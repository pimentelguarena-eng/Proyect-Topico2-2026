"""Reexportación de la aplicación FastAPI bajo backend.app.main para compatibilidad."""

from api.main import app, orchestrator, service

__all__ = ["app", "service", "orchestrator"]
