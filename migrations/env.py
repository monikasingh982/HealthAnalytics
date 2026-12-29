import os
from alembic import context
from sqlalchemy import create_engine
from backend.store import Base

engine = create_engine(os.environ["HA_DATABASE_URL"])
with engine.connect() as db:
    context.configure(connection=db, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
