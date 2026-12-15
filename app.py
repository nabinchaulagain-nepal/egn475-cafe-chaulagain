import math
import os
import sqlite3
from datetime import datetime
from functools import wraps
from zoneinfo import ZoneInfo

from flask import abort, Flask, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev")
app.config["DATABASE"] = os.path.join(app.instance_path, "cafe.sqlite")
os.makedirs(app.instance_path, exist_ok=True)
db.init_app(app)

CATEGORIES = ["Drinks", "Pastries", "Sandwiches", "Breakfast", "Desserts"]
CAFE_TIMEZONE = ZoneInfo("America/New_York")  # the cafe is in Miami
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


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def staff_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user["role"] != "staff":
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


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


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(403)
def forbidden(error):
    return render_template("403.html"), 403


@app.route("/")
def home():
    return redirect(url_for("menu"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        errors = []

        if not username:
            errors.append("Username is required.")
        # Bug #5: spaces do not count, so "        " is not a valid password.
        if len(password.strip()) < 8:
            errors.append("Password must be at least 8 characters, not counting spaces.")

        if not errors:
            database = db.get_db()
            # Bug #1: "Marta" and "marta" must count as the same username.
            existing = database.execute(
                "SELECT id FROM users WHERE lower(username) = lower(?)",
                (username,),
            ).fetchone()
            if existing is not None:
                errors.append("That username is taken")

        if not errors:
            try:
                database.execute(
                    "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                    (username, generate_password_hash(password), "customer"),
                )
                database.commit()
            except sqlite3.IntegrityError:
                database.rollback()
                errors.append("That username is taken")
            else:
                flash("Account created. Please log in.")
                return redirect(url_for("login"))

        return render_template("register.html", errors=errors, username=username)

    return render_template("register.html", errors=[], username="")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = db.get_db().execute(
            "SELECT id, username, password_hash, role FROM users WHERE username = ?",
            (username,),
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            return render_template(
                "login.html",
                errors=["Incorrect username or password."],
                username=username,
            )

        session.clear()
        session["user_id"] = user["id"]
        return redirect(url_for("menu"))

    return render_template("login.html", errors=[], username="")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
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


@app.route("/order/new", methods=["GET", "POST"])
@login_required
def new_order():
    database = db.get_db()
    menu_items = database.execute(
        "SELECT id, name, description, category, price_cents, available "
        "FROM menu_items WHERE available = ? ORDER BY category, id",
        (1,),
    ).fetchall()

    if request.method == "POST":
        selected_items = []
        invalid_quantity = False

        for item in menu_items:
            quantity_text = request.form.get(f"quantity_{item['id']}")
            if quantity_text is None:
                quantity_text = request.form.get(f"quantity-{item['id']}")

            if quantity_text is None:
                continue

            try:
                quantity = int(quantity_text)
            except (TypeError, ValueError):
                invalid_quantity = True
                continue

            if quantity < 0 or quantity > 20:
                invalid_quantity = True
            elif quantity >= 1:
                selected_items.append((item["id"], quantity))

        if invalid_quantity:
            flash("Quantities must be whole numbers from 0 to 20.")
        elif not selected_items:
            flash("Select at least one item with a quantity from 1 to 20.")
        else:
            # Bug #4: SQLite's default timestamp is UTC, so save the cafe's local time.
            created_at = datetime.now(CAFE_TIMEZONE).strftime("%Y-%m-%d %H:%M:%S")
            cursor = database.execute(
                "INSERT INTO orders (user_id, customer_name, created_at) VALUES (?, ?, ?)",
                (g.user["id"], g.user["username"], created_at),
            )
            order_id = cursor.lastrowid

            for menu_item_id, quantity in selected_items:
                database.execute(
                    "INSERT INTO order_items (order_id, menu_item_id, quantity) "
                    "VALUES (?, ?, ?)",
                    (order_id, menu_item_id, quantity),
                )

            database.commit()
            flash(f"Order #{order_id} placed.")
            return redirect(url_for("my_orders"))

    # Bug #3: the Add button on the menu sends ?item=<id>; start that item at quantity 1.
    selected_item_id = request.args.get("item", type=int)
    return render_template(
        "order_new.html",
        menu_items=menu_items,
        selected_item_id=selected_item_id,
    )


@app.route("/orders")
@login_required
def my_orders():
    database = db.get_db()
    order_rows = database.execute(
        "SELECT id, status, created_at FROM orders "
        "WHERE user_id = ? ORDER BY created_at DESC, id DESC",
        (g.user["id"],),
    ).fetchall()

    orders = []
    for order_row in order_rows:
        order_items = database.execute(
            "SELECT oi.quantity, mi.name "
            "FROM order_items AS oi "
            "JOIN menu_items AS mi ON mi.id = oi.menu_item_id "
            "WHERE oi.order_id = ?",
            (order_row["id"],),
        ).fetchall()
        placed_at = datetime.strptime(order_row["created_at"], "%Y-%m-%d %H:%M:%S")
        orders.append({
            "id": order_row["id"],
            "status": order_row["status"],
            "created_at": placed_at.strftime("%b %-d, %-I:%M %p"),
            "items": [dict(item) for item in order_items],
        })

    return render_template("my_orders.html", orders=orders)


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
@login_required
@staff_required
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
@login_required
@staff_required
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
@login_required
@staff_required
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
@login_required
@staff_required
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
@login_required
@staff_required
def admin_menu():
    database = db.get_db()
    menu_items = database.execute(
        "SELECT id, name, category, price_cents, available "
        "FROM menu_items ORDER BY id"
    ).fetchall()
    return render_template("admin_menu.html", menu_items=menu_items)


@app.route("/orders/<int:order_id>/status", methods=["POST"])
@login_required
@staff_required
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


if __name__ == "__main__":
    app.run(debug=True)
