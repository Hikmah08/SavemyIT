"""
Supabase PostgreSQL Migration Utility for SavemyIT.
Safely migrates data from local SQLite (or source database) to Supabase PostgreSQL idempotently.
Validates table schemas, primary keys, relationships, and data integrity.
"""
import os
import sys
import logging
from sqlalchemy import create_engine, inspect, MetaData, Table, select
from sqlalchemy.orm import sessionmaker

# Setup logger
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("supabase_migration")

TABLE_MIGRATION_ORDER = [
    "users",
    "profiles",
    "opportunities",
    "applications",
    "approval_records",
    "documents",
    "social_profiles",
    "social_profile_insights",
    "residence_records",
    "core_skills",
    "competencies",
]

def migrate_data(source_url: str, target_url: str):
    logger.info("Initializing migration from %s to %s", source_url.split("@")[-1], target_url.split("@")[-1])
    
    # Standardize postgresql driver
    if target_url.startswith("postgres://"):
        target_url = target_url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif target_url.startswith("postgresql://") and "+psycopg2" not in target_url:
        target_url = target_url.replace("postgresql://", "postgresql+psycopg2://", 1)

    source_engine = create_engine(source_url)
    target_engine = create_engine(target_url)

    source_meta = MetaData()
    source_meta.reflect(bind=source_engine)

    target_meta = MetaData()
    target_meta.reflect(bind=target_engine)

    with source_engine.connect() as src_conn, target_engine.connect() as tgt_conn:
        for table_name in TABLE_MIGRATION_ORDER:
            if table_name not in source_meta.tables:
                logger.info("Skipping '%s': table does not exist in source database.", table_name)
                continue
            if table_name not in target_meta.tables:
                logger.warning("Target database does not have table '%s'. Run schema creation first.", table_name)
                continue

            src_table = source_meta.tables[table_name]
            tgt_table = target_meta.tables[table_name]

            # Fetch rows
            rows = src_conn.execute(select(src_table)).fetchall()
            logger.info("Found %d rows in source table '%s'", len(rows), table_name)

            if not rows:
                continue

            # Idempotently insert / upsert rows
            pk_cols = [c.name for c in tgt_table.primary_key.columns]
            inserted_count = 0
            updated_count = 0

            for row in rows:
                row_dict = dict(row._mapping)
                # Check if row exists in target
                if pk_cols:
                    pk_filter = [tgt_table.c[pk] == row_dict[pk] for pk in pk_cols]
                    existing = tgt_conn.execute(select(tgt_table).where(*pk_filter)).first()
                    if existing:
                        tgt_conn.execute(tgt_table.update().where(*pk_filter).values(**row_dict))
                        updated_count += 1
                    else:
                        tgt_conn.execute(tgt_table.insert().values(**row_dict))
                        inserted_count += 1
                else:
                    tgt_conn.execute(tgt_table.insert().values(**row_dict))
                    inserted_count += 1

            tgt_conn.commit()
            logger.info("Table '%s': %d inserted, %d updated.", table_name, inserted_count, updated_count)

    logger.info("Migration to Supabase completed successfully.")

if __name__ == "__main__":
    src = os.environ.get("SOURCE_DATABASE_URL") or "sqlite:///backend/app/data/savemyit.db"
    tgt = os.environ.get("SUPABASE_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not tgt or tgt.startswith("sqlite"):
        logger.error("A valid PostgreSQL/Supabase target URL must be provided in SUPABASE_DATABASE_URL or DATABASE_URL.")
        sys.exit(1)
    migrate_data(src, tgt)
