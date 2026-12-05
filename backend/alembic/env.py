from logging.config import fileConfig

from alembic import context
from traceforge.database import Base, engine
from traceforge.guidance import models as _guidance  # noqa: F401  (register tables)
from traceforge.incidents import models as _incidents  # noqa: F401
from traceforge.repair import models as _repair  # noqa: F401
from traceforge.reviews import models as _reviews  # noqa: F401

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=engine.url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
