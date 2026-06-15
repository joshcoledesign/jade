"""Database engine, session, and initialization."""

from sqlalchemy import event, text
from sqlmodel import Session, SQLModel, create_engine

DATABASE_URL = "sqlite:///jade.db"

engine = create_engine(DATABASE_URL, echo=False)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def init_db() -> None:
    """Create all tables and the FTS5 virtual table for memory search."""
    # Import models so SQLModel registers them in metadata
    from jade.models import database as _models  # noqa: F841

    SQLModel.metadata.create_all(engine)
    with engine.connect() as conn:
        conn.execute(
            text(
                "CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts "
                "USING fts5(content, memory_id UNINDEXED)"
            )
        )
        conn.commit()


def get_session():
    with Session(engine) as session:
        yield session
