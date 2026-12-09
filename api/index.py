import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DB_PATH", "/tmp/schoolos.db")

from app import app  # noqa: E402

if __name__ == "__main__":
    app.run()
