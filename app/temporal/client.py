"""Temporal client factory."""
from temporalio.client import Client

from app.config.settings import get_settings


async def get_temporal_client() -> Client:
    """Connect to the Temporal server using settings (host + namespace)."""
    settings = get_settings()
    return await Client.connect(
        settings.temporal_host,
        namespace=settings.temporal_namespace,
    )
