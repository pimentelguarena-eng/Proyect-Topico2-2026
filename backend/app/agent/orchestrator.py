import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from pydantic import BaseModel, Field, field_validator

from backend.app.services.predictor_service import HybridPredictorService
from backend.app.agent.llm_client import DEFAULT_LLM_TIMEOUT, GeminiLLMClient
from backend.app.agent.router import RouteDecision, clasificar_ruta
from backend.app.agent.team_stats import obtener_estadisticas_partido
from src.config import BASE_DIR

MAX_TOOL_CALLS = 3
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", str(DEFAULT_LLM_TIMEOUT)))
DEFAULT_TRACE_LOG_PATH = BASE_DIR / "logs" / "agent_traces.jsonl"


class AgentQueryRequest(BaseModel):
    """Esquema de entrada validado con guardarrieles de longitud para el agente."""

    mensaje: str = Field(
        ...,
        min_length=5,
        max_length=500,
        description="Consulta en lenguaje natural para el Asistente IA de Futbolómetro.",
    )
    simular_fallo: bool = Field(
        default=False,
        description="Permite simular un fallo controlado del modelo del primer parcial para demostración.",
    )

    @field_validator("mensaje")
    @classmethod
    def validar_mensaje_no_vacio(cls, valor: str) -> str:
        texto = valor.strip()
        if len(texto) < 5:
            raise ValueError("El mensaje debe tener al menos 5 caracteres útiles.")
        if len(texto) > 500:
            raise ValueError("El mensaje no puede superar los 500 caracteres.")
        return texto


def ejecutar_herramienta_sentimiento(texto: str, predictor_service) -> dict:
    """
    Herramienta (Patrón 1 - Tool use) que invoca directamente el pipeline NLP
    serializado del primer parcial con tolerancia a fallos.
    """
    try:
        # Llama directamente al pipeline serializado del primer parcial
        resultado = predictor_service.predict(texto)
        return {
            "ok": True,
            "sentimiento": resultado["label"],
            "probabilidad": resultado["probability"],
            "probabilidades": resultado.get("probabilities", {}),
            "modelo_nlp": resultado.get("modelo_nlp", "naive_bayes"),
            "preprocesamiento": resultado.get("preprocesamiento", {}),
        }
    except Exception as exc:
        return {"ok": False, "error": f"Fallo en servicio de predicción: {str(exc)}"}


def registrar_traza(traza: dict, log_path: Path | str = DEFAULT_TRACE_LOG_PATH) -> None:
    """Persiste la traza estructurada de ejecución en formato JSON Lines."""
    destino = Path(log_path)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "a", encoding="utf-8") as f:
        f.write(json.dumps(traza, ensure_ascii=False) + "\n")


class _FailingPredictorProxy:
    """Proxy interno para simular fallo controlado del modelo base cuando se solicita."""

    def predict(self, texto: str) -> dict:
        raise FileNotFoundError(
            "Simulación de fallo controlado: artefacto model_nlp.joblib temporalmente deshabilitado."
        )


_TOOL_DECLARATIONS = [
    {
        "name": "analizar_sentimiento_nlp",
        "description": (
            "Clasifica el sentimiento de un comentario futbolístico usando el modelo "
            "TF-IDF + Naive Bayes/Regresión Logística entrenado en el primer parcial."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "texto": {
                    "type": "STRING",
                    "description": "Comentario o frase de hinchas/prensa a clasificar.",
                }
            },
            "required": ["texto"],
        },
    },
    {
        "name": "cruzar_metricas_equipos",
        "description": (
            "Consulta promedio de goles y racha de ambos equipos y calcula el ensamble "
            "híbrido (60% estadísticas + 40% NLP) usando los modelos del primer parcial."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "equipo_local": {"type": "STRING"},
                "equipo_visitante": {"type": "STRING"},
                "comentario": {"type": "STRING"},
            },
            "required": ["equipo_local", "equipo_visitante", "comentario"],
        },
    },
]


