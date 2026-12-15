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


# EDGE CASE (mine): restaurant policy, the kitchen board is for staff only
def test_customer_cannot_open_kitchen_board(client):
    login(client, "marta", "martapass123")
    response = client.get("/kitchen")
    assert response.status_code == 403


# EDGE CASE (mine): a quantity of 0 is invalid, it must not create an order
def test_quantity_zero_is_rejected(client):
    login(client, "marta", "martapass123")
    response = client.post("/order/new", data={"quantity_1": "0"})
    assert response.status_code == 200
    assert b"Select at least one item" in response.data


# EDGE CASE (mine): a logged-out person is no longer in our system, so they cannot order
def test_logged_out_user_cannot_order(client):
    response = client.post("/order/new", data={"quantity_1": "2"})
    assert response.status_code == 302
    assert response.headers["Location"] == "/login"


# EDGE CASE (mine): ready is not the final step, the order must go forward to be finished, never back
def test_ready_order_cannot_go_back_to_received(client, app):
    login(client, "staff", "staffpass123")
    client.post("/orders/40/status", data={"next_status": "received"})
    with app.app_context():
        order = db.get_db().execute("SELECT status FROM orders WHERE id = 40").fetchone()
    assert order["status"] == "ready"


# REGRESSION (bug #1): "Marta" must not be accepted when "marta" already exists
def test_username_differing_only_by_case_is_rejected(client, app):
    response = client.post("/register", data={"username": "Marta", "password": "12345678"})
    assert response.status_code == 200
    assert b"That username is taken" in response.data
    with app.app_context():
        count = db.get_db().execute(
            "SELECT COUNT(*) FROM users WHERE lower(username) = 'marta'"
        ).fetchone()[0]
    assert count == 1


# REGRESSION (bug #3): the Add button on the menu must lead to the order form
def test_menu_add_button_links_to_order_form(client):
    login(client, "marta", "martapass123")
    menu = client.get("/menu")
    assert b'href="/order/new?item=1"' in menu.data
    order_form = client.get("/order/new?item=1")
    assert order_form.status_code == 200
    assert b'name="quantity_1"' in order_form.data


# REGRESSION (bug #4): order times must be saved in the cafe's local time, not UTC
def test_order_time_is_cafe_local_time(client, app):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    login(client, "marta", "martapass123")
    client.post("/order/new", data={"quantity_1": "1"})
    with app.app_context():
        created_at = db.get_db().execute(
            "SELECT created_at FROM orders ORDER BY id DESC LIMIT 1"
        ).fetchone()[0]
    saved = datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S")
    cafe_now = datetime.now(ZoneInfo("America/New_York")).replace(tzinfo=None)
    assert abs((cafe_now - saved).total_seconds()) < 60


# REGRESSION (bug #5): a password made only of spaces must be rejected
def test_password_of_only_spaces_is_rejected(client, app):
    response = client.post("/register", data={"username": "spacetest", "password": " " * 8})
    assert response.status_code == 200
    assert b"Password must be at least 8 characters" in response.data
    with app.app_context():
        user = db.get_db().execute(
            "SELECT id FROM users WHERE username = 'spacetest'"
        ).fetchone()
    assert user is None
