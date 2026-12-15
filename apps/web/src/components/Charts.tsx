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
    <div className="space-y-2" role="region" aria-label="SHAP Feature Attribution Chart">
      {items.map((item) => {
        const pct = Math.min(100, Math.round((Math.abs(item.attribution) / maxAbs) * 100));
        const positive = item.attribution >= 0;
        return (
          <div key={item.feature} className="space-y-1 text-xs">
            <div className="flex justify-between font-medium">
              <span>
                {item.feature} <span className="text-slate-500">({item.value})</span>
              </span>
              <span className={positive ? "text-rose-600 dark:text-rose-400" : "text-emerald-600 dark:text-emerald-400"}>
                {positive ? "+" : ""}
                {item.attribution.toFixed(3)}
              </span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
              <div
                className={positive ? "h-full bg-rose-500" : "h-full bg-emerald-500"}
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

export function ElasticityChart({ points }: { points: ElasticityPoint[] }) {
  const width = 460;
  const height = 160;
  const pad = 24;
  const maxProfit = Math.max(1, ...points.map((p) => p.expectedProfit));
  const minPrice = Math.min(...points.map((p) => p.price));
  const maxPrice = Math.max(minPrice + 1, ...points.map((p) => p.price));

  const coords = points.map((pt) => {
    const x = pad + ((pt.price - minPrice) / (maxPrice - minPrice)) * (width - pad * 2);
    const y = height - pad - (pt.expectedProfit / maxProfit) * (height - pad * 2);
    return { x, y, pt };
  });

  const polyline = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      className="w-full rounded-lg border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950"
      role="img"
      aria-label="Price Elasticity and Expected Profit Curve"
    >
      <polyline fill="none" stroke="#059669" strokeWidth="3" points={polyline} />
      {coords.map((c) => (
        <g key={c.pt.price}>
          <circle cx={c.x} cy={c.y} r="4" fill="#059669" />
          <text x={c.x} y={height - 6} textAnchor="middle" fontSize="9" fill="currentColor">
            ₹{Math.round(c.pt.price)}
          </text>
        </g>
      ))}
    </svg>
  );
}
