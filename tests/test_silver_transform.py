from datetime import date
from decimal import Decimal

from jobs.silver_transform import clean_customers, clean_orders, clean_products


def test_clean_orders_dedupes_on_order_and_product_not_order_alone(spark):
    """Une commande contient plusieurs lignes (une par produit) : dédupliquer sur
    order_id seul écraserait les lignes légitimes d'une même commande multi-produits
    (régression du bug rencontré en pratique : 542k -> 22k lignes)."""
    df = spark.createDataFrame(
        [
            ("INV1", 1, "P1", "2011-01-01 10:00:00", 2, 1.5),
            ("INV1", 1, "P2", "2011-01-01 10:00:00", 1, 3.0),  # même commande, autre produit
            ("INV1", 1, "P1", "2011-01-01 10:00:00", 2, 1.5),  # vrai doublon (order_id, product_id)
        ],
        "order_id string, customer_id int, product_id string, order_date string, quantity int, unit_price double",
    )

    result = clean_orders(df)

    assert result.count() == 2
    assert {row.product_id for row in result.collect()} == {"P1", "P2"}


def test_clean_orders_casts_types_and_drops_incomplete_rows(spark):
    df = spark.createDataFrame(
        [
            ("INV1", 1, "P1", "2011-01-01 10:00:00", 2, 1.5),
            ("INV2", None, "P2", "2011-01-02 10:00:00", 1, 2.0),  # customer_id manquant -> exclu
        ],
        "order_id string, customer_id int, product_id string, order_date string, quantity int, unit_price double",
    )

    result = clean_orders(df)
    row = result.collect()[0]

    assert result.count() == 1
    assert row.order_date == date(2011, 1, 1)
    assert row.unit_price == Decimal("1.50")


def test_clean_customers_dedupes_and_drops_missing_id(spark):
    df = spark.createDataFrame(
        [
            (1, "France"),
            (1, "France"),     # doublon
            (None, "Spain"),   # customer_id manquant -> exclu
        ],
        "customer_id int, region string",
    )

    result = clean_customers(df)

    assert result.count() == 1
    assert result.collect()[0].customer_id == 1


def test_clean_products_drops_rows_missing_id_or_name(spark):
    df = spark.createDataFrame(
        [
            ("P1", "Mug"),
            ("P1", "Mug"),       # doublon
            ("P2", None),        # nom manquant -> exclu
            (None, "No code"),   # code manquant -> exclu
        ],
        "product_id string, product_name string",
    )

    result = clean_products(df)

    assert result.count() == 1
    assert result.collect()[0].product_id == "P1"
