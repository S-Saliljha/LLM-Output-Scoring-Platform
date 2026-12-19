import { useCallback, useEffect, useState } from "react";
import { getHistory, getStats, scoreText } from "./api";
import ScoreForm from "./components/ScoreForm.jsx";
import ResultCard from "./components/ResultCard.jsx";
import ScoreChart from "./components/ScoreChart.jsx";
import HistoryTable from "./components/HistoryTable.jsx";
import StatsBar from "./components/StatsBar.jsx";

const PAGE_SIZE = 10;
const CHART_POINTS = 50;

export default function App() {
  const [latest, setLatest] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [chartItems, setChartItems] = useState([]);
  const [page, setPage] = useState({ items: [], total: 0, limit: PAGE_SIZE, offset: 0 });
  const [stats, setStats] = useState(null);

  const refresh = useCallback(async (offset = 0) => {
    try {
      const [chart, table, summary] = await Promise.all([
        getHistory(CHART_POINTS, 0),
        getHistory(PAGE_SIZE, offset),
        getStats(),
      ]);
      setChartItems(chart.items);
      setPage(table);
      setStats(summary);
      setError(null);
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    refresh(0);
  }, [refresh]);

  async function handleSubmit(text, reference) {
    setSubmitting(true);
    setError(null);
    try {
      setLatest(await scoreText(text, reference));
      await refresh(0);
    } catch (e) {
      setError(e.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="container">
      <header>
        <h1>LLM Output Scorer</h1>
        <p className="muted">
          Paste text (e.g. a model's answer). Every enabled model scores it; each analysis is logged.
        </p>
      </header>

      {error && (
        <div className="banner" role="alert">
          {error}
        </div>
      )}

      <section className="card">
        <ScoreForm onSubmit={handleSubmit} submitting={submitting} />
      </section>

      {latest && (
        <section className="card">
          <ResultCard analysis={latest} />
        </section>
      )}

      <StatsBar stats={stats} />

      <section className="card">
        <h2>Scores over time</h2>
        <ScoreChart items={chartItems} />
      </section>

      <section className="card">
        <h2>History</h2>
        <HistoryTable page={page} onPage={refresh} />
      </section>
    </main>
  );
}
