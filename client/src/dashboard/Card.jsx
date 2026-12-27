import Button from "@mui/material/Button";
import ButtonBase from "@mui/material/ButtonBase";
import Dialog from "@mui/material/Dialog";
import DialogContent from "@mui/material/DialogContent";
import DialogTitle from "@mui/material/DialogTitle";
import IconButton from "@mui/material/IconButton";
import CloseIcon from "@mui/icons-material/Close";
import { useState } from "react";

import CardLoading from "./CardLoading.jsx";
import { scaledHeight, useChartMode } from "./chartMode.js";
import ChartBoundary from "./ChartBoundary.jsx";
import { EXPLAIN } from "./explain.js";
import Results from "./Results.jsx";

/**
 * One chart: title, a legend whose entries switch series on and off, a "Learn
 * more" dialog, and its own loading, empty or error state, so a route that
 * fails blanks only its own card.
 *
 * - `states`: every `useData` result the chart draws from.
 * - `legend`: `[{ id, label, color, shape }]`; with `onToggle`, entries are buttons.
 * - `results`: the chart's headline results, as `Results` items. Shown even where
 *   the chart is empty, so leave them out if they come from the same data.
 * - `footer`: shown under the chart on the same terms as `results`.
 * - `explain`: a key into `EXPLAIN`, and the card's name for its detail page.
 *
 * As a preview it drops the note, toolbar, legend and "Learn more", draws
 * smaller, and opens its detail page when clicked. On a detail page only the
 * cards named by it render, taller and full width.
 */
export default function Card({
  title,
  note,
  legend,
  hidden,
  onToggle,
  explain,
  toolbar,
  results = [],
  footer,
  states = [],
  empty = false,
  emptyText = "Nothing recorded in this range.",
  height: baseHeight = 240,
  wide: baseWide = false,
  children,
}) {
  const [open, setOpen] = useState(false);
  const { mode, chart, onOpen } = useChartMode();
  if (mode === "detail" && chart && explain !== chart) return null;
  const preview = mode === "preview";
  const height = scaledHeight(baseHeight, mode);
  const wide = mode === "detail" ? true : baseWide;

  const failed = states.find((state) => state.status === "error");
  const loading = states.some((state) => state.status === "loading");
  const showBody = !failed && !loading && !empty;
  const article = explain && !preview ? EXPLAIN[explain] : null;

  let body = <ChartBoundary resetKeys={states.map((state) => state.data)}>{children}</ChartBoundary>;
  if (failed) body = <p className="card-state alert">Couldn't load this: {failed.error.message}</p>;
  else if (loading) {
    body = height === "auto" ? <CardLoading shape="rows" /> : <CardLoading shape="chart" height={height} />;
  }
  else if (empty) body = <p className="card-state">{emptyText}</p>;

  return (
    <figure className={`card${wide ? " wide" : ""}${preview ? " preview" : ""}`} data-explain={explain}>
      <figcaption>
        <div className="card-head">
          <h2>{title}</h2>
          {article && (
            <Button size="small" variant="text" color="secondary" onClick={() => setOpen(true)}>
              Learn more
            </Button>
          )}
        </div>
        {note && !preview && <p className="card-note">{note}</p>}
        {!failed && !loading && results.length > 0 && <Results items={results} />}
        {showBody && !preview && toolbar}
        {showBody && !preview && legend && legend.length > 0 && (
          <Legend items={legend} hidden={hidden} onToggle={onToggle} />
        )}
      </figcaption>
      <div
        className={showBody && height !== "auto" ? "card-body grows" : "card-body"}
        style={{ minHeight: showBody && height !== "auto" ? height : undefined }}
      >
        {body}
      </div>
      {!failed && !loading && footer}
      {preview && explain && onOpen && (
        <ButtonBase className="card-open" aria-label={`Open ${title} in full`} onClick={() => onOpen(explain)} />
      )}
      {article && (
        <Dialog open={open} onClose={() => setOpen(false)} maxWidth="sm" fullWidth>
          <DialogTitle>{article.title ?? title}</DialogTitle>
          <IconButton
            aria-label="Close"
            onClick={() => setOpen(false)}
            sx={{ position: "absolute", right: 12, top: 12, border: 0 }}
          >
            <CloseIcon fontSize="small" />
          </IconButton>
          <DialogContent className="explain">
            {article.sections.map((section) => (
              <section key={section.heading}>
                <h3>{section.heading}</h3>
                <p>{section.text}</p>
              </section>
            ))}
            <p className="explain-disclaimer">
              General information, not medical advice. Your own trend matters more than
              anyone else's numbers; ask a doctor about anything that worries you.
            </p>
          </DialogContent>
        </Dialog>
      )}
    </figure>
  );
}

export function Legend({ items, hidden, onToggle }) {
  return (
    <ul className="legend">
      {items.map((item) => {
        const off = hidden?.has(item.id);
        const swatch = (
          <span
            className={`swatch ${item.shape ?? "block"}`}
            style={{ "--swatch": item.color }}
            aria-hidden="true"
          />
        );
        return (
          <li key={item.id ?? item.label}>
            {onToggle && item.id ? (
              <ButtonBase
                className={off ? "legend-item off" : "legend-item"}
                aria-pressed={!off}
                onClick={() => onToggle(item.id)}
              >
                {swatch}
                {item.label}
              </ButtonBase>
            ) : (
              <span className="legend-item static">
                {swatch}
                {item.label}
              </span>
            )}
          </li>
        );
      })}
    </ul>
  );
}
