# SchoolOS Lite

A small school operations app: student records, daily attendance and fee dues for one campus.

## Stack
- Flask REST API (`app.py`), SQLite storage, `pytest` suite.
- React 18 front end (`static/`) with no build step.
- Deployed on Vercel: `api/index.py` is the serverless entry point and `vercel.json` rewrites every path to it.

## API
| Method | Path | What it does |
| --- | --- | --- |
| GET | `/api/health` | service check |
| GET | `/api/students` | list students with fee totals and paid amounts |
| POST | `/api/students` | add a student (`name`, `grade`, optional `guardian_phone`, `fee_total`) |
| POST | `/api/attendance` | mark a student present/absent/late for a day (upserts) |
| GET | `/api/attendance/summary?day=YYYY-MM-DD` | counts per status and the attendance rate |
| POST | `/api/fees/payment` | record a payment, capped at the fee total |
| GET | `/api/fees/summary` | billed, collected, due and collection rate |

## Test
```
python3 -m pytest tests -q
```
7 tests cover the health check, student creation and validation, attendance upsert and validation, the payment cap and the fee summary maths.

## Run locally
```
python3 app.py        # http://localhost:5001
```
