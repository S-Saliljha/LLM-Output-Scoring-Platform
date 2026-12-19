import { describe, expect, it } from "vitest";
import { formatScore, pageLabel, scorerNames, toChartRows, truncate } from "./lib";

const ok = (score) => ({ status: "ok", score });
const items = [
  // API returns newest first
  { id: 2, created_at: "2026-01-02T00:00:00Z", results: { tox: ok(0.9), ref: { status: "skipped", score: null } } },
  { id: 1, created_at: "2026-01-01T00:00:00Z", results: { tox: ok(0.1), ref: ok(0.8) } },
];

describe("toChartRows", () => {
  it("orders oldest first so the chart reads left to right in time", () => {
    expect(toChartRows(items).map((r) => r.id)).toEqual([1, 2]);
  });
  it("leaves a gap, not a zero, for skipped scorers", () => {
    const rows = toChartRows(items);
    expect(rows[0].ref).toBe(0.8);
    expect(rows[1].ref).toBeNull();
  });
  it("does not mutate its input", () => {
    toChartRows(items);
    expect(items[0].id).toBe(2);
  });
});

describe("scorerNames", () => {
  it("collects unique names in first-seen order", () => {
    expect(scorerNames(items)).toEqual(["tox", "ref"]);
  });
});

describe("formatScore", () => {
  it("formats ok scores to 3 decimals and labels non-ok states", () => {
    expect(formatScore(ok(0.81234))).toBe("0.812");
    expect(formatScore({ status: "skipped" })).toBe("skipped");
    expect(formatScore({ status: "error" })).toBe("error");
    expect(formatScore(undefined)).toBe("–");
  });
});

describe("truncate / pageLabel", () => {
  it("truncates long text only", () => {
    expect(truncate("short", 10)).toBe("short");
    expect(truncate("x".repeat(20), 10)).toHaveLength(10);
  });
  it("describes pages", () => {
    expect(pageLabel(0, 10, 25)).toBe("1–10 of 25");
    expect(pageLabel(20, 10, 25)).toBe("21–25 of 25");
    expect(pageLabel(0, 10, 0)).toBe("0 of 0");
  });
});
