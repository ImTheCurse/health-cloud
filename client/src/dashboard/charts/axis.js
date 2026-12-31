// Axis ticks shared by the charts: few enough labels to read, on round times.

import { parseIsoDate } from "../dates.js";
import { formatDay, formatTime } from "../format.js";

const DAY_MS = 86_400_000;

// Minutes between labels where three hours are too far apart, widest first.
const FINE_STEPS = [60, 30, 15, 10, 5, 1];
const FINE_UP_TO_DAYS = 0.25;
const MIN_TICKS = 3;

/**
 * Ticks and label format for a time axis spanning `from`..`to`, on the local
 * clock: nivo's own "every 3 hours" counts in UTC.
 * `compact`: fewer labels, for a small card. A single night keeps them all.
 * `datesOnly`: never times, for a stretch of a chart with one value a day.
 */
export function timeAxis(from, to, compact = false, datesOnly = false) {
  const days = (to - from) / DAY_MS;
  if (datesOnly && days <= 8) return { tickValues: dayTicks(from, to, 1), format: formatDay };
  if (days <= FINE_UP_TO_DAYS) return { tickValues: fineTicks(from, to), format: formatTime };
  if (days <= 1.01) return { tickValues: hourTicks(from, to, compact && days > 0.5 ? 6 : 3), format: formatTime };
  if (days <= 2.01) return { tickValues: hourTicks(from, to, compact ? 12 : 6), format: formatTime };
  if (days <= 8) return { tickValues: dayTicks(from, to, compact ? 2 : 1), format: formatDay };
  if (days <= 16 && !compact) return { tickValues: dayTicks(from, to, 2), format: formatDay };
  if (days <= 31) return { tickValues: dayTicks(from, to, 5), format: formatDay };
  return { tickValues: dayTicks(from, to, 14), format: formatDay };
}

/** Every `step` hours counted from midnight. */
function hourTicks(from, to, step) {
  return minuteTicks(from, to, step * 60);
}

/** Every `step` minutes counted from midnight. */
function minuteTicks(from, to, step) {
  return ticks(from, to, (index) => new Date(from.getFullYear(), from.getMonth(), from.getDate(), 0, index * step));
}

/** Round times at the widest step that gives a few of them. */
function fineTicks(from, to) {
  let found = [];
  for (const step of FINE_STEPS) {
    found = minuteTicks(from, to, step);
    if (found.length >= MIN_TICKS) break;
  }
  return found;
}

/** Midnight every `step` days counted from the first day. */
function dayTicks(from, to, step) {
  return ticks(from, to, (index) => new Date(from.getFullYear(), from.getMonth(), from.getDate() + index * step));
}

/** `to` itself is left out: its label would be cut off at the edge. */
function ticks(from, to, at) {
  const found = [];
  for (let index = 0, tick = at(0); tick < to; index += 1, tick = at(index)) {
    if (tick >= from) found.push(tick);
  }
  return found;
}

// Minutes between bar labels, widest first: the first that gives a few is used.
const DAY_BAR_STEPS = [180, 60, 30, 15, 10, 5];
const DAYS_BAR_STEPS = [720, 360, 180, 60];

/**
 * Which rows of a bar chart get a label. Within one day, labels fall on whole
 * three-hour marks, or closer over a few hours; across days, sub-daily rows are
 * labelled at midnight only, or also at round hours when there are two days or
 * less. Either way they are thinned to at most `max`.
 */
export function barTicks(rows, max = 8) {
  let candidates = rows;
  if (isSingleDay(rows)) {
    candidates = roundRows(rows, DAY_BAR_STEPS);
  } else if (rows.length > 48) {
    candidates = rows.filter((row) => row.key.endsWith("T00:00"));
  } else if (rows.some((row) => minuteOf(row.key) > 0)) {
    candidates = roundRows(rows, DAYS_BAR_STEPS);
  }
  const step = Math.max(1, Math.ceil(candidates.length / max));
  return candidates.filter((_, index) => index % step === 0).map((row) => row.key);
}

/** The minute of the day a bar key starts at; 0 for a whole day. */
function minuteOf(key) {
  return key.length > 10 ? Number(key.slice(11, 13)) * 60 + Number(key.slice(14, 16)) : 0;
}

/** The rows on the widest of `steps` that gives a few, or all of them. */
function roundRows(rows, steps) {
  for (const step of steps) {
    const found = rows.filter((row) => minuteOf(row.key) % step === 0);
    if (found.length >= MIN_TICKS) return found;
  }
  return rows;
}

/**
 * The label of a bar key: a time within one day or part-way through one,
 * otherwise the date. Read from the key itself, not looked up: right after the
 * range changes, nivo can still ask for ticks of the previous chart, whose keys
 * are not in the new rows.
 */
export function barLabel(key, rows) {
  const date = key.length > 10 ? new Date(key) : parseIsoDate(key);
  return isSingleDay(rows) || minuteOf(key) > 0 ? formatTime(date) : formatDay(date);
}

function isSingleDay(rows) {
  return rows.length > 1 && rows[0].day === rows.at(-1).day;
}

/** Height for `days` rows, so cells stay legible however long the range. */
export function heatmapHeight(days) {
  return 30 + Math.max(days, 4) * (days > 31 ? 9 : 22);
}
