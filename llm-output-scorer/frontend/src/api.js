// All requests go to /api/*; nginx (prod) or the Vite dev proxy forwards them to FastAPI.
const BASE = import.meta.env.VITE_API_URL ?? "/api";

async function request(path, options) {
  let response;
  try {
    response = await fetch(`${BASE}${path}`, options);
  } catch {
    throw new Error("Cannot reach the API. Is the backend running?");
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = body.detail.map((d) => d.msg).join("; ");
    } catch {
      /* non-JSON error body: keep the status text */
    }
    throw new Error(response.status === 429 ? `Slow down: ${detail}` : detail);
  }
  return response.json();
}

export const scoreText = (text, reference) =>
  request("/v1/score", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, reference: reference?.trim() ? reference : null }),
  });

export const getHistory = (limit, offset) => request(`/v1/history?limit=${limit}&offset=${offset}`);
export const getStats = () => request("/v1/stats");
