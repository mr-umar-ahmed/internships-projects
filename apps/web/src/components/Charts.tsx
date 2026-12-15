"use client";

import React from "react";

export interface ShapBarItem {
  feature: string;
  value: number;
  attribution: number;
}

export function ShapForceChart({ items }: { items: ShapBarItem[] }) {
  const maxAbs = Math.max(0.05, ...items.map((d) => Math.abs(d.attribution)));
  return (
    <div className="space-y-2.5" role="region" aria-label="SHAP Feature Attribution Chart">
      {items.map((item) => {
        const pct = Math.min(100, Math.round((Math.abs(item.attribution) / maxAbs) * 100));
        const positive = item.attribution >= 0;
        return (
          <div key={item.feature} className="space-y-1 text-xs">
            <div className="flex items-center justify-between font-medium">
              <span className="font-mono text-[11px] text-slate-700 dark:text-slate-300">
                {item.feature}{" "}
                <span className="text-slate-500 dark:text-slate-400">({item.value})</span>
              </span>
              <span
                className={
                  positive
                    ? "font-mono font-semibold text-rose-600 dark:text-rose-400"
                    : "font-mono font-semibold text-emerald-600 dark:text-emerald-400"
                }
              >
                {positive ? "+" : ""}
                {item.attribution.toFixed(3)}
              </span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200/80 dark:bg-slate-800/80">
              <div
                className={
                  positive
                    ? "h-full rounded-full bg-gradient-to-r from-rose-500 to-orange-400 transition-all duration-300"
                    : "h-full rounded-full bg-gradient-to-r from-emerald-500 to-teal-400 transition-all duration-300"
                }
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export interface ElasticityPoint {
  price: number;
  expectedDemand: number;
  expectedProfit: number;
}

export function ElasticityChart({
  points,
  activePrice,
}: {
  points: ElasticityPoint[];
  activePrice?: number;
}) {
  const width = 460;
  const height = 180;
  const pad = 28;
  const maxProfit = Math.max(1, ...points.map((p) => p.expectedProfit));
  const minPrice = Math.min(...points.map((p) => p.price));
  const maxPrice = Math.max(minPrice + 1, ...points.map((p) => p.price));

  const coords = points.map((pt) => {
    const x = pad + ((pt.price - minPrice) / (maxPrice - minPrice)) * (width - pad * 2);
    const y = height - pad - (pt.expectedProfit / maxProfit) * (height - pad * 2);
    return { x, y, pt };
  });

  const polyline = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
  const areaPath =
    coords.length > 0
      ? `M ${coords[0].x.toFixed(1)},${height - pad} L ${coords
          .map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`)
          .join(" L ")} L ${coords[coords.length - 1].x.toFixed(1)},${height - pad} Z`
      : "";

  const activePt =
    activePrice !== undefined
      ? coords.reduce((best, curr) =>
          Math.abs(curr.pt.price - activePrice) < Math.abs(best.pt.price - activePrice)
            ? curr
            : best
        )
      : undefined;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="w-full rounded-xl border border-slate-200/80 bg-slate-50/70 dark:border-slate-800/80 dark:bg-slate-950/70"
      role="img"
      aria-label="Price Elasticity and Expected Profit Curve"
    >
      <defs>
        <linearGradient id="elasticityFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--accent-primary)" stopOpacity="0.28" />
          <stop offset="100%" stopColor="var(--accent-primary)" stopOpacity="0.02" />
        </linearGradient>
      </defs>

      {[0.25, 0.5, 0.75].map((ratio) => {
        const yLine = pad + (1 - ratio) * (height - pad * 2);
        return (
          <line
            key={ratio}
            x1={pad}
            x2={width - pad}
            y1={yLine}
            y2={yLine}
            stroke="currentColor"
            strokeOpacity="0.08"
            strokeDasharray="4 4"
          />
        );
      })}

      {areaPath && <path d={areaPath} fill="url(#elasticityFill)" />}
      <polyline
        fill="none"
        stroke="var(--accent-primary)"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={polyline}
      />

      {coords.map((c) => (
        <g key={c.pt.price}>
          <circle cx={c.x} cy={c.y} r="3.5" fill="var(--accent-primary)" />
          <text
            x={c.x}
            y={height - 8}
            textAnchor="middle"
            fontSize="9"
            fill="currentColor"
            fillOpacity="0.7"
          >
            ₹{Math.round(c.pt.price)}
          </text>
        </g>
      ))}

      {activePt && (
        <g>
          <line
            x1={activePt.x}
            x2={activePt.x}
            y1={pad}
            y2={height - pad}
            stroke="var(--accent-primary)"
            strokeOpacity="0.35"
            strokeDasharray="3 3"
          />
          <circle
            cx={activePt.x}
            cy={activePt.y}
            r="7"
            fill="var(--accent-primary)"
            fillOpacity="0.2"
          />
          <circle cx={activePt.x} cy={activePt.y} r="4.5" fill="#ffffff" stroke="var(--accent-primary)" strokeWidth="2.5" />
        </g>
      )}
    </svg>
  );
}
