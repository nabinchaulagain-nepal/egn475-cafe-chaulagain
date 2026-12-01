DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS menu_items;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('customer', 'staff'))
);

CREATE TABLE menu_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL,
    price_cents INTEGER NOT NULL,
    available INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    customer_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'received',
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    menu_item_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 20),
    FOREIGN KEY (order_id) REFERENCES orders(id),
    FOREIGN KEY (menu_item_id) REFERENCES menu_items(id)
);

INSERT INTO menu_items (id, name, description, category, price_cents, available) VALUES
    (1, 'Café con Leche', 'Espresso with steamed milk', 'Drinks', 450, 1),
    (2, 'Cuban Coffee', 'Strong espresso-style Cuban coffee', 'Drinks', 350, 1),
    (3, 'Guava Pastry', 'Flaky pastry filled with sweet guava', 'Pastries', 375, 1),
    (4, 'Croqueta Preparada', 'Ham croquette sandwich with Swiss cheese', 'Sandwiches', 725, 1),
    (5, 'Medianoche', 'Ham, pork, Swiss cheese, and pickles on sweet bread', 'Sandwiches', 950, 1),
    (6, 'Tostada', 'Toasted Cuban bread with butter', 'Breakfast', 300, 1),
    (7, 'Pastelito de Carne', 'Flaky pastry filled with seasoned beef', 'Pastries', 425, 0),
    (8, 'Batido de Mango', 'Creamy mango shake', 'Drinks', 650, 1);

INSERT INTO orders (id, user_id, customer_name, status, notes, created_at) VALUES
    (40, NULL, 'Yesenia', 'ready', NULL, '2026-11-29 07:41:00'),
    (41, NULL, 'Carlos', 'preparing', NULL, '2026-11-29 07:45:00'),
    (42, NULL, 'Marta', 'received', 'No sugar', '2026-11-29 07:48:00');

INSERT INTO order_items (id, order_id, menu_item_id, quantity) VALUES
    (1, 40, 8, 1),
    (2, 40, 4, 3),
    (3, 41, 2, 2),
    (4, 41, 4, 1),
    (5, 42, 1, 1),
    (6, 42, 3, 2);
