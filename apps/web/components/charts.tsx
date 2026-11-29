"use client";

import { type ReactNode, type Ref, useEffect, useId, useRef, useState } from "react";

// Small SVG charts for the results page, each picked for one job:
// - TimeLines: how one or two values moved over time (with optional reference lines).
// - IntervalPlot: the change per metric and its likely range, around "no change".
// - StackedArea: how visitors built up, per version (is the split even?).
// - Sparkline: a test's chance over time, at a glance in the list.
// Series colours: current = --s1, new = --s2 (validated pair, see test-cards). Identity is never
// colour alone: lines are labelled at their ends, hover shows a tooltip, and every chart has a
// text alternative plus the "Show data" table on the page.

export type Series = { name: string; tone: "s1" | "s2" | "ink"; values: (number | null)[] };
type ReferenceLine = { at: number; label: string };

const L = 44, T = 14, B = 26;

function scale(min: number, max: number, from: number, to: number) {
  return (v: number) => from + ((v - min) / (max - min || 1)) * (to - from);
}

function shortTime(at: string) {
  const d = new Date(at);
  return Number.isNaN(d.getTime()) ? at : d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}

function useChartWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(240, Math.floor(entry.contentRect.width))));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return { ref, width };
}

function ChartPlot({ children, plotRef, wide = false }: { children: ReactNode; plotRef?: Ref<HTMLDivElement>; wide?: boolean }) {
  return (
    <>
      <div className={wide ? "chart-scroll chart-wide" : "chart-scroll"} role={wide ? "region" : undefined}
        aria-label={wide ? "Chart plot" : undefined} tabIndex={wide ? 0 : undefined}>
        <div className="chart-wrap" ref={plotRef}>{children}</div>
      </div>
      {wide && <p className="chart-scroll-hint muted small no-print">Scroll the chart sideways to see all labels.</p>}
    </>
  );
}

/** One or two lines over the snapshots' times. `fmt` formats values for axis, labels and tooltip. */
export function TimeLines({ times, series, fmt, min, max, refs = [], height = 220, label }: {
  times: string[]; series: Series[]; fmt: (v: number) => string; min?: number; max?: number; refs?: ReferenceLine[]; height?: number; label: string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const { ref, width: W } = useChartWidth();
  const compact = W < 480;
  const R = compact ? 10 : 128;
  const H = height;
  const vals = series.flatMap((s) => s.values.filter((v): v is number => v != null));
  const lo = min ?? Math.min(0, ...vals);
  const hi = max ?? Math.max(...vals, lo + 1e-6) * 1.12;
  const x = scale(0, Math.max(1, times.length - 1), L, W - R);
  const y = scale(lo, hi, H - B, T);
  const path = (vs: (number | null)[]) =>
    vs.map((v, i) => (v == null ? "" : `${i === 0 || vs[i - 1] == null ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`)).join("");
  const ticks = [lo, (lo + hi) / 2, hi];
  // end labels: nudge apart when two lines finish close together
  const ends = series.map((s) => ({ s, v: [...s.values].reverse().find((v) => v != null) ?? null }));
  const yEnd = ends.map((e) => (e.v == null ? null : y(e.v)));
  if (yEnd.length === 2 && yEnd[0] != null && yEnd[1] != null && Math.abs(yEnd[0] - yEnd[1]) < 15) {
    const mid = (yEnd[0] + yEnd[1]) / 2, up = yEnd[0] < yEnd[1] ? 0 : 1;
    yEnd[up] = mid - 8;
    yEnd[1 - up] = mid + 8;
  }

  return (
    <ChartPlot plotRef={ref}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} onMouseLeave={() => setHover(null)}
        onMouseMove={(e) => {
          const box = e.currentTarget.getBoundingClientRect();
          const px = ((e.clientX - box.left) / box.width) * W;
          let best = 0;
          times.forEach((_, i) => { if (Math.abs(x(i) - px) < Math.abs(x(best) - px)) best = i; });
          setHover(best);
        }}>
        {ticks.map((t, i) => (
          <g key={i}>
            <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="grid" />
            <text x={L - 8} y={y(t) + 4} className="axis" textAnchor="end">{fmt(t)}</text>
          </g>
        ))}
        {refs.map((r) => r.at >= lo && r.at <= hi && (
          <g key={r.label}>
            <line x1={L} x2={W - R} y1={y(r.at)} y2={y(r.at)} className="ref" />
            {/* inside the plot, above its line, so it never collides with the lines' end labels */}
            <text x={L + 6} y={y(r.at) + (r.at > (lo + hi) / 2 ? 14 : -6)} className="ref-label">{r.label}</text>
          </g>
        ))}
        <text x={L} y={H - 6} className="axis">{shortTime(times[0])}</text>
        {times.length > 1 && <text x={W - R} y={H - 6} className="axis" textAnchor="end">{shortTime(times[times.length - 1])}</text>}
        {series.map((s) => <path key={s.name} d={path(s.values)} className={`line ${s.tone}`} />)}
        {series.map((s) => s.values.map((v, i) => v != null && (times.length < 8 || i === s.values.length - 1) && (
          <circle key={`${s.name}${i}`} cx={x(i)} cy={y(v)} r={3.5} className={`dot ${s.tone}`} />
        )))}
        {!compact && ends.map((e, i) => e.v != null && (
          <text key={e.s.name} x={W - R + 8} y={(yEnd[i] ?? 0) + 4} className="end-label">{e.s.name} {fmt(e.v)}</text>
        ))}
        {hover != null && <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} className="crosshair" />}
      </svg>
      {hover != null && (
        <div className="chart-tip" style={{ left: `clamp(5.5rem, ${(x(hover) / W) * 100}%, calc(100% - 5.5rem))` }} aria-hidden="true">
          <strong>{shortTime(times[hover])}</strong>
          {series.map((s) => (
            <span key={s.name}><span className={`swatch ${s.tone}`} />{s.name} {s.values[hover] == null ? "—" : fmt(s.values[hover]!)}</span>
          ))}
        </div>
      )}
      {compact && (
        <ul className="chart-legend">
          {ends.map(({ s, v }) => v != null && <li key={s.name}><span className={`swatch ${s.tone}`} />{s.name} <strong>{fmt(v)}</strong></li>)}
        </ul>
      )}
    </ChartPlot>
  );
}

