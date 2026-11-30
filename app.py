import os

from flask import abort, Flask, redirect, render_template, url_for

import db

app = Flask(__name__)
app.config["DATABASE"] = os.path.join(app.instance_path, "cafe.sqlite")
os.makedirs(app.instance_path, exist_ok=True)
db.init_app(app)

MENU_ITEMS = [
    {
        "id": 1,
        "name": "Café con Leche",
        "description": "Espresso with steamed milk",
        "category": "Drinks",
        "price_cents": 450,
        "sold_out": False,
    },
    {
        "id": 2,
        "name": "Cuban Coffee",
        "description": "Strong espresso-style Cuban coffee",
        "category": "Drinks",
        "price_cents": 350,
        "sold_out": False,
    },
    {
        "id": 3,
        "name": "Guava Pastry",
        "description": "Flaky pastry filled with sweet guava",
        "category": "Pastries",
        "price_cents": 375,
        "sold_out": False,
    },
    {
        "id": 4,
        "name": "Croqueta Preparada",
        "description": "Ham croquette sandwich with Swiss cheese",
        "category": "Sandwiches",
        "price_cents": 725,
        "sold_out": False,
    },
    {
        "id": 5,
        "name": "Medianoche",
        "description": "Ham, pork, Swiss cheese, and pickles on sweet bread",
        "category": "Sandwiches",
        "price_cents": 950,
        "sold_out": False,
    },
    {
        "id": 6,
        "name": "Tostada",
        "description": "Toasted Cuban bread with butter",
        "category": "Breakfast",
        "price_cents": 300,
        "sold_out": False,
    },
    {
        "id": 7,
        "name": "Pastelito de Carne",
        "description": "Flaky pastry filled with seasoned beef",
        "category": "Pastries",
        "price_cents": 425,
        "sold_out": True,
    },
    {
        "id": 8,
        "name": "Batido de Mango",
        "description": "Creamy mango shake",
        "category": "Drinks",
        "price_cents": 650,
        "sold_out": False,
    },
]

ORDERS = [
    {
        "id": 41,
        "customer": "Carlos",
        "time": "7:45 AM",
        "status": "Preparing",
        "items": [
            {"quantity": 2, "name": "Cuban Coffee"},
            {"quantity": 1, "name": "Croqueta Preparada"},
        ],
        "note": None,
    },
    {
        "id": 42,
        "customer": "Marta",
        "time": "7:48 AM",
        "status": "Received",
        "items": [
            {"quantity": 1, "name": "Café con Leche"},
            {"quantity": 2, "name": "Guava Pastry"},
        ],
        "note": "No sugar",
    },
    {
        "id": 40,
        "customer": "Yesenia",
        "time": "7:41 AM",
        "status": "Ready",
        "items": [
            {"quantity": 1, "name": "Batido de Mango"},
            {"quantity": 3, "name": "Croqueta Preparada"},
        ],
        "note": None,
    },
]


@app.route("/")
def home():
    return redirect(url_for("menu"))


@app.route("/menu")
def menu():
    menu_by_category = {}
    for item in MENU_ITEMS:
        menu_by_category.setdefault(item["category"], []).append(item)

    return render_template("menu.html", menu_by_category=menu_by_category)


@app.route("/menu/<int:item_id>")
def item_detail(item_id):
    item = next((menu_item for menu_item in MENU_ITEMS if menu_item["id"] == item_id), None)
    if item is None:
        abort(404)
    return render_template("item.html", item=item)


@app.route("/kitchen")
def kitchen():
    orders_oldest_first = sorted(ORDERS, key=lambda order: order["id"])
    sold_out_items = [item for item in MENU_ITEMS if item["sold_out"]]
    return render_template(
        "kitchen.html",
        orders=orders_oldest_first,
        sold_out_items=sold_out_items,
    )


if __name__ == "__main__":
    app.run(debug=True)
