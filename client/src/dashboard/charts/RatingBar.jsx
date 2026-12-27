/**
 * A value on a scale of named bands, with an arrow above it at the value, in
 * its band's colour. Display only; the value itself is shown beside the chart.
 *
 * - `value`: as it is printed, so a figure never reads as one band and sits in another.
 * - `bands`: `[{ label, from, range, color }]` in order; each runs up to the
 *   next one's `from`, and the last to `max`. `range` is its limits in words.
 * - `min`, `max`: the ends of the scale; a value beyond them sits at the end.
 */
export default function RatingBar({ label, value, bands, min = 0, max }) {
  const rating = bands.findLast((band) => value >= band.from) ?? bands[0];
  const position = ((Math.min(Math.max(value, min), max) - min) / (max - min)) * 100;
  return (
    <div className="rating" role="img" aria-label={`${label}: ${rating.label}`}>
      <div className="rating-head">
        <span>{label}</span>
        <b>{rating.label}</b>
      </div>
      <div className="rating-track">
        {bands.map((band, index) => (
          <span
            key={band.label}
            style={{ flexGrow: (bands[index + 1]?.from ?? max) - band.from, background: band.color }}
          />
        ))}
        <svg className="rating-marker" viewBox="0 0 22 18" style={{ left: `${position}%` }} aria-hidden="true">
          <path d="M3 2.5h16a1 1 0 0 1 .8 1.6l-8 11a1 1 0 0 1-1.6 0l-8-11A1 1 0 0 1 3 2.5z" fill={rating.color} />
        </svg>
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
