"""Start the invitation-only service on a TLS-terminating platform."""

import os


def configure_railway():
    """Use only the provider's internal network. Never log the connection string."""
    if not os.getenv("RAILWAY_SERVICE_ID"):
        return
    from sqlalchemy.engine import make_url

    url = make_url(os.environ["DATABASE_URL"])
    if (url.get_backend_name() != "postgresql" or not url.host
            or not url.host.endswith(".railway.internal")):
        raise RuntimeError("Use the private Railway Postgres DATABASE_URL reference.")
    url = url.set(drivername="postgresql+psycopg")
    os.environ.update(
        HA_STORAGE_MODE="postgres",
        HA_DATABASE_URL=url.render_as_string(hide_password=False),
        HA_PUBLIC_HOST=os.environ["RAILWAY_PUBLIC_DOMAIN"],
        HA_STORAGE="/srv/storage",
    )


def main():
    configure_railway()
    if os.getenv("RAILWAY_SERVICE_ID"):
        from alembic import command
        from alembic.config import Config

        if not os.getenv("HA_DATA_KEY") or not os.getenv("HA_SESSION_KEY"):
            raise RuntimeError("Set the two independent research secrets before deployment.")
        command.upgrade(Config("alembic.ini"), "head")
    from app import serve

    serve(hosted=True)


if __name__ == "__main__":
    main()
