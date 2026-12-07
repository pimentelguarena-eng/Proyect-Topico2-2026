import { useState } from 'react'

const CASOS_RAPIDOS = [
  {
    id: 1,
    titulo: 'Caso 1: Análisis partido (1er parcial)',
    mensaje:
      "Evalúa el ambiente para el partido Blooming vs Oriente con este comentario: 'El equipo está motivado y jugando excelente'",
    simularFallo: false,
  },
  {
    id: 2,
    titulo: 'Caso 2: Métricas del modelo',
    mensaje: '¿Qué métricas de precisión tiene el modelo de clasificación de Futbolómetro?',
    simularFallo: false,
  },
  {
    id: 3,
    titulo: 'Caso 3: Solicitud incompleta',
    mensaje: 'Analiza el partido de este domingo',
    simularFallo: false,
  },
  {
    id: 4,
    titulo: 'Caso 4: Fuera de alcance',
    mensaje: 'Genera una rutina de ejercicios para bajar de peso',
    simularFallo: false,
  },
  {
    id: 5,
    titulo: 'Caso 5: Fallo simulado modelo',
    mensaje:
      "Evalúa el ambiente para el partido Blooming vs Oriente con este comentario: 'El equipo está motivado y jugando excelente'",
    simularFallo: true,
  },
]

const RUTA_COLORES = {
  ANALISIS_PARTIDO: '#10b981',
  CONSULTA_MODELO_O_DATOS: '#3b82f6',
  PEDIR_DATOS: '#f59e0b',
  FUERA_DE_ALCANCE: '#ef4444',
}