export type Interval = { name: string; lift: number | null; low: number | null; high: number | null; verdict: "good" | "bad" | "neutral"; note: string };

/** The change per metric with its likely range, around "no change" (0). */
export function IntervalPlot({ rows, label }: { rows: Interval[]; label: string }) {
  const known = rows.filter((r) => r.lift != null);
  // The axis fits the data, but one very wide range mustn't squash the rest: past ~2x the biggest change
  // a range is cut at the edge and marked with an arrow.
  const reach = Math.max(0.1, ...known.flatMap((r) => [Math.abs(r.low ?? r.lift!), Math.abs(r.high ?? r.lift!)]));
  const biggest = Math.max(0.1, ...known.map((r) => Math.abs(r.lift!)));
  const span = Math.min(reach, Math.max(0.5, biggest * 2)) * 1.1;
  const clip = (v: number) => Math.max(-span, Math.min(span, v));
  const RW = 640, left = 170, right = 150, rowH = 38, H = rows.length * rowH + 30;
  const x = scale(-span, span, left, RW - right);
  const pctOf = (v: number) => `${v >= 0 ? "+" : "−"}${Math.abs(v * 100).toFixed(0)}%`;
  return (
    <ChartPlot wide>
      <svg viewBox={`0 0 ${RW} ${H}`} role="img" aria-label={label}>
        <line x1={x(0)} x2={x(0)} y1={6} y2={H - 22} className="zero" />
        <text x={x(0)} y={H - 6} className="axis" textAnchor="middle">no change</text>
        <text x={x(-span)} y={H - 6} className="axis">{pctOf(-span)}</text>
        <text x={x(span)} y={H - 6} className="axis" textAnchor="end">{pctOf(span)}</text>
        {rows.map((r, i) => {
          const cy = 6 + i * rowH + rowH / 2;
          return (
            <g key={r.name} className={`interval ${r.verdict}`}>
              <text x={0} y={cy + 4} className="row-label">{r.name}</text>
              {r.lift == null ? (
                <text x={x(0)} y={cy + 4} className="axis" textAnchor="middle">still counting</text>
              ) : (
                <>
                  {r.low != null && r.high != null && <line x1={x(clip(r.low))} x2={x(clip(r.high))} y1={cy} y2={cy} className="range" />}
                  {r.low != null && r.low < -span && <path d={`M${x(-span) + 6},${cy - 5}L${x(-span)},${cy}L${x(-span) + 6},${cy + 5}`} className="cut" />}
                  {r.high != null && r.high > span && <path d={`M${x(span) - 6},${cy - 5}L${x(span)},${cy}L${x(span) - 6},${cy + 5}`} className="cut" />}
                  <circle cx={x(clip(r.lift))} cy={cy} r={5} className="point" />
                  <text x={RW - right + 12} y={cy + 4} className="end-label">{pctOf(r.lift)}, {r.note}</text>
                </>
              )}
            </g>
          );
        })}
      </svg>
    </ChartPlot>
  );
}

