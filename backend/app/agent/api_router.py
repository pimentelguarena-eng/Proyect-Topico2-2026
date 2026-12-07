from fastapi import APIRouter, Request
from backend.app.agent.orchestrator import AgentOrchestrator, AgentQueryRequest

router = APIRouter(prefix="/api/v1/agent", tags=["Agente IA"])


def get_agent_orchestrator(request: Request) -> AgentOrchestrator:
    """Obtiene el orquestador compartido registrado en app.state."""
    return request.app.state.agent_orchestrator


@router.post("/chat")
def agent_chat(payload: AgentQueryRequest, request: Request):
    """
    Endpoint del Asistente IA (Router + Tool Use).
    Retorna la respuesta redactada, la ruta seleccionada y la traza de auditoría en vivo.
    """
    orchestrator = get_agent_orchestrator(request)
    return orchestrator.procesar_consulta(payload)
