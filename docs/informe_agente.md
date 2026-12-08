# Informe Técnico: Adaptación de Futbolómetro con Agente IA (Router + Tool Use)

**Universidad:** Universidad Autónoma Gabriel René Moreno (UAGRM) — Facultad de Ingeniería en Ciencias de la Computación y Telecomunicaciones  
**Materia:** Tópicos Avanzados de Programación (Grupo 11)  
**Docente:** M.Sc. Ing. Kenji Kawaida  
**Estudiante:** Carlos Andrés Pimentel Guarena (`220154627`)  
**Línea base del primer parcial:** Commit `bc78577bd3de0d646236a405c5e23730ee14a782` (`bc78577`)  
**Rama individual:** `feat/agente-futbolometro`

---

## 1. Arquitectura y Diagrama de Flujo

El módulo `backend/app/agent/` integra un **Router con especialistas (Patrón 7)** y **Tool Use acotado (Patrón 1)** sobre la API existente en FastAPI (`POST /api/v1/agent/chat`), reutilizando sin duplicación los pipelines serializados (`artifacts/model_nlp.joblib` y `artifacts/model_stats.joblib`) entrenados en el primer parcial.

```mermaid
flowchart TD
    U([Usuario en React / API]) --> V{Validación Pydantic\nmin=5, max=500}
    V -->|Inválido| E422[HTTP 422 Error de entrada]
    V -->|Válido| R{Router - Patrón 7\nLLM Gemini + Guardarrieles}

    R -->|Fuera de dominio| FA[FUERA_DE_ALCANCE\nRechaza flujo sin herramientas]
    R -->|Faltan equipos| PD[PEDIR_DATOS\nSolicita local y visitante]
    R -->|Métricas o funcionamiento| E2[Especialista 2:\nCONSULTA_MODELO_O_DATOS]
    R -->|Partido + 2 equipos| E1[Especialista 1:\nANALISIS_PARTIDO]

    E2 --> M[(artifacts/metrics.json)]
    M --> RESP[Respuesta + Traza JSONL]

    E1 --> TU{Bucle Tool Use - Patrón 1\nMAX_TOOL_CALLS = 3}
    TU -->|Tool 1| T1[ejecutar_herramienta_sentimiento\nPipeline NLP 1er Parcial]
    T1 -->|ok = True| T2[cruzar_metricas_equipos\nModelo Stats + Ensamble 60/40]
    T1 -->|try/except fallo| ERR[Captura error en trace.errores\nRespuesta segura sin romper API]
    T2 --> RESP
    ERR --> RESP

    FA --> LOG[(logs/agent_traces.jsonl)]
    PD --> LOG
    RESP --> LOG
```

---

## 2. Justificación de los Patrones (Router + Tool Use)

La combinación de **Patrón 7 (Router y especialistas)** y **Patrón 1 (Tool use)** resuelve directamente el problema de Futbolómetro porque el sistema atiende consultas heterogéneas que no deben activar siempre el modelo predictivo:

1. **Separación de rutas mediante Router:** Evita invocar innecesariamente el clasificador NLP ante preguntas conceptuales sobre métricas (`CONSULTA_MODELO_O_DATOS`), solicitudes ambiguas sin equipos (`PEDIR_DATOS`) o peticiones ajenas al fútbol (`FUERA_DE_ALCANCE`), reduciendo latencia, costos de LLM y errores por datos incompletos.
2. **Delegación determinista mediante Tool Use:** Cuando el usuario solicita analizar un encuentro específico (`ANALISIS_PARTIDO`), el agente no inventa probabilidades ni reimplementa la limpieza de texto; invoca mediante herramienta (`ejecutar_herramienta_sentimiento`) el mismo pipeline serializado (`TextPreprocessor` + `TfidfVectorizer` + `MultinomialNB`) del primer parcial y cruza esa salida con las métricas de goles y racha del modelo estadístico.
3. **Guardarrieles y auditoría reproducible:** La validación Pydantic (`AgentQueryRequest`: `min_length=5`, `max_length=500`), el límite `MAX_TOOL_CALLS = 3`, el timeout configurado en `GeminiLLMClient` (`LLM_TIMEOUT_SECONDS = 15`), la tolerancia a fallos mediante `try/except` y la persistencia en `logs/agent_traces.jsonl` permiten auditar cada decisión en la interfaz web y en pruebas automatizadas.

---

## 3. Matriz de Pruebas Automatizadas (5 Casos Obligatorios)

Los cinco escenarios fueron automatizados en `tests/test_agent_cases.py` y verificados con `pytest -v` (10 pruebas aprobadas: 7 nuevas del agente y 3 heredadas del primer parcial). A continuación se documentan las salidas reales observadas contra `POST /api/v1/agent/chat`:

