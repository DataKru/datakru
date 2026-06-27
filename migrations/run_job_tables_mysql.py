"""Apply job_tables_mysql.sql using app database connection."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text

from app.database import engine


def main():
    sql_path = os.path.join(os.path.dirname(__file__), "job_tables_mysql.sql")
    with open(sql_path, encoding="utf-8") as handle:
        script = handle.read()
    statements = [s.strip() for s in script.split(";") if s.strip() and not s.strip().startswith("--")]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
    print("Applied job_tables_mysql.sql successfully.")


if __name__ == "__main__":
    main()
