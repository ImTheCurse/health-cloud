import { ResponsiveLine } from "@nivo/line";
import { useMemo } from "react";

import { formatNumber, formatSignedPercent } from "../format.js";
import { CHART, HALF, HOVER, INK_SOFT, nivoTheme, PLATE } from "../theme.js";

const MARGIN = { top: 26, right: 28, bottom: 30, left: 56 };

/**
 * One run's heartbeats per metre over time, as a percentage over the first
 * half's average. The second half is shaded, and each half's average is a
 * dashed line: the step between them is the drift.
 */
export default function DriftCurve({ run, yMin, yMax }) {
  const data = useMemo(
    () => [{ id: "drift", data: run.curve.map((point) => ({ x: point.minute, y: point.percent })) }],
    [run],
  );
  const layers = useMemo(() => [Halves(run), "axes", "lines", "points", "crosshair", "mesh"], [run]);
  return (
    <ResponsiveLine
      data={data}
      theme={nivoTheme}
      margin={MARGIN}
      colors={[CHART.drift]}
      xScale={{ type: "linear", min: 0, max: run.minutes, nice: false }}
      yScale={{ type: "linear", min: yMin, max: yMax }}
      curve="linear"
      lineWidth={2.25}
      pointSize={7}
      pointColor={PLATE}
      pointBorderWidth={2}
      pointBorderColor={{ from: "seriesColor" }}
      enableGridX={false}
      enableGridY={false}
      axisLeft={{ tickSize: 0, tickPadding: 6, tickValues: 4, format: formatSignedPercent }}
      axisBottom={{ tickSize: 4, tickPadding: 4, tickValues: 6, format: (minute) => `${minute} min` }}
      layers={layers}
      useMesh
      tooltip={({ point }) => (
        <div className="tip">
          <strong>Around minute {formatNumber(point.data.x)}</strong>
          <Comparison percent={point.data.y} />
        </div>
      )}
      animate={false}
      role="img"
    />
  );
}

/** A point in words, against the one average of the whole first half. */
function Comparison({ percent }) {
  const amount = percent === 0 ? "Same" : `${formatNumber(Math.abs(percent), 1)}% ${percent > 0 ? "more" : "fewer"}`;
  return (
    <>
      <div className="tip-row">
        <b>{amount}</b> heartbeats per metre
      </div>
      <div className="tip-row muted">{percent === 0 ? "as" : "than"} your first-half average</div>
    </>
  );
}

function Halves(run) {
  return function HalfMarks({ xScale, yScale, innerWidth, innerHeight }) {
    const left = xScale(10);
    const middle = xScale(run.half_at_minute);
    const halves = [
      { label: "First half", from: left, to: middle, y: yScale(0), color: HALF.first },
      { label: "Second half", from: middle, to: innerWidth, y: yScale(run.drift_percent), color: HALF.second },
    ];
    return (
      <g pointerEvents="none">
        <rect x={middle} width={innerWidth - middle} height={innerHeight} fill={HOVER} />
        {halves.map(({ label, from, to, y, color }) => (
          <g key={label}>
            <line x1={from} x2={to} y1={y} y2={y} stroke={color} strokeWidth={2} strokeDasharray="6 4" />
            <text x={(from + to) / 2} y={-8} textAnchor="middle" fontSize={11} fontWeight={600} fill={INK_SOFT}>
              {label}
            </text>
          </g>
        ))}
      </g>
    );
  };
}
