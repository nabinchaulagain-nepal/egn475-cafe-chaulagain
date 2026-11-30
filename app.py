import os
from datetime import datetime

from flask import abort, Flask, redirect, render_template, request, url_for

import db

app = Flask(__name__)
app.config["DATABASE"] = os.path.join(app.instance_path, "cafe.sqlite")
os.makedirs(app.instance_path, exist_ok=True)
db.init_app(app)


@app.route("/")
def home():
    return redirect(url_for("menu"))


@app.route("/menu")
def menu():
    database = db.get_db()
    menu_items = database.execute(
        "SELECT id, name, description, category, price_cents, available FROM menu_items"
    ).fetchall()

    menu_by_category = {}
    for item in menu_items:
        menu_by_category.setdefault(item["category"], []).append(item)

    return render_template("menu.html", menu_by_category=menu_by_category)


@app.route("/menu/<int:item_id>")
def item_detail(item_id):
    item = db.get_db().execute(
        "SELECT id, name, description, category, price_cents, available "
        "FROM menu_items WHERE id = ?",
        (item_id,),
    ).fetchone()
    if item is None:
        abort(404)
    return render_template("item.html", item=item)


@app.route("/kitchen")
def kitchen():
    database = db.get_db()
    order_rows = database.execute(
        "SELECT id, customer_name, status, notes, created_at "
        "FROM orders ORDER BY created_at ASC"
    ).fetchall()

    orders_oldest_first = []
    for order_row in order_rows:
        order_items = database.execute(
            "SELECT oi.quantity, mi.name "
            "FROM order_items AS oi "
            "JOIN menu_items AS mi ON mi.id = oi.menu_item_id "
            "WHERE oi.order_id = ?",
            (order_row["id"],),
        ).fetchall()

        created_at = datetime.strptime(order_row["created_at"], "%Y-%m-%d %H:%M:%S")
        orders_oldest_first.append({
            "id": order_row["id"],
            "customer": order_row["customer_name"],
            "time": created_at.strftime("%-I:%M %p"),
            "status": order_row["status"],
            "items": [dict(item) for item in order_items],
            "note": order_row["notes"],
        })

    sold_out_items = database.execute(
        "SELECT id, name, description, category, price_cents, available "
        "FROM menu_items WHERE available = 0"
    ).fetchall()

    return render_template(
        "kitchen.html",
        orders=orders_oldest_first,
        sold_out_items=sold_out_items,
    )


@app.route("/admin/menu/new", methods=["GET", "POST"])
def new_menu_item():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "")
        category = request.form.get("category", "")
        price = request.form.get("price", "")

        if not name:
            return render_template(
                "menu_form.html",
                error="Name is required.",
                name=name,
                description=description,
                category=category,
                price=price,
            )

        try:
            if not price.strip():
                raise ValueError
            price_cents = round(float(price) * 100)
        except (ValueError, TypeError, OverflowError):
            return render_template(
                "menu_form.html",
                error="Enter a valid price.",
                name=name,
                description=description,
                category=category,
                price=price,
            )

        database = db.get_db()
        database.execute(
            "INSERT INTO menu_items (name, description, category, price_cents) "
            "VALUES (?, ?, ?, ?)",
            (name, description, category, price_cents),
        )
        database.commit()
        return redirect(url_for("menu"))

    return render_template("menu_form.html")


if __name__ == "__main__":
    app.run(debug=True)
