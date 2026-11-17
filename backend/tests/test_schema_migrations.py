from sqlalchemy import create_engine, inspect

from app.models import db_models


def test_schema_migrations_add_missing_columns_and_are_idempotent(monkeypatch):
    test_engine = create_engine("sqlite:///:memory:")
    with test_engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE users (id VARCHAR PRIMARY KEY, email VARCHAR, "
            "hashed_password VARCHAR, full_name VARCHAR)"
        )

    monkeypatch.setattr(db_models, "engine", test_engine)

    db_models.init_db()
    db_models.init_db()

    columns = {column["name"] for column in inspect(test_engine).get_columns("users")}
    assert {"username", "verification_token_expires", "password_reset_expires"} <= columns
