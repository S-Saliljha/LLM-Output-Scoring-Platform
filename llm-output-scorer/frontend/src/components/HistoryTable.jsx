import { formatScore, formatTime, pageLabel, scorerNames, truncate } from "../lib";

export default function HistoryTable({ page, onPage }) {
  const { items, total, limit, offset } = page;
  if (total === 0) return <p className="muted">Nothing logged yet.</p>;

  const names = scorerNames(items);
  return (
    <>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Time</th>
              <th>Text</th>
              {names.map((n) => (
                <th key={n}>{n}</th>
              ))}
              <th>ms</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td>{item.id}</td>
                <td className="nowrap">{formatTime(item.created_at)}</td>
                <td title={item.text}>{truncate(item.text)}</td>
                {names.map((n) => {
                  const r = item.results[n];
                  return (
                    <td key={n} className={r && r.status !== "ok" ? "muted" : ""} title={r?.error ?? r?.label ?? ""}>
                      {formatScore(r)}
                    </td>
                  );
                })}
                <td>{item.total_latency_ms}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row pager">
        <button disabled={offset === 0} onClick={() => onPage(Math.max(0, offset - limit))}>
          ← Newer
        </button>
        <span className="muted">{pageLabel(offset, limit, total)}</span>
        <button disabled={offset + limit >= total} onClick={() => onPage(offset + limit)}>
          Older →
        </button>
      </div>
    </>
  );
}
