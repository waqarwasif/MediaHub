from collections.abc import AsyncGenerator
from datetime import datetime, timezone
import uuid

from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Uuid
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase, relationship
from fastapi_users.db import SQLAlchemyUserDatabase,SQLAlchemyBaseUserTableUUID
from fastapi import Depends

# Connection string for the database.
# Format: "<dialect>+<async_driver>:///<path_or_db_name>"
# Here: SQLite database, using aiosqlite as the async driver, stored in a local file ".test.db"
DATABASE_URL = "sqlite+aiosqlite:///.test.db"


class Base(DeclarativeBase):
    """
    Base class for all ORM models.
    SQLAlchemy uses this to keep track of every table/model defined in the app,
    via Base.metadata (used later for creating tables).
    """

    pass


class User(SQLAlchemyBaseUserTableUUID,Base):
    posts = relationship("Post",back_populates="user")


class Post(Base):
    """
    ORM model representing the 'posts' table.
    Each class attribute below maps to a column in that table.
    """

    __tablename__ = "posts"  # actual table name in the database

    # Primary key column, stored as a UUID.
    # Uuid (from sqlalchemy core, not the postgres dialect) works across
    # SQLite, Postgres, MySQL, etc. — on SQLite it's stored as a CHAR(32)
    # under the hood, on Postgres it uses the native UUID type.
    id = Column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)

    #user_id
    user_id = Column(Uuid(as_uuid=True),ForeignKey("user.id"),nullable=False)

    # Optional long-form text field (nullable by default since no nullable=False is set)
    caption = Column(Text)

    # Required string field, e.g. link to the uploaded file (S3, CDN, etc.)
    url = Column(String, nullable=False)

    # Required string field, e.g. "image/png", "video/mp4"
    file_type = Column(String, nullable=False)

    # Required string field, e.g. original uploaded filename
    file_name = Column(String, nullable=False)

    # Timestamp of row creation.
    # default= runs a Python-side function at insert time (not a DB-side default),
    # producing a timezone-aware UTC datetime.
    created_at = Column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    user = relationship("User",back_populates="posts")


# The async engine manages the actual connection pool to the database.
# Created once and reused across the whole application lifetime.
engine = create_async_engine(DATABASE_URL)

# Factory for creating new AsyncSession objects.
# expire_on_commit=False keeps ORM objects usable after commit()
# (otherwise SQLAlchemy would mark all attributes "expired" and try to
# re-fetch them on next access, which doesn't work well in async code).
async_session_maker = async_sessionmaker(engine, expire_on_commit=False)


async def create_db_and_tables() -> None:
    """
    Creates all tables registered on Base.metadata (i.e. every model that
    inherits from Base) if they don't already exist.

    Typically called once at application startup (e.g. FastAPI lifespan event).
    Not suitable for production schema changes — use Alembic migrations for that.
    """
    async with engine.begin() as conn:
        # create_all is a synchronous SQLAlchemy method, so run_sync bridges
        # it into this async context.
        await conn.run_sync(Base.metadata.create_all)


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides a database session per request.

    Usage in a route:
        async def endpoint(session: AsyncSession = Depends(get_async_session)):
            ...

    The 'async with' ensures the session is properly closed after the request
    finishes, whether it succeeds or raises an exception.
    """
    async with async_session_maker() as session:
        yield session


async def get_user_db(session:AsyncSession = Depends(get_async_session)):
    yield SQLAlchemyUserDatabase(session,User)