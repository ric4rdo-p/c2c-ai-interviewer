"""Alembic environment. The database URL comes from the app settings, the same as the server."""

from alembic import context

from app.core.settings import Settings
from app.storage.repository import make_engine
from app.storage.tables import Base

engine = make_engine(Settings().database_url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
