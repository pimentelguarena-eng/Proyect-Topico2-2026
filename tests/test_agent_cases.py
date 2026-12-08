import json
from pathlib import Path
from fastapi.testclient import TestClient

from backend.app.main import app, service
from backend.app.services.predictor_service import HybridPredictorService
from backend.app.agent.llm_client import GeminiLLMClient
from backend.app.agent.orchestrator import AgentOrchestrator, MAX_TOOL_CALLS

client = TestClient(app)


def _configurar_orquestador_prueba(tmp_path: Path, predictor=None):
    """Configura un orquestador aislado con traza temporal y modelos reales del 1er parcial."""
    log_file = tmp_path / "agent_traces.jsonl"
    orch = AgentOrchestrator(
        predictor_service=predictor or service,
        llm_client=GeminiLLMClient(api_key=""),
        log_path=log_file,
    )
    app.state.agent_orchestrator = orch
    return log_file


def _leer_trazas(log_file: Path) -> list[dict]:
    lineas = log_file.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(linea) for linea in lineas]


def test_caso_1_analisis_partido_usa_modelo_primer_parcial(tmp_path):
    """Caso 1: Solicitud válida -> ANALISIS_PARTIDO, invoca NLP real y cruza estadísticas."""
    original = app.state.agent_orchestrator
    try:
        log_file = _configurar_orquestador_prueba(tmp_path)
        payload = {
            "mensaje": (
                "Evalúa el ambiente para el partido Blooming vs Oriente con este comentario: "
                "'El equipo está motivado y jugando excelente'"
            )
        }
        res = client.post("/api/v1/agent/chat", json=payload)
        assert res.status_code == 200
        data = res.json()

        assert data["ruta"] == "ANALISIS_PARTIDO"
        trace = data["trace"]
        assert trace["ruta_seleccionada"] == "ANALISIS_PARTIDO"
        assert trace["tool_calls_count"] <= MAX_TOOL_CALLS
        assert trace["errores"] == []

        nombres_tools = [t["nombre"] for t in trace["herramientas_ejecutadas"]]
        assert "analizar_sentimiento_nlp" in nombres_tools
        assert trace["resultado_modelo_parcial"] is not None
        assert trace["resultado_modelo_parcial"]["etiqueta"] in {"local", "empate", "visitante"}
        assert 0.0 <= trace["resultado_modelo_parcial"]["probabilidad"] <= 1.0
        assert "Blooming" in data["respuesta"]
        assert "Oriente" in data["respuesta"]

        trazas = _leer_trazas(log_file)
        assert len(trazas) == 1
        assert trazas[0]["ruta_seleccionada"] == "ANALISIS_PARTIDO"
    finally:
        app.state.agent_orchestrator = original


def test_caso_2_consulta_metricas_sin_invocar_clasificador(tmp_path):
    """Caso 2: Consulta de métricas -> CONSULTA_MODELO_O_DATOS sin invocar NLP."""
    original = app.state.agent_orchestrator
    try:
        log_file = _configurar_orquestador_prueba(tmp_path)
        payload = {
            "mensaje": "¿Qué métricas de precisión tiene el modelo de clasificación de Futbolómetro?"
        }
        res = client.post("/api/v1/agent/chat", json=payload)
        assert res.status_code == 200
        data = res.json()

        assert data["ruta"] == "CONSULTA_MODELO_O_DATOS"
        trace = data["trace"]
        assert trace["ruta_seleccionada"] == "CONSULTA_MODELO_O_DATOS"
        assert trace["resultado_modelo_parcial"] is None
        nombres_tools = [t["nombre"] for t in trace["herramientas_ejecutadas"]]
        assert "analizar_sentimiento_nlp" not in nombres_tools
        assert trace["errores"] == []
        assert "Naive Bayes" in data["respuesta"] or "Accuracy" in data["respuesta"]

        trazas = _leer_trazas(log_file)
        assert len(trazas) == 1
        assert trazas[0]["ruta_seleccionada"] == "CONSULTA_MODELO_O_DATOS"
    finally:
        app.state.agent_orchestrator = original


