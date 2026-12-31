import Button from "@mui/material/Button";
import { useEffect, useMemo, useRef, useState } from "react";

import { useChartMode } from "../chartMode.js";
import { formatStretch } from "./zoom.js";

// A press that moves less than this is a click, not a selection.
const DRAG_PX = 5;

// On the whole page while the button is down, so the pointer keeps its shape
// where the drag leaves the chart.
const SELECTING = "time-zoom-selecting";
// On the chart while the pointer is where a selection can start.
const READY = "time-zoom-ready";

/**
 * Lets a chart be zoomed by dragging across it with the mouse. The chart shows
 * the time between the press and the release until "Reset zoom". Only on a
 * chart's own page: a preview draws the whole range.
 *
 * - `from`, `to`: the whole range, as Dates or as plain numbers.
 * - `margin`: the chart's own, to tell its plot from its axes.
 * - `accepts(from, to)`: whether a stretch has enough in it to draw. One that
 *   does not leaves the chart as it is.
 * - `timeAt(fraction, shown)`: the time at a fraction of the plot's width, for
 *   an axis that is not linear in time.
 * - `daily`, `format(from, to)`: how the stretch is written beside the button.
 * - `children({ from, to, zoomed })`: draws the chart over that stretch.
 */
export default function TimeZoom(props) {
  const { mode, resolution } = useChartMode();
  if (mode === "preview") return props.children({ from: props.from, to: props.to, zoomed: false });
  // Another bucket size starts from the whole range again.
  return <Zoomable key={resolution} {...props} />;
}

function linearTimeAt(fraction, { from, to }) {
  const time = Number(from) + fraction * (to - from);
  return from instanceof Date ? new Date(time) : time;
}

function Zoomable({ from, to, margin, accepts, timeAt = linearTimeAt, daily = false, format, children }) {
  const [stretch, setStretch] = useState(null);
  const [selection, setSelection] = useState(null);
  const plot = useRef(null);
  const stopTracking = useRef(null);
  const dragged = useRef(false);

  useEffect(() => () => stopTracking.current?.(), []);

  const shown = useMemo(
    () => (stretch ? { ...stretch, zoomed: true } : { from, to, zoomed: false }),
    [stretch, from, to],
  );
  // Held while the selection moves: redrawing a day of minutes takes longer
  // than the mouse takes to move again.
  const chart = useMemo(() => children(shown), [children, shown]);

  /** Where the pointer is across the plot, or null over the axes and margins. */
  const locate = (event) => {
    const box = plot.current.getBoundingClientRect();
    const left = box.left + margin.left;
    const width = box.width - margin.left - margin.right;
    const start = event.clientX - left;
    const y = event.clientY - box.top;
    if (start < 0 || start > width || y < margin.top || y > box.height - margin.bottom) return null;
    return { left, width, start };
  };

  // Set on the element, not in state, so hovering never redraws the chart.
  const hover = (event) => plot.current.classList.toggle(READY, locate(event) !== null);

  const press = (event) => {
    dragged.current = false;
    if (event.button !== 0) return;
    const place = locate(event);
    if (!place) return;
    const { left, width, start } = place;
    // Keeps the drag from selecting the page's text.
    event.preventDefault();

    const offsetOf = (moved) => Math.min(width, Math.max(0, moved.clientX - left));
    const stop = () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", release);
      stopTracking.current = null;
      document.documentElement.classList.remove(SELECTING);
      setSelection(null);
    };
    const move = (moved) => {
      // The button came up where the page could not see it.
      if (!(moved.buttons & 1)) return stop();
      const end = offsetOf(moved);
      if (!dragged.current && Math.abs(end - start) < DRAG_PX) return;
      dragged.current = true;
      setSelection({ left: margin.left + Math.min(start, end), width: Math.abs(end - start) });
    };
    const release = (released) => {
      if (released.button !== 0) return;
      stop();
      if (!dragged.current) return;
      const [first, last] = [start, offsetOf(released)].sort((a, b) => a - b);
      const next = { from: timeAt(first / width, shown), to: timeAt(last / width, shown) };
      if (next.from < next.to && accepts(next.from, next.to)) setStretch(next);
    };
    stopTracking.current?.();
    stopTracking.current = stop;
    document.documentElement.classList.add(SELECTING);
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", release);
  };

  // The browser ends a drag with a click, which would open the day under it.
  const swallowClick = (event) => {
    if (dragged.current) event.stopPropagation();
    dragged.current = false;
  };

  return (
    <div className="time-zoom">
      {stretch && (
        <div className="time-zoom-bar">
          <span className="hint">
            {format ? format(stretch.from, stretch.to) : formatStretch(stretch.from, stretch.to, daily)}
          </span>
          <Button size="small" variant="outlined" color="primary" onClick={() => setStretch(null)}>
            Reset zoom
          </Button>
        </div>
      )}
      <div className="time-zoom-plot" ref={plot} onMouseMove={hover} onMouseDown={press} onClickCapture={swallowClick}>
        {chart}
        {selection && (
          // Covers the chart, so nothing under the drag shows its tooltip.
          <div className="time-zoom-cover">
            <div
              className="time-zoom-selection"
              style={{ ...selection, top: margin.top, bottom: margin.bottom }}
            />
          </div>
        )}
      </div>
    </div>
  );
}
