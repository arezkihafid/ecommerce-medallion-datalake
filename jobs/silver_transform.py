"""Nettoie les données Bronze (types, doublons, valeurs nulles) et écrit le résultat dans la couche Silver."""

from pyspark.sql import functions as F

from common import get_spark

BRONZE_BUCKET = "s3a://bronze"
SILVER_BUCKET = "s3a://silver"


def clean_orders(df):
    return (
        df.dropDuplicates(["order_id", "product_id"])
        .dropna(subset=["order_id", "customer_id", "product_id"])
        .withColumn("order_date", F.to_date("order_date"))
        .withColumn("quantity", F.col("quantity").cast("int"))
        .withColumn("unit_price", F.col("unit_price").cast("decimal(10,2)"))
    )


def clean_customers(df):
    return df.dropDuplicates(["customer_id"]).dropna(subset=["customer_id"])


def clean_products(df):
    return df.dropDuplicates(["product_id"]).dropna(subset=["product_id", "product_name"])


def main():
    spark = get_spark("silver-transform")

    orders = clean_orders(spark.read.parquet(f"{BRONZE_BUCKET}/orders"))
    customers = clean_customers(spark.read.parquet(f"{BRONZE_BUCKET}/customers"))
    products = clean_products(spark.read.parquet(f"{BRONZE_BUCKET}/products"))

    orders.write.mode("overwrite").parquet(f"{SILVER_BUCKET}/orders")
    customers.write.mode("overwrite").parquet(f"{SILVER_BUCKET}/customers")
    products.write.mode("overwrite").parquet(f"{SILVER_BUCKET}/products")

    print(f"[silver] orders: {orders.count()} | customers: {customers.count()} | products: {products.count()}")

    spark.stop()


if __name__ == "__main__":
    main()
