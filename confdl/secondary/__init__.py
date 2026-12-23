"""Secondary sources: third-party listings used only while an official site cannot be read.

A secondary source is consulted for a conference only when its official site yielded no
record (robots.txt refusal, the site blocking automated requests, no adapter, ...).  What it
returns is published clearly marked as secondary, with a link to the listing, and is
replaced by the official record on the first run in which the official site can be read.
Each source has its own dedicated reader, like the directory and official adapters.
"""
from . import ccfddl, ifac

SECONDARY = {"ccfddl": ccfddl, "ifac": ifac}
