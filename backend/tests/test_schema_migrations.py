from sqlalchemy import create_engine, inspect

from app.models import db_models


def test_schema_migrations_add_missing_columns_and_are_idempotent(monkeypatch):
    test_engine = create_engine("sqlite:///:memory:")
    with test_engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE users (id VARCHAR PRIMARY KEY, email VARCHAR, "
            "hashed_password VARCHAR, full_name VARCHAR)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE opportunities ("
            "id VARCHAR PRIMARY KEY, title VARCHAR NOT NULL, organization VARCHAR NOT NULL, "
            "department VARCHAR, location VARCHAR NOT NULL, is_remote BOOLEAN, "
            "industry VARCHAR NOT NULL, employment_type VARCHAR, duration VARCHAR, "
            "compensation VARCHAR, deadline VARCHAR NOT NULL, url VARCHAR NOT NULL, "
            "description TEXT NOT NULL, requirements_data TEXT, preferred_skills_data TEXT, "
            "source VARCHAR, status VARCHAR, created_at TIMESTAMP)"
        )

    monkeypatch.setattr(db_models, "engine", test_engine)

    db_models.init_db()
    db_models.init_db()

    columns = {column["name"] for column in inspect(test_engine).get_columns("users")}
    assert {"username", "token_version", "password_reset_expires"} <= columns
    assert "verification_token" not in columns
    opportunity_columns = {
        column["name"] for column in inspect(test_engine).get_columns("opportunities")
    }
    assert {
        "country",
        "category",
        "publication_date",
        "eligible_levels_data",
        "source_type",
        "verified",
    } <= opportunity_columns
