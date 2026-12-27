// Axis ticks shared by the charts: few enough labels to read, on round times.

import { parseIsoDate } from "../dates.js";
import { formatDay, formatTime } from "../format.js";

const DAY_MS = 86_400_000;

/**
 * Ticks and label format for a time axis spanning `from`..`to`, on the local
 * clock: nivo's own "every 3 hours" counts in UTC.
 * `compact`: fewer labels, for a small card. A single night keeps them all.
 */
export function timeAxis(from, to, compact = false) {
  const days = (to - from) / DAY_MS;
  if (days <= 1.01) return { tickValues: hourTicks(from, to, compact && days > 0.5 ? 6 : 3), format: formatTime };
  if (days <= 2.01) return { tickValues: hourTicks(from, to, compact ? 12 : 6), format: formatTime };
  if (days <= 8) return { tickValues: dayTicks(from, to, compact ? 2 : 1), format: formatDay };
  if (days <= 31) return { tickValues: dayTicks(from, to, 5), format: formatDay };
  return { tickValues: dayTicks(from, to, 14), format: formatDay };
}

/** Every `step` hours counted from midnight. */
function hourTicks(from, to, step) {
  return ticks(from, to, (index) => new Date(from.getFullYear(), from.getMonth(), from.getDate(), index * step));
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

/**
 * Which rows of a bar chart get a label. Within one day, labels fall on whole
 * three-hour marks; across days, sub-daily rows are labelled at midnight only.
 * Either way they are thinned to at most `max`.
 */
export function barTicks(rows, max = 8) {
  let candidates = rows;
  if (isSingleDay(rows)) {
    candidates = rows.filter((row) => /T(00|03|06|09|12|15|18|21):00$/.test(row.key));
  } else if (rows.length > 48) {
    candidates = rows.filter((row) => row.key.endsWith("T00:00"));
  }
  const step = Math.max(1, Math.ceil(candidates.length / max));
  return candidates.filter((_, index) => index % step === 0).map((row) => row.key);
}

/**
 * The label of a bar key: a time within one day, otherwise the date. Read from
 * the key itself, not looked up: right after the range changes, nivo can still
 * ask for ticks of the previous chart, whose keys are not in the new rows.
 */
export function barLabel(key, rows) {
  const date = key.length > 10 ? new Date(key) : parseIsoDate(key);
  return isSingleDay(rows) ? formatTime(date) : formatDay(date);
}

function isSingleDay(rows) {
  return rows.length > 1 && rows[0].day === rows.at(-1).day;
}

/** Height for `days` rows, so cells stay legible however long the range. */
export function heatmapHeight(days) {
  return 30 + Math.max(days, 4) * (days > 31 ? 9 : 22);
}
