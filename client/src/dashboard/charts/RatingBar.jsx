import { formatNumber } from "../format.js";

/**
 * A value on a scale of named bands, with a marker at the value in its
 * band's colour. Display only.
 *
 * - `bands`: `[{ label, from, color }]` in order, in whole units; each runs up
 *   to the next one's `from`, and the last to `max`.
 */
export default function RatingBar({ label, value, unit = "", bands, max }) {
  // Rated as it is printed, so a figure never reads as one band and sits in another.
  const shown = Math.round(value);
  const rating = bands.findLast((band) => shown >= band.from) ?? bands[0];
  const position = (Math.min(Math.max(shown, 0), max) / max) * 100;
  const text = `${formatNumber(shown)}${unit}`;
  return (
    <div className="rating" role="img" aria-label={`${label}: ${text}, ${rating.label}`}>
      <div className="rating-head">
        <span>{label}</span>
        <span>
          <b>{rating.label}</b> · {text}
        </span>
      </div>
      <div className="rating-track">
        {bands.map((band, index) => (
          <span
            key={band.label}
            style={{ flexGrow: (bands[index + 1]?.from ?? max) - band.from, background: band.color }}
          />
        ))}
        <i className="rating-marker" style={{ left: `${position}%`, background: rating.color }} />
      </div>
      <div className="rating-labels">
        {bands.map((band, index) => (
          <span key={band.label} style={{ flexGrow: (bands[index + 1]?.from ?? max) - band.from }}>
            {band.label}
            <small>{bands[index + 1] ? `${band.from}–${bands[index + 1].from - 1}` : `${band.from}+`}</small>
          </span>
        ))}
      </div>
    </div>
  );
}
