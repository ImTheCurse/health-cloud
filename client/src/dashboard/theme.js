// Chart colours and the nivo theme. Each is a custom property of colors.css, so
// the browser swaps them all between light and dark. SVG and CSS take them as
// they are; a canvas cannot, and needs `resolveColor`.

export const INK = "var(--ink)";
export const INK_SOFT = "var(--ink-soft)";
export const RULE = "var(--rule)";
export const SURFACE = "var(--card)";
export const EMPTY = "var(--empty)";
export const HOVER = "var(--hover)";
/** Behind text and inside rings drawn over a chart. */
export const PLATE = "var(--plate)";

// Each chart has a colour of its own, the same at every range and bucket size,
// and no two charts on one tab share one. Kept off the zone, stage and
// reference-line colours below where those share a tab.
export const CHART = {
  heartRate: "var(--pink)",
  resting: "var(--navy)",
  variability: "var(--orange)",
  nightlyHrv: "var(--brown)",
  deepSleepHrv: "var(--olive)",
  nonRemHeartRate: "var(--rose)",
  entropy: "var(--slate)",

  sleepTiming: "var(--brown)",
  breathingNight: "var(--pink)",

  oxygen: "var(--blue)",
  oxygenNightly: "var(--navy)",
  breathing: "var(--green)",

  steps: "var(--orange)",
  distance: "var(--blue)",
  floors: "var(--brown)",
  sedentary: "var(--slate)",

  exerciseMinutes: "var(--green)",
  runs: "var(--orange)",
  pace: "var(--pink)",
  weeklyDistance: "var(--blue)",
  hrr60: "var(--pink)",
  hrr120: "var(--navy)",
  drift: "var(--violet)",

  energy: "var(--orange)",
  water: "var(--blue)",
  vo2: "var(--green)",
  runVo2: "var(--pink)",
  height: "var(--slate)",
};

// The intensity scale, the same wherever zones appear: light blue, moderate
// green, vigorous yellow, peak red. Every use also names the zone, so colour
// is never the only cue.
export const ZONE = {
  LIGHT: "var(--blue)",
  MODERATE: "var(--green)",
  VIGOROUS: "var(--yellow)",
  PEAK: "var(--red)",
};
// Google's Active Zone Minutes name the same scale differently.
export const AZM_ZONE = { FAT_BURN: ZONE.MODERATE, CARDIO: ZONE.VIGOROUS, PEAK: ZONE.PEAK };
export const ACTIVITY_LEVEL = {
  SEDENTARY: "var(--grey)",
  LIGHTLY_ACTIVE: ZONE.LIGHT,
  MODERATELY_ACTIVE: ZONE.MODERATE,
  VERY_ACTIVE: ZONE.PEAK,
};

export const STAGE = {
  DEEP: "var(--navy)",
  LIGHT: "var(--sky)",
  REM: "var(--violet)",
  AWAKE: "var(--orange)",
};

// The dashed reference lines every chart can show.
export const REFERENCE = {
  avg: "var(--average)",
  max: "var(--highest)",
  min: "var(--lowest)",
};

// Your personal range: a light green band, and the ring on a day outside it,
// blue on the good side and orange on the side to watch.
export const PERSONAL_BAND = "var(--personal-band)";
export const PERSONAL_SWATCH = "var(--personal-swatch)";
export const PERSONAL_TONE = { good: "var(--blue)", watch: "var(--personal-watch)" };

// A whole beside its parts: a run and its halves, a night and its stages.
export const WHOLE = "var(--teal)";

// The averages of a run's two halves on the drift chart.
export const HALF = { first: "var(--half-first)", second: "var(--half-second)" };

// A rated scale: orange for the band to watch, then blues, stronger for better.
export const RATING = {
  poor: "var(--rating-poor)",
  watch: "var(--rating-watch)",
  fair: "var(--rating-fair)",
  good: "var(--rating-good)",
  excellent: "var(--rating-excellent)",
  superior: "var(--rating-superior)",
};

export const FELL_ASLEEP = "var(--violet)";
export const WOKE_UP = "var(--yellow)";

// Categorical slots for things with no fixed colour, such as exercise types.
export const SERIES = ["var(--blue)", "var(--orange)", "var(--aqua)"];
export const OTHER = "var(--grey)";

// One hue for magnitude, least to most: heatmap cells, calendar days.
export const SEQUENTIAL = [
  "var(--scale-a)",
  "var(--scale-b)",
  "var(--scale-c)",
  "var(--scale-d)",
  "var(--scale-e)",
  "var(--scale-f)",
  "var(--scale-g)",
];

// Two poles for a value either side of a baseline.
export const BELOW = "var(--blue)";
export const ABOVE = "var(--red)";

export const nivoTheme = {
  background: "transparent",
  text: {
    fontFamily: '"IBM Plex Sans", system-ui, sans-serif',
    fontSize: 12,
    fill: INK_SOFT,
  },
  axis: {
    domain: { line: { stroke: "transparent" } },
    ticks: {
      line: { stroke: RULE, strokeWidth: 1 },
      text: { fill: INK_SOFT, fontSize: 12 },
    },
    legend: { text: { fill: INK_SOFT, fontSize: 12 } },
  },
  grid: { line: { stroke: RULE, strokeWidth: 1, strokeOpacity: 0.6 } },
  crosshair: { line: { stroke: INK, strokeWidth: 1, strokeOpacity: 0.5 } },
  tooltip: {
    container: {
      background: PLATE,
      color: INK,
      fontSize: 13,
      borderRadius: 2,
      boxShadow: "0 2px 10px var(--shadow)",
      padding: "7px 10px",
    },
  },
};

/** The sequential step for `value` between `min` and `max`. */
export function sequentialColor(value, min, max) {
  if (value === null || value === undefined) return EMPTY;
  const span = max - min || 1;
  const position = Math.min(Math.max((value - min) / span, 0), 1);
  return SEQUENTIAL[Math.min(Math.floor(position * SEQUENTIAL.length), SEQUENTIAL.length - 1)];
}

/** The plain colour a custom property stands for now, for drawing on a canvas. */
export function resolveColor(color) {
  const name = /^var\((--[a-z-]+)\)$/.exec(color)?.[1];
  return name ? getComputedStyle(document.documentElement).getPropertyValue(name).trim() : color;
}

/** `nivoTheme` in plain colours, for a canvas chart. */
export function resolveTheme(part = nivoTheme) {
  return Object.fromEntries(
    Object.entries(part).map(([key, value]) => [
      key,
      typeof value === "object" ? resolveTheme(value) : typeof value === "string" ? resolveColor(value) : value,
    ]),
  );
}