/** Visitors per version, built up over time (stacked), so an uneven split shows at a glance. */
export function StackedArea({ times, now, next, label }: { times: string[]; now: number[]; next: number[]; label: string }) {
  const { ref, width: W } = useChartWidth();
  const compact = W < 480;
  const R = compact ? 10 : 128;
  const H = 160;
  const tot = now.map((v, i) => v + (next[i] ?? 0));
  const hi = Math.max(1, ...tot) * 1.1;
  const x = scale(0, Math.max(1, times.length - 1), L, W - R);
  const y = scale(0, hi, H - B, T);
  const area = (top: number[], bottom: number[]) =>
    `M${top.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("L")}L${bottom.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).reverse().join("L")}Z`;
  const zero = now.map(() => 0);
  const last = times.length - 1;
  const share = tot[last] ? Math.round((now[last] / tot[last]) * 100) : 50;
  return (
    <ChartPlot plotRef={ref}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
        <line x1={L} x2={W - R} y1={y(0)} y2={y(0)} className="grid" />
        <text x={L - 8} y={y(hi / 1.1) + 4} className="axis" textAnchor="end">{Math.round(hi / 1.1).toLocaleString()}</text>
        <path d={area(now, zero)} className="area s1" />
        <path d={area(tot, now)} className="area s2" />
        {!compact && <text x={W - R + 8} y={y(now[last] / 2) + 4} className="end-label">Current {share}%</text>}
        {!compact && <text x={W - R + 8} y={y(now[last] + (next[last] ?? 0) / 2) + 4} className="end-label">New {100 - share}%</text>}
        <text x={L} y={H - 6} className="axis">{shortTime(times[0])}</text>
        {times.length > 1 && <text x={W - R} y={H - 6} className="axis" textAnchor="end">{shortTime(times[last])}</text>}
      </svg>
      {compact && (
        <ul className="chart-legend">
          <li><span className="swatch s1" />Current <strong>{share}%</strong></li>
          <li><span className="swatch s2" />New <strong>{100 - share}%</strong></li>
        </ul>
      )}
    </ChartPlot>
  );
}

/** A tiny line of a test's chance over time (0–100%), with the 95% line. */
export function Sparkline({ values, label }: { values: (number | null)[]; label: string }) {
  const id = useId();
  const SW = 120, SH = 32;
  const pts = values.map((v, i) => (v == null ? null : [values.length < 2 ? SW / 2 : (i / (values.length - 1)) * (SW - 4) + 2, SH - 3 - v * (SH - 6)] as const));
  const d = pts.map((p, i) => (p ? `${i === 0 || !pts[i - 1] ? "M" : "L"}${p[0].toFixed(1)},${p[1].toFixed(1)}` : "")).join("");
  const last = [...pts].reverse().find(Boolean);
  return (
    <svg viewBox={`0 0 ${SW} ${SH}`} className="sparkline" role="img" aria-labelledby={id}>
      <title id={id}>{label}</title>
      <line x1={0} x2={SW} y1={SH - 3 - 0.95 * (SH - 6)} y2={SH - 3 - 0.95 * (SH - 6)} className="ref" />
      <path d={d} className="line s2" />
      {last && <circle cx={last[0]} cy={last[1]} r={2.5} className="dot s2" />}
    </svg>
  );
}
