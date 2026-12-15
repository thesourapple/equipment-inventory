import secrets

import psycopg
from flask import Flask, abort, redirect, render_template, request, session, url_for
from psycopg.rows import dict_row

app = Flask(__name__)
app.config.update(SECRET_KEY=secrets.token_hex(32), MAX_CONTENT_LENGTH=16_384)

STATUSES = {"working": "Исправно", "repair": "В ремонте", "retired": "Списано"}


def connect():
    return psycopg.connect(row_factory=dict_row, connect_timeout=4)


@app.before_request
def check_form():
    if request.method == "POST" and request.form.get("token", "") != session.get("token"):
        abort(400, "Форма устарела. Вернитесь к инвентарю и повторите действие.")


@app.errorhandler(400)
@app.errorhandler(404)
def request_error(error):
    message = "Запись или страница не найдена." if error.code == 404 else error.description
    return render_template("error.html", message=message), error.code


@app.errorhandler(psycopg.OperationalError)
def database_error(error):
    app.logger.exception("Ошибка подключения к PostgreSQL")
    return render_template("error.html", message="База данных временно недоступна."), 503


@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT id FROM equipment LIMIT 1")
    return "OK"


def validate(data, types):
    for key, limit in (("inventory_number", 32), ("name", 100), ("room", 20)):
        if not 1 <= len(data[key]) <= limit or not data[key].isprintable():
            return "Проверьте номер, название и кабинет. Заполните все поля."
    if data["type_id"] not in {str(row["id"]) for row in types}:
        return "Выберите тип оборудования из списка."
    if data["status"] not in STATUSES:
        return "Выберите состояние из списка."


def save_equipment(db, item_id, data):
    room = db.execute(
        "INSERT INTO rooms (number) VALUES (%s) ON CONFLICT (number) DO NOTHING RETURNING id",
        (data["room"],),
    ).fetchone()
    if room is None:
        room = db.execute("SELECT id FROM rooms WHERE number = %s", (data["room"],)).fetchone()

    values = (data["inventory_number"], data["name"], data["type_id"], room["id"], data["status"])
    if item_id is None:
        db.execute(
            """INSERT INTO equipment (inventory_number, name, type_id, room_id, status)
               VALUES (%s, %s, %s, %s, %s)""",
            values,
        )
    else:
        result = db.execute(
            """UPDATE equipment SET inventory_number = %s, name = %s, type_id = %s,
                      room_id = %s, status = %s WHERE id = %s""",
            (*values, item_id),
        )
        if not result.rowcount:
            abort(404)


@app.route("/", methods=["GET", "POST"])
@app.route("/equipment/<int:item_id>/edit", methods=["GET", "POST"])
def inventory(item_id=None):
    session.setdefault("token", secrets.token_hex(24))
    error = None
    code = 200
    data = {"status": "working"}
    with connect() as db:
        types = db.execute("SELECT id, name FROM equipment_types ORDER BY id").fetchall()
        if request.method == "POST":
            fields = ("inventory_number", "name", "type_id", "room", "status")
            data = {field: request.form.get(field, "").strip() for field in fields}
            data["inventory_number"] = data["inventory_number"].upper()
            error = validate(data, types)
            if error:
                code = 400
            else:
                try:
                    save_equipment(db, item_id, data)
                    return redirect(url_for("inventory", _anchor="inventory"), code=303)
                except psycopg.errors.UniqueViolation:
                    db.rollback()
                    error = "Этот инвентарный номер уже занят."
                    code = 409

        items = db.execute(
            """SELECT e.id, e.inventory_number, e.name, e.status, e.type_id,
                      t.name AS type_name, r.number AS room
               FROM equipment e
               JOIN equipment_types t ON t.id = e.type_id
               JOIN rooms r ON r.id = e.room_id
               ORDER BY e.id DESC"""
        ).fetchall()
        rooms = db.execute("SELECT number FROM rooms ORDER BY number").fetchall()
    if item_id is not None and request.method == "GET":
        data = next((item for item in items if item["id"] == item_id), None)
        if data is None:
            abort(404)
    return render_template(
        "inventory.html", items=items, types=types, rooms=rooms, statuses=STATUSES,
        data=data, item_id=item_id, error=error,
    ), code


@app.post("/equipment/<int:item_id>/delete")
def delete(item_id):
    with connect() as db:
        result = db.execute("DELETE FROM equipment WHERE id = %s", (item_id,))
        if not result.rowcount:
            abort(404)
    return redirect(url_for("inventory"), code=303)
