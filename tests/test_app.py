import db

from conftest import login


def test_home_page_loads(client):
    response = client.get("/", follow_redirects=True)
    assert response.status_code == 200


def test_menu_page_loads(client):
    response = client.get("/menu")
    assert response.status_code == 200
    assert b"Guava Pastry" in response.data


def test_customer_order_is_saved(client, app):
    login(client, "marta", "martapass123")

    response = client.post("/order/new", data={"quantity_1": "2"})

    assert response.status_code == 302
    with app.app_context():
        order = db.get_db().execute(
            "SELECT id, user_id, customer_name FROM orders "
            "WHERE user_id = (SELECT id FROM users WHERE username = ?) "
            "ORDER BY id DESC LIMIT 1",
            ("marta",),
        ).fetchone()
        assert order is not None
        assert order["customer_name"] == "marta"

        order_item = db.get_db().execute(
            "SELECT menu_item_id, quantity FROM order_items WHERE order_id = ?",
            (order["id"],),
        ).fetchone()
        assert order_item["menu_item_id"] == 1
        assert order_item["quantity"] == 2


def test_placing_order_redirects_to_orders(client):
    login(client, "marta", "martapass123")

    response = client.post("/order/new", data={"quantity_3": "1"})

    assert response.status_code == 302
    assert response.headers["Location"] == "/orders"


def test_staff_can_open_kitchen_board(client):
    login(client, "staff", "staffpass123")

    response = client.get("/kitchen")

    assert response.status_code == 200

    assert b"Kitchen board" in response.data