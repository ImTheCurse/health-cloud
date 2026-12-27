import { formatNumber } from "../format.js";
import { ROUTES } from "../routes.js";
import { CHART } from "../theme.js";
import NormBars from "../NormBars.jsx";
import { useData } from "../useData.js";
import { ReadingBandCard, ReadingsCard, StatCard } from "./common.jsx";
import { latestReading, useHistory } from "./view.js";

const SPO2_BAND = {
  low: "lower_bound_percent",
  mid: "average_percent",
  high: "upper_bound_percent",
};
const SPO2_LABELS = { low: "Lower bound", mid: "Nightly average", high: "Upper bound" };
const BREATHING_FIELDS = [{ field: "breaths_per_minute", label: "Breathing rate", color: CHART.breathing }];

/** The night's blood oxygen, how far readings strayed from it, and breathing rate. */
function nightResults(daily, breathing) {
  const average = latestReading(daily, "average_percent");
  const spread = latestReading(daily, "standard_deviation_percent");
  const rate = latestReading(breathing, "breaths_per_minute");
  const results = [];
  if (average !== null) {
    results.push({ label: "Blood oxygen", value: `${formatNumber(average, 1)}%`, detail: "night average", color: CHART.oxygenNightly });
  }
  if (spread !== null) {
    results.push({ label: "Oxygen spread", value: `±${formatNumber(spread, 1)}%`, detail: "around the average", color: CHART.oxygen });
  }
  if (rate !== null) {
    results.push({ label: "Breathing rate", value: formatNumber(rate, 1), detail: "breaths/min", color: CHART.breathing });
  }
  return results;
}

export default function Breathing({ view }) {
  const routes = ROUTES.breathing(view);
  const oxygen = useData(...routes.oxygen);
  const oxygenDaily = useData(...routes.oxygenDaily);
  const breathing = useData(...routes.breathing);

  // The 30 days before the range, for each chart's personal range.
  const oxygenBefore = useHistory(ROUTES.breathing, view, "oxygen", { bucketed: true });
  const oxygenDailyBefore = useHistory(ROUTES.breathing, view, "oxygenDaily");
  const breathingBefore = useHistory(ROUTES.breathing, view, "breathing");

  if (view.mode === "day") {
    return (
      <StatCard
        title="Blood oxygen and breathing"
        note="The line is blood oxygen through the day."
        explain="oxygen"
        state={oxygen}
        view={view}
        unit="%"
        digits={1}
        color={CHART.oxygen}
        results={nightResults(oxygenDaily.data, breathing.data)}
        footer={
          <NormBars
            day={view.start}
            values={{
              oxygen: latestReading(oxygenDaily.data, "average_percent"),
              breathing: latestReading(breathing.data, "breaths_per_minute"),
            }}
          />
        }
        wide
      />
    );
  }

  return (
    <>
      <StatCard
        title="Blood oxygen"
        note="SpO₂ samples, mostly taken in sleep."
        explain="oxygen"
        state={oxygen}
        view={view}
        unit="%"
        digits={1}
        color={CHART.oxygen}
        personal={{ history: oxygenBefore, notes: "oxygen" }}
      />
      <ReadingBandCard
        title="Nightly blood oxygen"
        note="Google's nightly average; hover for its lower and upper bound."
        explain="oxygenNightly"
        state={oxygenDaily}
        view={view}
        fields={SPO2_BAND}
        labels={SPO2_LABELS}
        unit="%"
        digits={1}
        color={CHART.oxygenNightly}
        personal={{ history: oxygenDailyBefore, notes: "oxygenNightly" }}
      />
      <ReadingsCard
        title="Breathing rate"
        note="Breaths per minute, one figure a day."
        explain="breathing"
        state={breathing}
        view={view}
        fields={BREATHING_FIELDS}
        digits={1}
        personal={{ history: breathingBefore, notes: "breathing" }}
      />
    </>
  );
}
