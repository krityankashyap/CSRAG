from pathlib import Path

from alembic.config import Config

from alembic import command


def upgrade_database(database_url: str) -> None:
    """Apply Alembic migrations to the given Postgres database."""
    config = Config(_alembic_ini())
    # ConfigParser treats "%" as interpolation. Escape it so URL-encoded passwords survive.
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.upgrade(config, "head")


def _alembic_ini() -> str:
    path = Path.cwd() / "alembic.ini"
    if not path.is_file():
        raise FileNotFoundError("alembic.ini was not found in the working directory")
    return str(path)
