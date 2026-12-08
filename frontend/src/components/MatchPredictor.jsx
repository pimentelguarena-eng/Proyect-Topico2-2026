import { useState } from 'react'
import { AUDIO_CHAMPIONS, AUDIO_EQUIPOS, LIGAS } from '../data/leagues'
import { predecirPartido } from '../services/api'
import TeamBadge from './TeamBadge'

function MatchPredictor() {
  const [ligaLocal, setLigaLocal] = useState('Premier League')
  const [ligaVisitante, setLigaVisitante] = useState('Premier League')
  const [equipoLocal, setEquipoLocal] = useState('Arsenal')
  const [equipoVisitante, setEquipoVisitante] = useState('Liverpool')

  const [form, setForm] = useState({
    comentario: 'El equipo local viene en una racha increible y seguro goleamos hoy en casa',
    promedio_goles_local: 2.1,
    promedio_goles_visitante: 0.9,
    racha_puntos_local: 12,
    racha_puntos_visitante: 5,
  })

  const [resultado, setResultado] = useState(null)
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState('')
  const [currentAudio, setCurrentAudio] = useState(null)

  const stopCurrentAudio = () => {
    if (currentAudio) {
      currentAudio.pause()
      currentAudio.currentTime = 0
      setCurrentAudio(null)
    }
  }

  const playAudio = (src) => {
    stopCurrentAudio()
    const audio = new Audio(src)
    audio.volume = 0.7
    audio.play().catch((err) => console.log('Error audio:', err))
    setCurrentAudio(audio)
  }

  const playTeamMusic = (equipo) => {
    const src = AUDIO_EQUIPOS[equipo]
    if (src) playAudio(src)
    else stopCurrentAudio()
  }

  const handleLigaLocal = (e) => {
    const value = e.target.value
    setLigaLocal(value)
    const primerEquipo = LIGAS[value][0]
    setEquipoLocal(primerEquipo)
    stopCurrentAudio()
    if (value === 'Champions League') playAudio(AUDIO_CHAMPIONS)
    else playTeamMusic(primerEquipo)
  }

  const handleLigaVisitante = (e) => {
    const value = e.target.value
    setLigaVisitante(value)
    const primerEquipo = LIGAS[value][0]
    setEquipoVisitante(primerEquipo)
    stopCurrentAudio()
    if (value === 'Champions League') playAudio(AUDIO_CHAMPIONS)
    else playTeamMusic(primerEquipo)
  }

  const handleChange = (e) => {
    const { name, value } = e.target
    setForm((prev) => ({
      ...prev,
      [name]: name.includes('promedio') || name.includes('racha') ? parseFloat(value) || 0 : value,
    }))
  }

  const predecir = async (e) => {
    e.preventDefault()
    setCargando(true)
    setError('')
    setResultado(null)

    try {
      const data = await predecirPartido({
        comentario: form.comentario,
        promedio_goles_local: form.promedio_goles_local,
        promedio_goles_visitante: form.promedio_goles_visitante,
        racha_puntos_local: form.racha_puntos_local,
        racha_puntos_visitante: form.racha_puntos_visitante,
      })
      setResultado(data)
    } catch (err) {
      setError(
        err.message ||
          'No se pudo conectar con el backend. Asegúrate de que la API esté corriendo en http://localhost:8000'
      )
    } finally {
      setCargando(false)
    }
  }

  const getColor = (pred) => {
    if (pred === 'local') return '#10b981'
    if (pred === 'empate') return '#f59e0b'
    return '#ef4444'
  }

  const getLabel = (pred) => {
    if (pred === 'local') return equipoLocal
    if (pred === 'empate') return 'Empate'
    return equipoVisitante
  }

  const prep = resultado?.preprocesamiento_paso_a_paso

  return (
    <>
      <div className="match-card">
        <div className="match-header">
          <h2>Nuevo Análisis de Partido</h2>
          <span className="badge">Híbrido NLP + Stats</span>
        </div>

        <form onSubmit={predecir} className="form">
          <div className="field">
            <label>Comentario / Análisis del partido</label>
            <textarea
              name="comentario"
              value={form.comentario}
              onChange={handleChange}
              rows={3}
              required
            />
          </div>

          <div className="stats-grid">
            <div className="stat-group">
              <div className="team-header">
                <TeamBadge equipo={equipoLocal} />
                <div>
                  <label>Liga Local</label>
                  <select value={ligaLocal} onChange={handleLigaLocal}>
                    {Object.keys(LIGAS).map((liga) => (
                      <option key={liga}>{liga}</option>
                    ))}
                  </select>
                  <label>Equipo Local</label>
                  <select
                    value={equipoLocal}
                    onChange={(e) => {
                      const eq = e.target.value
                      setEquipoLocal(eq)
                      playTeamMusic(eq)
                    }}
                  >
                    {LIGAS[ligaLocal].map((eq) => (
                      <option key={eq}>{eq}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="inputs">
                <div className="field">
                  <label>Prom. Goles</label>
                  <input
                    type="number"
                    step="0.1"
                    name="promedio_goles_local"
                    value={form.promedio_goles_local}
                    onChange={handleChange}
                    required
                  />
                </div>
                <div className="field">
                  <label>Racha Puntos</label>
                  <input
                    type="number"
                    name="racha_puntos_local"
                    value={form.racha_puntos_local}
                    onChange={handleChange}
                    required
                  />
                </div>
              </div>
            </div>

            <div className="vs">VS</div>

            <div className="stat-group">
              <div className="team-header">
                <TeamBadge equipo={equipoVisitante} />
                <div>
                  <label>Liga Visitante</label>
                  <select value={ligaVisitante} onChange={handleLigaVisitante}>
                    {Object.keys(LIGAS).map((liga) => (
                      <option key={liga}>{liga}</option>
                    ))}
                  </select>
                  <label>Equipo Visitante</label>
                  <select
                    value={equipoVisitante}
                    onChange={(e) => {
                      const eq = e.target.value
                      setEquipoVisitante(eq)
                      playTeamMusic(eq)
                    }}
                  >
                    {LIGAS[ligaVisitante].map((eq) => (
                      <option key={eq}>{eq}</option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="inputs">
                <div className="field">
                  <label>Prom. Goles</label>
                  <input
                    type="number"
                    step="0.1"
                    name="promedio_goles_visitante"
                    value={form.promedio_goles_visitante}
                    onChange={handleChange}
                    required
                  />
                </div>
                <div className="field">
                  <label>Racha Puntos</label>
                  <input
                    type="number"
                    name="racha_puntos_visitante"
                    value={form.racha_puntos_visitante}
                    onChange={handleChange}
                    required
                  />
                </div>
              </div>
            </div>
          </div>

          <button type="submit" className="predict-btn" disabled={cargando}>
            {cargando ? 'Analizando...' : 'Obtener Predicción'}
          </button>
        </form>
      </div>

      {error && <div className="error-card">{error}</div>}

      {resultado && (
        <div className="result-card">
          <div className="result-header">
            <div className="result-teams">
              <TeamBadge equipo={equipoLocal} />
              <h2>
                {equipoLocal} vs {equipoVisitante}
              </h2>
              <TeamBadge equipo={equipoVisitante} />
            </div>
            <p className="ligas-info">
              {ligaLocal} · {ligaVisitante}
            </p>
          </div>

          <div
            className="prediction-box"
            style={{ borderColor: getColor(resultado.prediccion_final) }}
          >
            <div className="prediction-label">Predicción Final</div>
            <div
              className="prediction-value"
              style={{ color: getColor(resultado.prediccion_final) }}
            >
              {getLabel(resultado.prediccion_final)}
            </div>
          </div>

          <div className="probs-section">
            <h3>Probabilidades</h3>
            {Object.entries(resultado.probabilidades_combinadas).map(([clase, prob]) => (
              <div key={clase} className="prob-row">
                <span className="prob-name">{getLabel(clase)}</span>
                <div className="prob-bar">
                  <div
                    className="prob-fill"
                    style={{ width: `${prob * 100}%`, background: getColor(clase) }}
                  />
                </div>
                <span className="prob-percent">{(prob * 100).toFixed(1)}%</span>
              </div>
            ))}
          </div>

          <div className="breakdown">
            <h3>Desglose de Modelos</h3>
            <div className="breakdown-grid">
              <div className="model-card">
                <h4>NLP (Comentarios)</h4>
                {Object.entries(resultado.desglose_modelos.probabilidades_nlp_comentarios).map(
                  ([k, v]) => (
                    <div key={k} className="model-line">
                      <span>{getLabel(k)}</span>
                      <strong>{(v * 100).toFixed(1)}%</strong>
                    </div>
                  )
                )}
              </div>
              <div className="model-card">
                <h4>Estadísticas</h4>
                {Object.entries(
                  resultado.desglose_modelos.probabilidades_estadisticas_goles_racha
                ).map(([k, v]) => (
                  <div key={k} className="model-line">
                    <span>{getLabel(k)}</span>
                    <strong>{(v * 100).toFixed(1)}%</strong>
                  </div>
                ))}
              </div>
            </div>
            <p className="weights">
              Peso Estadísticas: {resultado.desglose_modelos.pesos_aplicados.peso_stats * 100}% ·
              Peso NLP: {resultado.desglose_modelos.pesos_aplicados.peso_nlp * 100}%
            </p>
          </div>

          {prep && (
            <div className="preprocess-section">
              <h3>Preprocesamiento NLP (paso a paso)</h3>
              <div className="preprocess-grid">
                {(prep.normalizado || prep.texto_normalizado) && (
                  <div className="preprocess-item">
                    <h4>Texto normalizado</h4>
                    <p>{prep.normalizado || prep.texto_normalizado}</p>
                  </div>
                )}
                {prep.tokens && (
                  <div className="preprocess-item">
                    <h4>Tokens</h4>
                    <p>{Array.isArray(prep.tokens) ? prep.tokens.join(' ') : prep.tokens}</p>
                  </div>
                )}
                {(prep.stopwords_eliminadas || prep.stop_words_eliminadas) && (
                  <div className="preprocess-item">
                    <h4>Stop words eliminadas</h4>
                    <p>
                      {Array.isArray(prep.stopwords_eliminadas || prep.stop_words_eliminadas)
                        ? (prep.stopwords_eliminadas || prep.stop_words_eliminadas).join(' ')
                        : prep.stopwords_eliminadas || prep.stop_words_eliminadas}
                    </p>
                  </div>
                )}
                {(prep.terminos_reducidos || prep.stemming_o_lemas) && (
                  <div className="preprocess-item">
                    <h4>Stemming / Lemas</h4>
                    <p>
                      {Array.isArray(prep.terminos_reducidos || prep.stemming_o_lemas)
                        ? (prep.terminos_reducidos || prep.stemming_o_lemas).join(' ')
                        : prep.terminos_reducidos || prep.stemming_o_lemas}
                    </p>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </>
  )
}

export default MatchPredictor
