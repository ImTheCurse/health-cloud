import { useMemo } from "react";

import Card, { Legend } from "../Card.jsx";
import DriftCurve from "../charts/DriftCurve.jsx";
import RatingBar from "../charts/RatingBar.jsx";
import { REFERENCE_KEYS } from "../charts/stats.js";
import TimeLine from "../charts/TimeLine.jsx";
import { parseLocal } from "../dates.js";
import { formatMinutes, formatNumber, formatPace, formatSignedPercent, formatTime } from "../format.js";
import { ROUTES } from "../routes.js";
import { driftDayRows, meanOfLast } from "../series.js";
import { CHART, HALF, RATING, RUN } from "../theme.js";
import { useData } from "../useData.js";
import { useHidden } from "../useHidden.js";
import { useBounds } from "./view.js";

// Measured runs averaged into the figure.
const FIGURE_RUNS = 5;

// The axis always reaches at least this far, so a wobble of a percent looks small.
const AXIS = { min: -4, max: 8 };

// Coaching rules of thumb, as "Learn more" says.
const DRIFT_BANDS = [
  { label: "Steady", from: 0, range: "under 5%", color: RATING.excellent },
  { label: "Some drift", from: 5, range: "5–10%", color: RATING.good },
  { label: "High drift", from: 10, range: "10% or more", color: RATING.poor },
];
const DRIFT_SCALE_MAX = 15;

const REASONS = {
  walk_breaks: "more than 10% of it was not running",
  uneven_pace: "the pace changed too much",
  missing_data: "heart rate or distance is missing",
};

function axisOver(values) {
  return { yMin: Math.min(AXIS.min, ...values), yMax: Math.max(AXIS.max, ...values) };
}

/** Heart-rate drift in long runs: the trend over a range, each run on a day. */
export default function Drift({ view }) {
  const state = useData(...ROUTES.exercise(view).drift);
  const runs = useMemo(() => state.data?.runs ?? [], [state.data]);
  return view.mode === "day" ? (
    <DayDrift state={state} runs={runs} />
  ) : (
    <DriftTrend state={state} runs={runs} view={view} />
  );
}

function DriftTrend({ state, runs, view }) {
  const { from, to } = useBounds(view);
  const [hidden, toggle] = useHidden();
  const measured = useMemo(() => runs.filter((run) => !run.reason), [runs]);
  const rows = useMemo(() => driftDayRows(runs), [runs]);
  const series = useMemo(
    () => [{ id: "drift", label: "Drift", color: CHART.drift, points: rows.map(({ x, y }) => ({ x, y })) }],
    [rows],
  );
  const byTime = useMemo(() => new Map(rows.map((row) => [row.x.getTime(), row])), [rows]);
  const tipExtra = (x) => {
    const row = byTime.get(x.getTime());
    if (!row) return null;
    return row.minutes.length > 1
      ? `mean of ${row.minutes.length} long runs`
      : `${formatMinutes(row.minutes[0])} run`;
  };

  return (
    <Card
      title="Heart-rate drift: effort in the first half vs the second"
      note={`How much more each metre cost in the second half of each run of 45 minutes or more, by day. Lower is better. ${measured.length} of ${runs.length} long runs could be measured.`}
      explain="drift"
      states={[state]}
      empty={measured.length === 0}
      emptyText={
        runs.length
          ? `None of the ${runs.length} long runs in this range could be measured. Open a day to see why.`
          : "No runs of 45 minutes or more in this range."
      }
      legend={REFERENCE_KEYS}
      hidden={hidden}
      onToggle={toggle}
      height={300}
      wide
    >
      <div className="recovery">
        <dl className="figures">
          <div>
            <dt>Drift, mean of last {FIGURE_RUNS}</dt>
            <dd>
              <span className="figure">
                {formatSignedPercent(meanOfLast(measured.map((run) => run.drift_percent), FIGURE_RUNS))}
              </span>
            </dd>
          </div>
        </dl>
        <div className="recovery-chart">
          <TimeLine
            series={series}
            hidden={hidden}
            from={from}
            to={to}
            unit="%"
            digits={1}
            {...axisOver(rows.map((row) => row.y))}
            yFormat={formatSignedPercent}
            daily
            curve="linear"
            tipExtra={tipExtra}
            onDay={view.onDay}
          />
        </div>
      </div>
    </Card>
  );
}

/** One result in a box: what it is, the figure, and a line of detail. */
function Result({ label, value, detail, color }) {
  return (
    <div className="result" style={{ "--result": color }}>
      <dt>{label}</dt>
      <dd>
        <span className="figure">{value}</span>
        <span className="result-detail">{detail}</span>
      </dd>
    </div>
  );
}

function HalfResult({ label, half, color }) {
  return (
    <Result
      label={label}
      value={`${formatNumber(half.bpm)} bpm`}
      detail={`at ${formatPace(half.pace_minutes_per_km)} /km`}
      color={color}
    />
  );
}

function DayDrift({ state, runs }) {
  const measured = runs.filter((run) => !run.reason);
  return (
    <Card
      title="Heart-rate drift: effort in the first half vs the second"
      note="Heartbeats per metre through the run, against the first half's average. One point is 5 minutes; the first 10 minutes are left out."
      explain="drift"
      states={[state]}
      empty={runs.length === 0}
      emptyText="No runs of 45 minutes or more on this day."
      height={measured.length ? 300 : "auto"}
      wide
    >
      <div className="recovery">
        {runs.map((run, index) => (
          <RunDrift key={`${run.start}-${index}`} run={run} />
        ))}
      </div>
    </Card>
  );
}

function RunDrift({ run }) {
  const time = run.start ? formatTime(parseLocal(run.start)) : "Run";
  if (run.reason) {
    return (
      <p className="recovery-runs">
        <b>{time}</b> {formatMinutes(run.minutes)} · Not measured: {REASONS[run.reason] ?? "unknown reason"}
      </p>
    );
  }
  return (
    <>
      <dl className="results">
        <Result label="Run" value={formatMinutes(run.minutes)} detail={`started ${time}`} color={RUN} />
        <HalfResult label="First half" half={run.first} color={HALF.first} />
        <HalfResult label="Second half" half={run.second} color={HALF.second} />
        <Result
          label="Drift"
          value={formatSignedPercent(run.drift_percent)}
          detail="second half against first"
          color={CHART.drift}
        />
      </dl>
      <Legend
        items={[
          { label: "Heartbeats per metre", color: CHART.drift, shape: "line" },
          { label: "First-half average (baseline)", color: HALF.first, shape: "dash" },
          { label: "Second-half average (drift)", color: HALF.second, shape: "dash" },
        ]}
      />
      <div className="recovery-chart">
        <DriftCurve run={run} {...axisOver(run.curve.map((point) => point.percent))} />
      </div>
      <RatingBar
        label="Rating"
        value={run.drift_percent}
        bands={DRIFT_BANDS}
        max={DRIFT_SCALE_MAX}
      />
    </>
  );
}
