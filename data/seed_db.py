"""Seeds a SQLite DB with 15 edge-case orders. Run: python -m data.seed_db"""
import os, sqlite3, sys

ORDERS = [
 # order_id, customer, product, category, amount, status, delivered_date, prior_returns_90d, is_final_sale
 (1001, "C01", "Wireless Headphones", "electronics", 2499, "delivered", "2025-02-20", 0, 0),
 (1002, "C02", "Cotton T-Shirt", "apparel", 799, "delivered", "2025-02-01", 0, 0),
 (1003, "C03", "Running Shoes", "apparel", 3499, "delivered", "2025-01-30", 1, 0),   # day 30 boundary -> ok
 (1004, "C04", "Denim Jacket", "apparel", 4999, "delivered", "2025-01-29", 0, 0),    # day 31 -> expired
 (1005, "C05", "Gaming Laptop", "electronics", 64999, "delivered", "2025-02-25", 0, 0),
 (1006, "C06", "Innerwear Pack", "innerwear", 599, "delivered", "2025-02-27", 0, 0),
 (1007, "C07", "Phone Case", "accessories", 299, "shipped", None, 0, 0),
 (1008, "C08", "Mixer Grinder", "home", 3999, "refunded", "2025-02-10", 0, 0),
 (1009, "C09", "Novel Box Set", "books", 450, "delivered", "2025-02-15", 3, 0),      # return abuse
 (1010, "C10", "Smartwatch", "electronics", 9999, "delivered", "2025-02-10", 0, 0),  # <=10000 boundary -> ok
 (1011, "C11", "Tablet", "electronics", 10001, "delivered", "2025-02-12", 0, 0),     # >10000 -> high value
 (1012, "C12", "Protein Powder", "perishables", 1899, "delivered", "2025-02-26", 0, 0),
 (1013, "C13", "Laptop Backpack", "accessories", 1299, "delivered", "2025-02-28", 2, 0),
 (1014, "C14", "Desk Lamp", "home", 1500, "cancelled", None, 0, 0),
 (1015, "C15", "Custom Printed Mug", "home", 399, "delivered", "2025-02-25", 0, 1),  # final sale
]

def seed(db_path: str) -> None:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    if os.path.exists(db_path):
        os.remove(db_path)
    con = sqlite3.connect(db_path)
    con.executescript("""
    CREATE TABLE orders(order_id INTEGER PRIMARY KEY, customer_id TEXT, product TEXT, category TEXT,
        amount REAL, status TEXT, delivered_date TEXT, prior_returns_90d INTEGER, is_final_sale INTEGER);
    CREATE TABLE tickets(ticket_id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, decision TEXT,
        reason_code TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?)", ORDERS)
    con.commit(); con.close()

if __name__ == "__main__":
    path = os.getenv("DB_PATH", "data/orders.db")
    seed(path)
    print(f"Seeded {len(ORDERS)} orders into {path}")
