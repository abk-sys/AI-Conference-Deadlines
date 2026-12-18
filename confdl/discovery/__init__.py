"""Registry of directory (Type A) discovery adapters.

To support a new directory website: write ``confdl/discovery/<name>.py`` exposing
``discover(config, client) -> DiscoveryResult``, register it here, and add an entry
to ``directories`` in ``config/sources.json`` with ``"adapter": "<name>"``.
"""
from . import opencurious
from .base import Discovered, DiscoveryResult, split_slug

DISCOVERY_ADAPTERS = {
    "opencurious": opencurious.discover,
}
