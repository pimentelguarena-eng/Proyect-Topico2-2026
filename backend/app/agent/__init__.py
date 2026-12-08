"""Módulo del agente inteligente (Router + Tool Use) de Futbolómetro."""

from backend.app.agent.orchestrator import (
    MAX_TOOL_CALLS,
    LLM_TIMEOUT_SECONDS,
    AgentOrchestrator,
    AgentQueryRequest,
    ejecutar_herramienta_sentimiento,
    registrar_traza,
)

__all__ = [
    "MAX_TOOL_CALLS",
    "LLM_TIMEOUT_SECONDS",
    "AgentOrchestrator",
    "AgentQueryRequest",
    "ejecutar_herramienta_sentimiento",
    "registrar_traza",
]