class AgentOrchestrator:
    """
    Orquestador del Agente Futbolómetro que combina:
    - Patrón 7 (Router + Especialistas)
    - Patrón 1 (Tool use acotado a MAX_TOOL_CALLS = 3)
    - Guardarrieles de entrada, timeout, tolerancia a fallos y trazabilidad JSONL.
    """

    def __init__(
        self,
        predictor_service: HybridPredictorService,
        llm_client: GeminiLLMClient | None = None,
        log_path: Path | str = DEFAULT_TRACE_LOG_PATH,
    ):
        self.predictor_service = predictor_service
        self.llm_client = llm_client or GeminiLLMClient(timeout_seconds=LLM_TIMEOUT_SECONDS)
        self.log_path = Path(log_path)

    def _cruzar_metricas_y_ensamble(
        self,
        equipo_local: str,
        equipo_visitante: str,
        comentario: str,
        predictor: Any,
    ) -> dict:
        stats = obtener_estadisticas_partido(equipo_local, equipo_visitante)
        try:
            payload = {
                "comentario": comentario,
                "promedio_goles_local": stats["promedio_goles_local"],
                "promedio_goles_visitante": stats["promedio_goles_visitante"],
                "racha_puntos_local": stats["racha_puntos_local"],
                "racha_puntos_visitante": stats["racha_puntos_visitante"],
            }
            ensamble = predictor.predecir_partido(payload)
            return {"ok": True, "estadisticas": stats, "ensamble": ensamble}
        except Exception as exc:
            return {
                "ok": False,
                "estadisticas": stats,
                "error": f"Fallo al calcular ensamble estadístico: {str(exc)}",
            }

    def _manejar_fuera_de_alcance(self, decision: RouteDecision) -> str:
        return (
            "Lo siento, esa solicitud está fuera del alcance de Futbolómetro. "
            "Solo puedo ayudarte a analizar partidos de fútbol (equipos y comentarios de hinchas) "
            "o responder consultas sobre las métricas y el funcionamiento del modelo NLP/estadístico."
        )

    def _manejar_pedir_datos(self, mensaje: str, decision: RouteDecision) -> str:
        if self.llm_client.is_configured():
            try:
                prompt = (
                    f"El usuario escribió: '{mensaje}'. "
                    "Faltan los nombres de los dos equipos del partido (local y visitante). "
                    "Pídele de forma breve y cordial que indique ambos equipos y, si lo desea, "
                    "un comentario de hinchas para analizar el encuentro."
                )
                texto = self.llm_client.generate_text(
                    "Eres el asistente de Futbolómetro. Responde en español en máximo 3 líneas.",
                    prompt,
                )
                if texto:
                    return texto
            except Exception as exc:
                decision.advertencias.append(f"Síntesis LLM en respaldo: {type(exc).__name__}")

        if len(decision.equipos) == 1:
            return (
                f"Detecté únicamente a **{decision.equipos[0]}**. "
                "Por favor, indica el nombre del equipo rival (por ejemplo: "
                f"'Evalúa {decision.equipos[0]} vs Bolívar con este comentario: ...') "
                "antes de ejecutar el análisis."
            )
        return (
            "Para analizar el partido necesito que especifiques **los dos equipos** "
            "(local vs visitante) y, opcionalmente, un comentario de hinchas. "
            "Ejemplo: *Evalúa el partido Blooming vs Oriente con el comentario 'El equipo está motivado'*."
        )

    def _manejar_consulta_modelo(self, mensaje: str, decision: RouteDecision, trace: dict) -> str:
        metrics = getattr(self.predictor_service, "metrics", {}) or {}
        comp = metrics.get("comparacion_modelos_nlp", {})
        stats_m = metrics.get("modelo_estadistico_goles_racha", {})
        pesos = metrics.get("pesos_ensamble", {"peso_stats": 0.6, "peso_nlp": 0.4})
        nlp_cfg = metrics.get("configuracion_nlp", {})
        modelo_activo = metrics.get("modelo_nlp_en_produccion", "naive_bayes")

        herramienta_info = {
            "nombre": "consultar_metricas_proyecto",
            "iteracion": 1,
            "ok": True,
            "invoco_modelo_nlp": False,
            "salida": {
                "modelo_nlp_en_produccion": modelo_activo,
                "comparacion_modelos_nlp": comp,
                "modelo_estadistico_goles_racha": stats_m,
                "pesos_ensamble": pesos,
            },
        }
        trace["herramientas_ejecutadas"].append(herramienta_info)
        trace["tool_calls_count"] = 1

        if self.llm_client.is_configured():
            try:
                system_prompt = (
                    "Eres el especialista técnico de Futbolómetro. Responde en español usando "
                    "ÚNICAMENTE las métricas reales proporcionadas, sin inventar cifras."
                )
                user_prompt = (
                    f"Pregunta del usuario: {mensaje}\n"
                    f"Métricas reales del primer parcial (artifacts/metrics.json): "
                    f"{json.dumps(metrics, ensure_ascii=False)}"
                )
                texto = self.llm_client.generate_text(system_prompt, user_prompt)
                if texto:
                    return texto
            except Exception as exc:
                decision.advertencias.append(f"Síntesis LLM en respaldo: {type(exc).__name__}")

        nb = comp.get("naive_bayes", {})
        lr = comp.get("logistic_regression", {})
        base = comp.get("baseline", {})
        return (
            f"El modelo de clasificación NLP activo en producción es **{modelo_activo}** "
            f"(preprocesamiento con `{nlp_cfg.get('reduccion', 'stemming')}`, "
            f"n-gramas `{nlp_cfg.get('ngram_range', [1, 2])}` y vectorización TF-IDF).\n\n"
            f"- **Naive Bayes Multinomial**: Accuracy test = `{nb.get('accuracy_test', 'N/D')}`, "
            f"F1-macro test = `{nb.get('f1_macro_test', 'N/D')}`, F1-macro CV = `{nb.get('f1_macro_cv', 'N/D')}`.\n"
            f"- **Regresión Logística (NLP)**: Accuracy test = `{lr.get('accuracy_test', 'N/D')}`, "
            f"F1-macro test = `{lr.get('f1_macro_test', 'N/D')}`, F1-macro CV = `{lr.get('f1_macro_cv', 'N/D')}`.\n"
            f"- **Línea Base**: Accuracy test = `{base.get('accuracy_test', 'N/D')}`, "
            f"F1-macro test = `{base.get('f1_macro_test', 'N/D')}`.\n"
            f"- **Modelo Estadístico (goles y racha)**: Accuracy test = `{stats_m.get('accuracy_test', 'N/D')}`, "
            f"F1-macro CV = `{stats_m.get('f1_macro_cv', 'N/D')}`.\n"
            f"- **Ensamble híbrido**: {int(pesos.get('peso_stats', 0.6)*100)}% estadísticas + "
            f"{int(pesos.get('peso_nlp', 0.4)*100)}% NLP."
        )

    def _ejecutar_analisis_con_llm(
        self,
        mensaje: str,
        equipo_local: str,
        equipo_visitante: str,
        comentario: str,
        predictor: Any,
        trace: dict,
        decision: RouteDecision,
    ) -> str | None:
        """Ejecuta el ciclo Tool Use nativo con Gemini limitado a MAX_TOOL_CALLS."""
        system_prompt = (
            "Eres el analista deportivo de Futbolómetro (Especialista ANALISIS_PARTIDO). "
            "Para responder DEBES invocar la herramienta 'analizar_sentimiento_nlp' sobre el comentario "
            "y luego 'cruzar_metricas_equipos' para combinar con estadísticas reales. "
            "Si alguna herramienta devuelve ok=False, NO inventes resultados: explica claramente "
            "que el motor de predicción no está disponible en este momento."
        )
        contents: list[dict[str, Any]] = [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            f"Consulta: {mensaje}\n"
                            f"Equipos detectados: local='{equipo_local}', visitante='{equipo_visitante}'.\n"
                            f"Comentario extraído: '{comentario}'."
                        )
                    }
                ],
            }
        ]

        sentimiento_res = None
        cruce_res = None

        while trace["tool_calls_count"] < MAX_TOOL_CALLS:
            turno = self.llm_client.generate_with_tools(system_prompt, contents, _TOOL_DECLARATIONS)
            if turno["type"] == "text":
                # Guardarriel: si el LLM intentó responder sin llamar al modelo NLP, forzamos ejecución
                if sentimiento_res is None:
                    return None
                return turno["text"]

            contents.append({"role": "model", "parts": turno["model_parts"]})
            response_parts = []

            for call in turno["calls"]:
                if trace["tool_calls_count"] >= MAX_TOOL_CALLS:
                    break
                nombre = call["name"]
                args = call.get("args", {})
                trace["tool_calls_count"] += 1
                iteracion = trace["tool_calls_count"]

                if nombre == "analizar_sentimiento_nlp":
                    texto_arg = str(args.get("texto") or comentario)
                    res = ejecutar_herramienta_sentimiento(texto_arg, predictor)
                    sentimiento_res = res
                    if res.get("ok"):
                        trace["resultado_modelo_parcial"] = {
                            "etiqueta": res["sentimiento"],
                            "probabilidad": res["probabilidad"],
                            "probabilidades": res.get("probabilidades", {}),
                            "modelo_nlp": res.get("modelo_nlp"),
                        }
                    else:
                        trace["errores"].append(res["error"])
                    trace["herramientas_ejecutadas"].append(
                        {
                            "nombre": "analizar_sentimiento_nlp",
                            "iteracion": iteracion,
                            "ok": res["ok"],
                            "entrada": {"texto": texto_arg},
                            "salida": res,
                        }
                    )
                    response_parts.append(
                        {"functionResponse": {"name": nombre, "response": res}}
                    )
                elif nombre == "cruzar_metricas_equipos":
                    loc = str(args.get("equipo_local") or equipo_local)
                    vis = str(args.get("equipo_visitante") or equipo_visitante)
                    com = str(args.get("comentario") or comentario)
                    res = self._cruzar_metricas_y_ensamble(loc, vis, com, predictor)
                    cruce_res = res
                    if not res.get("ok"):
                        trace["errores"].append(res["error"])
                    else:
                        trace["ensamble_hibrido"] = res["ensamble"]
                    trace["herramientas_ejecutadas"].append(
                        {
                            "nombre": "cruzar_metricas_equipos",
                            "iteracion": iteracion,
                            "ok": res["ok"],
                            "entrada": {
                                "equipo_local": loc,
                                "equipo_visitante": vis,
                            },
                            "salida": res,
                        }
                    )
                    response_parts.append(
                        {"functionResponse": {"name": nombre, "response": res}}
                    )

            contents.append({"role": "user", "parts": response_parts})

            if sentimiento_res and not sentimiento_res.get("ok"):
                break

        # Síntesis final si salió del bucle por límite o error
        if sentimiento_res and not sentimiento_res.get("ok"):
            return None
        if sentimiento_res and cruce_res:
            turno_final = self.llm_client.generate_with_tools(
                system_prompt, contents, _TOOL_DECLARATIONS
            )
            if turno_final["type"] == "text" and turno_final["text"]:
                return turno_final["text"]
        return None

    def _manejar_analisis_partido(
        self,
        mensaje: str,
        decision: RouteDecision,
        trace: dict,
        simular_fallo: bool,
    ) -> str:
        equipo_local, equipo_visitante = decision.equipos[0], decision.equipos[1]
        comentario = decision.comentario or mensaje
        predictor = _FailingPredictorProxy() if simular_fallo else self.predictor_service

        # Intentar flujo Tool Use nativo con Gemini si está configurado
        if self.llm_client.is_configured():
            try:
                respuesta_llm = self._ejecutar_analisis_con_llm(
                    mensaje,
                    equipo_local,
                    equipo_visitante,
                    comentario,
                    predictor,
                    trace,
                    decision,
                )
                if respuesta_llm:
                    return respuesta_llm
            except Exception as exc:
                decision.advertencias.append(f"Orquestación LLM en respaldo: {type(exc).__name__}")

        # Ejecución directa acotada (modo sin API key o respaldo garantizado tras fallo/omisión)
        if trace["resultado_modelo_parcial"] is None and not trace["errores"]:
            if trace["tool_calls_count"] < MAX_TOOL_CALLS:
                trace["tool_calls_count"] += 1
                res_sent = ejecutar_herramienta_sentimiento(comentario, predictor)
                trace["herramientas_ejecutadas"].append(
                    {
                        "nombre": "analizar_sentimiento_nlp",
                        "iteracion": trace["tool_calls_count"],
                        "ok": res_sent["ok"],
                        "entrada": {"texto": comentario},
                        "salida": res_sent,
                    }
                )
                if not res_sent["ok"]:
                    trace["errores"].append(res_sent["error"])
                else:
                    trace["resultado_modelo_parcial"] = {
                        "etiqueta": res_sent["sentimiento"],
                        "probabilidad": res_sent["probabilidad"],
                        "probabilidades": res_sent.get("probabilidades", {}),
                        "modelo_nlp": res_sent.get("modelo_nlp"),
                    }

        if trace["errores"]:
            return (
                f"No se pudo completar el análisis del partido **{equipo_local} vs {equipo_visitante}** "
                "porque el motor de predicción del primer parcial no está disponible en este momento. "
                f"Detalle registrado: {trace['errores'][-1]}"
            )

        cruce = trace.get("ensamble_hibrido")
        if cruce is None and trace["tool_calls_count"] < MAX_TOOL_CALLS:
            trace["tool_calls_count"] += 1
            res_cruce = self._cruzar_metricas_y_ensamble(
                equipo_local, equipo_visitante, comentario, predictor
            )
            trace["herramientas_ejecutadas"].append(
                {
                    "nombre": "cruzar_metricas_equipos",
                    "iteracion": trace["tool_calls_count"],
                    "ok": res_cruce["ok"],
                    "entrada": {
                        "equipo_local": equipo_local,
                        "equipo_visitante": equipo_visitante,
                    },
                    "salida": res_cruce,
                }
            )
            if not res_cruce["ok"]:
                trace["errores"].append(res_cruce["error"])
                return (
                    f"El análisis estadístico para **{equipo_local} vs {equipo_visitante}** "
                    "falló temporalmente. El motor híbrido no pudo generar el cruce final."
                )
            cruce = res_cruce["ensamble"]
            stats = res_cruce["estadisticas"]
            trace["ensamble_hibrido"] = cruce
        else:
            stats = obtener_estadisticas_partido(equipo_local, equipo_visitante)

        nlp_info = trace["resultado_modelo_parcial"]
        probs_comb = cruce["probabilidades_combinadas"]
        ganador = cruce["prediccion_final"]
        ganador_texto = (
            equipo_local
            if ganador == "local"
            else (equipo_visitante if ganador == "visitante" else "Empate")
        )
        return (
            f"### Análisis del encuentro: {equipo_local} vs {equipo_visitante}\n\n"
            f"- **Análisis NLP del comentario** (modelo `{nlp_info.get('modelo_nlp', 'naive_bayes')}`): "
            f"tendencia **{nlp_info['etiqueta']}** con probabilidad **{nlp_info['probabilidad']*100:.1f}%**.\n"
            f"- **Métricas de los equipos**: {equipo_local} "
            f"({stats['promedio_goles_local']} goles/partido, {stats['racha_puntos_local']} pts racha) vs "
            f"{equipo_visitante} ({stats['promedio_goles_visitante']} goles/partido, "
            f"{stats['racha_puntos_visitante']} pts racha).\n"
            f"- **Cruce híbrido (60% estadísticas + 40% NLP)**: "
            f"predicción final **{ganador_texto}** "
            f"(Local: {probs_comb['local']*100:.1f}%, Empate: {probs_comb['empate']*100:.1f}%, "
            f"Visitante: {probs_comb['visitante']*100:.1f}%)."
        )

    def procesar_consulta(self, request: AgentQueryRequest) -> dict:
        """Ejecuta el flujo completo Router -> Especialista/Tool Use -> Traza JSONL."""
        inicio = time.perf_counter()
        decision = clasificar_ruta(request.mensaje, self.llm_client)

        trace: dict[str, Any] = {
            "trace_id": uuid.uuid4().hex[:12],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mensaje_usuario": request.mensaje,
            "ruta_seleccionada": decision.ruta,
            "motivo_ruta": decision.motivo,
            "equipos_detectados": decision.equipos,
            "llm_usado": decision.llm_usado,
            "herramientas_ejecutadas": [],
            "tool_calls_count": 0,
            "max_tool_calls": MAX_TOOL_CALLS,
            "timeout_llm_segundos": self.llm_client.timeout_seconds,
            "resultado_modelo_parcial": None,
            "errores": [],
            "latencia_ms": 0.0,
        }

        if decision.ruta == "FUERA_DE_ALCANCE":
            respuesta = self._manejar_fuera_de_alcance(decision)
        elif decision.ruta == "PEDIR_DATOS":
            respuesta = self._manejar_pedir_datos(request.mensaje, decision)
        elif decision.ruta == "CONSULTA_MODELO_O_DATOS":
            respuesta = self._manejar_consulta_modelo(request.mensaje, decision, trace)
        else:
            respuesta = self._manejar_analisis_partido(
                request.mensaje,
                decision,
                trace,
                simular_fallo=request.simular_fallo,
            )

        if decision.advertencias:
            trace["advertencias"] = decision.advertencias

        trace["latencia_ms"] = round((time.perf_counter() - inicio) * 1000, 2)
        registrar_traza(trace, log_path=self.log_path)

        return {
            "respuesta": respuesta,
            "ruta": decision.ruta,
            "trace": trace,
        }
