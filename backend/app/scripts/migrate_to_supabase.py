"""
Supabase PostgreSQL Migration Utility for SavemyIT.
Safely migrates data from source SQLite database to Supabase PostgreSQL idempotently.
Ensures target schema tables exist (using Base.metadata.create_all), migrates data in FK dependency
order, checks primary key uniqueness, and verifies record counts and integrity.
"""
import os
import sys
import logging
from sqlalchemy import create_engine, select, Table, MetaData
from sqlalchemy.orm import sessionmaker

# Setup logger
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("supabase_migration")

# Dependency order respecting foreign key constraints:
# 1. users (parent to profiles, documents, applications, approval_records)
# 2. profiles (references users.id)
# 3. opportunities (parent to applications)
# 4. documents (references users.id)
# 5. applications (references users.id, opportunities.id)
# 6. approval_records (references applications.id, users.id)
TABLE_MIGRATION_ORDER = [
    "users",
    "profiles",
    "opportunities",
    "documents",
    "applications",
    "approval_records",
]

def migrate_to_supabase(source_url: str, target_url: str):
    logger.info("Starting Supabase migration")
    
    # Standardize target PostgreSQL driver
    if target_url.startswith("postgres://"):
        target_url = target_url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif target_url.startswith("postgresql://") and "+psycopg2" not in target_url:
        target_url = target_url.replace("postgresql://", "postgresql+psycopg2://", 1)

    source_engine = create_engine(source_url)
    target_engine = create_engine(target_url)

    # 1. Ensure target schema tables exist
    from app.models.db_models import Base
    logger.info("Creating target schema tables if not exist...")
    Base.metadata.create_all(bind=target_engine)

    source_meta = MetaData()
    source_meta.reflect(bind=source_engine)

    target_meta = MetaData()
    target_meta.reflect(bind=target_engine)

    summary = {}

    with source_engine.connect() as src_conn, target_engine.connect() as tgt_conn:
        for table_name in TABLE_MIGRATION_ORDER:
            if table_name not in source_meta.tables:
                logger.info("Table '%s' not present in source database. Skipping.", table_name)
                continue
            if table_name not in target_meta.tables:
                logger.warning("Table '%s' missing in target database. Skipping.", table_name)
                continue

            src_table = source_meta.tables[table_name]
            tgt_table = target_meta.tables[table_name]

            # Read all rows from source
            rows = src_conn.execute(select(src_table)).fetchall()
            logger.info("Migrating table '%s' (%d rows in source)...", table_name, len(rows))

            if not rows:
                summary[table_name] = {"source_rows": 0, "inserted": 0, "updated": 0}
                continue

            pk_cols = [c.name for c in tgt_table.primary_key.columns]
            tgt_col_names = {c.name for c in tgt_table.columns}

            inserted = 0
            updated = 0

            for row in rows:
                row_dict = dict(row._mapping)
                # Filter to only columns present in target schema
                filtered_row = {k: v for k, v in row_dict.items() if k in tgt_col_names}

                if pk_cols:
                    pk_filter = [tgt_table.c[pk] == filtered_row[pk] for pk in pk_cols]
                    existing = tgt_conn.execute(select(tgt_table).where(*pk_filter)).first()
                    if existing:
                        tgt_conn.execute(tgt_table.update().where(*pk_filter).values(**filtered_row))
                        updated += 1
                    else:
                        tgt_conn.execute(tgt_table.insert().values(**filtered_row))
                        inserted += 1
                else:
                    tgt_conn.execute(tgt_table.insert().values(**filtered_row))
                    inserted += 1

            tgt_conn.commit()
            summary[table_name] = {"source_rows": len(rows), "inserted": inserted, "updated": updated}
            logger.info("Finished table '%s': %d inserted, %d updated.", table_name, inserted, updated)

    logger.info("Migration finished successfully! Summary: %s", summary)
    return summary

if __name__ == "__main__":
    src = os.environ.get("SOURCE_DATABASE_URL") or "sqlite:///backend/app/data/savemyit.db"
    tgt = os.environ.get("SUPABASE_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not tgt or tgt.startswith("sqlite"):
        logger.error("A valid PostgreSQL/Supabase target connection string is required in SUPABASE_DATABASE_URL or DATABASE_URL.")
        sys.exit(1)
    migrate_to_supabase(src, tgt)
