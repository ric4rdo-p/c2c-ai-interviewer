"""Alembic environment. The database URL comes from the app settings."""

from alembic import context
from sqlalchemy import create_engine

from app.core.settings import Settings
from app.storage.tables import Base

engine = create_engine(Settings().database_url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
