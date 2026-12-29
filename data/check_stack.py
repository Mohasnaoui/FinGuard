"""Run inside the projections service against the optional data stack."""

import os
from time import sleep

from bridge import GraphDatabase, Redis, store
from minio.error import MinioException
from neo4j.exceptions import DriverError, Neo4jError
from redis.exceptions import RedisError
from urllib3.exceptions import HTTPError

for _ in range(48):
    try:
        with (
            GraphDatabase.driver(
                "bolt://neo4j:7687", auth=("neo4j", os.environ["GRAPH_PASSWORD"])
            ) as graph,
            graph.session() as session,
        ):
            n = session.run("MATCH (o:Operation) RETURN count(o) AS n").single()["n"]
            assert n >= 11, n
        assert Redis(host="redis").zcard("account:1:operations") >= 3
        lake = store()
        for layer in ["bronze", "silver", "gold"]:
            assert next(
                lake.list_objects("finguard", prefix=layer + "/", recursive=True), None
            ), layer
        print("PASS Kafka projections + Spark outputs")
        break
    except (
        AssertionError,
        OSError,
        RedisError,
        DriverError,
        Neo4jError,
        MinioException,
        HTTPError,
    ) as err:
        print("Waiting for data", repr(err), flush=True)
        sleep(5)
else:
    raise SystemExit("Incomplete pipeline after 4 minutes")
