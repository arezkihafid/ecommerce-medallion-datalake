"""Lit les fichiers CSV bruts et les écrit tels quels (Parquet) dans la couche Bronze sur MinIO."""

from common import get_spark

RAW_PATH = "/opt/data/raw"
BRONZE_BUCKET = "s3a://bronze"

SOURCES = ["orders", "customers", "products"]


def main():
    spark = get_spark("bronze-ingest")

    for source in SOURCES:
        df = spark.read.option("header", True).option("inferSchema", True).csv(f"{RAW_PATH}/{source}.csv")
        df.write.mode("overwrite").parquet(f"{BRONZE_BUCKET}/{source}")
        print(f"[bronze] {source}: {df.count()} lignes ingérées")

    spark.stop()


if __name__ == "__main__":
    main()
