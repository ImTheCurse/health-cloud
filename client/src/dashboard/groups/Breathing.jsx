import { formatNumber } from "../format.js";
import { ROUTES } from "../routes.js";
import { CHART } from "../theme.js";
import { useData } from "../useData.js";
import { Figures, ReadingBandCard, ReadingsCard, StatCard } from "./common.jsx";
import { latestReading, useHistory } from "./view.js";

const SPO2_BAND = {
  low: "lower_bound_percent",
  mid: "average_percent",
  high: "upper_bound_percent",
};
const SPO2_LABELS = { low: "Lower bound", mid: "Nightly average", high: "Upper bound" };
const BREATHING_FIELDS = [{ field: "breaths_per_minute", label: "Breathing rate", color: CHART.breathing }];

/** The night's average blood oxygen and how far readings strayed from it. */
function nightlyOxygen(daily) {
  const average = latestReading(daily, "average_percent");
  const spread = latestReading(daily, "standard_deviation_percent");
  const results = [];
  if (average !== null) {
    results.push({ label: "Night average", value: `${formatNumber(average, 1)}%`, color: CHART.oxygenNightly });
  }
  if (spread !== null) {
    results.push({ label: "Spread", value: `±${formatNumber(spread, 1)}%`, detail: "around the average", color: CHART.oxygen });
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
      <>
        <StatCard
          title="Blood oxygen"
          explain="oxygen"
          state={oxygen}
          view={view}
          unit="%"
          digits={1}
          color={CHART.oxygen}
          results={nightlyOxygen(oxygenDaily.data)}
        />
        <Figures
          title="Breathing rate"
          explain="breathing"
          states={[breathing]}
          items={[
            {
              label: "That night",
              value: latestReading(breathing.data, "breaths_per_minute"),
              digits: 1,
              detail: "breaths/min",
              color: CHART.breathing,
            },
          ]}
        />
      </>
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
