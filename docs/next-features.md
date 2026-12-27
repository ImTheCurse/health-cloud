# Next features

Part of the [health-cloud design context](CONTEXT.md). What to build after the
current build order: heart-rate recovery after exercise, then models that
analyse running and predict the next day. Features 1 and 5 are built; nothing
else here is built or scheduled, and each item needs its own go-ahead.

## Order

Features 3, 4, 7 and 8 are the goal. Features 1, 2 and 5 are small calculations
that come first, because the models and the suggestion use them.

| Priority | # | Feature | Kind | Can start |
| --- | --- | --- | --- | --- |
| ✅ | 1 | [Heart-rate recovery after exercise](#1-heart-rate-recovery-after-exercise) | Calculation | **Done** 2026-12-24, in `v0.1.6` |
| 1 | 2 | [Long-run warning](#2-long-run-warning) | Rule | Now |
| ✅ | 5 | [Heart-rate drift in long runs](#5-heart-rate-drift-in-long-runs) | Calculation | **Done** 2026-12-27, in `v0.1.7` |
| 2 | 4 | [Expected heart rate for a run](#4-expected-heart-rate-for-a-run) | Model | At about 40 runs |
| 2 | 3 | [Next-morning recovery](#3-next-morning-recovery) | Model | At about 90 nights |
| 3 | 7 | [Race-time estimate](#7-race-time-estimate) | Model | After a few hard efforts or races |
| 4 | 8 | [Suggestion for tomorrow's run](#8-suggestion-for-tomorrows-run) | Rules over 2, 3 and 4, sent as a notification | After those work |

Three of these are not machine learning, on purpose: where a formula answers the
question, a model only adds error. The night and run counts are judgement, not
figures from the research.

One person's data is small. Every choice below follows from that: few inputs,
simple models, and nothing shown until it beats a plain guess.

## 1. Heart-rate recovery after exercise

**Done.** Released in `v0.1.6`.

**What it is.** How many beats per minute the heart rate falls in the first
minute (HRR60) and first two minutes (HRR120) after a run ends.

**Why build it.** The fall is driven by the nervous system switching from effort
to rest. It is faster in trained people, and most long-term studies saw it
improve along with training status [1]. It needs no new data. It is also an
input for models 3 and 4.

**How far to trust it.** As a trend over weeks, not a score for one run. A later
review of running-based sports found the results inconclusive for tracking
aerobic fitness [2], and the first review asks for better standardisation.

**How it is calculated** (`server/aggregation/recovery.py`):

- The run stops at its `STOP` event, or at the end of the session when it has no
  events. Steps cannot time the stop: they arrive in one-minute windows.
- Steps check that running lasted until then: a minute at 130 steps or more has
  to hold the stop or end within the minute before it. A run that ended well
  before its session is not measured.
- Walking afterwards is allowed. Running on is not: it rules out HRR60, HRR120 or
  both, by when it happens.
- The heart rate at the end is the mean of the last 15 seconds, and the later
  readings are the means of the 15 seconds around 60 and 120 seconds. Each needs
  at least 3 samples, and one can be missing without losing the other.
- A run ending below 130 bpm is not measured. Stopping at 175 bpm gives a bigger
  fall than stopping at 140, so the ending heart rate is returned with the result.
- Reads keep to the sources every other route reads, so `FITBIT` runs only.
- **Computed on each read, not stored.** Only the few minutes around each run's
  end are decrypted, so there is no table to rebuild when data arrives late.

**On the dashboard.** The Exercise tab's Recovery sub-tab: see
[Charting](charting.md#recovery).

## 2. Long-run warning

**What it predicts.** Whether a planned distance is a risky jump.

**Why build it.** The strongest evidence on this list. In 5,205 runners over 18
months, a run more than 10% longer than the longest of the past 30 days came
with more overuse injuries: hazard ratios of 1.64 for 10–30% longer, 1.52 for
30–100% and 2.28 for more than double [3]. The popular acute:chronic workload
ratio did not show higher risk as it rose, so it is not worth building.

**Why a rule.** The finding is already a threshold. `longest run in 30 days ×
1.1` is the whole feature, and it can be checked by eye.

**Limits.** An observed link, not proof of cause, and injuries were
self-reported.

## 3. Next-morning recovery

**What it predicts.** Tomorrow morning's HRV and resting heart rate, as a range.

**Why build it.** It answers the question asked: what will today do to tomorrow?
The closest study followed 43 endurance athletes for 12 weeks and predicted the
next day's HRV change with an error of 0.22, against 0.29 for a plain baseline
[4]. A real gain, and a modest one.

**Model.** Ridge or LASSO regression; LASSO was the best group model in that
study. Not a neural network: a few hundred nights cannot train one.

| Input | Why it earns its place |
| --- | --- |
| HRV over the last 1, 2 and 7 days, and its 7-day average | The five strongest HRV predictors in the study were all recent HRV values [4] |
| Last night's resting heart rate | The same signal from a second, steadier measurement |
| Today's load: minutes in zone × zone weight | The main thing a runner controls. Already calculated for the exercise chart |
| Load over the last 7 days | Fatigue builds over days, not one run |
| Hours from the end of the run to sleep | A late hard run leaves less time to settle |
| Sleep length and timing | Directly affects the night being predicted |
| HRR60 of today's run | Tests whether feature 1 carries next-day information |

The inputs the study supports are the HRV ones. The rest are reasonable guesses,
and any that do not lower the error are dropped.

**Limits.** In the study, accuracy for individuals varied more than fivefold
[4]. It may simply not work for one person, and the baseline test below is there
to say so. Perceived recovery depended on soreness, stress and sleep quality,
which a watch cannot record; see [data to start
collecting](#data-to-start-collecting-now).

## 4. Expected heart rate for a run

**What it predicts.** The average heart rate a run *should* have had, given its
pace, length, hills and heat. The useful figure is the difference: consistently
lower than expected means getting fitter; suddenly higher can mean fatigue, heat
or illness.

**Why build it.** Pace alone misleads, because a hot or hilly run is slower at
the same effort. The existing aerobic-efficiency chart plots pace against heart
rate but cannot separate fitness from conditions. Apple's researchers predicted
heart rate through a workout from speed, steps and elevation, with a median error
of 6.1 bpm per workout, and found that high temperatures can raise heart rate by
10% [5].

**Model.** Linear regression on one row per run. Apple's model learned from many
people's workouts; tens of runs need something far smaller.

| Input | Why it earns its place |
| --- | --- |
| Average pace | The main driver of effort |
| Duration | Heart rate creeps up in longer runs (feature 5) |
| Elevation gain per km | Hills raise effort at the same pace. Known only for runs recorded with GPS |
| Temperature and humidity | Heat raises heart rate at the same pace [5]. Not collected yet |
| That morning's resting heart rate | Accounts for the day's starting point |

The date is left out on purpose: fitness changing over time is what the
difference is meant to show.

## 5. Heart-rate drift in long runs

**Done.** Released in `v0.1.7`.

**What it is.** How much heart rate rises relative to pace as a run goes on: the
ratio of heart rate to speed in the second half against the first.

**Why build it.** It measures durability, which average pace hides. In about
82,000 marathon runners, the ratio began to climb at around 25 km on average, and
those whose ratio climbed later and less ran better marathons. Adding it to a
performance model cut the prediction error from 6.45% to 5.16% [6].

**How it is calculated** (`server/aggregation/drift.py`):

- Runs of 45 minutes or more only. The first 10 minutes are left out, while heart
  rate is still rising, and the rest is split into two halves of equal time.
- Drift is mean heart rate over mean speed in the second half against the first,
  as a percentage. Pace comes from one-minute `distance` windows.
- Minutes under 130 steps are left out. A run is not measured when they are more
  than 10% of the time, when pace varies by more than 10% (standard deviation
  over mean), or when over 10% of the running minutes lack heart rate.
- **Computed on each read, not stored.** Only the samples inside long runs are
  decrypted, a small share of what is recorded, so no summary table is needed.

**The bands.** Under 5% steady, 5–10% some drift, above that high: a coaching rule
of thumb for steady aerobic runs [13], not a research cutoff.

**Limits.** Heat also causes drift, so show the temperature beside it once it is
collected. Where the watch estimates distance from steps, a real change of pace
can be partly hidden.

**On the dashboard.** The Exercise tab's Drift sub-tab: see
[Charting](charting.md#drift).

## 7. Race-time estimate

**What it predicts.** A finish time for 5 km up to a marathon.

**Why build it.** It sets training paces and shows progress in terms a runner
cares about. Critical speed, estimated from the fastest stretches in ordinary
training, explained about 70% of the differences in marathon time among more than
25,000 recreational runners, with an error of about 8% [9].

**Model.** The critical-speed formula fitted to best efforts over 400 m, 800 m
and 5 km, the combination that worked best in that study.

**Limits.** An 8% error is about 19 minutes on a four-hour marathon, so it is
shown as a range. It needs real hard efforts; easy runs only give a lower bound.
Pace within a run has to come from the `distance` intervals, so check first that
they are fine-grained enough for 400 m.

## 8. Suggestion for tomorrow's run

**What it gives.** Rest, easy, or hard is fine, with the reason, as a
notification the evening before, once the day's runs are in.

**Why build it.** It turns the rest into a decision. Adjusting training to daily
HRV gave a small improvement in VO₂ max in one pooled analysis [10]. Another
found no significant gain in performance, though fewer people failed to improve
[11].

**Why rules.** A model would need to know which advice turned out well, and
nothing records that. Rules can also explain themselves: "easy: HRV below your
normal range, and 18 km yesterday".

**Inputs.** The long-run warning (2), the forecast for the next morning (3) and
how far the latest runs sat above or below their expected heart rate (4).

**Notifications.** The same push channel as the alerts on token expiry in step 11
of the build order, so it is built once. One notification a day at most, and none
when the answer is "as planned".

## Turned down for now

- **An injury-prediction model.** The best-known study reached an AUC of 0.72
  (0.5 is a coin toss) with seven years of logs from a whole team [12]. One
  runner has too few injuries to learn from. The long-run warning uses the same
  kind of evidence without training anything.
- **An unusual-morning alert:** distance from the personal normal across resting
  heart rate, HRV, skin temperature and breathing rate. Studies found resting heart
  rate and skin temperature rising around illness [7], and a fever model caught
  half of the cases with a 0.8% false-alarm rate [8]. Left out because checking its
  alerts depends on keeping a note of every illness, and features 3 and 4 already
  show a tired or ill day in their own way.
- **Neural networks** for any of the above, until there are years of data.
- **A single readiness score.** It hides which measurement moved.

## Rules for every model

- **Beat a plain guess or stay off the dashboard.** For HRV the guess is the
  7-day average; for a run, the average at that pace. Both errors are reported.
- **Test on the future only.** Train on the past and predict the next day, moving
  forward one day at a time. Shuffling days lets the model see the future.
- **Show a range, not one number.**
- **Use only what was known at the time.** The next morning's sleep data must not
  reach a prediction made the evening before.
- **Store each prediction when it is made**, so accuracy is measured on what was
  shown. Predictions are health data and are
  [encrypted](encryption.md) like the rest.

## Data to start collecting now

How a day felt, injuries and illness, and GPS cannot be filled in later, so those
come first. Past weather can be looked up for a known place, and old race results
entered by hand:

| Data | Needed by | How |
| --- | --- | --- |
| Effort, soreness and stress, 1–10 | 3, 8 | One tap each day. Soreness and stress were among the top predictors of perceived recovery [4] |
| Injury or illness, with dates | 2, 8 | A note on the day. The only way to check whether the warnings were right |
| Temperature and humidity at each run | 4, 5 | A weather service. Needs a location, which is private: decide how coarse it can be |
| Race results | 7 | Entered by hand |
| GPS and elevation | 4, 7 | Start runs in the Google Health app, which records GPS. Strava's data export holds older runs with GPS |

## Sources

Figures come from the papers' abstracts or published summaries, except [4],
which was read directly. Check the full paper before building on a number.

1. Daanen et al., 2012, [heart-rate recovery and training status, systematic
   review](https://research.vu.nl/ws/files/3163042/292221.pdf)
2. [Running-based fitness monitoring, systematic
   review](https://pmc.ncbi.nlm.nih.gov/articles/PMC9940993), 2022
3. Frandsen et al., 2025, [How much running is too
   much?](https://pmc.ncbi.nlm.nih.gov/articles/PMC12421110)
4. Rothschild et al., 2024, [Predicting daily
   recovery](https://pmc.ncbi.nlm.nih.gov/articles/PMC11519101/)
5. Apple, 2023, [Personalised heart-rate
   model](https://www.nature.com/articles/s41746-023-00926-4.pdf)
6. Smyth et al., 2022, [Decoupling of heart rate and speed in the
   marathon](https://link.springer.com/article/10.1007/s40279-022-01680-5)
7. Stanford, 2017, [Wearables and the onset of
   illness](https://med.stanford.edu/news/all-news/2017/01/wearable-sensors-can-tell-when-you-are-getting-sick.html)
8. Kasl et al., 2024, [Fever detection from
   wearables](https://pmc.ncbi.nlm.nih.gov/articles/PMC10975930)
9. Smyth & Muniz-Pumares, 2020, [Critical speed from training
   data](https://pmc.ncbi.nlm.nih.gov/articles/PMC7664951)
10. Granero-Gallegos et al., 2020, [HRV-based training and VO₂
    max](https://pmc.ncbi.nlm.nih.gov/articles/PMC7663087/)
11. Düking et al., 2021, [Adapting endurance training to HRV,
    meta-analysis](https://pubmed.ncbi.nlm.nih.gov/34489178/)
12. Lövdal et al., 2021, Injury prediction in competitive runners, IJSPP,
    doi:10.1123/ijspp.2020-0518
13. TrainingPeaks, [Aerobic endurance and
    decoupling](https://www.trainingpeaks.com/coach-blog/aerobic-endurance-and-decoupling/)
