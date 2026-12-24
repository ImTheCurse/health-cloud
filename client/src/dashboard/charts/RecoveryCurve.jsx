import { ResponsiveLine } from "@nivo/line";
import { useMemo } from "react";

import { formatNumber } from "../format.js";
import { INK_SOFT, nivoTheme } from "../theme.js";

const MARGIN = { top: 26, right: 28, bottom: 30, left: 48 };
const TICKS = [-60, 0, 60, 120, 180];

function formatSeconds(seconds) {
  return seconds === 0 ? "Stop" : `${seconds > 0 ? "+" : "−"}${Math.abs(Math.round(seconds))} s`;
}

/**
 * Heart rate against seconds since a run stopped, one line per run, with the
 * stop and the two moments recovery is read at marked.
 *
 * `series`: `[{ id, color, points: [{ x: seconds, y: bpm }] }]`.
 */
export default function RecoveryCurve({ series }) {
  const data = useMemo(
    () => series.map((line) => ({ id: line.id, color: line.color, data: line.points })),
    [series],
  );
  return (
    <ResponsiveLine
      data={data}
      theme={nivoTheme}
      margin={MARGIN}
      colors={(line) => line.color}
      xScale={{ type: "linear", min: TICKS[0], max: TICKS.at(-1) }}
      yScale={{ type: "linear", min: "auto", max: "auto" }}
      curve="monotoneX"
      lineWidth={2.25}
      enablePoints={false}
      enableGridX={false}
      gridYValues={4}
      axisLeft={{ tickSize: 0, tickPadding: 6, tickValues: 4 }}
      axisBottom={{ tickSize: 4, tickPadding: 4, tickValues: TICKS, format: formatSeconds }}
      layers={["grid", Marks, "axes", "lines", "crosshair", "mesh"]}
      useMesh
      tooltip={({ point }) => (
        <div className="tip">
          <strong>{formatSeconds(point.data.x)}</strong>
          <div className="tip-row">
            <span className="swatch line" style={{ "--swatch": point.seriesColor }} />
            {data.length > 1 ? `${point.seriesId}: ` : ""}
            <b>{formatNumber(point.data.y)} bpm</b>
          </div>
        </div>
      )}
      animate={false}
      role="img"
    />
  );
}

const MARKS = [
  { at: 0, label: "Stopped" },
  { at: 60, label: "HRR60" },
  { at: 120, label: "HRR120" },
];

function Marks({ xScale, innerHeight }) {
  return (
    <g pointerEvents="none">
      {MARKS.map(({ at, label }) => (
        <g key={at} transform={`translate(${xScale(at)},0)`}>
          <line y2={innerHeight} stroke={INK_SOFT} strokeWidth={1} strokeDasharray="4 4" />
          <text y={-8} textAnchor="middle" fontSize={11} fontWeight={600} fill={INK_SOFT}>
            {label}
          </text>
        </g>
      ))}
    </g>
  );
}
