"""Local development settings."""
import os

from .base import *  # noqa: F401, F403

DEBUG = True

# In local dev without a separate `qcluster` process, set Q_SYNC=1 to run tasks synchronously.
if os.environ.get("Q_SYNC", "0").lower() in {"1", "true", "yes"}:
    Q_CLUSTER["sync"] = True
