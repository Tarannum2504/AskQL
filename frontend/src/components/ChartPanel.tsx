import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ChartSpec, ChartType } from "../api/types";
import { readCssVar } from "../theme/applyTheme";

interface ChartPanelProps {
  spec: ChartSpec | null | undefined;
  columns: string[];
  rows: unknown[][];
  themeVersion?: string;
}

function isNumericCol(rows: unknown[][], colIndex: number): boolean {
  let hasNonNull = false;
  for (const row of rows) {
    const v = row[colIndex];
    if (v === null || v === undefined || v === "") continue;
    hasNonNull = true;
    if (typeof v !== "number" || !Number.isFinite(v)) {
      return false;
    }
  }
  return hasNonNull;
}

export function getValidChartTypes(
  columns: string[],
  rows: unknown[][],
  spec: ChartSpec | null | undefined
): ChartType[] {
  if (!columns.length || !rows.length) return [];
  if (rows.length === 1 && columns.length === 1) {
    return isNumericCol(rows, 0) || spec?.type === "metric" ? ["metric"] : [];
  }

  const numericIndices = columns
    .map((_, idx) => (isNumericCol(rows, idx) ? idx : -1))
    .filter((idx) => idx >= 0);

  if (numericIndices.length === 0) return [];
  if (columns.length === 1) return ["histogram"];

  const types: ChartType[] = ["bar", "line"];
  const xName = spec?.x ?? columns.find((_, i) => !numericIndices.includes(i)) ?? columns[0];
  const xIdx = columns.indexOf(xName);
  if (xIdx >= 0) {
    const uniqueX = new Set(rows.map((r) => String(r[xIdx] ?? ""))).size;
    if (uniqueX <= 8) {
      types.push("pie");
    }
  }
  if (numericIndices.length >= 2) {
    types.push("scatter");
  }
  types.push("histogram");
  return types;
}

function buildHistogramBins(values: number[], binCount = 8): { bin: string; count: number }[] {
  if (values.length === 0) return [];
  const min = Math.min(...values);
  const max = Math.max(...values);
  if (min === max) {
    return [{ bin: String(min), count: values.length }];
  }
  const step = (max - min) / binCount;
  const counts = Array.from({ length: binCount }, () => 0);
  for (const v of values) {
    const idx = Math.min(binCount - 1, Math.floor((v - min) / step));
    counts[idx] += 1;
  }
  return counts.map((count, i) => {
    const lo = (min + i * step).toFixed(1);
    const hi = (min + (i + 1) * step).toFixed(1);
    return { bin: `${lo}–${hi}`, count };
  });
}

