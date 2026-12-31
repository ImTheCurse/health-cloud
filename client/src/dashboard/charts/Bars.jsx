import { ResponsiveBar, ResponsiveBarCanvas } from "@nivo/bar";
import { useMemo, useState } from "react";

import { usePreview } from "../chartMode.js";
import { formatDay, formatDayTime, formatNumber } from "../format.js";
import { useDarkMode } from "../../themeMode.js";
import { HOVER, nivoTheme, REFERENCE, resolveColor, resolveTheme } from "../theme.js";
import { barLabel, barTicks } from "./axis.js";
import { ReferenceLines, Tag } from "./Reference.jsx";
import { summarize } from "./stats.js";
import TimeZoom from "./TimeZoom.jsx";
import { barEnd, barsWithin, barTimeAt } from "./zoom.js";

const MARGIN = { top: 26, right: 16, bottom: 30, left: 52 };

// Past this many bars SVG gets slow to hover; canvas draws them instead, without
// the overlays.
const CANVAS_FROM = 400;

/** The gap between bars, as a share of a bar's step. */
const paddingOf = (rows) => (rows.length > 60 ? 0.08 : 0.25);

/**
 * Bars over time, single or stacked, with the dashed average, max and min of
 * the bar totals, the extreme bars labelled, and a shaded column on hover.
 *
 * - `keys`: `[{ key, label, color }]`, stacked bottom to top.
 * - `hidden`: legend ids switched off: keys, and "avg", "max", "min".
 * - `spacers`: keys drawn invisible, such as the lead-in of a floating bar.
 * - `colorFor(bar)`: overrides the colour per bar, such as by sign.
 * - `layers`: extra SVG layers drawn above the bars.
 */
export default function Bars(props) {
  const { rows, keys, hidden, spacers } = props;
  const daily = props.daily ?? rows.every((row) => row.key.length === 10 || row.key.endsWith("T00:00"));
  if (rows.length === 0) return <BarChart {...props} daily={daily} />;

  const drawn = keys.filter((k) => !hidden?.has(k.key) && !spacers?.includes(k.key));
  const accepts = (from, to) => {
    const bars = barsWithin(rows, from, to);
    return bars.length > 1 && bars.some((row) => drawn.some((k) => row[k.key]));
  };
  const timeAt = (fraction, { from, to }) => {
    const bars = barsWithin(rows, from, to);
    return barTimeAt(bars, fraction, paddingOf(bars));
  };
  return (
    <TimeZoom
      from={rows[0].x}
      to={barEnd(rows, rows.length - 1)}
      margin={MARGIN}
      daily={daily}
      accepts={accepts}
      timeAt={timeAt}
    >
      {(shown) => <BarChart {...props} {...shown} daily={daily} />}
    </TimeZoom>
  );
}

