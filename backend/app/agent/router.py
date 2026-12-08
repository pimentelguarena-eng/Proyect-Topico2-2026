import re
from dataclasses import dataclass, field
from unidecode import unidecode
from backend.app.agent.llm_client import GeminiLLMClient
from backend.app.agent.team_stats import (
    extraer_comentario_desde_texto,
    extraer_equipos_desde_texto,
    resolver_nombre_equipo,
)

RUTAS_VALIDAS = {
    "ANALISIS_PARTIDO",
    "CONSULTA_MODELO_O_DATOS",
    "PEDIR_DATOS",
    "FUERA_DE_ALCANCE",
}

_KEYWORDS_MODELO_O_DATOS = (
    "metrica",
    "metricas",
    "precision",
    "accuracy",
    "f1",
    "f1-score",
    "f1_macro",
    "matriz de confusion",
    "tf-idf",
    "tfidf",
    "naive bayes",
    "regresion logistica",
    "stemming",
    "lematizacion",
    "pipeline",
    "ensamble",
    "modelo",
    "clasificador",
    "dataset",
    "entrenamiento",
    "validacion cruzada",
    "como funciona futbolometro",
    "pesos",
)

_KEYWORDS_FUTBOL = (
    "partido",
    "futbol",
    "encuentro",
    "clasico",
    "duelo",
    "jornada",
    "liga",
    "torneo",
    "champions",
    "libertadores",
    "sudamericana",
    "gol",
    "goles",
    "racha",
    "equipo",
    "equipos",
    "local",
    "visitante",
    "empate",
    "gana",
    "ganar",
    "ganador",
    "perder",
    "hincha",
    "hinchas",
    "aficion",
    "comentario",
    "ambiente",
    "pronostico",
    "prediccion",
    "predecir",
    "evalua",
    "analiza",
    "vs",
    "futbolometro",
)

_KEYWORDS_FUERA_DOMINIO = (
    "rutina",
    "ejercicio",
    "ejercicios",
    "bajar de peso",
    "dieta",
    "receta",
    "cocina",
    "clima",
    "horoscopo",
    "programar en java",
    "poema",
    "cancion",
    "chiste",
    "medicina",
    "criptomoneda",
    "bitcoin",
)

_ROUTER_SYSTEM_PROMPT = """Eres el Router (Patrón 7) de Futbolómetro.
Clasifica la consulta del usuario en EXACTAMENTE UNA de estas 4 rutas:
1. "ANALISIS_PARTIDO": El usuario pide evaluar un partido, analizar el ambiente o predecir un encuentro entre DOS equipos específicos (por ejemplo, "Blooming vs Oriente").
2. "CONSULTA_MODELO_O_DATOS": El usuario pregunta por métricas del modelo (accuracy, F1, Naive Bayes, Regresión Logística, TF-IDF, stemming, arquitectura o estadísticas generales del proyecto) sin pedir analizar un partido específico.
3. "PEDIR_DATOS": El usuario pide analizar o predecir un partido ("¿Quién gana mañana?", "Analiza el partido de este domingo") pero NO especifica los dos equipos.
4. "FUERA_DE_ALCANCE": La consulta trata de cualquier tema ajeno al fútbol o al sistema Futbolómetro (ejercicios, cocina, salud, etc.).

Responde ÚNICAMENTE un JSON válido con:
{
  "ruta": "<UNA_DE_LAS_4_RUTAS>",
  "motivo": "<explicación breve en español>",
  "equipos": ["<equipo1>", "<equipo2>"],
  "comentario": "<comentario textual si existe, o cadena vacía>"
}"""


@dataclass
class RouteDecision:
    ruta: str
    motivo: str
    equipos: list[str] = field(default_factory=list)
    comentario: str = ""
    llm_usado: str = "reglas-locales"
    advertencias: list[str] = field(default_factory=list)


def _contiene_palabra(texto_norm: str, keywords: tuple[str, ...]) -> bool:
    for kw in keywords:
        kw_norm = unidecode(kw.lower())
        if " " in kw_norm or "-" in kw_norm:
            if kw_norm in texto_norm:
                return True
        else:
            if re.search(rf"\b{re.escape(kw_norm)}\b", texto_norm):
                return True
    return False


