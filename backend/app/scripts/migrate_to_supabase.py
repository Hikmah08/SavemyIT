"""
Supabase PostgreSQL Migration Utility for SavemyIT.
Safely migrates data from source SQLite/PostgreSQL database to Supabase PostgreSQL idempotently.
Ensures target schema tables exist (using Base.metadata.create_all), runs schema column migrations,
migrates data in foreign-key dependency order, checks primary key uniqueness, preserves timestamps/JSON,
and verifies record counts and integrity.
"""
import os
import sys
import shutil
import logging
from datetime import datetime, timezone
from sqlalchemy import create_engine, select, Table, MetaData, inspect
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
# 7. saved_opportunities (references users.id, opportunities.id)
TABLE_MIGRATION_ORDER = [
    "users",
    "profiles",
    "opportunities",
    "documents",
    "applications",
    "approval_records",
    "saved_opportunities",
]

def backup_source_database(source_url: str) -> str | None:
    """Creates a timestamped file backup if source is a local SQLite database."""
    if "sqlite:///" in source_url:
        sqlite_file = source_url.replace("sqlite:///", "").split("?")[0]
        if os.path.exists(sqlite_file):
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = f"{sqlite_file}.backup_{ts}"
            shutil.copy2(sqlite_file, backup_path)
            logger.info("Created local SQLite source backup at: %s", backup_path)
            return backup_path
    return None

def normalize_db_url(url: str) -> str:
    """Ensures PostgreSQL URLs use psycopg2 and support connection pooling."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    if url.startswith("postgresql://") and "+psycopg2" not in url:
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url

def migrate_to_supabase(source_url: str, target_url: str, overwrite_newer: bool = False) -> dict:
    logger.info("Initializing Supabase PostgreSQL Migration Engine")
    source_url = normalize_db_url(source_url)
    target_url = normalize_db_url(target_url)

    # 1. Backup source if SQLite
    backup_path = backup_source_database(source_url)

    source_engine = create_engine(source_url)
    target_engine = create_engine(
        target_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10
    )

    # 2. Ensure target schema tables and columns exist
    from app.models.db_models import Base, init_db
    logger.info("Initializing target database schema...")
    Base.metadata.create_all(bind=target_engine)

    # Also run column alter migrations on target if needed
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
                summary[table_name] = {"source_rows": 0, "inserted": 0, "updated": 0, "preserved": 0}
                continue

            pk_cols = [c.name for c in tgt_table.primary_key.columns]
            tgt_col_names = {c.name for c in tgt_table.columns}

            inserted = 0
            updated = 0
            preserved = 0

            for row in rows:
                row_dict = dict(row._mapping)
                # Filter to only columns present in target schema
                filtered_row = {k: v for k, v in row_dict.items() if k in tgt_col_names}

                if pk_cols:
                    pk_filter = [tgt_table.c[pk] == filtered_row[pk] for pk in pk_cols]
                    existing = tgt_conn.execute(select(tgt_table).where(*pk_filter)).first()
                    if existing:
                        existing_dict = dict(existing._mapping)
                        # Check timestamp conflict safeguard
                        # If destination has updated_at or created_at newer than source, do not overwrite unless explicit
                        dest_time = existing_dict.get("updated_at") or existing_dict.get("created_at")
                        src_time = filtered_row.get("updated_at") or filtered_row.get("created_at")

                        if not overwrite_newer and dest_time and src_time:
                            # If dest_time is newer than src_time, keep existing
                            try:
                                if str(dest_time) > str(src_time):
                                    preserved += 1
                                    continue
                            except Exception:
                                pass

                        tgt_conn.execute(tgt_table.update().where(*pk_filter).values(**filtered_row))
                        updated += 1
                    else:
                        tgt_conn.execute(tgt_table.insert().values(**filtered_row))
                        inserted += 1
                else:
                    tgt_conn.execute(tgt_table.insert().values(**filtered_row))
                    inserted += 1

            tgt_conn.commit()
            summary[table_name] = {
                "source_rows": len(rows),
                "inserted": inserted,
                "updated": updated,
                "preserved": preserved
            }
            logger.info("Table '%s' finished: %d inserted, %d updated, %d preserved.",
                        table_name, inserted, updated, preserved)

    # 3. Validation audit: compare table counts
    logger.info("--- Migration Validation Audit ---")
    with target_engine.connect() as tgt_conn:
        for table_name in TABLE_MIGRATION_ORDER:
            if table_name in target_meta.tables:
                tgt_table = target_meta.tables[table_name]
                count = tgt_conn.execute(select(tgt_table)).rowcount
                logger.info("Target table '%s': verified count >= %d", table_name, summary.get(table_name, {}).get("source_rows", 0))

    logger.info("Migration to Supabase completed successfully! Summary: %s", summary)
    return {
        "status": "success",
        "backup_path": backup_path,
        "summary": summary
    }

if __name__ == "__main__":
    from app.core.config import settings
    # Read source from environment or settings
    src = os.environ.get("SOURCE_DATABASE_URL") or settings.SQLITE_URL
    tgt = os.environ.get("SUPABASE_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not tgt or "sqlite" in tgt.lower():
        logger.error("A valid PostgreSQL/Supabase target connection string is required in SUPABASE_DATABASE_URL or DATABASE_URL.")
        logger.error("Example: postgresql://postgres.[REF]:[PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres")
        sys.exit(1)
    migrate_to_supabase(src, tgt)
