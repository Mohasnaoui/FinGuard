"""Each gold folder is a complete snapshot. Never sum across snapshots."""

import os
from pathlib import Path

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

root = Path(os.getenv("LAKE", "/lake"))
schema = "seq LONG,id STRING,source INT,merchant INT,target INT,channel STRING,amount LONG,status STRING,created TIMESTAMP,score INT,label BOOLEAN"


def materialize(batch, epoch):
    # One immutable input file per event. A retried batch replaces its own partition.
    clean = batch.filter(
        "amount > 0 AND id IS NOT NULL AND seq IS NOT NULL"
    ).dropDuplicates(["seq"])
    clean.write.mode("overwrite").parquet(str(root / f"silver/batch={epoch}"))
    history = batch.sparkSession.read.parquet(str(root / "silver"))
    window = Window.partitionBy("id").orderBy(F.desc("seq"))
    latest = history.withColumn("rn", F.row_number().over(window)).filter("rn=1")
    kpi = latest.groupBy("channel", "status").agg(
        F.count("*").alias("operations"),
        F.sum("amount").alias("centimes"),
        F.avg("score").alias("avg_score"),
    )
    kpi.coalesce(1).write.mode("overwrite").parquet(
        str(root / f"gold/snapshot={epoch}")
    )


if __name__ == "__main__":
    spark = (
        SparkSession.builder.appName("FinGuard")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    events = spark.readStream.schema(schema).json(str(root / "bronze"))
    writer = events.writeStream.option(
        "checkpointLocation", str(root / "checkpoint")
    ).foreachBatch(materialize)
    if os.getenv("ONCE"):
        writer = writer.trigger(availableNow=True)
    else:
        writer = writer.trigger(processingTime="15 seconds")
    writer.start().awaitTermination()
