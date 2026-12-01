import sqlite3

import click
from flask import current_app, g
from werkzeug.security import generate_password_hash


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE"]
        )
        g.db.row_factory = sqlite3.Row

    return g.db


def close_db(e=None):
    db = g.pop("db", None)

    if db is not None:
        db.close()


@click.command("init-db")
def init_db_command():
    """Clear the existing data and create new tables."""
    db = get_db()

    with current_app.open_resource("schema.sql") as f:
        db.executescript(f.read().decode("utf8"))

    db.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        ("staff", generate_password_hash("staffpass123"), "staff"),
    )
    customer = db.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        ("marta", generate_password_hash("martapass123"), "customer"),
    )

    db.execute(
        "UPDATE orders SET user_id = ? WHERE id = ?",
        (customer.lastrowid, 42),
    )
    db.commit()

    click.echo("Initialized the database.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
