import math
import os
import sqlite3
from datetime import datetime

from flask import abort, Flask, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev")
app.config["DATABASE"] = os.path.join(app.instance_path, "cafe.sqlite")
os.makedirs(app.instance_path, exist_ok=True)
db.init_app(app)

CATEGORIES = ["Drinks", "Pastries", "Sandwiches", "Breakfast", "Desserts"]
NEXT_STATUS = {
    "received": "preparing",
    "preparing": "ready",
    "ready": "picked up",
}


@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
    else:
        g.user = db.get_db().execute(
            "SELECT id, username, role FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()


def validate_item(form, item_id=None):
    errors = []

    name = form.get("name", "").strip()
    if not name:
        errors.append("Name is required.")
    else:
        database = db.get_db()
        if item_id is None:
            existing = database.execute(
                "SELECT id FROM menu_items WHERE lower(trim(name)) = lower(trim(?))",
                (name,),
            ).fetchone()
        else:
            existing = database.execute(
                "SELECT id FROM menu_items "
                "WHERE lower(trim(name)) = lower(trim(?)) AND id != ?",
                (name, item_id),
            ).fetchone()
        if existing is not None:
            errors.append("A menu item with this name already exists.")

    price = form.get("price", type=float)
    if (
        price is None
        or price <= 0
        or price > 50
        or math.isinf(price)
        or math.isnan(price)
    ):
        errors.append("Price must be a number greater than 0 and at most 50 dollars.")

    category = form.get("category", "")
    if category not in CATEGORIES:
        errors.append("Category must be one of: Drinks, Pastries, Sandwiches, Breakfast, Desserts.")

    return errors


@app.before_request
def load_logged_in_user():
    g.user = None
    if "user_id" in session:
        database = db.get_db()
        g.user = database.execute(
            "SELECT id, username, is_admin FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()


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
            "status": order_row["status"].strip().lower(),
            "next_status": NEXT_STATUS.get(order_row["status"].strip().lower()),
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
        price_text = request.form.get("price", "")

        errors = validate_item(request.form)
        if errors:
            return render_template(
                "menu_form.html",
                errors=errors,
                CATEGORIES=CATEGORIES,
                name=name,
                description=description,
                category=category,
                price=price_text,
            )

        price = request.form.get("price", type=float)
        price_cents = round(price * 100)

        database = db.get_db()
        database.execute(
            "INSERT INTO menu_items (name, description, category, price_cents) "
            "VALUES (?, ?, ?, ?)",
            (name, description, category, price_cents),
        )
        database.commit()
        flash("Menu item added.")
        return redirect(url_for("admin_menu"))

    return render_template("menu_form.html", CATEGORIES=CATEGORIES)


@app.route("/items/<int:item_id>/edit", methods=["GET", "POST"])
def edit_menu_item(item_id):
    database = db.get_db()
    item = database.execute(
        "SELECT id, name, description, category, price_cents, available "
        "FROM menu_items WHERE id = ?",
        (item_id,),
    ).fetchone()
    if item is None:
        abort(404)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "")
        category = request.form.get("category", "")
        price_text = request.form.get("price", "")
        available_value = request.form.get("available", "0").lower()
        available = 1 if available_value in ("1", "on", "true", "yes") else 0

        errors = validate_item(request.form, item_id=item_id)
        if errors:
            return render_template(
                "edit_item.html",
                item=item,
                errors=errors,
                CATEGORIES=CATEGORIES,
                name=name,
                description=description,
                category=category,
                price=price_text,
                available=available,
            )

        price = request.form.get("price", type=float)
        price_cents = round(price * 100)

        database.execute(
            "UPDATE menu_items SET name = ?, description = ?, category = ?, "
            "price_cents = ?, available = ? WHERE id = ?",
            (name, description, category, price_cents, available, item_id),
        )
        database.commit()
        flash("Menu item updated.")
        return redirect(url_for("admin_menu"))

    return render_template(
        "edit_item.html",
        item=item,
        CATEGORIES=CATEGORIES,
        name=item["name"],
        description=item["description"],
        category=item["category"],
        price=item["price_cents"] / 100,
        available=item["available"],
    )


@app.route("/items/<int:item_id>/delete", methods=["POST"])
def delete_item(item_id):
    database = db.get_db()
    item = database.execute(
        "SELECT id FROM menu_items WHERE id = ?",
        (item_id,),
    ).fetchone()
    if item is None:
        abort(404)

    in_existing_order = database.execute(
        "SELECT id FROM order_items WHERE menu_item_id = ? LIMIT 1",
        (item_id,),
    ).fetchone()

    if in_existing_order is not None:
        database.execute(
            "UPDATE menu_items SET available = 0 WHERE id = ?",
            (item_id,),
        )
        flash("This item is in existing orders, so it was marked unavailable instead of deleted.")
    else:
        database.execute(
            "DELETE FROM menu_items WHERE id = ?",
            (item_id,),
        )
        flash("Menu item deleted.")

    database.commit()
    return redirect(url_for("admin_menu"))


@app.route("/admin/menu")
def admin_menu():
    database = db.get_db()
    menu_items = database.execute(
        "SELECT id, name, category, price_cents, available "
        "FROM menu_items ORDER BY id"
    ).fetchall()
    return render_template("admin_menu.html", menu_items=menu_items)


@app.route("/orders/<int:order_id>/status", methods=["POST"])
def update_order_status(order_id):
    database = db.get_db()
    order = database.execute(
        "SELECT id, status FROM orders WHERE id = ?",
        (order_id,),
    ).fetchone()
    if order is None:
        abort(404)

    current = order["status"].strip().lower()
    requested = request.form.get("next_status", "")

    if NEXT_STATUS.get(current) == requested:
        database.execute(
            "UPDATE orders SET status = ? WHERE id = ?",
            (requested, order_id),
        )
        database.commit()
        flash(f"Order #{order_id} is now {requested}.")
    else:
        flash(f"Order #{order_id} is already {current}; that move is not allowed.")

    return redirect(url_for("kitchen"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not username or not password:
            flash("Username and password are required.")
            return redirect(url_for("register"))

        database = db.get_db()
        existing_user = database.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if existing_user is not None:
            flash("Username already taken. Please choose another one.")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        database.execute(
            "INSERT INTO users (username, password) VALUES (?, ?)",
            (username, hashed_password),
        )
        database.commit()

        flash("Registration successful! You can now log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        database = db.get_db()
        user = database.execute(
            "SELECT id, password FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        if user is None or not check_password_hash(user["password"], password):
            flash("Invalid username or password.")
            return redirect(url_for("login"))

        session.clear()
        session["user_id"] = user["id"]

        flash("Welcome back!")
        return redirect(url_for("home"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)
