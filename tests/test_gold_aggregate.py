from datetime import date
from decimal import Decimal

from jobs.gold_aggregate import build_monthly_revenue, build_order_facts, build_top_products


def _orders(spark):
    return spark.createDataFrame(
        [
            ("INV1", 1, "P1", date(2011, 1, 15), 2, Decimal("10.00")),
            ("INV1", 1, "P2", date(2011, 1, 15), 1, Decimal("5.00")),
            ("INV2", 2, "P1", date(2011, 2, 20), 3, Decimal("10.00")),
        ],
        "order_id string, customer_id int, product_id string, order_date date, quantity int, unit_price decimal(10,2)",
    )


def _customers(spark):
    return spark.createDataFrame(
        [(1, "France"), (2, "Germany")],
        "customer_id int, region string",
    )


def _products(spark):
    return spark.createDataFrame(
        [("P1", "Mug"), ("P2", "Plate")],
        "product_id string, product_name string",
    )


def test_build_monthly_revenue_aggregates_by_month_and_region(spark):
    result = build_monthly_revenue(_orders(spark), _customers(spark)).collect()
    by_key = {(r.year_month, r.region): r for r in result}

    france_jan = by_key[("2011-01", "France")]
    assert france_jan.revenue == Decimal("25.00")  # 2*10 + 1*5
    assert france_jan.order_count == 1

    germany_feb = by_key[("2011-02", "Germany")]
    assert germany_feb.revenue == Decimal("30.00")  # 3*10
    assert germany_feb.order_count == 1


def test_build_top_products_sums_quantity_and_revenue_per_product(spark):
    result = build_top_products(_orders(spark), _products(spark)).collect()
    by_id = {r.product_id: r for r in result}

    assert by_id["P1"].total_quantity == 5       # 2 + 3
    assert by_id["P1"].total_revenue == Decimal("50.00")  # 2*10 + 3*10
    assert by_id["P2"].total_quantity == 1
    assert by_id["P2"].total_revenue == Decimal("5.00")


def test_build_order_facts_joins_and_computes_line_revenue(spark):
    result = build_order_facts(_orders(spark), _customers(spark), _products(spark)).collect()
    by_line = {(r.order_id, r.product_id): r for r in result}

    line = by_line[("INV1", "P1")]
    assert line.region == "France"
    assert line.product_name == "Mug"
    assert line.revenue == Decimal("20.00")  # 2 * 10.00
    assert len(result) == 3
