import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path):
    app = create_app(str(tmp_path / "test.db"))
    app.config.update(TESTING=True)
    with app.test_client() as c:
        yield c


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


def test_add_student_and_list(client):
    r = client.post("/api/students", json={"name": "Aarav Sharma", "grade": "6B",
                                           "guardian_phone": "9000000001", "fee_total": 24000})
    assert r.status_code == 201
    sid = r.get_json()["id"]
    assert r.get_json()["fee_paid"] == 0
    rows = client.get("/api/students").get_json()
    assert [s["id"] for s in rows] == [sid]


def test_add_student_validation(client):
    assert client.post("/api/students", json={"name": "  "}).status_code == 400
    assert client.post("/api/students", json={"name": "R", "grade": "1A", "fee_total": "abc"}).status_code == 400


def test_attendance_upsert_and_summary(client):
    sid = client.post("/api/students", json={"name": "Meera", "grade": "7A", "fee_total": 1000}).get_json()["id"]
    r = client.post("/api/attendance", json={"student_id": sid, "status": "present", "day": "2026-12-09"})
    assert r.status_code == 201
    r = client.post("/api/attendance", json={"student_id": sid, "status": "late", "day": "2026-12-09"})
    assert r.get_json()["status"] == "late"
    s = client.get("/api/attendance/summary?day=2026-12-09").get_json()
    assert s["counts"] == {"present": 0, "absent": 0, "late": 1}
    assert s["attendance_rate"] == 100.0


def test_attendance_validation(client):
    assert client.post("/api/attendance", json={"student_id": 999, "status": "present"}).status_code == 404
    sid = client.post("/api/students", json={"name": "Kabir", "grade": "8A"}).get_json()["id"]
    assert client.post("/api/attendance", json={"student_id": sid, "status": "sick"}).status_code == 400


def test_fee_payment_caps_at_total(client):
    sid = client.post("/api/students", json={"name": "Ira", "grade": "9A", "fee_total": 5000}).get_json()["id"]
    r = client.post("/api/fees/payment", json={"student_id": sid, "amount": 3000})
    assert r.get_json()["due"] == 2000
    r = client.post("/api/fees/payment", json={"student_id": sid, "amount": 4000})
    assert r.get_json()["fee_paid"] == 5000 and r.get_json()["due"] == 0


def test_fee_summary(client):
    a = client.post("/api/students", json={"name": "Dev", "grade": "5A", "fee_total": 10000}).get_json()["id"]
    client.post("/api/students", json={"name": "Nia", "grade": "5B", "fee_total": 5000})
    client.post("/api/fees/payment", json={"student_id": a, "amount": 2500})
    s = client.get("/api/fees/summary").get_json()
    assert s == {"students": 2, "billed": 15000, "collected": 2500, "due": 12500, "collection_rate": 16.7}
