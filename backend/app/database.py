import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.abspath(os.path.expanduser(os.environ.get("AVITO_DB_PATH", os.path.join(DEFAULT_DATA_DIR, "avito.db"))))
# Keep database and push key together so the volume-mounted app data persists in Docker.
DATA_DIR = os.path.dirname(DB_PATH)
os.makedirs(DATA_DIR, exist_ok=True)
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False, "timeout": 15})

@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()
    try:
        os.chmod(DB_PATH, 0o600)
    except OSError:
        pass

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def migrate_sqlite_schema():
    """Apply small additive SQLite migrations for existing personal databases."""
    if not DATABASE_URL.startswith("sqlite:///"):
        return
    additions = {
        "watchlists": {
            "storage": "VARCHAR(50) NOT NULL DEFAULT ''",
            "min_price": "FLOAT",
            "min_battery_pct": "INTEGER",
            "no_repair": "BOOLEAN NOT NULL DEFAULT 0",
        },
    }
    with engine.begin() as connection:
        for table, columns in additions.items():
            exists = connection.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)
            ).first()
            if not exists:
                continue
            current = {row[1] for row in connection.exec_driver_sql(f'PRAGMA table_info("{table}")').all()}
            for name, declaration in columns.items():
                if name not in current:
                    connection.exec_driver_sql(f'ALTER TABLE "{table}" ADD COLUMN "{name}" {declaration}')

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
