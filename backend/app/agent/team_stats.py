import re
from unidecode import unidecode

# Métricas de referencia (promedio de goles y racha de últimos 5 partidos) para clubes del catálogo
TEAM_STATS = {
    # Liga Boliviana
    "Blooming": {"liga": "Liga Boliviana", "promedio_goles": 1.85, "racha_puntos": 11},
    "Oriente Petrolero": {"liga": "Liga Boliviana", "promedio_goles": 1.35, "racha_puntos": 7},
    "Bolívar": {"liga": "Liga Boliviana", "promedio_goles": 2.30, "racha_puntos": 13},
    "The Strongest": {"liga": "Liga Boliviana", "promedio_goles": 2.15, "racha_puntos": 12},
    "Always Ready": {"liga": "Liga Boliviana", "promedio_goles": 1.75, "racha_puntos": 10},
    "Aurora": {"liga": "Liga Boliviana", "promedio_goles": 1.40, "racha_puntos": 8},
    "Jorge Wilstermann": {"liga": "Liga Boliviana", "promedio_goles": 1.25, "racha_puntos": 7},
    "Nacional Potosí": {"liga": "Liga Boliviana", "promedio_goles": 1.55, "racha_puntos": 9},
    "Guabirá": {"liga": "Liga Boliviana", "promedio_goles": 1.20, "racha_puntos": 6},
    # La Liga
    "Real Madrid": {"liga": "La Liga", "promedio_goles": 2.35, "racha_puntos": 13},
    "Barcelona": {"liga": "La Liga", "promedio_goles": 2.40, "racha_puntos": 13},
    "Atlético Madrid": {"liga": "La Liga", "promedio_goles": 1.85, "racha_puntos": 11},
    "Athletic Club": {"liga": "La Liga", "promedio_goles": 1.60, "racha_puntos": 10},
    "Real Sociedad": {"liga": "La Liga", "promedio_goles": 1.45, "racha_puntos": 8},
    "Sevilla": {"liga": "La Liga", "promedio_goles": 1.30, "racha_puntos": 7},
    "Valencia": {"liga": "La Liga", "promedio_goles": 1.20, "racha_puntos": 6},
    "Villarreal": {"liga": "La Liga", "promedio_goles": 1.70, "racha_puntos": 10},
    "Betis": {"liga": "La Liga", "promedio_goles": 1.50, "racha_puntos": 9},
    "Girona": {"liga": "La Liga", "promedio_goles": 1.65, "racha_puntos": 9},
    # Premier League
    "Arsenal": {"liga": "Premier League", "promedio_goles": 2.15, "racha_puntos": 12},
    "Liverpool": {"liga": "Premier League", "promedio_goles": 2.25, "racha_puntos": 13},
    "Manchester City": {"liga": "Premier League", "promedio_goles": 2.30, "racha_puntos": 12},
    "Chelsea": {"liga": "Premier League", "promedio_goles": 1.85, "racha_puntos": 10},
    "Manchester United": {"liga": "Premier League", "promedio_goles": 1.45, "racha_puntos": 8},
    "Tottenham": {"liga": "Premier League", "promedio_goles": 1.80, "racha_puntos": 9},
    "Aston Villa": {"liga": "Premier League", "promedio_goles": 1.75, "racha_puntos": 10},
    "Newcastle": {"liga": "Premier League", "promedio_goles": 1.70, "racha_puntos": 9},
    # Serie A / Bundesliga / Ligue 1 / Sudamérica
    "Inter": {"liga": "Serie A", "promedio_goles": 2.15, "racha_puntos": 12},
    "Milan": {"liga": "Serie A", "promedio_goles": 1.75, "racha_puntos": 10},
    "Juventus": {"liga": "Serie A", "promedio_goles": 1.65, "racha_puntos": 10},
    "Napoli": {"liga": "Serie A", "promedio_goles": 1.90, "racha_puntos": 11},
    "Roma": {"liga": "Serie A", "promedio_goles": 1.55, "racha_puntos": 8},
    "Bayern Munich": {"liga": "Bundesliga", "promedio_goles": 2.55, "racha_puntos": 13},
    "Borussia Dortmund": {"liga": "Bundesliga", "promedio_goles": 1.95, "racha_puntos": 10},
    "Leverkusen": {"liga": "Bundesliga", "promedio_goles": 2.10, "racha_puntos": 12},
    "Paris Saint-Germain": {"liga": "Ligue 1", "promedio_goles": 2.40, "racha_puntos": 13},
    "Boca Juniors": {"liga": "Copa Libertadores", "promedio_goles": 1.55, "racha_puntos": 9},
    "River Plate": {"liga": "Copa Libertadores", "promedio_goles": 1.90, "racha_puntos": 11},
    "Flamengo": {"liga": "Copa Libertadores", "promedio_goles": 2.05, "racha_puntos": 11},
    "Palmeiras": {"liga": "Copa Libertadores", "promedio_goles": 1.95, "racha_puntos": 12},
}

TEAM_ALIASES = {
    "oriente": "Oriente Petrolero",
    "oriente petrolero": "Oriente Petrolero",
    "blooming": "Blooming",
    "bolivar": "Bolívar",
    "tigre": "The Strongest",
    "the strongest": "The Strongest",
    "wilstermann": "Jorge Wilstermann",
    "barca": "Barcelona",
    "fc barcelona": "Barcelona",
    "madrid": "Real Madrid",
    "real madrid": "Real Madrid",
    "atleti": "Atlético Madrid",
    "atletico": "Atlético Madrid",
    "atletico madrid": "Atlético Madrid",
    "city": "Manchester City",
    "manchester city": "Manchester City",
    "united": "Manchester United",
    "manchester united": "Manchester United",
    "psg": "Paris Saint-Germain",
    "paris saint germain": "Paris Saint-Germain",
    "bayern": "Bayern Munich",
    "dortmund": "Borussia Dortmund",
    "boca": "Boca Juniors",
    "river": "River Plate",
}

