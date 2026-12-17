"""Shared types. Every workstream talks to the others only through these models.

Change rules: adding an optional field is fine. Renaming, removing or changing the meaning
of a field needs a bump of CONTRACT_VERSION and a heads-up to everyone.
Run `make contracts` after any change to refresh the JSON Schema and the TypeScript types.
"""

from .models import *  # noqa: F403
from .models import __all__  # noqa: F401
