function Header({ vistaActiva, onCambiarVista }) {
  return (
    <header className="header">
      <div className="header-inner">
        <div className="logo">
          <span className="logo-icon">⚽</span>
          <div>
            <h1>Futbolómetro</h1>
            <p>Predicción inteligente de partidos</p>
          </div>
        </div>
        <nav className="nav-tabs" aria-label="Vistas de Futbolómetro">
          <button
            type="button"
            className={`nav-tab ${vistaActiva === 'predictor' ? 'active' : ''}`}
            onClick={() => onCambiarVista('predictor')}
          >
            Predictor Clásico
          </button>
          <button
            type="button"
            className={`nav-tab ${vistaActiva === 'asistente' ? 'active' : ''}`}
            onClick={() => onCambiarVista('asistente')}
          >
            Asistente IA
          </button>
        </nav>
      </div>
    </header>
  )
}

export default Header
