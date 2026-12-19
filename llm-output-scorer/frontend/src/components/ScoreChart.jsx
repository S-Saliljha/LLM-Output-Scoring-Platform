import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { scorerNames, toChartRows } from "../lib";

const COLORS = ["#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed"];

export default function ScoreChart({ items }) {
  if (items.length === 0) return <p className="muted">No analyses yet. Score some text above.</p>;

  const rows = toChartRows(items);
  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
        <XAxis dataKey="n" label={{ value: "analysis (oldest → newest)", position: "insideBottom", offset: -4 }} height={40} />
        <YAxis domain={[0, 1]} />
        <Tooltip
          labelFormatter={(n) => {
            const row = rows[n - 1];
            return row ? `#${row.id} · ${new Date(row.time).toLocaleString()}` : n;
          }}
          formatter={(v) => (v == null ? "n/a" : Number(v).toFixed(3))}
        />
        <Legend verticalAlign="top" />
        {scorerNames(items).map((name, i) => (
          <Line
            key={name}
            type="monotone"
            dataKey={name}
            stroke={COLORS[i % COLORS.length]}
            strokeWidth={2}
            dot={{ r: 3 }}
            connectNulls={false}
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
