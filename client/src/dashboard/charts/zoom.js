// Arithmetic behind zooming a chart into a stretch of time. Every `from` and
// `to` is a Date, or a plain number on an axis that counts from an event.

import { formatDay, formatDayTime, formatTime } from "../format.js";
import { isoDate } from "../dates.js";

// Fewer points than this make a chart with nothing to read.
const MIN_POINTS = 2;
const DAY_MS = 86_400_000;

/** The points between `from` and `to`, both included. */
export function pointsWithin(points, from, to) {
  return points.filter((point) => point.x >= from && point.x <= to);
}

/** Whether `points` has enough measured values between `from` and `to` to draw. */
export function enoughPoints(points, from, to) {
  const measured = pointsWithin(points, from, to).filter((point) => point.y !== null && point.y !== undefined);
  return measured.length >= MIN_POINTS;
}

/**
 * A step line between `from` and `to`. The level already running at `from` and
 * the one still running at `to` are carried to the edges.
 */
export function stepsWithin(points, from, to) {
  const inside = pointsWithin(points, from, to);
  const before = points.findLast((point) => point.x < from);
  if (before && !(inside[0]?.x <= from)) inside.unshift({ ...before, x: from });
  const after = points.some((point) => point.x > to);
  if (after && inside.length && inside.at(-1).x < to) inside.push({ ...inside.at(-1), x: to });
  return inside;
}

/** When the bucket of bar `index` ends: at the next bar, or after an equal length. */
export function barEnd(rows, index) {
  if (index + 1 < rows.length) return rows[index + 1].x;
  const length = index > 0 ? rows[index].x - rows[index - 1].x : DAY_MS;
  return new Date(rows[index].x.getTime() + length);
}

/** The bars whose bucket overlaps `from` to `to`. */
export function barsWithin(rows, from, to) {
  return rows.filter((row, index) => row.x < to && barEnd(rows, index) > from);
}

/** The time at `fraction` of the way across bars drawn with `padding` between them. */
export function barTimeAt(rows, fraction, padding) {
  const position = fraction * (rows.length + padding) - padding / 2;
  const clamped = Math.min(rows.length, Math.max(0, position));
  const index = Math.min(rows.length - 1, Math.floor(clamped));
  const start = rows[index].x.getTime();
  return new Date(start + (clamped - index) * (barEnd(rows, index) - start));
}

/** A stretch of time as text: times within a day, dates on a daily chart. */
export function formatStretch(from, to, daily) {
  if (daily) {
    // An end at midnight belongs to the day before it.
    const [first, last] = [formatDay(from), formatDay(new Date(to.getTime() - 1))];
    return first === last ? first : `${first} – ${last}`;
  }
  if (isoDate(from) === isoDate(to)) return `${formatTime(from)} – ${formatTime(to)}`;
  return `${formatDayTime(from)} – ${formatDayTime(to)}`;
}
