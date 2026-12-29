"""Transactional outbox to Kafka. Replays are safe by event sequence."""

import io
import json
import os
import time
from pathlib import Path

import psycopg
from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic
from minio import Minio
from neo4j import GraphDatabase
from redis import Redis

TOPIC = "bank.decisions"
CFG = {"bootstrap.servers": "kafka:9092"}
ROOT = Path("/lake")


def ensure_topic():
    future = AdminClient(CFG).create_topics(
        [NewTopic(TOPIC, 1, 1)], operation_timeout=10
    )[TOPIC]
    try:
        future.result(timeout=15)
    except KafkaException as exc:
        if exc.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
            raise


def publish():
    producer = Producer(
        {**CFG, "enable.idempotence": True, "message.timeout.ms": 10000}
    )
    with psycopg.connect(
        host="postgres", user="bank", dbname="bank", password=os.environ["DB_PASSWORD"]
    ) as db:
        while True:
            with db.transaction():
                batch = db.execute(
                    "select seq,payload from events where not sent order by seq limit 100 for update"
                ).fetchall()
                errors = []

                def ack(err, msg, errors=errors):
                    if err:
                        errors.append(err)

                for seq, row in batch:
                    # Notes are kept in PostgreSQL only.
                    row.pop("note", None)
                    producer.produce(
                        TOPIC,
                        key=row["id"],
                        value=json.dumps(dict(seq=seq, **row)),
                        on_delivery=ack,
                    )
                if producer.flush(15) or errors:
                    raise RuntimeError(errors)
                if batch:
                    db.execute(
                        "update events set sent=true where seq=any(%s)",
                        ([s for s, _ in batch],),
                    )
            if not batch:
                time.sleep(1)


def store():
    client = Minio(
        "minio:9000",
        access_key="finguard",
        secret_key=os.environ["LAKE_PASSWORD"],
        secure=False,
    )
    if not client.bucket_exists("finguard"):
        client.make_bucket("finguard")
    return client


def graph_write(session, row):
    session.run(
        """
        MERGE (a:Account {id:$source})
        MERGE (o:Operation {id:$id})
        MERGE (a)-[:INITIATED]->(o)
        MERGE (d:Destination {key:$destination})
        MERGE (o)-[:TO]->(d)
        WITH o WHERE coalesce(o.seq,0)<$seq
        SET o.seq=$seq,o.amount=$amount,o.status=$status,o.fraud=$label
    """,
        destination=(
            "merchant:" + str(row["merchant"])
            if row["merchant"]
            else "account:" + str(row["target"])
        ),
        **row,
    ).consume()


def consume():
    cache = Redis(host="redis")
    s3 = store()
    graph = GraphDatabase.driver(
        "bolt://neo4j:7687", auth=("neo4j", os.environ["GRAPH_PASSWORD"])
    )
    reader = Consumer(
        {
            **CFG,
            "group.id": "projection-v1",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    reader.subscribe([TOPIC])
    with graph.session() as session:
        while True:
            msg = reader.poll(1)
            if msg is None:
                continue
            if msg.error():
                raise KafkaException(msg.error())
            raw = msg.value()
            row = json.loads(raw)
            seq = row["seq"]
            s3.put_object(
                "finguard",
                f"bronze/{seq}.json",
                io.BytesIO(raw),
                len(raw),
                "application/json",
            )
            graph_write(session, row)
            cache.zadd(f"account:{row['source']}:operations", {row["id"]: seq}, gt=True)
            cache.zremrangebyrank(f"account:{row['source']}:operations", 0, -101)
            dest = ROOT / "bronze" / f"{seq}.json"
            if not dest.exists():
                tmp = ROOT / f".{seq}.part"
                tmp.write_bytes(raw)
                tmp.replace(dest)
            reader.commit(message=msg, asynchronous=False)


def sync():
    s3 = store()
    seen = set()
    while True:
        for layer in ["silver", "gold"]:
            for path in (ROOT / layer).rglob("*.parquet"):
                if path not in seen and "_temporary" not in path.parts:
                    s3.fput_object("finguard", str(path.relative_to(ROOT)), str(path))
                    seen.add(path)
        time.sleep(10)


if __name__ == "__main__":
    ensure_topic()
    {"publish": publish, "consume": consume, "sync": sync}[os.environ["JOB"]]()