function AsistenteIA() {
  const [mensaje, setMensaje] = useState(CASOS_RAPIDOS[0].mensaje)
  const [simularFallo, setSimularFallo] = useState(false)
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')
  const [respuestaData, setRespuestaData] = useState(null)
  const [trazaAbierta, setTrazaAbierta] = useState(true)

  const enviarConsulta = async (textoConsulta, flagFallo) => {
    setCargando(true)
    setError('')
    setRespuestaData(null)

    try {
      const res = await fetch('/api/v1/agent/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mensaje: textoConsulta,
          simular_fallo: flagFallo,
        }),
      })

      const data = await res.json()
      if (!res.ok) {
        const detalle = Array.isArray(data?.detail)
          ? data.detail.map((d) => d.msg).join(' · ')
          : data?.detail || 'Error al procesar la consulta del agente'
        throw new Error(detalle)
      }

      setRespuestaData(data)
      setTrazaAbierta(true)
    } catch (err) {
      setError(
        err.message ||
          'No se pudo conectar con el endpoint /api/v1/agent/chat. Verifica que el backend esté activo.'
      )
    } finally {
      setCargando(false)
    }
  }

  const handleSubmit = (e) => {
    e.preventDefault()
    enviarConsulta(mensaje, simularFallo)
  }

  const ejecutarCasoRapido = (caso) => {
    setMensaje(caso.mensaje)
    setSimularFallo(caso.simularFallo)
    enviarConsulta(caso.mensaje, caso.simularFallo)
  }

  const trace = respuestaData?.trace
  const rutaColor = RUTA_COLORES[trace?.ruta_seleccionada] || '#60a5fa'

  return (
    <div className="agent-wrapper">
      <div className="match-card">
        <div className="match-header">
          <div>
            <h2>Asistente IA de Futbolómetro</h2>
            <p className="agent-subtitle">
              Arquitectura combinada: Patrón 7 (Router + Especialistas) y Patrón 1 (Tool Use)
            </p>
          </div>
          <span className="badge">Router + Tool Use</span>
        </div>

        <div className="quick-tests">
          <span className="quick-tests-label">Pruebas rápidas de defensa (5 casos):</span>
          <div className="quick-tests-grid">
            {CASOS_RAPIDOS.map((caso) => (
              <button
                key={caso.id}
                type="button"
                className={`quick-btn ${caso.simularFallo ? 'quick-btn-danger' : ''}`}
                disabled={cargando}
                onClick={() => ejecutarCasoRapido(caso)}
              >
                {caso.titulo}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="form">
          <div className="field">
            <div className="field-label-row">
              <label htmlFor="agent-mensaje">Consulta para el agente</label>
              <span className="char-counter">{mensaje.length} / 500</span>
            </div>
            <textarea
              id="agent-mensaje"
              value={mensaje}
              onChange={(e) => setMensaje(e.target.value)}
              rows={3}
              minLength={5}
              maxLength={500}
              placeholder="Ej: Evalúa el ambiente para el partido Blooming vs Oriente con este comentario: 'El equipo está motivado'"
              required
            />
          </div>

          <label className="simulate-toggle">
            <input
              type="checkbox"
              checked={simularFallo}
              onChange={(e) => setSimularFallo(e.target.checked)}
            />
            <span>Simular fallo controlado del modelo del primer parcial (Caso 5)</span>
          </label>

          <button type="submit" className="predict-btn" disabled={cargando}>
            {cargando ? 'Consultando agente...' : 'Enviar consulta al Asistente IA'}
          </button>
        </form>
      </div>

      {error && <div className="error-card">{error}</div>}

      {respuestaData && trace && (
        <div className="result-card">
          <div className="agent-result-header">
            <span className="route-pill" style={{ borderColor: rutaColor, color: rutaColor }}>
              Ruta: {trace.ruta_seleccionada}
            </span>
            <span className="agent-meta">
              LLM: {trace.llm_usado} · Herramientas: {trace.tool_calls_count}/{trace.max_tool_calls}{' '}
              · {trace.latencia_ms} ms
            </span>
          </div>

          <div className="agent-answer-box">
            <h3>Respuesta del Agente</h3>
            <p className="agent-answer-text">{respuestaData.respuesta}</p>
          </div>

          <div className="trace-container">
            <button
              type="button"
              className="trace-toggle-btn"
              onClick={() => setTrazaAbierta((prev) => !prev)}
            >
              <span>Traza de Ejecución (Auditoría en vivo)</span>
              <span>{trazaAbierta ? 'Ocultar ▲' : 'Mostrar ▼'}</span>
            </button>

            {trazaAbierta && (
              <div className="trace-body">
                <div className="trace-grid">
                  <div className="trace-item">
                    <h4>ruta_seleccionada</h4>
                    <p>
                      <strong>{trace.ruta_seleccionada}</strong>
                    </p>
                    <small className="trace-muted">{trace.motivo_ruta}</small>
                  </div>

                  <div className="trace-item">
                    <h4>errores</h4>
                    {trace.errores && trace.errores.length > 0 ? (
                      <ul className="trace-error-list">
                        {trace.errores.map((errMsg, idx) => (
                          <li key={idx}>{errMsg}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="trace-ok">Sin errores ([])</p>
                    )}
                  </div>
                </div>

                <div className="trace-item trace-block">
                  <h4>herramientas_ejecutadas ({trace.herramientas_ejecutadas?.length || 0})</h4>
                  {trace.herramientas_ejecutadas && trace.herramientas_ejecutadas.length > 0 ? (
                    <pre className="trace-pre">
                      {JSON.stringify(trace.herramientas_ejecutadas, null, 2)}
                    </pre>
                  ) : (
                    <p className="trace-muted">
                      Ninguna herramienta ejecutada ([]) — flujo detenido por Router / guardarriel.
                    </p>
                  )}
                </div>

                <div className="trace-item trace-block">
                  <h4>resultado_modelo_parcial</h4>
                  {trace.resultado_modelo_parcial ? (
                    <pre className="trace-pre">
                      {JSON.stringify(trace.resultado_modelo_parcial, null, 2)}
                    </pre>
                  ) : (
                    <p className="trace-muted">
                      null (No se invocó el clasificador NLP del primer parcial o no estuvo disponible)
                    </p>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}

export default AsistenteIA