def _clasificar_por_reglas(mensaje: str, equipos: list[str], comentario: str) -> RouteDecision:
    texto_norm = unidecode(mensaje.lower())

    es_fuera_explicito = _contiene_palabra(texto_norm, _KEYWORDS_FUERA_DOMINIO)
    tiene_contexto_futbol = bool(equipos) or _contiene_palabra(texto_norm, _KEYWORDS_FUTBOL)
    pide_info_modelo = _contiene_palabra(texto_norm, _KEYWORDS_MODELO_O_DATOS)

    if es_fuera_explicito and not tiene_contexto_futbol and not pide_info_modelo:
        return RouteDecision(
            ruta="FUERA_DE_ALCANCE",
            motivo="Consulta ajena al dominio de fútbol y de Futbolómetro.",
        )

    if not tiene_contexto_futbol and not pide_info_modelo:
        return RouteDecision(
            ruta="FUERA_DE_ALCANCE",
            motivo="La consulta no está relacionada con fútbol ni con el sistema Futbolómetro.",
        )

    # Si hay 2 equipos identificados y pide análisis/evaluación/predicción (o trae comentario)
    if len(equipos) >= 2:
        return RouteDecision(
            ruta="ANALISIS_PARTIDO",
            motivo=f"Se detectaron dos equipos ({equipos[0]} vs {equipos[1]}) para análisis de partido.",
            equipos=equipos[:2],
            comentario=comentario,
        )

    # Si pregunta por métricas/modelo/arquitectura sin pedir partido específico
    pide_partido = any(
        w in texto_norm
        for w in ("partido", "encuentro", "quien gana", "mañana", "domingo", "jornada", "vs")
    )
    if pide_info_modelo and not pide_partido:
        return RouteDecision(
            ruta="CONSULTA_MODELO_O_DATOS",
            motivo="Consulta sobre métricas, funcionamiento o datos del modelo de Futbolómetro.",
        )

    # Si menciona partido/predicción pero faltan los dos equipos
    if pide_partido or len(equipos) == 1:
        return RouteDecision(
            ruta="PEDIR_DATOS",
            motivo="Falta especificar los dos equipos del encuentro antes de ejecutar herramientas.",
            equipos=equipos,
            comentario=comentario,
        )

    if pide_info_modelo:
        return RouteDecision(
            ruta="CONSULTA_MODELO_O_DATOS",
            motivo="Consulta informativa sobre el modelo o estadísticas de Futbolómetro.",
        )

    return RouteDecision(
        ruta="PEDIR_DATOS",
        motivo="Se requieren los nombres de ambos equipos para realizar el análisis del partido.",
        equipos=equipos,
        comentario=comentario,
    )


def clasificar_ruta(
    mensaje: str,
    llm_client: GeminiLLMClient | None = None,
) -> RouteDecision:
    """
    Ejecuta el Router (Patrón 7). Usa Gemini si está configurado con timeout,
    y aplica guardarrieles deterministas para garantizar rutas seguras y consistentes.
    """
    equipos = extraer_equipos_desde_texto(mensaje)
    comentario = extraer_comentario_desde_texto(mensaje)
    regla = _clasificar_por_reglas(mensaje, equipos, comentario)

    if llm_client is None or not llm_client.is_configured():
        return regla

    try:
        llm_res = llm_client.generate_json(_ROUTER_SYSTEM_PROMPT, mensaje)
        if not isinstance(llm_res, dict):
            return regla

        ruta_llm = str(llm_res.get("ruta", "")).strip().upper()
        motivo_llm = str(llm_res.get("motivo", "")).strip() or regla.motivo
        equipos_llm_raw = llm_res.get("equipos") or []
        equipos_llm = [
            resolver_nombre_equipo(str(eq))
            for eq in equipos_llm_raw
            if isinstance(eq, str)
            and len(eq.strip()) >= 2
            and unidecode(eq.strip().lower()) in unidecode(mensaje.lower())
        ]
        equipos_finales = equipos if len(equipos) >= 2 else (equipos_llm if len(equipos_llm) >= 2 else equipos)
        comentario_llm = str(llm_res.get("comentario", "")).strip() or comentario

        if ruta_llm not in RUTAS_VALIDAS:
            return regla

        # Guardarriel 1: nunca permitir FUERA_DE_ALCANCE si es claramente análisis o consulta del proyecto
        if regla.ruta == "FUERA_DE_ALCANCE":
            return RouteDecision(
                ruta="FUERA_DE_ALCANCE",
                motivo=motivo_llm if ruta_llm == "FUERA_DE_ALCANCE" else regla.motivo,
                llm_usado=llm_client.model,
            )

        # Guardarriel 2: si el LLM sugiere ANALISIS_PARTIDO pero no hay 2 equipos reales, pedir datos
        if ruta_llm == "ANALISIS_PARTIDO" and len(equipos_finales) < 2:
            return RouteDecision(
                ruta="PEDIR_DATOS",
                motivo="Guardarriel: faltan los nombres de los dos equipos para analizar el partido.",
                equipos=equipos_finales,
                comentario=comentario_llm,
                llm_usado=llm_client.model,
            )

        return RouteDecision(
            ruta=ruta_llm,
            motivo=motivo_llm,
            equipos=equipos_finales[:2],
            comentario=comentario_llm,
            llm_usado=llm_client.model,
        )
    except Exception as exc:
        regla.advertencias.append(f"Router LLM en respaldo por excepción: {type(exc).__name__}")
        return regla
