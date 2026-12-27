/**
 * A value on a scale of named bands, with a marker at the value in its
 * band's colour. Display only.
 *
 * - `value`: as it is printed, so a figure never reads as one band and sits in another.
 * - `text`: the value in words, left out where it is already shown nearby.
 * - `bands`: `[{ label, from, range, color }]` in order; each runs up to the
 *   next one's `from`, and the last to `max`. `range` is its limits in words.
 */
export default function RatingBar({ label, value, text, bands, max }) {
  const rating = bands.findLast((band) => value >= band.from) ?? bands[0];
  const position = (Math.min(Math.max(value, 0), max) / max) * 100;
  return (
    <div className="rating" role="img" aria-label={`${label}: ${text ? `${text}, ` : ""}${rating.label}`}>
      <div className="rating-head">
        <span>{label}</span>
        <span>
          <b>{rating.label}</b>
          {text && ` · ${text}`}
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
            <small>{band.range}</small>
          </span>
        ))}
      </div>
    </div>
  );
}