_NEUTRAL_STATS = {"liga": "Referencia general", "promedio_goles": 1.45, "racha_puntos": 8}


def _normalizar_clave(texto: str) -> str:
    limpio = unidecode(texto.lower()).strip()
    limpio = re.sub(r"[^a-z0-9\s]", " ", limpio)
    return re.sub(r"\s+", " ", limpio).strip()


_CANONICAL_BY_NORM = {_normalizar_clave(k): k for k in TEAM_STATS}
_CANONICAL_BY_NORM.update({_normalizar_clave(k): v for k, v in TEAM_ALIASES.items()})


def resolver_nombre_equipo(nombre: str) -> str:
    """Normaliza alias conocidos al nombre canónico del club."""
    clave = _normalizar_clave(nombre)
    if clave in _CANONICAL_BY_NORM:
        return _CANONICAL_BY_NORM[clave]
    return nombre.strip().title()


def obtener_stats_equipo(equipo: str) -> dict:
    """Devuelve promedio de goles y racha de puntos del club o una base neutra."""
    canonico = resolver_nombre_equipo(equipo)
    if canonico in TEAM_STATS:
        datos = TEAM_STATS[canonico]
        return {
            "equipo": canonico,
            "liga": datos["liga"],
            "promedio_goles": datos["promedio_goles"],
            "racha_puntos": datos["racha_puntos"],
            "fuente": "catalogo_referencia",
        }
    return {
        "equipo": canonico,
        "liga": _NEUTRAL_STATS["liga"],
        "promedio_goles": _NEUTRAL_STATS["promedio_goles"],
        "racha_puntos": _NEUTRAL_STATS["racha_puntos"],
        "fuente": "estimacion_neutra",
    }


def obtener_estadisticas_partido(equipo_local: str, equipo_visitante: str) -> dict:
    """Arma el diccionario de variables numéricas compatible con HybridPredictorService."""
    local = obtener_stats_equipo(equipo_local)
    visitante = obtener_stats_equipo(equipo_visitante)
    return {
        "equipo_local": local["equipo"],
        "equipo_visitante": visitante["equipo"],
        "liga_local": local["liga"],
        "liga_visitante": visitante["liga"],
        "promedio_goles_local": local["promedio_goles"],
        "promedio_goles_visitante": visitante["promedio_goles"],
        "racha_puntos_local": local["racha_puntos"],
        "racha_puntos_visitante": visitante["racha_puntos"],
        "fuente_local": local["fuente"],
        "fuente_visitante": visitante["fuente"],
    }


def _limpiar_fragmento_equipo(fragmento: str) -> str:
    fragmento = re.split(
        r"\b(?:con|sobre|usando|segun|según|donde|para|del|de|hoy|mañana|este)\b|[:,.'\"!?]",
        fragmento,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    fragmento = re.sub(
        r"^(?:el|la|los|las|partido|encuentro|clasico|clásico|duelo|ambiente|para|entre)\s+",
        "",
        fragmento.strip(),
        flags=re.IGNORECASE,
    )
    return fragmento.strip(" -.,;:")


def extraer_equipos_desde_texto(mensaje: str) -> list[str]:
    """
    Extrae dos equipos cuando el texto usa conectores ('vs', 'contra', 'frente a', 'entre X y Y')
    o cuando aparecen clubes reconocidos del catálogo.
    """
    patrones = [
        r"(?:partido|encuentro|duelo|ambiente(?:\s+para\s+el\s+partido)?)\s+(?:entre\s+)?([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\s.-]{2,35}?)\s+(?:vs\.?|versus|contra|frente\s+a)\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\s.-]{2,35})",
        r"([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9.-]+(?:\s+[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9.-]+){0,2})\s+(?:vs\.?|versus|contra|frente\s+a)\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9.-]+(?:\s+[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9.-]+){0,2})",
        r"\bentre\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\s.-]{2,30}?)\s+y\s+([A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9\s.-]{2,30})",
    ]
    for patron in patrones:
        m = re.search(patron, mensaje, flags=re.IGNORECASE)
        if m:
            eq1 = _limpiar_fragmento_equipo(m.group(1))
            eq2 = _limpiar_fragmento_equipo(m.group(2))
            if len(eq1) >= 2 and len(eq2) >= 2 and _normalizar_clave(eq1) != _normalizar_clave(eq2):
                return [resolver_nombre_equipo(eq1), resolver_nombre_equipo(eq2)]

    # Búsqueda secundaria por mención directa de clubes conocidos (orden de aparición)
    norm_msg = f" {_normalizar_clave(mensaje)} "
    encontrados: list[tuple[int, str]] = []
    vistos: set[str] = set()
    for alias in sorted(_CANONICAL_BY_NORM.keys(), key=len, reverse=True):
        idx = norm_msg.find(f" {alias} ")
        if idx != -1:
            canon = _CANONICAL_BY_NORM[alias]
            if canon not in vistos:
                vistos.add(canon)
                encontrados.append((idx, canon))
    encontrados.sort(key=lambda item: item[0])
    return [canon for _, canon in encontrados[:2]]


def extraer_comentario_desde_texto(mensaje: str) -> str:
    """Extrae el comentario de hinchas entre comillas o después de 'comentario:'."""
    comillas = re.findall(r"['\"«»]([^'\"«»]{5,})['\"«»]", mensaje)
    if comillas:
        return comillas[-1].strip()

    m = re.search(r"comentario\s*:\s*(.+)$", mensaje, flags=re.IGNORECASE)
    if m:
        return m.group(1).strip().strip("'\"")

    return mensaje.strip()
