import { useMemo } from "react";

import Card from "../Card.jsx";
import RatingBar from "../charts/RatingBar.jsx";
import RecoveryCurve from "../charts/RecoveryCurve.jsx";
import { REFERENCE_KEYS } from "../charts/stats.js";
import TimeLine from "../charts/TimeLine.jsx";
import { parseLocal } from "../dates.js";
import { formatNumber, formatTime } from "../format.js";
import Results from "../Results.jsx";
import { ROUTES } from "../routes.js";
import { meanOfLast, recoveryDayRows } from "../series.js";
import { CHART, OTHER, RATING, SERIES, WHOLE } from "../theme.js";
import { useData } from "../useData.js";
import { useHidden } from "../useHidden.js";
import { useBounds } from "./view.js";

// Measured runs averaged into the two figures.
const FIGURE_RUNS = 5;

const LINES = [
  { id: "hrr60", label: "HRR60", color: CHART.hrr60 },
  { id: "hrr120", label: "HRR120", color: CHART.hrr120 },
];

// Bands for HRR60 in bpm: rough guides, as its "Learn more" says. HRR120 has none.
const HRR60_BANDS = [
  { label: "Poor", from: 0, range: "0–12", color: RATING.poor },
  { label: "Good", from: 13, range: "13–24", color: RATING.good },
  { label: "Excellent", from: 25, range: "25–34", color: RATING.excellent },
  { label: "Superior", from: 35, range: "35+", color: RATING.superior },
];
const HRR60_SCALE_MAX = 50;

const REASONS = {
  stopped_early: "not running when the session ended",
  kept_running: "kept running after the session ended",
  low_heart_rate: "finished below 130 bpm",
  no_heart_rate: "too few heart-rate readings",
};

/** Heart-rate recovery: the trend over a range, each run's curve on a day. */
export default function Recovery({ view }) {
  const state = useData(...ROUTES.exercise(view).recovery);
  const runs = useMemo(() => state.data?.runs ?? [], [state.data]);
  return view.mode === "day" ? (
    <DayCurves state={state} runs={runs} />
  ) : (
    <RecoveryTrend state={state} runs={runs} view={view} />
  );
}

function RecoveryTrend({ state, runs, view }) {
  const { from, to } = useBounds(view);
  const [hidden, toggle] = useHidden();
  const measured = useMemo(() => runs.filter((run) => !run.reason), [runs]);
  const rows = useMemo(() => recoveryDayRows(runs), [runs]);
  const series = useMemo(
    () =>
      LINES.map((line) => ({
        ...line,
        points: rows.filter((row) => row[line.id] !== null).map((row) => ({ x: row.x, y: row[line.id] })),
      })),
    [rows],
  );
  const byTime = useMemo(() => new Map(rows.map((row) => [row.x.getTime(), row])), [rows]);
  const tipExtra = (x) => {
    const row = byTime.get(x.getTime());
    if (!row) return null;
    const ended = `ended at ${formatNumber(row.end_bpm)} bpm`;
    return row.runs > 1 ? `${ended}, mean of ${row.runs} runs` : ended;
  };

  return (
    <Card
      title="Heart-rate recovery"
      note="How far heart rate fell 60 and 120 seconds after each run, by day."
      results={measured.length === 0 ? [] : [
        ...LINES.map((line) => ({
          label: line.label,
          value: `${formatNumber(meanOfLast(measured.map((run) => run[line.id]), FIGURE_RUNS))} bpm`,
          detail: `mean of last ${FIGURE_RUNS} runs`,
          color: line.color,
        })),
        { label: "Measured", value: `${measured.length} of ${runs.length}`, detail: "runs", color: WHOLE },
      ]}
      explain="recovery"
      states={[state]}
      empty={measured.length === 0}
      emptyText={
        runs.length ? `None of the ${runs.length} runs in this range could be measured.` : "No runs in this range."
      }
      legend={[...LINES.map((line) => ({ ...line, shape: "line" })), ...REFERENCE_KEYS]}
      hidden={hidden}
      onToggle={toggle}
      height={300}
      wide
    >
      <div className="recovery">
        <div className="recovery-chart">
          <TimeLine
            series={series}
            hidden={hidden}
            from={from}
            to={to}
            unit=" bpm"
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

function runTime(run) {
  return run.start ? formatTime(parseLocal(run.start)) : "Run";
}

const seriesColor = (index) => SERIES[index] ?? OTHER;

/** One run's results; its first box is in the colour of its curve. */
function runResults(run, color) {
  const fall = (value) => (value === null ? "–" : `${formatNumber(value)} bpm`);
  return [
    { label: "Run", value: runTime(run), detail: "started", color },
    { label: "HRR60", value: fall(run.hrr60), detail: "drop in 60 s", color: CHART.hrr60 },
    { label: "HRR120", value: fall(run.hrr120), detail: "drop in 120 s", color: CHART.hrr120 },
    { label: "Heart rate at stop", value: `${formatNumber(run.end_bpm)} bpm` },
  ];
}

function DayCurves({ state, runs }) {
  const measured = useMemo(() => runs.filter((run) => !run.reason), [runs]);
  const unmeasured = runs.filter((run) => run.reason);
  const series = useMemo(
    () =>
      measured.map((run, index) => ({
        id: `${runTime(run)} run`,
        color: seriesColor(index),
        points: run.curve.map((point) => ({ x: point.seconds, y: point.bpm })),
      })),
    [measured],
  );
  return (
    <Card
      title="Heart-rate recovery"
      note="Heart rate from one minute before each run stopped to three minutes after."
      explain="recovery"
      states={[state]}
      empty={runs.length === 0}
      emptyText="No runs on this day."
      legend={series.length > 1 ? series.map((line) => ({ label: line.id, color: line.color, shape: "line" })) : []}
      height={measured.length ? 300 : "auto"}
      wide
    >
      <div className="recovery">
        {measured.map((run, index) => (
          <Results key={`${run.start}-${index}`} items={runResults(run, seriesColor(index))} />
        ))}
        {unmeasured.length > 0 && (
          <ul className="recovery-runs">
            {unmeasured.map((run, index) => (
              <li key={`${run.start}-${index}`}>
                <b>{runTime(run)}</b> Not measured: {REASONS[run.reason] ?? "unknown reason"}
              </li>
            ))}
          </ul>
        )}
        {measured.length > 0 && (
          <div className="recovery-chart">
            <RecoveryCurve series={series} />
          </div>
        )}
        {measured
          .filter((run) => run.hrr60 !== null)
          .map((run, index) => (
            <RatingBar
              key={`${run.start}-${index}`}
              label={measured.length > 1 ? `${runTime(run)} run, HRR60 rating` : "HRR60 rating"}
              value={Math.round(run.hrr60)}
              bands={HRR60_BANDS}
              max={HRR60_SCALE_MAX}
            />
          ))}
      </div>
    </Card>
  );
}
