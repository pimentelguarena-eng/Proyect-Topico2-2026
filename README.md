# Futbolómetro - Proyecto Integrador (NLP + Estadísticas + Agente IA)

Sistema web completo que predice el resultado de un partido de fútbol (`local`, `empate`, `visitante`) y ofrece un **Asistente IA** con arquitectura **Router (Patrón 7) + Tool Use (Patrón 1)**:

1. **Pipeline completo de NLP (1er parcial):** Preprocesamiento reproducible (`TextPreprocessor` con normalización, tokenización, conservación de negaciones y stemming/lematización) + TF-IDF + comparación **Naive Bayes Multinomial** vs **Regresión Logística**.
2. **Modelo estadístico tabular (1er parcial):** **Regresión Logística** sobre promedio de goles y racha de puntos de los últimos 5 partidos, combinado mediante ensamble ponderado (60% estadísticas / 40% NLP).
3. **Agente IA en FastAPI (`backend/app/agent/`):** Clasifica la intención con **Router** (`ANALISIS_PARTIDO`, `CONSULTA_MODELO_O_DATOS`, `PEDIR_DATOS`, `FUERA_DE_ALCANCE`), ejecuta herramientas acotadas (`MAX_TOOL_CALLS = 3`) reutilizando directamente los modelos serializados del primer parcial, aplica guardarrieles (`AgentQueryRequest`, timeout al LLM, `try/except`) y registra trazas en `logs/agent_traces.jsonl`.
4. **Frontend React + Vite (`frontend/`):** Pestaña clásica de predicción y nueva pestaña **"Asistente IA"** con 5 botones de prueba rápida y bloque desplegable **"Traza de Ejecución"** en vivo.

---

## Estructura del proyecto

```text
futbolometro/
├── backend/                     # API FastAPI y Agente IA
│   └── app/
│       ├── main.py              # Entrada FastAPI (uvicorn backend.app.main:app)
│       ├── schemas/             # Validación Pydantic (MatchPredictionRequest)
│       ├── services/            # HybridPredictorService (carga artifacts/*.joblib)
│       └── agent/               # Router (Patrón 7) + Tool Use (Patrón 1) + trazas
├── src/                         # Pipeline reproducible de entrenamiento ML (1er parcial)
├── frontend/                    # Aplicación Web React + Vite
│   ├── public/audio/            # Himnos y audios de equipos
│   └── src/
│       ├── components/          # Header, TeamBadge, MatchPredictor, AsistenteIA
│       ├── data/                # Ligas, escudos y mapeo de audios
│       ├── services/            # Cliente HTTP centralizado (fetch a /api)
│       └── styles/              # Estilos CSS
├── tests/                       # Pruebas automatizadas pytest (1er parcial + 5 casos agente)
├── docs/                        # Informes técnicos (.md y .pdf)
├── artifacts/                   # Modelos entrenados (.joblib) y metrics.json
└── logs/                        # Auditoría en vivo (agent_traces.jsonl)
```

---

## Línea base del Primer Parcial

- **Repositorio grupal de origen:** `oscarvallar827/futbolometro`
- **Hash del último commit del primer parcial (línea base):** `bc78577bd3de0d646236a405c5e23730ee14a782` (`bc78577`)
- **Rama de adaptación individual:** `feat/agente-futbolometro`

---

## Guía de ejecución desde cero

### 1. Clonar el repositorio y ubicarse en la rama del agente

```bash
git clone <URL_DE_TU_REPOSITORIO_INDIVIDUAL>
cd futbolometro
git checkout feat/agente-futbolometro
```

### 2. Configurar entorno Python y entrenar modelos del primer parcial

```bash
python3 -m venv .venv
source .venv/bin/activate        # En Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Entrenar modelos del 1er parcial y generar artifacts/ (model_nlp.joblib, model_stats.joblib, metrics.json)
python -m src.pipeline
```

### 3. Configurar variables de entorno del LLM

Copia `.env.example` a `.env` y coloca tu clave de Google Gemini:

```bash
cp .env.example .env
```

Contenido de `.env`:

```env
GEMINI_API_KEY=tu_api_key_de_gemini_aqui
GEMINI_MODEL=gemini-2.5-flash
LLM_TIMEOUT_SECONDS=15
```

> Nota: Si `GEMINI_API_KEY` no está configurada o se queda con el valor de ejemplo, el orquestador activa automáticamente su modo de respaldo determinista manteniendo intactos el Router, la invocación real a los artefactos `.joblib` del primer parcial y el registro de trazas.

### 4. Levantar Backend (FastAPI) y Frontend (React + Vite)

**Terminal 1 — Backend (puerto 8000):**

```bash
source .venv/bin/activate
uvicorn backend.app.main:app --reload --port 8000
```

Endpoints principales:
- `GET /api/health`
- `GET /api/metrics`
- `POST /api/predict`
- `POST /api/v1/agent/chat`

**Terminal 2 — Frontend (puerto 5173):**

```bash
cd frontend
npm install
npm run dev
```

Abre `http://localhost:5173` en el navegador y selecciona la pestaña **Asistente IA**.

### 5. Ejecutar pruebas automatizadas (`pytest`)

```bash
source .venv/bin/activate
pytest -v
```

Las ejecuciones del agente registran cada auditoría en `logs/agent_traces.jsonl`.

---

## Documentación adicional

- Informe técnico del agente, matriz de pruebas y guion de defensa de 2 minutos: [docs/informe_agente.md](docs/informe_agente.md) y [docs/informe_agente.pdf](docs/informe_agente.pdf).
- Informe del primer parcial: [docs/informe_tecnico.md](docs/informe_tecnico.md) y [docs/Informe_Futbolometro.pdf](docs/Informe_Futbolometro.pdf).
