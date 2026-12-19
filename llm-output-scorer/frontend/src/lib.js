// Pure helpers, kept free of React so they can be unit-tested.

/** Scorer names present in a list of analyses, in first-seen order. */
export function scorerNames(items) {
  const names = [];
  for (const item of items) {
    for (const name of Object.keys(item.results)) {
      if (!names.includes(name)) names.push(name);
    }
  }
  return names;
}

/**
 * Chart rows, oldest first. Only analyses where a scorer returned status "ok" get a
 * value; skipped/errored scorers leave a gap (null) rather than a misleading 0.
 */
export function toChartRows(items) {
  return [...items].reverse().map((item, index) => {
    const row = { n: index + 1, id: item.id, time: item.created_at };
    for (const [name, result] of Object.entries(item.results)) {
      row[name] = result.status === "ok" ? result.score : null;
    }
    return row;
  });
}

export function formatScore(result) {
  if (!result) return "–";
  if (result.status === "skipped") return "skipped";
  if (result.status === "error") return "error";
  return result.score.toFixed(3);
}

export function truncate(text, max = 80) {
  return text.length > max ? text.slice(0, max - 1) + "…" : text;
}

export function formatTime(iso) {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function pageLabel(offset, limit, total) {
  if (total === 0) return "0 of 0";
  return `${offset + 1}–${Math.min(offset + limit, total)} of ${total}`;
}
