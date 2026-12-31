from pathlib import Path
import sqlite3
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CLEAN_DIR = BASE_DIR / "data_clean"
DB_PATH = BASE_DIR / "olist.db"

TABLE_FILES = {
    "customers": "olist_customers_dataset.csv",
    "geolocation_raw": "olist_geolocation_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
}

DATE_COLS = {
    "orders": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "order_items": ["shipping_limit_date"],
    "order_reviews": ["review_creation_date", "review_answer_timestamp"],
}


def load_csv(filename: str) -> pd.DataFrame:
    path = DATA_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Thieu file: {path}")
    return pd.read_csv(path)


def clean_geolocation(geo_df: pd.DataFrame) -> pd.DataFrame:
    geo_clean = (
        geo_df.groupby("geolocation_zip_code_prefix", as_index=False)
        .agg(
            lat=("geolocation_lat", "mean"),
            lng=("geolocation_lng", "mean"),
            city=("geolocation_city", "first"),
            state=("geolocation_state", "first"),
            points_count=("geolocation_zip_code_prefix", "count"),
        )
    )
    return geo_clean


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    dfs = {name: load_csv(fname) for name, fname in TABLE_FILES.items()}

    # Chuẩn hóa kiểu ngày
    for tbl, cols in DATE_COLS.items():
        for c in cols:
            dfs[tbl][c] = pd.to_datetime(dfs[tbl][c], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")

    # Khử trùng geolocation theo zip prefix trước khi nạp DB
    geo_clean = clean_geolocation(dfs.pop("geolocation_raw"))
    dfs["geolocation"] = geo_clean
    geo_clean.to_csv(CLEAN_DIR / "geolocation_dedup.csv", index=False, encoding="utf-8-sig")

    # Gộp tên danh mục tiếng Anh vào products để query BI gọn hơn
    products = dfs["products"].merge(
        dfs["category_translation"],
        on="product_category_name",
        how="left",
    )
    dfs["products"] = products

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        for name, df in dfs.items():
            df.to_sql(name, conn, index=False, if_exists="replace")
            print(f"Loaded {name}: {df.shape}")

        # Index khóa join để tăng tốc view/BI
        conn.executescript(
            """
            CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
            CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(order_status);
            CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);
            CREATE INDEX IF NOT EXISTS idx_items_product ON order_items(product_id);
            CREATE INDEX IF NOT EXISTS idx_payments_order ON order_payments(order_id);
            CREATE INDEX IF NOT EXISTS idx_reviews_order ON order_reviews(order_id);
            CREATE INDEX IF NOT EXISTS idx_customers_unique ON customers(customer_unique_id);
            CREATE INDEX IF NOT EXISTS idx_geo_zip ON geolocation(geolocation_zip_code_prefix);
            """
        )
        conn.commit()
    finally:
        conn.close()

    print(f"Done -> {DB_PATH}")


if __name__ == "__main__":
    main()