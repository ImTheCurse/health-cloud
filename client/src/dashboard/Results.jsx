import { INK_SOFT } from "./theme.js";

/**
 * Measured results, each in a box of its own so they stand out from labels
 * and notes.
 *
 * `items`: `[{ label, value, detail, color }]`. `value` is as it is printed,
 * with its unit; `detail` is a few words beside it; `color` matches the
 * chart's colour for the same thing.
 */
export default function Results({ items }) {
  return (
    <dl className="results">
      {items.map(({ label, value, detail, color = INK_SOFT }) => (
        <div key={label} className="result" style={{ "--result": color }}>
          <dt>{label}</dt>
          <dd>
            <span className="figure">{value}</span>
            {detail && <span className="result-detail">{detail}</span>}
          </dd>
        </div>
      ))}
    </dl>
  );
}
