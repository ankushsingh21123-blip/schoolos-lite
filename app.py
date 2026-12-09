"""SchoolOS Lite - a small school operations API.

Students, daily attendance and fee dues for one campus, backed by SQLite.
Built as a compact REST service so a React front end can render it.
"""
import os
import sqlite3
from datetime import date

from flask import Flask, g, jsonify, request, send_from_directory

DB_PATH = os.environ.get("DB_PATH", ":memory:")
_SHARED = {}


def _connect(path):
    """Open the store. ":memory:" keeps one shared connection per process so the
    deployed demo survives across requests on the same instance."""
    if path == ":memory:":
        if "conn" not in _SHARED:
            _SHARED["conn"] = sqlite3.connect(":memory:", check_same_thread=False)
        return _SHARED["conn"]
    return sqlite3.connect(path)


def create_app(db_path=None):
    app = Flask(__name__, static_folder="static")
    app.config["DB_PATH"] = db_path or DB_PATH

    def db():
        if "db" not in g:
            g.db = _connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None and app.config["DB_PATH"] != ":memory:":
            conn.close()

    def init_db():
        conn = _connect(app.config["DB_PATH"])
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                grade TEXT NOT NULL,
                guardian_phone TEXT,
                fee_total INTEGER NOT NULL DEFAULT 0,
                fee_paid INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                day TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('present','absent','late')),
                UNIQUE (student_id, day)
            );
            """
        )
        conn.commit()
        if app.config["DB_PATH"] != ":memory:":
            conn.close()

    with app.app_context():
        init_db()
        if not db().execute("SELECT 1 FROM students LIMIT 1").fetchone():
            seed = [
                ("Aarav Sharma", "6B", "9000000001", 24000, 24000),
                ("Meera Iyer", "7A", "9000000002", 27000, 18000),
                ("Kabir Nair", "8A", "9000000003", 30000, 30000),
                ("Ira Menon", "9A", "9000000004", 33000, 12000),
                ("Dev Patel", "5A", "9000000005", 21000, 21000),
            ]
            db().executemany(
                "INSERT INTO students (name, grade, guardian_phone, fee_total, fee_paid) VALUES (?,?,?,?,?)",
                seed,
            )
            db().commit()

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "schoolos-lite"})

    @app.get("/api/students")
    def list_students():
        rows = db().execute(
            "SELECT id, name, grade, guardian_phone, fee_total, fee_paid FROM students ORDER BY id"
        ).fetchall()
        return jsonify([dict(r) for r in rows])

    @app.post("/api/students")
    def add_student():
        data = request.get_json(silent=True) or {}
        name = (data.get("name") or "").strip()
        grade = (data.get("grade") or "").strip()
        if not name or not grade:
            return jsonify({"error": "name and grade are required"}), 400
        try:
            fee_total = int(data.get("fee_total") or 0)
        except (TypeError, ValueError):
            return jsonify({"error": "fee_total must be a number"}), 400
        cur = db().execute(
            "INSERT INTO students (name, grade, guardian_phone, fee_total, fee_paid) VALUES (?,?,?,?,0)",
            (name, grade, (data.get("guardian_phone") or "").strip(), fee_total),
        )
        db().commit()
        row = db().execute(
            "SELECT id, name, grade, guardian_phone, fee_total, fee_paid FROM students WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
        return jsonify(dict(row)), 201

    @app.post("/api/attendance")
    def mark_attendance():
        data = request.get_json(silent=True) or {}
        try:
            student_id = int(data.get("student_id"))
        except (TypeError, ValueError):
            return jsonify({"error": "student_id must be a number"}), 400
        status = (data.get("status") or "").strip().lower()
        if status not in ("present", "absent", "late"):
            return jsonify({"error": "status must be present, absent or late"}), 400
        day = (data.get("day") or date.today().isoformat()).strip()
        exists = db().execute("SELECT 1 FROM students WHERE id = ?", (student_id,)).fetchone()
        if not exists:
            return jsonify({"error": "unknown student"}), 404
        db().execute(
            "INSERT INTO attendance (student_id, day, status) VALUES (?,?,?) "
            "ON CONFLICT(student_id, day) DO UPDATE SET status = excluded.status",
            (student_id, day, status),
        )
        db().commit()
        return jsonify({"student_id": student_id, "day": day, "status": status}), 201

    @app.get("/api/attendance/summary")
    def attendance_summary():
        day = (request.args.get("day") or date.today().isoformat()).strip()
        rows = db().execute(
            "SELECT status, COUNT(*) AS n FROM attendance WHERE day = ? GROUP BY status", (day,)
        ).fetchall()
        counts = {"present": 0, "absent": 0, "late": 0}
        for r in rows:
            counts[r["status"]] = r["n"]
        marked = sum(counts.values())
        rate = round((counts["present"] + counts["late"]) / marked * 100, 1) if marked else 0.0
        return jsonify({"day": day, "counts": counts, "marked": marked, "attendance_rate": rate})

    @app.post("/api/fees/payment")
    def record_payment():
        data = request.get_json(silent=True) or {}
        try:
            student_id = int(data.get("student_id"))
            amount = int(data.get("amount"))
        except (TypeError, ValueError):
            return jsonify({"error": "student_id and amount must be numbers"}), 400
        if amount <= 0:
            return jsonify({"error": "amount must be positive"}), 400
        row = db().execute("SELECT fee_total, fee_paid FROM students WHERE id = ?", (student_id,)).fetchone()
        if not row:
            return jsonify({"error": "unknown student"}), 404
        paid = min(row["fee_paid"] + amount, row["fee_total"])
        db().execute("UPDATE students SET fee_paid = ? WHERE id = ?", (paid, student_id))
        db().commit()
        return jsonify({"student_id": student_id, "fee_total": row["fee_total"], "fee_paid": paid,
                        "due": row["fee_total"] - paid}), 201

    @app.get("/api/fees/summary")
    def fees_summary():
        row = db().execute(
            "SELECT COUNT(*) AS students, COALESCE(SUM(fee_total),0) AS billed, "
            "COALESCE(SUM(fee_paid),0) AS collected FROM students"
        ).fetchone()
        billed, collected = row["billed"], row["collected"]
        rate = round(collected / billed * 100, 1) if billed else 0.0
        return jsonify({"students": row["students"], "billed": billed, "collected": collected,
                        "due": billed - collected, "collection_rate": rate})

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(port=5001, debug=True)
