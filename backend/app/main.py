from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.agent.api_router import router as agent_router
from backend.app.agent.orchestrator import AgentOrchestrator
from backend.app.schemas.prediction import MatchPredictionRequest
from backend.app.services.predictor_service import HybridPredictorService

app = FastAPI(
    title="Futbolómetro API - Proyecto Integrador",
    description="Predicción híbrida de partidos combinando NLP sobre comentarios, estadísticas y Agente IA.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

service = HybridPredictorService()
orchestrator = AgentOrchestrator(predictor_service=service)
app.state.predictor_service = service
app.state.agent_orchestrator = orchestrator
app.include_router(agent_router)


@app.get("/api/health")
def health_check():
    """Endpoint de estado del servicio."""
    return {
        "status": "ok",
        "modelo_nlp_activo": service.metrics.get("modelo_nlp_en_produccion", "desconocido"),
    }


@app.get("/api/metrics")
def obtener_metricas():
    """Devuelve las métricas de validación cruzada, prueba y comparación de modelos."""
    return service.metrics


@app.post("/api/predict")
def predecir(req: MatchPredictionRequest):
    """Recibe un comentario y las estadísticas de goles/racha y devuelve la predicción combinada."""
    return service.predecir_partido(req.model_dump())
