from pathlib import Path
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "olist.db"
EXPORTS_DIR = BASE_DIR / "exports"


def create_views(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        DROP VIEW IF EXISTS v_monthly_gmv_orders;
        CREATE VIEW v_monthly_gmv_orders AS
        SELECT
            substr(o.order_purchase_timestamp, 1, 7) AS year_month,
            COUNT(DISTINCT o.order_id) AS orders_count,
            SUM(i.price) AS item_revenue,
            SUM(i.freight_value) AS freight_total,
            SUM(i.price + i.freight_value) AS gmv,
            ROUND(SUM(i.price + i.freight_value) * 1.0 / NULLIF(COUNT(DISTINCT o.order_id), 0), 2) AS aov
        FROM orders o
        JOIN order_items i ON o.order_id = i.order_id
        WHERE o.order_status NOT IN ('canceled', 'unavailable')
          AND substr(o.order_purchase_timestamp, 1, 7) BETWEEN '2017-01' AND '2018-08'
        GROUP BY 1
        ORDER BY 1;

        DROP VIEW IF EXISTS v_category_performance;
        CREATE VIEW v_category_performance AS
        SELECT
            COALESCE(p.product_category_name_english, 'unknown') AS category_en,
            COUNT(DISTINCT i.order_id) AS orders_count,
            COUNT(*) AS items_sold,
            ROUND(SUM(i.price + i.freight_value), 2) AS gmv,
            ROUND(AVG(r.review_score), 2) AS avg_review_score
        FROM order_items i
        JOIN orders o ON i.order_id = o.order_id
        LEFT JOIN products p ON i.product_id = p.product_id
        LEFT JOIN (
            SELECT order_id, AVG(review_score) AS review_score
            FROM order_reviews
            GROUP BY order_id
        ) r ON o.order_id = r.order_id
        WHERE o.order_status = 'delivered'
        GROUP BY 1
        ORDER BY gmv DESC;

        DROP VIEW IF EXISTS v_delivery_sla_reviews;
        CREATE VIEW v_delivery_sla_reviews AS
        SELECT
            CASE
                WHEN date(order_delivered_customer_date) > date(order_estimated_delivery_date)
                THEN 'Late' ELSE 'On-Time / Early'
            END AS delivery_status,
            COUNT(DISTINCT o.order_id) AS orders_count,
            ROUND(AVG(julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp)), 2) AS avg_lead_days,
            ROUND(AVG(r.review_score), 2) AS avg_review_score
        FROM orders o
        LEFT JOIN (
            SELECT order_id, AVG(review_score) AS review_score
            FROM order_reviews
            GROUP BY order_id
        ) r ON o.order_id = r.order_id
        WHERE o.order_status = 'delivered'
          AND o.order_delivered_customer_date IS NOT NULL
          AND o.order_estimated_delivery_date IS NOT NULL
        GROUP BY 1;

        DROP VIEW IF EXISTS v_payment_mix;
        CREATE VIEW v_payment_mix AS
        SELECT
            payment_type,
            COUNT(*) AS tx_count,
            ROUND(AVG(payment_installments), 2) AS avg_installments,
            ROUND(SUM(payment_value), 2) AS total_paid
        FROM order_payments
        GROUP BY 1
        ORDER BY total_paid DESC;

        DROP VIEW IF EXISTS v_customer_repeat_rate;
        CREATE VIEW v_customer_repeat_rate AS
        WITH cust_orders AS (
            SELECT
                c.customer_unique_id,
                c.customer_state,
                COUNT(DISTINCT o.order_id) AS total_orders,
                SUM(p.payment_value) AS total_payment
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            LEFT JOIN order_payments p ON o.order_id = p.order_id
            GROUP BY 1, 2
        )
        SELECT
            customer_state,
            COUNT(*) AS unique_customers,
            SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END) AS repeat_customers,
            ROUND(SUM(CASE WHEN total_orders > 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS repeat_rate_pct,
            ROUND(AVG(total_payment), 2) AS avg_spend_per_customer
        FROM cust_orders
        GROUP BY 1
        ORDER BY unique_customers DESC;
        """
    )
    conn.commit()


def export_and_plot(conn: sqlite3.Connection) -> None:
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    views = [
        "v_monthly_gmv_orders",
        "v_category_performance",
        "v_delivery_sla_reviews",
        "v_payment_mix",
        "v_customer_repeat_rate",
    ]
    data = {}
    for v in views:
        df = pd.read_sql_query(f"SELECT * FROM {v}", conn)
        df.to_csv(EXPORTS_DIR / f"{v.removeprefix('v_')}.csv", index=False, encoding="utf-8-sig")
        data[v] = df

    fig, axes = plt.subplots(2, 2, figsize=(13, 8))

    m = data["v_monthly_gmv_orders"]
    axes[0, 0].plot(m["year_month"], m["gmv"] / 1e6, marker="o")
    axes[0, 0].set_title("Monthly GMV (Million BRL)")
    axes[0, 0].tick_params(axis="x", rotation=45)
    axes[0, 0].grid(True, alpha=0.3)

    c = data["v_category_performance"].head(10).iloc[::-1]
    axes[0, 1].barh(c["category_en"], c["gmv"] / 1e5)
    axes[0, 1].set_title("Top 10 Categories by GMV (x100k)")
    axes[0, 1].grid(True, axis="x", alpha=0.3)

    s = data["v_delivery_sla_reviews"]
    axes[1, 0].bar(s["delivery_status"], s["avg_review_score"])
    axes[1, 0].set_title("Avg Review Score: On-Time vs Late")
    axes[1, 0].set_ylim(0, 5.2)
    axes[1, 0].grid(True, axis="y", alpha=0.3)

    pm = data["v_payment_mix"]
    axes[1, 1].bar(pm["payment_type"], pm["total_paid"] / 1e6)
    axes[1, 1].set_title("Payment Volume by Type (Million BRL)")
    axes[1, 1].grid(True, axis="y", alpha=0.3)

    plt.tight_layout()
    plt.savefig(EXPORTS_DIR / "olist_overview.png", dpi=150)
    plt.close(fig)


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError("Chua co olist.db. Hay chay 01_build_olist.py truoc.")
    conn = sqlite3.connect(DB_PATH)
    try:
        create_views(conn)
        export_and_plot(conn)
        print(f"Done views & exports -> {EXPORTS_DIR}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()