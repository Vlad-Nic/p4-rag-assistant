"""Runs the migrations. The database address comes from DATABASE_URL, never from alembic.ini."""

from alembic import context

from app.core.config import get_settings
from app.repositories import models  # noqa: F401  (registers the tables)
from app.repositories.database import Base, get_engine

url = context.config.attributes.get("url")
if url is None:
    setting = get_settings().database_url
    if setting is None:
        raise SystemExit("Set DATABASE_URL in .env first")
    url = setting.get_secret_value()

with get_engine(url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
