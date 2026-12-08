function extraerMensajeError(data, fallbackMsg) {
  if (Array.isArray(data?.detail)) {
    return data.detail.map((item) => item.msg).join(' · ')
  }
  return data?.detail || fallbackMsg
}

export async function predecirPartido(payload) {
  const res = await fetch('/api/predict', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const data = await res.json()
  if (!res.ok) {
    throw new Error(extraerMensajeError(data, 'Error al calcular la predicción del partido'))
  }
  return data
}

export async function consultarAgente(mensaje, simularFallo = false) {
  const res = await fetch('/api/v1/agent/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      mensaje,
      simular_fallo: simularFallo,
    }),
  })
  const data = await res.json()
  if (!res.ok) {
    throw new Error(extraerMensajeError(data, 'Error al procesar la consulta del agente'))
  }
  return data
}
