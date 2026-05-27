import os
from datetime import date, datetime
from decimal import Decimal
from functools import wraps

import requests
from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, jsonify)
from werkzeug.security import generate_password_hash, check_password_hash

from db import get_connection, init_db

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key")

RATE_SERVICE_URL = os.getenv("RATE_SERVICE_URL", "http://localhost:5001/rate")

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def get_rate(currency):
    if currency == "RUB":
        return Decimal("1")
    response = requests.get(RATE_SERVICE_URL, params={"currency": currency}, timeout=5)
    response.raise_for_status()
    return Decimal(str(response.json()["rate"]))


def convert(amount_rub, rate):
    return (Decimal(amount_rub) / rate).quantize(Decimal("0.01"))


@app.route("/reg", methods=["GET", "POST"])
def reg():
    if request.method == "GET":
        return render_template("register.html")

    data = request.get_json(silent=True) or request.form
    login = data.get("login")
    password = data.get("password")
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE name = %s", (login,))
            if cur.fetchone() is not None:
                conn.close()
                if request.is_json:
                    return jsonify({"message": "USER ALREADY EXISTS"}), 400
                flash("Пользователь с таким логином уже существует")
                return render_template("register.html")
            cur.execute(
                "INSERT INTO users (name, password_hash) VALUES (%s, %s)",
                (login, generate_password_hash(password)),
            )
        conn.commit()
        conn.close()
    except Exception:
        return jsonify({"message": "INTERNAL ERROR"}), 500

    if request.is_json:
        return jsonify({"message": "OK"}), 200
    flash("Регистрация прошла успешно, войдите в систему")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    data = request.form
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM users WHERE name = %s", (data.get("login"),))
        user = cur.fetchone()
    conn.close()

    if user and check_password_hash(user["password_hash"], data.get("password")):
        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        return redirect(url_for("operations"))
    flash("Неверный логин или пароль")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/add_operation", methods=["GET", "POST"])
@login_required
def add_operation():
    if request.method == "GET":
        return render_template("add_operation.html")

    data = request.get_json(silent=True) or request.form
    try:
        op_date = data.get("date") or date.today().isoformat()
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO operations (date, sum, user_id, type_operation) "
                "VALUES (%s, %s, %s, %s)",
                (op_date, data.get("sum"), session["user_id"], data.get("type_operation")),
            )
        conn.commit()
        conn.close()
    except Exception:
        return jsonify({"message": "INTERNAL ERROR"}), 500

    if request.is_json:
        return jsonify({"message": "OK"}), 200
    flash("Операция добавлена")
    return redirect(url_for("operations"))


@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    current_month = datetime.now().strftime("%Y-%m")

    if request.method == "GET":
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT amount FROM budget WHERE user_id = %s AND month = %s",
                (session["user_id"], current_month),
            )
            row = cur.fetchone()
        conn.close()
        current_amount = row["amount"] if row else None
        return render_template("budget.html", month=current_month, current_amount=current_amount)

    amount = request.form.get("amount")
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO budget (user_id, month, amount) VALUES (%s, %s, %s) "
            "ON CONFLICT (user_id, month) DO UPDATE SET amount = EXCLUDED.amount",
            (session["user_id"], current_month, amount),
        )
    conn.commit()
    conn.close()
    flash("Бюджет на текущий месяц сохранён")
    return render_template("budget.html", month=current_month, current_amount=amount)


@app.route("/operations", methods=["GET"])
@login_required
def operations():
    currency = request.args.get("currency", "RUB")
    if currency not in ("RUB", "EUR", "USD"):
        currency = "RUB"

    rate = get_rate(currency)
    current_month = datetime.now().strftime("%Y-%m")

    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT date, sum, type_operation FROM operations "
            "WHERE user_id = %s ORDER BY date DESC",
            (session["user_id"],),
        )
        rows = cur.fetchall()
        cur.execute(
            "SELECT amount FROM budget WHERE user_id = %s AND month = %s",
            (session["user_id"], current_month),
        )
        budget_row = cur.fetchone()
    conn.close()

    operations_view = [
        {
            "date": r["date"],
            "sum": convert(r["sum"], rate),
            "type_operation": r["type_operation"],
        }
        for r in rows
    ]

    budget_view = None
    if budget_row is not None:
        budget_view = convert(budget_row["amount"], rate)

    return render_template(
        "operations.html",
        operations=operations_view,
        currency=currency,
        budget=budget_view,
        month=current_month,
    )


@app.route("/")
def index():
    return redirect(url_for("operations"))


if __name__ == "__main__":
    init_db()
    app.run(port=int(os.getenv("PORT", "5000")), debug=True, use_reloader=False)
