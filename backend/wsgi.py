"""Production WSGI entry point (e.g., gunicorn backend.wsgi:application)."""

from backend.server import application

__all__ = ["application"]