function BarChart({
  rows: allRows,
  from,
  to,
  zoomed = false,
  keys,
  hidden,
  spacers = [],
  digits = 0,
  unit = "",
  format,
  colorFor,
  layers: extraLayers = [],
  minValue = "auto",
  maxValue = "auto",
  reverse = false,
  yFormat,
  yTicks = 4,
  daily: isDaily,
  references = true,
  onDay,
}) {
  const rows = useMemo(
    () => (zoomed ? barsWithin(allRows, from, to) : allRows),
    [allRows, zoomed, from, to],
  );
  const [hovered, setHovered] = useState(null);
  const shown = useMemo(() => keys.filter((k) => !hidden?.has(k.key)), [keys, hidden]);
  const colors = useMemo(() => Object.fromEntries(keys.map((k) => [k.key, k.color])), [keys]);
  const labels = useMemo(() => Object.fromEntries(keys.map((k) => [k.key, k.label])), [keys]);
  const rowByKey = useMemo(() => new Map(rows.map((row) => [row.key, row])), [rows]);

  const formatValue = format ?? ((value) => `${formatNumber(value, digits)}${unit}`);
  const formatShort = (value) => formatNumber(value, digits);

  // Statistics over the bars that have something in them: an empty hour is a
  // gap in the record, not a measured zero.
  const totals = useMemo(
    () =>
      rows.map((row) =>
        shown.filter((k) => !spacers.includes(k.key)).reduce((sum, k) => sum + (row[k.key] ?? 0), 0),
      ),
    [rows, shown, spacers],
  );
  const preview = usePreview();
  const stats = useMemo(
    () => (references && !preview ? summarize(totals.filter((total) => total > 0)) : null),
    [references, preview, totals],
  );

  const canvas = rows.length > CANVAS_FROM;
  const Chart = canvas ? ResponsiveBarCanvas : ResponsiveBar;
  // Read so that a canvas, whose colours are fixed once drawn, redraws when the page changes.
  const dark = useDarkMode();
  const theme = useMemo(
    () => (canvas ? resolveTheme() : nivoTheme),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [canvas, dark],
  );

  const layers = useMemo(() => {
    if (canvas) return undefined;
    const overlay = stats ? [Overlay(stats, totals, rows, hidden, formatShort, unit, reverse)] : [];
    return ["grid", HoverColumn(hovered), "axes", "bars", ...extraLayers, ...overlay];
    // formatShort only reads `digits`.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [canvas, stats, totals, rows, hidden, digits, unit, reverse, hovered, extraLayers]);

  return (
    <Chart
      data={rows}
      keys={shown.map((k) => k.key)}
      indexBy="key"
      theme={theme}
      margin={MARGIN}
      padding={paddingOf(rows)}
      innerPadding={shown.length > 1 && rows.length <= 60 ? 1 : 0}
      groupMode="stacked"
      valueScale={{ type: "linear", min: minValue, max: maxValue, reverse }}
      colors={(bar) => {
        if (spacers.includes(bar.id)) return "transparent";
        const color = colorFor ? colorFor(bar) : colors[bar.id];
        return canvas ? resolveColor(color) : color;
      }}
      borderRadius={rows.length <= 60 ? 2 : 0}
      enableLabel={false}
      enableGridY
      gridYValues={yTicks}
      axisLeft={{ tickSize: 0, tickPadding: 6, tickValues: yTicks, format: yFormat }}
      axisBottom={{
        tickSize: 4,
        tickPadding: 4,
        tickValues: barTicks(rows, preview ? 4 : 8),
        format: (key) => barLabel(key, rows),
      }}
      layers={layers}
      onMouseEnter={(bar) => setHovered(bar.indexValue)}
      onMouseLeave={() => setHovered(null)}
      tooltip={({ id, value, indexValue }) => {
        if (spacers.includes(id)) return null;
        const row = rowByKey.get(indexValue);
        if (!row) return null;
        const parts = shown.filter((k) => !spacers.includes(k.key) && row[k.key]);
        return (
          <div className="tip">
            <strong>{isDaily ? formatDay(row.x) : formatDayTime(row.x)}</strong>
            {parts.length > 1 ? (
              parts.map((k) => (
                <div key={k.key} className={k.key === id ? "tip-row current" : "tip-row"}>
                  <span className="swatch block" style={{ "--swatch": colors[k.key] }} />
                  {labels[k.key]}: <b>{formatValue(row[k.key], row)}</b>
                </div>
              ))
            ) : (
              <div className="tip-row">
                <span className="swatch block" style={{ "--swatch": colors[id] }} />
                <b>{formatValue(value, row)}</b>
              </div>
            )}
          </div>
        );
      }}
      onClick={(bar) => {
        const row = rowByKey.get(bar.indexValue);
        if (onDay && row) onDay(row.day);
      }}
      animate={false}
      role="img"
    />
  );
}

/** A soft column behind the hovered bar. */
function HoverColumn(hoveredKey) {
  return function Hover({ bars, innerHeight }) {
    if (hoveredKey === null) return null;
    const bar = bars.find((candidate) => candidate.data.indexValue === hoveredKey);
    if (!bar) return null;
    const width = Math.max(bar.width + 6, 10);
    return (
      <rect
        x={bar.x + bar.width / 2 - width / 2}
        y={0}
        width={width}
        height={innerHeight}
        fill={HOVER}
        pointerEvents="none"
      />
    );
  };
}

/** Reference lines over the bars, and the tallest and shortest bar labelled. */
function Overlay(stats, totals, rows, hidden, format, unit, reverse) {
  const maxIndex = totals.indexOf(stats.max);
  const minIndex = totals.findIndex((total) => total === stats.min && total > 0);
  return function BarOverlay({ bars, yScale, innerWidth, innerHeight }) {
    const centre = (index) => {
      const bar = bars.find((candidate) => candidate.data.indexValue === rows[index]?.key);
      return bar ? bar.x + bar.width / 2 : null;
    };
    const mark = (index, color, value) => {
      const x = centre(index);
      if (x === null) return null;
      const y = yScale(value);
      return (
        <Tag x={x} y={reverse ? y + 12 : y - 12} anchor="middle" color={color}>
          {`${format(value)}${unit}`}
        </Tag>
      );
    };
    return (
      <g>
        <ReferenceLines
          stats={stats}
          hidden={hidden}
          yScale={yScale}
          width={innerWidth}
          height={innerHeight}
          format={format}
        />
        {!hidden?.has("max") && mark(maxIndex, REFERENCE.max, stats.max)}
        {!hidden?.has("min") && minIndex !== maxIndex && mark(minIndex, REFERENCE.min, stats.min)}
      </g>
    );
  };
}
