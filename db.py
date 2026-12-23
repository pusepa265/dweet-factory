import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.environ.get("DB_PATH", Path(__file__).parent / "dweet_factory.db"))


def get_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 1,
                reorder_level INTEGER NOT NULL DEFAULT 3,
                description TEXT DEFAULT '',
                image_url TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'AVAILABLE',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_ref TEXT NOT NULL UNIQUE,
                customer_name TEXT NOT NULL,
                phone_number TEXT NOT NULL,
                delivery_address TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                payment_account TEXT NOT NULL,
                product_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                unit_price REAL NOT NULL,
                total_amount REAL NOT NULL,
                pin_verified INTEGER NOT NULL DEFAULT 1,
                delivery_status TEXT NOT NULL DEFAULT 'CONFIRMED - PREPARING DELIVERY',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products(id)
            );
            """
        )

        count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if count == 0 and os.environ.get("SEED_STARTER_PRODUCTS") == "1":
            starter_products = [
                ("Blantyre Street Runners", "Shoes", 45000, 5, 3, "Lightweight everyday sneakers.", ""),
                ("Classic Dweet Tee", "T-shirts", 15000, 8, 4, "100% cotton crewneck t-shirt.", ""),
                ("Crisp Oxford Shirt", "Shirts", 28000, 4, 3, "Slim-fit long sleeve button-up.", ""),
                ("Dweet Heritage Cap", "Caps", 9500, 6, 3, "Structured curved-brim cap.", ""),
                ("Tailored Chino Trousers", "Trousers", 32000, 3, 2, "Stretch cotton chinos.", ""),
                ("Essential Cotton Boxers (3-Pack)", "Underwear", 14000, 10, 5, "Breathable everyday comfort.", ""),
                ("Cuban Link Chain", "Necklaces", 22000, 2, 2, "Stainless steel gold-tone necklace.", ""),
            ]
            conn.executemany(
                """
                INSERT INTO products (name, category, price, stock, reorder_level, description, image_url)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                starter_products,
            )


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {DB_PATH}")
