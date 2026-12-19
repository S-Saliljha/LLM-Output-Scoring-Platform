import { formatScore } from "../lib";

export default function ResultCard({ analysis }) {
  return (
    <div>
      <h2>
        Result <span className="muted">#{analysis.id} · {analysis.total_latency_ms} ms</span>
      </h2>
      <ul className="results">
        {Object.entries(analysis.results).map(([name, r]) => (
          <li key={name}>
            <div className="results-head">
              <strong>{name}</strong>
              <span>
                {r.status === "ok" ? (
                  <>
                    {r.label && <span className="pill">{r.label}</span>} {formatScore(r)}
                  </>
                ) : (
                  <span className={`pill pill-${r.status}`}>{r.status}</span>
                )}
              </span>
            </div>
            {r.status === "ok" ? (
              <div className="bar" aria-hidden="true">
                <div className="bar-fill" style={{ width: `${r.score * 100}%` }} />
              </div>
            ) : (
              <p className="muted small">{r.error}</p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