def test_caso_3_solicitud_incompleta_pide_equipos(tmp_path):
    """Caso 3: Falta de equipos -> PEDIR_DATOS antes de ejecutar herramientas."""
    original = app.state.agent_orchestrator
    try:
        log_file = _configurar_orquestador_prueba(tmp_path)
        res = client.post(
            "/api/v1/agent/chat",
            json={"mensaje": "Analiza el partido de este domingo"},
        )
        assert res.status_code == 200
        data = res.json()

        assert data["ruta"] == "PEDIR_DATOS"
        trace = data["trace"]
        assert trace["ruta_seleccionada"] == "PEDIR_DATOS"
        assert trace["herramientas_ejecutadas"] == []
        assert trace["tool_calls_count"] == 0
        assert trace["resultado_modelo_parcial"] is None
        assert "equipos" in data["respuesta"].lower()

        trazas = _leer_trazas(log_file)
        assert len(trazas) == 1
        assert trazas[0]["ruta_seleccionada"] == "PEDIR_DATOS"
    finally:
        app.state.agent_orchestrator = original


def test_caso_4_fuera_de_alcance_rechaza_flujo(tmp_path):
    """Caso 4: Tema ajeno al fútbol -> FUERA_DE_ALCANCE sin ejecutar herramientas."""
    original = app.state.agent_orchestrator
    try:
        log_file = _configurar_orquestador_prueba(tmp_path)
        res = client.post(
            "/api/v1/agent/chat",
            json={"mensaje": "Genera una rutina de ejercicios para bajar de peso"},
        )
        assert res.status_code == 200
        data = res.json()

        assert data["ruta"] == "FUERA_DE_ALCANCE"
        trace = data["trace"]
        assert trace["ruta_seleccionada"] == "FUERA_DE_ALCANCE"
        assert trace["herramientas_ejecutadas"] == []
        assert trace["tool_calls_count"] == 0
        assert trace["resultado_modelo_parcial"] is None
        assert "fuera del alcance" in data["respuesta"].lower()

        trazas = _leer_trazas(log_file)
        assert len(trazas) == 1
        assert trazas[0]["ruta_seleccionada"] == "FUERA_DE_ALCANCE"
    finally:
        app.state.agent_orchestrator = original


def test_caso_5_fallo_simulado_modelo_primer_parcial(tmp_path):
    """Caso 5: Artefacto .joblib deshabilitado -> captura error, registra log y responde claro."""
    original = app.state.agent_orchestrator
    try:
        dir_sin_modelo = tmp_path / "artifacts_vacios"
        dir_sin_modelo.mkdir(parents=True, exist_ok=True)
        servicio_roto = HybridPredictorService(
            artifacts_dir=dir_sin_modelo,
            auto_train=False,
        )
        log_file = _configurar_orquestador_prueba(tmp_path, predictor=servicio_roto)

        res = client.post(
            "/api/v1/agent/chat",
            json={
                "mensaje": (
                    "Evalúa el ambiente para el partido Blooming vs Oriente con este comentario: "
                    "'El equipo está motivado y jugando excelente'"
                )
            },
        )
        assert res.status_code == 200
        data = res.json()

        assert data["ruta"] == "ANALISIS_PARTIDO"
        trace = data["trace"]
        assert trace["resultado_modelo_parcial"] is None
        assert len(trace["errores"]) >= 1
        assert "Fallo en servicio de predicción" in trace["errores"][0]
        assert "no está disponible" in data["respuesta"].lower()

        trazas = _leer_trazas(log_file)
        assert len(trazas) == 1
        assert len(trazas[0]["errores"]) >= 1
    finally:
        app.state.agent_orchestrator = original


def test_guardarrailes_validacion_entrada_pydantic():
    """Verifica min_length=5, max_length=500 y bloqueo de cadenas vacías."""
    res_corto = client.post("/api/v1/agent/chat", json={"mensaje": "hola"})
    assert res_corto.status_code == 422

    res_espacios = client.post("/api/v1/agent/chat", json={"mensaje": "     "})
    assert res_espacios.status_code == 422

    res_largo = client.post("/api/v1/agent/chat", json={"mensaje": "a" * 501})
    assert res_largo.status_code == 422


def test_endpoint_reutiliza_mismo_artefacto_primer_parcial():
    """Verifica que el orquestador comparta el mismo pipeline NLP cargado al inicio."""
    assert app.state.agent_orchestrator.predictor_service.model_nlp is service.model_nlp
    assert app.state.agent_orchestrator.predictor_service.model_stats is service.model_stats
