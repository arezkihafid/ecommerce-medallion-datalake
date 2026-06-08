"""Adapte le dataset public 'Online Retail' (UCI) au schéma attendu par le pipeline
(orders.csv, customers.csv, products.csv) et écrit le résultat dans data/raw/.

Source : https://archive.ics.uci.edu/dataset/352/online+retail
Colonnes d'origine : InvoiceNo, StockCode, Description, Quantity, InvoiceDate,
                     UnitPrice, CustomerID, Country
"""

import pandas as pd

RAW_DIR = "data/raw"
SOURCE_FILE = f"{RAW_DIR}/Online Retail.xlsx"

df = pd.read_excel(SOURCE_FILE)
df["CustomerID"] = df["CustomerID"].astype("Int64")  # évite le suffixe ".0" issu du float (NaN présents)

orders = df.rename(
    columns={
        "InvoiceNo": "order_id",
        "CustomerID": "customer_id",
        "StockCode": "product_id",
        "InvoiceDate": "order_date",
        "Quantity": "quantity",
        "UnitPrice": "unit_price",
    }
)[["order_id", "customer_id", "product_id", "order_date", "quantity", "unit_price"]]

customers = (
    df.dropna(subset=["CustomerID"])
    .rename(columns={"CustomerID": "customer_id", "Country": "region"})
    .drop_duplicates(subset=["customer_id"])[["customer_id", "region"]]
)

products = (
    df.dropna(subset=["StockCode", "Description"])
    .rename(columns={"StockCode": "product_id", "Description": "product_name"})
    .drop_duplicates(subset=["product_id"])[["product_id", "product_name"]]
)

orders.to_csv(f"{RAW_DIR}/orders.csv", index=False)
customers.to_csv(f"{RAW_DIR}/customers.csv", index=False)
products.to_csv(f"{RAW_DIR}/products.csv", index=False)

print(f"orders: {len(orders)} lignes")
print(f"customers: {len(customers)} lignes")
print(f"products: {len(products)} lignes")
