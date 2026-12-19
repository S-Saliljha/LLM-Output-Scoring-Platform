export default function StatsBar({ stats }) {
  if (!stats) return null;
  return (
    <section className="stats">
      <div className="stat">
        <div className="stat-value">{stats.total_analyses.toLocaleString()}</div>
        <div className="muted small">analyses logged</div>
      </div>
      {Object.entries(stats.scorers).map(([name, s]) => (
        <div className="stat" key={name}>
          <div className="stat-value">{s.mean_score == null ? "–" : s.mean_score.toFixed(3)}</div>
          <div className="muted small">
            mean {name}
            {s.mean_latency_ms != null && ` · ${s.mean_latency_ms} ms`}
            {s.error > 0 && ` · ${s.error} errors`}
          </div>
        </div>
      ))}
    </section>
  );
}
