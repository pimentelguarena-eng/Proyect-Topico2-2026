import { getEscudo } from '../data/leagues'

function TeamBadge({ equipo }) {
  const url = getEscudo(equipo)
  if (url) {
    return (
      <img
        src={url}
        alt={equipo}
        className="team-badge"
        onError={(e) => {
          e.target.style.display = 'none'
        }}
      />
    )
  }
  return <div className="team-initials">{equipo.slice(0, 3).toUpperCase()}</div>
}

export default TeamBadge
