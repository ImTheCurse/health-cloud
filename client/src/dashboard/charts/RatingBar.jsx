/**
 * A value on a scale of named bands, with a marker at the value in its
 * band's colour. Display only; the value itself is shown beside the chart.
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
