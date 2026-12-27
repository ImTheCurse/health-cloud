// Published ranges a day's figures are compared with, some by age and sex.
// Sources and their limits are in docs/charting.md, "Normal ranges".

import { RATING } from "./theme.js";

const MALE = "male";
const FEMALE = "female";

// Resting pulse of US adults, awake and seated, NHANES 1999-2008 (NCHS report
// 41): `[from age, 5th, 25th, 75th, 95th percentile]`.
const RESTING = {
  [MALE]: [
    [16, 52, 61, 78, 92],
    [20, 52, 61, 76, 89],
    [40, 52, 61, 77, 90],
    [60, 50, 60, 75, 91],
    [80, 51, 61, 78, 94],
  ],
  [FEMALE]: [
    [16, 58, 69, 85, 99],
    [20, 57, 66, 82, 95],
    [40, 56, 64, 79, 92],
    [60, 56, 64, 78, 92],
    [80, 56, 64, 77, 93],
  ],
};

// RMSSD at 6-7 am, Fitbit users, Natarajan 2019: `[age, 25th, 75th percentile]`.
const HRV = {
  [MALE]: [
    [20, 45, 96],
    [25, 35, 79],
    [30, 34, 71],
    [35, 31, 62],
    [40, 27, 54],
    [45, 25, 48],
    [50, 23, 42],
    [55, 21, 39],
    [60, 20, 37],
  ],
  [FEMALE]: [
    [20, 37, 85],
    [25, 32, 73],
    [30, 31, 67],
    [35, 29, 60],
    [40, 26, 52],
    [45, 24, 46],
    [50, 22, 42],
    [55, 22, 40],
    [60, 21, 38],
  ],
};

const ADULT = 18;
const OLDER_ADULT = 65;
const MINUTE = 1 / 60;

/** One sex's limits, or, where it was not said, the widest that cover both. */
function limitsFor(table, sex, rowOf) {
  const rows = (table[sex] ? [table[sex]] : Object.values(table)).map((list) => rowOf(list).slice(1));
  return rows[0].map((_, index) => {
    const values = rows.map((row) => row[index]);
    return index < rows[0].length / 2 ? Math.min(...values) : Math.max(...values);
  });
}

function restingScale({ age, sex }) {
  if (age < RESTING[MALE][0][0]) return null;
  const [p5, p25, p75, p95] = limitsFor(RESTING, sex, (rows) => rows.findLast(([from]) => age >= from));
  const min = p5 - 10;
  return {
    min,
    max: p95 + 10,
    bands: [
      { label: "Superior", from: min, range: `under ${p5}`, color: RATING.superior },
      { label: "Excellent", from: p5, range: `${p5}–${p25 - 1}`, color: RATING.excellent },
      { label: "Good", from: p25, range: `${p25}–${p75}`, color: RATING.good },
      { label: "Fair", from: p75 + 1, range: `${p75 + 1}–${p95}`, color: RATING.fair },
      { label: "Poor", from: p95 + 1, range: `over ${p95}`, color: RATING.poor },
    ],
  };
}

function hrvScale({ age, sex }) {
  if (age < ADULT) return null;
  const nearest = (rows) => rows.reduce((best, row) => (Math.abs(row[0] - age) < Math.abs(best[0] - age) ? row : best));
  const [p25, p75] = limitsFor(HRV, sex, nearest);
  return {
    min: 0,
    max: p75 + p25,
    bands: [
      { label: "Low", from: 0, range: `under ${p25} ms`, color: RATING.watch },
      { label: "Normal", from: p25, range: `${p25}–${p75} ms`, color: RATING.excellent },
      { label: "Above normal", from: p75 + 0.1, range: `over ${p75} ms`, color: RATING.superior },
    ],
  };
}

// National Sleep Foundation: 7-9 hours, 7-8 from the age of 65.
function sleepScale({ age }) {
  if (age < ADULT) return null;
  const most = age >= OLDER_ADULT ? 8 : 9;
  return {
    min: 4,
    max: 11,
    bands: [
      { label: "Short", from: 4, range: "under 6 h", color: RATING.poor },
      { label: "Slightly short", from: 6, range: "6–7 h", color: RATING.watch },
      { label: "Recommended", from: 7, range: `7–${most} h`, color: RATING.excellent },
      { label: "Long", from: most + MINUTE, range: `over ${most} h`, color: RATING.good },
    ],
  };
}

const OXYGEN_SCALE = {
  min: 85,
  max: 100,
  bands: [
    { label: "Low", from: 85, range: "under 90%", color: RATING.poor },
    { label: "Slightly low", from: 90, range: "90–95%", color: RATING.watch },
    { label: "Normal", from: 95, range: "95% or more", color: RATING.excellent },
  ],
};

const BREATHING_SCALE = {
  min: 9,
  max: 20,
  bands: [
    { label: "Low", from: 9, range: "under 12", color: RATING.watch },
    { label: "Normal", from: 12, range: "12–15", color: RATING.excellent },
    { label: "Above normal", from: 15.1, range: "over 15", color: RATING.watch },
  ],
};

/**
 * Every figure with a normal range. `digits` is how the figure is printed, so
 * a value rounded on screen is rated as the number shown. `personal` ones need
 * the profile. `scaleOf` gives `RatingBar`'s `{ min, max, bands }`, or null
 * where no range was published for that age.
 */
export const NORMS = {
  oxygen: { label: "Blood oxygen", digits: 1, scaleOf: () => OXYGEN_SCALE },
  breathing: { label: "Breathing rate", digits: 1, scaleOf: () => BREATHING_SCALE },
  resting: { label: "Resting heart rate", digits: 0, personal: true, scaleOf: restingScale },
  hrv: { label: "Nightly HRV", digits: 1, personal: true, scaleOf: hrvScale },
  // In hours, from whole minutes, so there is nothing to round.
  sleep: { label: "Time asleep", digits: null, personal: true, scaleOf: sleepScale },
};

/** Who to compare with on `day` (an ISO date). Only the birth year is known, so the age can be a year out. */
export function personOn(profile, day) {
  return { age: Number(day.slice(0, 4)) - profile.birth_year, sex: profile.sex };
}
