import { useState } from 'react'
import './styles/App.css'
import AsistenteIA from './components/AsistenteIA'
import Header from './components/Header'
import MatchPredictor from './components/MatchPredictor'

function App() {
  const [vistaActiva, setVistaActiva] = useState('predictor')

  return (
    <div className="app">
      <Header vistaActiva={vistaActiva} onCambiarVista={setVistaActiva} />
      <main className="container">
        {vistaActiva === 'asistente' ? <AsistenteIA /> : <MatchPredictor />}
      </main>
    </div>
  )
}

export default App
