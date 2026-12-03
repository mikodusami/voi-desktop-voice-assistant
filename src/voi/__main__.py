"""Lets ``python -m voi`` do the same as ``voi``."""

from voi.cli import app

if __name__ == "__main__":
    app.app()