export function ChartPanel({ spec, columns, rows, themeVersion }: ChartPanelProps) {
  const validTypes = useMemo(() => getValidChartTypes(columns, rows, spec), [columns, rows, spec]);
  const [selectedType, setSelectedType] = useState<ChartType | null>(spec?.type ?? null);

  useEffect(() => {
    if (spec?.type && validTypes.includes(spec.type)) {
      setSelectedType(spec.type);
    } else if (validTypes.length > 0 && spec?.type !== null) {
      setSelectedType(validTypes[0]);
    } else {
      setSelectedType(null);
    }
  }, [spec, validTypes]);

  const colors = useMemo(() => {
    void themeVersion;
    return [
      readCssVar("--chart-1", "#00758F"),
      readCssVar("--chart-2", "#F29111"),
      readCssVar("--chart-3", "#4FA8BF"),
      readCssVar("--chart-4", "#C26A00"),
      readCssVar("--chart-5", "#1D4E63"),
      readCssVar("--chart-6", "#F7C26B"),
    ];
  }, [themeVersion]);

  const gridColor = useMemo(() => {
    void themeVersion;
    return readCssVar("--chart-grid", "#262d38");
  }, [themeVersion]);

  const axisColor = useMemo(() => {
    void themeVersion;
    return readCssVar("--chart-axis", "#9aa4b2");
  }, [themeVersion]);

  if (!spec || spec.type === null || validTypes.length === 0 || !selectedType) {
    return (
      <section className="card" aria-label="Chart panel">
        <h3 className="card-title">Chart</h3>
        <p className="muted" style={{ margin: 0 }}>
          {spec?.reason || "No chart available for this result."}
        </p>
      </section>
    );
  }

  if (selectedType === "metric") {
    const label = spec.value || columns[0] || "Value";
    const rawVal = rows[0]?.[0];
    const displayVal = rawVal === null || rawVal === undefined ? "—" : String(rawVal);
    return (
      <section className="card" aria-label="Metric card">
        <h3 className="card-title">Metric</h3>
        <div className="metric-card">
          <span className="metric-label">{label}</span>
          <span className="metric-value">{displayVal}</span>
        </div>
      </section>
    );
  }

  const numericCols = columns.filter((_, i) => isNumericCol(rows, i));
  const nonNumericCols = columns.filter((_, i) => !isNumericCol(rows, i));

  const xKey =
    spec.x && columns.includes(spec.x)
      ? spec.x
      : nonNumericCols[0] ?? columns[0];
  const yKey =
    spec.y && columns.includes(spec.y) && isNumericCol(rows, columns.indexOf(spec.y))
      ? spec.y
      : numericCols.find((c) => c !== xKey) ?? numericCols[0];

  const xIdx = columns.indexOf(xKey);
  const yIdx = columns.indexOf(yKey);

  const records = rows.slice(0, 200).map((row) => ({
    [xKey]: row[xIdx] ?? "",
    [yKey]: typeof row[yIdx] === "number" ? row[yIdx] : Number(row[yIdx] ?? 0),
  }));

  const histCol = numericCols[0] ?? yKey ?? xKey;
  const histIdx = columns.indexOf(histCol);
  const histData =
    selectedType === "histogram"
      ? buildHistogramBins(
          rows
            .map((r) => r[histIdx])
            .filter((v): v is number => typeof v === "number" && Number.isFinite(v))
        )
      : [];

  return (
    <section className="card" aria-label="Chart panel">
      <div className="table-toolbar">
        <h3 className="card-title" style={{ margin: 0 }}>
          Visualization
        </h3>
        <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "0.85rem" }}>
          <span className="muted">Chart type</span>
          <select
            className="select-input"
            aria-label="Chart type"
            value={selectedType}
            onChange={(e) => setSelectedType(e.target.value as ChartType)}
          >
            {validTypes.map((t) => (
              <option key={t} value={t}>
                {t.charAt(0).toUpperCase() + t.slice(1)}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="chart-box" data-chart-type={selectedType}>
        <ResponsiveContainer width="100%" height="100%">
          {selectedType === "bar" ? (
            <BarChart data={records.slice(0, 20)}>
              <CartesianGrid stroke={gridColor} strokeDasharray="3 3" />
              <XAxis dataKey={xKey} stroke={axisColor} />
              <YAxis stroke={axisColor} />
              <Tooltip />
              <Bar dataKey={yKey} fill={colors[0]} radius={[4, 4, 0, 0]} />
            </BarChart>
          ) : selectedType === "line" ? (
            <LineChart data={records}>
              <CartesianGrid stroke={gridColor} strokeDasharray="3 3" />
              <XAxis dataKey={xKey} stroke={axisColor} />
              <YAxis stroke={axisColor} />
              <Tooltip />
              <Line type="monotone" dataKey={yKey} stroke={colors[0]} strokeWidth={2} dot={{ r: 3 }} />
            </LineChart>
          ) : selectedType === "pie" ? (
            <PieChart>
              <Tooltip />
              <Legend />
              <Pie
                data={records.slice(0, 8)}
                dataKey={yKey}
                nameKey={xKey}
                cx="50%"
                cy="50%"
                outerRadius={100}
              >
                {records.slice(0, 8).map((_, idx) => (
                  <Cell key={idx} fill={colors[idx % colors.length]} />
                ))}
              </Pie>
            </PieChart>
          ) : selectedType === "scatter" ? (
            <ScatterChart>
              <CartesianGrid stroke={gridColor} strokeDasharray="3 3" />
              <XAxis type="number" dataKey={xKey} name={xKey} stroke={axisColor} />
              <YAxis type="number" dataKey={yKey} name={yKey} stroke={axisColor} />
              <Tooltip cursor={{ strokeDasharray: "3 3" }} />
              <Scatter data={records} fill={colors[0]} />
            </ScatterChart>
          ) : (
            <BarChart data={histData}>
              <CartesianGrid stroke={gridColor} strokeDasharray="3 3" />
              <XAxis dataKey="bin" stroke={axisColor} />
              <YAxis stroke={axisColor} />
              <Tooltip />
              <Bar dataKey="count" fill={colors[1]} radius={[4, 4, 0, 0]} />
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </section>
  );
}
