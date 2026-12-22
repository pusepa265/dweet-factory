import os
import uuid
from flask import Flask, jsonify, render_template, request
from db import get_db, init_db

app = Flask(__name__)
CATEGORIES = ["Shoes", "T-shirts", "Shirts", "Caps", "Trousers", "Underwear", "Necklaces"]

init_db()


@app.route("/")
def home():
    return render_template("store.html", categories=CATEGORIES)


@app.route("/api/products", methods=["GET"])
def list_products():
    category = request.args.get("category", "").strip()
    search = request.args.get("search", "").strip()

    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if category and category != "All":
        query += " AND category = ?"
        params.append(category)

    if search:
        query += " AND (name LIKE ? OR description LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])

    query += " ORDER BY id DESC"

    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()

    return jsonify([dict(r) for r in rows])


@app.route("/api/checkout", methods=["POST"])
def checkout():
    data = request.get_json(silent=True) or {}

    customer_name = (data.get("customer_name") or "").strip()
    phone_number = (data.get("phone_number") or "").strip()
    delivery_address = (data.get("delivery_address") or "").strip()
    payment_method = (data.get("payment_method") or "").strip()
    payment_account = (data.get("payment_account") or "").strip() or phone_number
    pin_code = (data.get("pin_code") or "").strip()
    product_id = data.get("product_id")
    quantity = int(data.get("quantity") or 1)

    if not all([customer_name, phone_number, delivery_address, payment_method, product_id]):
        return jsonify({"error": "Please fill in all required customer, address, and payment fields."}), 400

    if payment_method not in ("Airtel Money", "TNM Mpamba", "PayPal", "Visa Card"):
        return jsonify({"error": "Invalid payment method."}), 400

    # PIN is entered on the customer's handset via gateway/USSD, not inside the browser.

    if quantity < 1:
        return jsonify({"error": "Quantity must be at least 1."}), 400

    with get_db() as conn:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not product:
            return jsonify({"error": "Product not found."}), 404

        if product["stock"] < quantity or product["status"] == "SOLD":
            return jsonify({"error": "Sorry, this item is sold out or does not have enough stock."}), 409

        new_stock = product["stock"] - quantity
        new_status = "SOLD" if new_stock <= 0 else "AVAILABLE"
        total_amount = float(product["price"]) * quantity
        order_ref = f"DWT-{uuid.uuid4().hex[:8].upper()}"

        conn.execute(
            "UPDATE products SET stock = ?, status = ? WHERE id = ?",
            (new_stock, new_status, product_id),
        )

        stored_account = (
            f"**** **** **** {payment_account[-4:]}"
            if payment_method == "Visa Card" and len(payment_account) >= 4
            else payment_account
        )

        conn.execute(
            """
            INSERT INTO orders (
                order_ref, customer_name, phone_number, delivery_address,
                payment_method, payment_account, product_id, product_name,
                quantity, unit_price, total_amount, pin_verified
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                order_ref,
                customer_name,
                phone_number,
                delivery_address,
                payment_method,
                stored_account,
                product["id"],
                product["name"],
                quantity,
                product["price"],
                total_amount,
            ),
        )

    sms_message = (
        f"Dweet Factory ({order_ref}): Thank you, {customer_name}. Once you complete the PIN prompt on your phone "
        f"({payment_method}), you will receive a call from a Dweet Factory sales agent regarding your order of "
        f"{quantity}x {product['name']} (MWK {total_amount:,.0f}) for delivery to {delivery_address}."
    )

    return jsonify({
        "success": True,
        "order_ref": order_ref,
        "product_name": product["name"],
        "new_stock": new_stock,
        "status": new_status,
        "total_amount": total_amount,
        "sms_message": sms_message,
    })



@app.route("/api/placeholder/<category>")
def placeholder_img(category):
    palette = {
        "Shoes": ("#1E1C21", "#E31E24"),
        "T-shirts": ("#1E1C21", "#F9B233"),
        "Shirts": ("#1E1C21", "#46B3E6"),
        "Caps": ("#1E1C21", "#FCEE21"),
        "Trousers": ("#1E1C21", "#7AC143"),
        "Underwear": ("#2B2830", "#46B3E6"),
        "Necklaces": ("#1E1C21", "#F9B233"),
    }
    bg, fg = palette.get(category, ("#1E1C21", "#7AC143"))
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400" viewBox="0 0 600 400">
      <rect width="600" height="400" fill="{bg}"/>
      <rect x="0" y="386" width="120" height="14" fill="#E31E24"/>
      <rect x="120" y="386" width="120" height="14" fill="#F9B233"/>
      <rect x="240" y="386" width="120" height="14" fill="#FCEE21"/>
      <rect x="360" y="386" width="120" height="14" fill="#46B3E6"/>
      <rect x="480" y="386" width="120" height="14" fill="#7AC143"/>
      <text x="300" y="185" text-anchor="middle" fill="#FFFFFF" font-family="sans-serif" font-size="44" font-weight="800">DWEET FACTORY</text>
      <text x="300" y="235" text-anchor="middle" fill="{fg}" font-family="sans-serif" font-size="24" font-weight="700">{category.upper()}</text>
    </svg>"""
    return svg, 200, {"Content-Type": "image/svg+xml"}


@app.route("/api/pay-logo/<slug>")
def pay_logo(slug):
    logos = {
        "airtel": """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90" viewBox="0 0 160 90">
          <rect width="160" height="90" rx="12" fill="#E31E24"/>
          <circle cx="80" cy="34" r="16" fill="none" stroke="#FFFFFF" stroke-width="5"/>
          <text x="80" y="72" text-anchor="middle" fill="#FFFFFF" font-family="sans-serif" font-size="18" font-weight="800">airtel money</text>
        </svg>""",
        "mpamba": """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90" viewBox="0 0 160 90">
          <rect width="160" height="90" rx="12" fill="#15803D"/>
          <rect x="6" y="76" width="148" height="8" rx="4" fill="#FACC15"/>
          <text x="80" y="42" text-anchor="middle" fill="#FFFFFF" font-family="sans-serif" font-size="20" font-weight="800">TNM</text>
          <text x="80" y="64" text-anchor="middle" fill="#FEF08A" font-family="sans-serif" font-size="15" font-weight="700">MPAMBA</text>
        </svg>""",
        "visa": """<svg xmlns="http://www.w3.org/2000/svg" width="160" height="90" viewBox="0 0 160 90">
          <rect width="160" height="90" rx="12" fill="#1A1F71"/>
          <polygon points="24,22 46,22 38,34 18,34" fill="#F9B233"/>
          <text x="84" y="56" text-anchor="middle" fill="#FFFFFF" font-family="sans-serif" font-size="30" font-style="italic" font-weight="900">VISA</text>
        </svg>""",
    }
    svg = logos.get(slug)
    if not svg:
        return "", 404
    return svg, 200, {"Content-Type": "image/svg+xml"}



@app.route("/v2")
def nike_draft():
    return render_template("nike_draft.html")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
