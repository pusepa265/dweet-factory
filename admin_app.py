import os
import time
from pathlib import Path
from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename
from db import get_db, init_db

app = Flask(__name__)
UPLOAD_DIR = Path(__file__).parent / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

CATEGORIES = ["Shoes", "T-shirts", "Shirts", "Caps", "Trousers", "Underwear", "Necklaces"]

init_db()


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


@app.route("/")
def dashboard():
    return render_template("admin.html", categories=CATEGORIES)



@app.route("/purchases")
def purchases_page():
    return render_template("purchases.html")

@app.route("/api/admin/overview", methods=["GET"])
def overview():
    with get_db() as conn:
        products = [dict(r) for r in conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()]
        orders = [dict(r) for r in conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()]

    for p in products:
        p["reorder_needed"] = max(0, (p["reorder_level"] * 2) - p["stock"]) if p["stock"] <= p["reorder_level"] else 0

    total_revenue = sum(o["total_amount"] for o in orders)
    sold_out_count = sum(1 for p in products if p["status"] == "SOLD")
    low_stock_count = sum(1 for p in products if p["stock"] <= p["reorder_level"])

    return jsonify({
        "products": products,
        "orders": orders,
        "stats": {
            "total_products": len(products),
            "sold_out_count": sold_out_count,
            "low_stock_count": low_stock_count,
            "total_orders": len(orders),
            "total_revenue": total_revenue,
        },
    })


@app.route("/api/admin/products", methods=["POST"])
def add_product():
    name = (request.form.get("name") or "").strip()
    category = (request.form.get("category") or "").strip()
    price = float(request.form.get("price") or 0)
    stock = int(request.form.get("stock") or 0)
    reorder_level = int(request.form.get("reorder_level") or 3)
    description = (request.form.get("description") or "").strip()
    image_url = (request.form.get("image_url") or "").strip()

    if not name or category not in CATEGORIES or price <= 0:
        return jsonify({"error": "Provide a valid name, category, and price."}), 400

    file = request.files.get("image_file")
    if file and file.filename and allowed_file(file.filename):
        filename = f"{int(time.time())}_{secure_filename(file.filename)}"
        file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
        image_url = f"/uploads/{filename}"

    status = "SOLD" if stock <= 0 else "AVAILABLE"

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO products (name, category, price, stock, reorder_level, description, image_url, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, category, price, stock, reorder_level, description, image_url, status),
        )

    return jsonify({"success": True})


@app.route("/api/admin/products/<int:product_id>/restock", methods=["POST"])
def restock_product(product_id):
    data = request.get_json(silent=True) or {}
    add_qty = int(data.get("quantity") or 0)
    if add_qty <= 0:
        return jsonify({"error": "Restock quantity must be positive."}), 400

    with get_db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not product:
            return jsonify({"error": "Product not found."}), 404
        new_stock = product["stock"] + add_qty
        conn.execute(
            "UPDATE products SET stock = ?, status = 'AVAILABLE' WHERE id = ?",
            (new_stock, product_id),
        )

    return jsonify({"success": True, "new_stock": new_stock})


@app.route("/api/admin/products/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    with get_db() as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    return jsonify({"success": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5001))
    app.run(host="0.0.0.0", port=port)