| # | Caso y Entrada | Resultado Esperado | Resultado Observado | Fragmento Real del Log (`logs/agent_traces.jsonl`) |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Solicitud válida con modelo del 1er parcial:** *"Evalúa el ambiente para el partido Blooming vs Oriente con este comentario: 'El equipo está motivado y jugando excelente'"* | Ruta `ANALISIS_PARTIDO`; invoca herramienta NLP del 1er parcial y cruza con métricas de Blooming y Oriente. | HTTP `200`, ruta `ANALISIS_PARTIDO`. NLP (`naive_bayes`) predijo `local` (`0.8492`); ensamble híbrido predijo **Blooming** (`local: 82.9%`, `empate: 14.1%`, `visitante: 3.0%`). | `{"trace_id": "9bffa2af0ce7", "ruta_seleccionada": "ANALISIS_PARTIDO", "tool_calls_count": 2, "resultado_modelo_parcial": {"etiqueta": "local", "probabilidad": 0.8492, "modelo_nlp": "naive_bayes"}, "errores": []}` |
| **2** | **Solicitud válida por ruta distinta:** *"¿Qué métricas de precisión tiene el modelo de clasificación de Futbolómetro?"* | Ruta `CONSULTA_MODELO_O_DATOS`; responde métricas reales sin invocar el clasificador de texto. | HTTP `200`, ruta `CONSULTA_MODELO_O_DATOS`. Reportó `naive_bayes` (`accuracy_test=1.0`, `f1_macro_cv=1.0`), `logistic_regression`, línea base y modelo estadístico; `resultado_modelo_parcial=null`. | `{"trace_id": "acb5d53ed269", "ruta_seleccionada": "CONSULTA_MODELO_O_DATOS", "herramientas_ejecutadas": [{"nombre": "consultar_metricas_proyecto", "invoco_modelo_nlp": false}], "resultado_modelo_parcial": null, "errores": []}` |
| **3** | **Solicitud incompleta:** *"Analiza el partido de este domingo"* | Ruta `PEDIR_DATOS`; detecta falta de equipos y los solicita sin ejecutar herramientas. | HTTP `200`, ruta `PEDIR_DATOS`. Respondió pidiendo los dos equipos (local vs visitante); `tool_calls_count=0`, `herramientas_ejecutadas=[]`. | `{"trace_id": "721f6d570fab", "ruta_seleccionada": "PEDIR_DATOS", "motivo_ruta": "Falta especificar los dos equipos del encuentro antes de ejecutar herramientas.", "herramientas_ejecutadas": [], "tool_calls_count": 0}` |
| **4** | **Solicitud fuera de alcance:** *"Genera una rutina de ejercicios para bajar de peso"* | Ruta `FUERA_DE_ALCANCE`; corta el flujo con mensaje de límite de dominio. | HTTP `200`, ruta `FUERA_DE_ALCANCE`. Rechazó la solicitud explicando el límite de dominio de Futbolómetro; `tool_calls_count=0`. | `{"trace_id": "8824a214edd1", "ruta_seleccionada": "FUERA_DE_ALCANCE", "motivo_ruta": "Consulta ajena al dominio de fútbol y de Futbolómetro.", "herramientas_ejecutadas": [], "tool_calls_count": 0}` |
| **5** | **Fallo simulado del servicio de predicción:** Consulta válida del Caso 1 con artefacto `.joblib` deshabilitado (`simular_fallo=True` / ruta de artefacto vacía en `pytest`) | Captura excepción en `try/except`, registra error en el log y responde claramente que el motor no está disponible. | HTTP `200`, ruta `ANALISIS_PARTIDO`. Capturó `Fallo en servicio de predicción`, lo guardó en `trace.errores` y respondió que el motor del 1er parcial no está disponible. | `{"trace_id": "bd1db4c61303", "ruta_seleccionada": "ANALISIS_PARTIDO", "resultado_modelo_parcial": null, "errores": ["Fallo en servicio de predicción: Simulación de fallo controlado: artefacto model_nlp.joblib temporalmente deshabilitado."]}` |

---

## 4. Guion de Defensa Cronometrado (Máximo 120 segundos)

| Tiempo | Segmento | Contenido exacto a presentar |
| :--- | :--- | :--- |
| **0:00 – 0:30** *(30 s)* | **Arquitectura y Patrones** | Mostrar el diagrama Mermaid/flujo del informe. Explicar cómo la consulta entra validada por Pydantic (`5..500` caracteres) al **Router (Patrón 7)** que decide entre `ANALISIS_PARTIDO`, `CONSULTA_MODELO_O_DATOS`, `PEDIR_DATOS` y `FUERA_DE_ALCANCE`. Señalar que solo `ANALISIS_PARTIDO` entra al bucle **Tool Use (Patrón 1)** acotado a `MAX_TOOL_CALLS = 3` para invocar el pipeline TF-IDF + Naive Bayes entrenado en el primer parcial. |
| **0:30 – 1:20** *(50 s)* | **Demostración en vivo en React** | Abrir la pestaña **Asistente IA** en `http://localhost:5173`. <br>1. Clic en **Caso 1**: mostrar la predicción combinada para *Blooming vs Oriente* y abrir la **Traza de Ejecución** señalando `ruta_seleccionada: ANALISIS_PARTIDO`, `analizar_sentimiento_nlp` y `resultado_modelo_parcial` (`local`, `84.9%`). <br>2. Clic en **Caso 4** (*Fuera de alcance*, `0` herramientas) y **Caso 5** (*Fallo simulado*, mostrando `errores` capturados en vivo sin romper la API y registrados en `logs/agent_traces.jsonl`). |
| **1:20 – 2:00** *(40 s)* | **Preguntas del Docente** | Espacio reservado para explicar en código `backend/app/agent/orchestrator.py` (constante `MAX_TOOL_CALLS`, `try/except` en `ejecutar_herramienta_sentimiento`, timeout HTTP en `GeminiLLMClient`) o `tests/test_agent_cases.py`. |

---

## 5. Declaración de Uso de Herramientas de IA

Durante el desarrollo de esta adaptación se utilizó asistencia de inteligencia artificial (Google Antigravity / Gemini) para estructurar el módulo del agente en FastAPI, la interfaz React de auditoría en vivo y la redacción técnica del informe; todo el código, los guardarrieles, la integración con los modelos del primer parcial y los casos de prueba `pytest` fueron revisados, ejecutados y validados por el autor.
