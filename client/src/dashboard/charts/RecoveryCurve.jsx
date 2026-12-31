import { ResponsiveLine } from "@nivo/line";
import { useMemo } from "react";

import { formatNumber } from "../format.js";
import { INK_SOFT, nivoTheme } from "../theme.js";
import TimeZoom from "./TimeZoom.jsx";
import { enoughPoints, pointsWithin } from "./zoom.js";

const MARGIN = { top: 26, right: 28, bottom: 30, left: 48 };
const START = -60;
const END = 180;
// Seconds between labels, widest first.
const TICK_STEPS = [60, 30, 15, 10, 5, 1];
const MIN_TICKS = 3;

/** Labels on whole steps from the stop, at the widest step that gives a few. */
function ticksBetween(from, to) {
  let ticks = [];
  for (const step of TICK_STEPS) {
    ticks = [];
    for (let tick = Math.ceil(from / step) * step; tick <= to; tick += step) ticks.push(tick);
    if (ticks.length >= MIN_TICKS) break;
  }
  return ticks;
}

function formatSeconds(seconds) {
  return Math.round(seconds) === 0 ? "Stop" : `${seconds > 0 ? "+" : "−"}${Math.abs(Math.round(seconds))} s`;
}

/**
 * Heart rate against seconds since a run stopped, one line per run, with the
 * stop and the two moments recovery is read at marked.
 *
 * `series`: `[{ id, color, points: [{ x: seconds, y: bpm }] }]`.
 */
export default function RecoveryCurve({ series }) {
  return (
    <TimeZoom
      from={START}
      to={END}
      margin={MARGIN}
      accepts={(from, to) => series.some((line) => enoughPoints(line.points, from, to))}
      format={(from, to) => `${formatSeconds(from)} – ${formatSeconds(to)}`}
    >
      {(shown) => <Curves series={series} {...shown} />}
    </TimeZoom>
  );
}

function Curves({ series, from, to }) {
  const data = useMemo(
    () => series.map((line) => ({ id: line.id, color: line.color, data: pointsWithin(line.points, from, to) })),
    [series, from, to],
  );
  return (
    <ResponsiveLine
      data={data}
      theme={nivoTheme}
      margin={MARGIN}
      colors={(line) => line.color}
      xScale={{ type: "linear", min: from, max: to }}
      yScale={{ type: "linear", min: "auto", max: "auto" }}
      curve="monotoneX"
      lineWidth={2.25}
      enablePoints={false}
      enableGridX={false}
      gridYValues={4}
      axisLeft={{ tickSize: 0, tickPadding: 6, tickValues: 4 }}
      axisBottom={{ tickSize: 4, tickPadding: 4, tickValues: ticksBetween(from, to), format: formatSeconds }}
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

function Marks({ xScale, innerWidth, innerHeight }) {
  return (
    <g pointerEvents="none">
      {MARKS.filter(({ at }) => xScale(at) >= 0 && xScale(at) <= innerWidth).map(({ at, label }) => (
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
