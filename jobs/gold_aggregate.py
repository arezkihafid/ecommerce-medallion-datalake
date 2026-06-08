"""Joint et agrège les données Silver pour produire des tables métier (Gold), chargées dans PostgreSQL."""

from pyspark.sql import functions as F

from common import get_spark, POSTGRES_URL, POSTGRES_PROPERTIES

SILVER_BUCKET = "s3a://silver"


def build_monthly_revenue(orders, customers):
    joined = orders.join(customers, on="customer_id", how="inner")
    return (
        joined.withColumn("year_month", F.date_format("order_date", "yyyy-MM"))
        .withColumn("line_revenue", F.col("quantity") * F.col("unit_price"))
        .groupBy("year_month", "region")
        .agg(
            F.sum("line_revenue").alias("revenue"),
            F.countDistinct("order_id").alias("order_count"),
        )
    )


def build_top_products(orders, products):
    joined = orders.join(products, on="product_id", how="inner")
    return (
        joined.withColumn("line_revenue", F.col("quantity") * F.col("unit_price"))
        .groupBy("product_id", "product_name")
        .agg(
            F.sum("quantity").alias("total_quantity"),
            F.sum("line_revenue").alias("total_revenue"),
        )
        .orderBy(F.desc("total_revenue"))
    )


def build_order_facts(orders, customers, products):
    return (
        orders.join(customers, on="customer_id", how="inner")
        .join(products, on="product_id", how="inner")
        .withColumn("revenue", F.col("quantity") * F.col("unit_price"))
        .select(
            "order_id",
            "customer_id",
            "region",
            "product_id",
            "product_name",
            "order_date",
            "quantity",
            "unit_price",
            "revenue",
        )
    )


def write_to_postgres(df, table_name):
    df.write.mode("overwrite").jdbc(url=POSTGRES_URL, table=table_name, properties=POSTGRES_PROPERTIES)


def main():
    spark = get_spark("gold-aggregate")

    orders = spark.read.parquet(f"{SILVER_BUCKET}/orders")
    customers = spark.read.parquet(f"{SILVER_BUCKET}/customers")
    products = spark.read.parquet(f"{SILVER_BUCKET}/products")

    monthly_revenue = build_monthly_revenue(orders, customers)
    top_products = build_top_products(orders, products)
    order_facts = build_order_facts(orders, customers, products)

    write_to_postgres(monthly_revenue, "gold_monthly_revenue")
    write_to_postgres(top_products, "gold_top_products")
    write_to_postgres(order_facts, "gold_order_facts")

    print(f"[gold] gold_monthly_revenue: {monthly_revenue.count()} lignes")
    print(f"[gold] gold_top_products: {top_products.count()} lignes")
    print(f"[gold] gold_order_facts: {order_facts.count()} lignes")

    spark.stop()


if __name__ == "__main__":
    main()
