"""`python -m app` starts the app through the launcher (see app/launcher.py)."""

import sys

from app.launcher import run

if __name__ == "__main__":
    sys.exit(run())
