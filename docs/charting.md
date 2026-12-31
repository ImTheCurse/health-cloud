# Charting

Part of the [health-cloud design context](CONTEXT.md). How the dashboard in
`client/` turns the read API into charts: the home page, the tabs, the
controls, every chart and why it was chosen, the colour rules, and what was
deferred or turned down.

## Stack

- **nivo** (`@nivo/line`, `bar`, `heatmap`, `calendar`, `swarmplot`,
  `scatterplot`) draws every chart. Custom SVG layers add what nivo lacks: the
  reference lines, hover column, zone bands, sleep-stage step line, longest-run
  ticks and midnight lines.
- **MUI** (`@mui/material`, `@mui/x-date-pickers` with `dayjs`) supplies every
  control: tabs, toggle groups, the date picker, icon buttons, the "Learn more"
  dialog and the lane tooltips. It is restyled in `client/src/dashboard/muiTheme.js`
  to the page's paper-and-ink look, never used with default Material styling.
  Prefer an existing library component to a hand-built control.
- Plain JavaScript, no TypeScript; data fetching through `api.js`, no fetching
  library.

## Data and caching

Each tab's routes are listed once in `routes.js`, and the tab and the
background preloading both read from that list.

Responses live in an in-memory store (`dataStore.js`) for as long as the tab is
open:

- A chart asking for data already held gets it immediately.
- A refresh re-fetches in the background and swaps the new data in; the chart
  never goes back to "Loading…". A failed refresh keeps the data on screen.
- Every **5 minutes**, and on the refresh button, what is on screen
  re-fetches; everything else held is marked stale and re-fetches when next
  shown.
- Once every chart on the open tab has its data, the other tabs' views over
  the same span are fetched in the background, cheapest first, two at a time,
  so switching tabs usually shows data straight away. The raw-sample routes are
  skipped. The home page preloads nothing; its tiles fetch only what they show.
- **Memory only.** Nothing is written to `localStorage` or IndexedDB: that would
  leave decrypted health values on disk and undo
  [encryption at rest](encryption.md). A reload starts empty.

The refresh indicator is its own component, subscribed to the store, so a
request finishing re-renders it and the charts that use that data, not the whole
dashboard. Re-rendering every chart on every response froze the page.

## Pages

Three levels, each a history entry, so the browser's back button climbs back
up:

1. **Home:** the day's most telling figures as tiles. The default page.
2. **A group:** one tab's charts as compact previews, opened from a tile, from
   "← Home", from the tab row, or from the side menu.
3. **A chart:** one card in full, opened by clicking its preview.

Two menus sit in the header of every page:

- **The side menu**, from the button at the top left, lists every page and
  keeps the chosen span and day. Exercise opens a sub-menu of its sub-tabs,
  closed by default.
- **The account menu**, from the picture at the top right, holds the Google
  connection with Renew, the birth year and sex with Change, "Backfill today",
  the theme and Sign out. The picture carries an orange dot when under two days
  of the connection are left. Once it has expired, the header also says
  "Recording stopped" beside a Reconnect button, since a stopped recording must
  not depend on opening a menu.

## Home page

One day, today by default, with ‹ › arrows and a date picker. Ten tiles in two
groups, activity first:

| Group | Tiles |
| --- | --- |
| **Activity** (the last 24 hours on today, else that day) | steps, distance, Active Zone Minutes, heart-rate average |
| **Recovery** (overnight) | sleep, resting heart rate, nightly HRV, skin temperature, breathing rate, nightly blood oxygen |

- **The figure** is that day's value. On **today**, steps, distance, Active Zone
  Minutes and heart-rate average cover the **last 24 hours** instead, so a
  morning is not compared with whole days; the Activity heading says so. Skin temperature is the night's difference from the
  personal baseline Google reports.
- **The comparison** is against the **average of the seven complete days
  before**: a chip at the top right with an ▲/▼ and the difference, blue where
  that direction is usually better and orange where it is usually worse, grey
  where neither is (heart-rate average, breathing rate). A difference too small
  to show at the tile's precision reads "= usual". Skin temperature has no
  chip, since it is already a difference. The average itself is printed under
  the figure.
- **A bar** under each figure. Totals (steps, distance, Active Zone Minutes)
  **fill up from zero**, full at the week's best day or at the day itself when
  it beats it. Every other tile shows the day against the **personal range**:
  the same 10th-to-90th percentile of the 30 days before that the charts draw,
  as a green band, with the day as a dot, the 7-day average as a tick, and a
  caption giving the range in figures. The dot is in the tile's colour inside
  the range, and blue or orange outside it by which side is usually better. The
  six overnight tiles read 30 days of their daily routes for it. The heart-rate
  average reads the earlier days in a second, daily-bucket request, served from
  the stored hourly summaries. A tile with under 14 days of history shows the past
  week's lowest to highest in grey instead.
- **Layout:** column counts that divide each group evenly, so no row ends on a
  lone tile: the four Activity tiles in one row, the six Recovery tiles three by
  two, both two across on a medium page and one on a phone. On a wide page the
  three rows fill the screen below the controls exactly, the figures growing
  with the window's height, so the whole day reads without scrolling.
- **An icon** from `@mui/icons-material` per tile, in the colour of its chart.
- **Clicking a tile** opens its group on that day, scrolls to the matching card
  and outlines it briefly. Where the day view has no such card, the group opens
  at the top.
- Each tile has its **own loading, empty ("No data yet") and error state.**
- **Data** comes from the existing routes over the day and the seven before it;
  the Activity tiles and heart-rate average read hourly buckets so the last 24
  hours can be cut from them. The heart-rate average reads the stored hourly
  summaries, about 200 rows for the eight days.

## Previews and the chart page

On a group page every card is a **preview**: smaller, without its note, sub-tabs,
legend, "Learn more", dashed reference lines or ringed extremes. The personal
range band and its marks stay. Clicking a preview opens its **chart page**: the
card, and any other card on the tab measuring the same thing (steps bars, steps
by hour and the steps calendar together), full width and taller, with
everything back. A card is named by its `explain` key, which is also what a home
tile scrolls to. A chart page whose cards have nothing at the chosen span says
so.

Previews are all one size and fill every row: three across on a wide page, two
on a medium one, one on a phone. When the count does not divide evenly the last
cards widen rather than leave one alone on a row: four become two and two, and
a remainder of two shares the row half and half. Only a tab with a single card
shows it on a row by itself. A card stretched by a taller neighbour in its row grows its
chart to fill the space; the height a card asks for is its minimum.

## Tabs and grouping

Routes are grouped by what they measure, one tab each. Only the open tab's
charts render.

| Tab | Routes |
| --- | --- |
| **Heart** | heart rate, resting heart rate, HRV, nightly HRV, zone limits, time in zone |
| **Sleep** | sleep sessions and stages, skin temperature, breathing rate per stage |
| **Breathing & oxygen** | SpO₂, nightly SpO₂, daily breathing rate |
| **Activity** | steps, distance, floors, activity level, Active Zone Minutes, sedentary periods |
| **Exercise** | exercise sessions, then the runs among them; heart-rate recovery and drift in sub-tabs |
| **Food & body** | nutrition, hydration, height, VO₂ max, run VO₂ max |

Runs share the Exercise tab: they are exercise sessions from the same route,
filtered to `exercise_type` `RUNNING`, and a tab of their own added a click
without adding anything to read. They are recorded by the watch (`FITBIT`
source) with pace, distance and zone minutes. The same runs also arrive from
Nike Run Club through `HEALTH_KIT`, which reads drop, so nothing is counted
twice.

## Controls

The view lives in the query string (`group`, `section`, `chart`, `span`, `day`,
`from`, `bucket`, `res`), so a reload or a shared link lands on the same view.
No `group` is the home page; no `day` is today.

- **Span:** Day / Week / Month / 3 months, the last 1, 7, 30 or 90 days **ending
  on the chosen day**, or **Custom**: a From and a To date picker, at most 90
  days apart, so the raw-sample routes stay bounded. `end` is sent
  as the day after the last one shown, because the API excludes it.
- **The chosen day** moves with the ‹ › arrows, by the span's length, or with
  the date picker. Clicking a day on any chart switches to Day on that date.
- **Bucket size:** hourly / daily, offered only for spans of seven days or
  fewer; longer spans are always daily, so a long span never asks for hundreds
  of thousands of samples. It changes only the routes that take a `resolution`;
  the rest are always daily. The hour-by-day heatmaps therefore appear at a
  week or less only.
- **A single day** has its own bucket size: 1 min / 5 / 10 / 30 min / 1 hour,
  defaulting to 1 hour.
- **Defaults:** a week, hourly, ending today.

## On every chart

- **Reference lines:** dashed average, max and min of what is on screen, in
  fixed colours: dark grey for average, purple for max, teal for min. Each is
  labelled at the right, labels pushed apart when lines are close. For stacked
  bars they track the bar total; with several lines, the first visible line.
  Charts where they mislead leave them out: sleep timing, temperature
  deviation, intensity shares, the stage step line.
- **Extremes:** the max and min points are ringed and labelled with their value.
- **Bars count only buckets with data** toward the statistics: an empty hour is
  a gap in the record, not a measured zero.
- **Legend toggles:** every series, and each reference line, switches on and off
  from the legend.
- **Hover:** a soft column behind the hovered time or bar, a halo behind a
  hovered dot, and a tooltip with the exact value.
- **Zoom** (`TimeZoom.jsx`): on the chart page, dragging across a chart with the
  mouse shows only the time between the press and the release. It works on every
  chart with time along the bottom: lines, bars, the stacked area, the session
  swarm, pace, floors and the recovery curve. Heatmaps, the calendar, lanes, the
  drift curve and aerobic efficiency do not zoom.
  - The pointer is a crosshair over the plot, where a selection can start, and
    keeps that shape until the release.
  - The stretch and a "Reset zoom" button sit above the plot. Dragging again goes
    further in; the reset returns to the whole range.
  - The reference lines, extremes and vertical axis follow the stretch. Result
    boxes and sub-tab totals keep describing the whole range.
  - Bars show every bucket the stretch overlaps. A stretch with fewer than two
    points or bars is ignored.
  - It draws the data already loaded, never finer buckets: those would read the
    raw-sample routes. For finer detail, open the day.
  - It affects one chart, survives a refresh, and ends when the day, span or
    bucket size changes or the page closes. It is not in the URL.
  - Mouse only: on a touch screen the same movement scrolls the page.
- **Result boxes** (`Results.jsx`): a measured result printed beside a chart, such
  as a day's total or a run's averages, sits in a white box with its label, unit
  and an edge in the chart's colour for it, never in the note or a line of text.
  A figure appears once per card, so the legend and rating bar do not repeat it.
  Previews keep the boxes. Home tiles and tables have their own form.
- **Normal ranges:** on a day, a figure with a published normal range is placed on
  a display-only scale below its boxes. See [Normal ranges](#normal-ranges).
- **Time labels thin out with the space:** previews label every 6 hours or every
  second day where the chart page labels every 3 hours or every day, and
  [Lanes](#lanes) go from 3 to 6 to 12 hours by their own width.
- **On the chart page only:** the reference lines, extremes, legend and
  "Learn more" below; previews leave them out.
- **Learn more:** a dialog per chart (`explain.js`) saying what the measurement
  is, how the watch gets it, and which way is usually better, ending with a
  not-medical-advice line.
- **Own states:** each card shows its own loading, empty or error state, so one
  failing route blanks only its card.

## Charts

### Heart

- **Heart rate:** the bucket mean as a line; the bucket's own range shows on
  hover. On a day, heart-rate zones are shaded behind it.
- **Heart rate by hour** (hourly buckets only): hour of day across, one row per
  day, one hue stronger for higher. Shows the daily rhythm at a glance.
- **Resting heart rate**, **non-REM heart rate**, **HRV entropy:** one line each.
- **Heart-rate variability:** bucket mean as a line, with its dashed average.
- **Nightly HRV:** the night average and deep-sleep RMSSD, two lines, one unit.
- **Time in heart-rate zone:** over a range, one sub-tab per zone comparing that
  zone's minutes across the days; on a day, see [Lanes](#lanes).
- **Heart-rate zones:** the latest limits, in boxes.

### Sleep

- **Sleep:** hours per night stacked by stage, naps folded into the day the sleep
  ended.
- **Sleep timing:** a floating bar per night from falling asleep to waking, on a
  clock axis measured from noon so a night does not wrap past midnight. A dot
  marks each start and each end. Even bars mean a steady schedule.
- **Skin temperature:** each night minus the baseline, as diverging bars, red
  above and blue below, on a scale symmetric around zero.
- **Breathing rate in sleep:** the whole night and each stage, stages in their
  stage colours.
- **On a day:** a step line through the stages, each stretch in its stage
  colour, across the whole row. That night's summary figures and its breathing and
  temperature share the row below.

### Breathing & oxygen

- **Blood oxygen:** bucket mean as a line. On a day, the night's average, its
  spread (standard deviation) and the breathing rate are in boxes above, all in
  this one card.
- **Nightly blood oxygen:** Google's nightly average; the lower and upper bound
  show on hover.
- **Breathing rate:** one line, a figure a day.

### Activity

Each card uses the form that fits its data, so the tab is not six bar charts in
a row.

- **Steps:** bars, the one place a bar chart is the right form: comparing one
  day's count with another's. At daily buckets a solid line runs through them at
  the average of the last 7 days with steps, so the trend shows through the
  day-to-day noise; hourly buckets get no average. On a day, a **running total**
  line instead, which climbs on a walk and flattens while sitting.
- **Distance:** a **running total** line over the span, or through the day. Daily
  distance mostly repeats steps; the total answers a different question ("how far
  this month"). No reference lines: the average or maximum of a running total
  means nothing. The bucket's own amount shows on hover.
- **Activity level:** a **stacked area** of hours a day (minutes an hour at
  hourly buckets) at each level, so the split and the total read at once.
  Very active sits on the baseline and sedentary, the largest, on top, so the
  thin active bands stay readable. Lanes on a day.
- **Active Zone Minutes:** a **heatmap**, one row per zone (fat burn, cardio,
  peak) and one column per day, one blue ramp stronger for more minutes. Each row
  is named, so colour is never the only cue. Hourly data is summed to days.
  Lanes on a day.
- **Floors:** a **dot plot**, a dot at each day's count with a thin stem down to
  zero. Floors are small whole numbers, often zero, and a wall of bars hid the
  busy days.
- **Sitting still:** a **line** of hours a day, with the reference lines: the
  trend matters more than any one day. Lanes of idle periods on a day.
- **Steps by hour** (hourly buckets only): the same hour-by-day heatmap.
- **Steps calendar** (exactly 90 days: 3 months, or a 90-day custom span): one
  square a day, stronger for more. Bars are unreadable at 90 days; a calendar
  shows weekly patterns.

### Exercise

- **Sessions:** a swarm, one dot per session along time. Dot **area** grows
  with load, so radius grows with its square root, and diameter is capped at
  7–26 px so one hard session cannot cover its week. Colour is the type: the
  three most frequent types get a hue each, the rest share "other". Dotted lines
  mark midnight, Mondays only past 31 days.
- **Load** is Google's Active Zone Minutes for the session. Google sends no
  cardio-load figure, so where AZM is missing, load is minutes in each
  heart-rate zone weighted 1 (light) to 4 (peak), the usual zone-based
  training-load estimate.
- **Minutes of exercise:** bars.
- **Latest sessions:** a table, last on the tab.
- **On a day:** session lanes and the day's sessions, then the same for runs.

Then the running charts, on the same tab:

- **Runs:** the session swarm, runs only.
- **Pace:** min/km per run on an ordinary axis, so faster runs sit lower and
  improving pace reads as a falling line, with the mean of the last 5 runs.
- **Weekly distance:** km per Monday-started week, with a tick for the week's
  longest run.
- **Aerobic efficiency:** pace against average heart rate per run, older runs
  lighter. Fitter moves dots towards faster pace at the same heart rate.
- **Intensity by week:** share of each week's running time in each zone, as 100%
  stacked bars; most plans aim for about 80% easy.

#### Recovery

The Exercise tab has three sub-tabs, **Sessions** (everything above),
**Recovery** and [**Drift**](#drift), kept in the URL as `section`.

- **Over a range:** HRR60 and HRR120 as two lines by day, joining the days with a
  measured run; days without one get no point. Two runs on a day are averaged.
  In boxes above them, each figure's mean over the last 5 measured runs in the
  range and how many runs could be measured. The ending heart rate is in the
  tooltip.
- **On a day:** heart rate from one minute before each run stopped to three
  minutes after, one line per run, with the stop and the two readings marked. Its
  figures are in boxes above, the first edged in the colour of its line. A run that
  could not be measured says why. Below the graph, a display-only scale
  per measured run rates HRR60: poor to 12 bpm, good 13–24, excellent 25–34,
  superior from 35. No accepted scale exists: 12 is the clinical cutoff for a low
  result, 25 the top of the range often quoted as average, and 35 a judgement.
  HRR120 is not rated, having no usable bands, and neither is a range.

How the figures are calculated is in
[Next features](next-features.md#1-heart-rate-recovery-after-exercise).

#### Drift

Runs of 45 minutes or more only.

- **Over a range:** drift by day, joining the days with a measured run, with the
  mean of the last 5 and how many long runs could be measured in boxes above.
- **On a day:** heartbeats per metre as a percentage over the first half's
  average, one point per 5 minutes, since a point a minute is too noisy to read.
  The second half is shaded and each half's average is a dashed line in its own
  colour, named in the legend: the first is the 0% baseline, the second the drift.
  No grid lines, so the averages are the only other lines until a point is
  hovered, which draws a guide to both axes. The run's length, each half's heart
  rate and pace, and the drift are in boxes above, not on a second axis. Below, a
  display-only scale: steady under 5%, some drift 5–10%, high above. An
  unmeasured run says why.
- **The axis** always covers at least −4% to +8%, so a wobble of one percent does
  not fill the chart.
- The route reads raw samples, so it is not preloaded.

How drift is calculated is in
[Next features](next-features.md#5-heart-rate-drift-in-long-runs).

### Food & body

- **Energy eaten**, **water:** bars. **VO₂ max**, **run VO₂ max:** lines.
  **Height:** a figure. **On a day:** totals, macros and the food log.

### Normal ranges

Day view only, in the style of the Recovery and Drift scales: named bands, an
arrow above the bar in the colour of its band, and no repeat of the figure itself. The ranges
are in `norms.js`.

| Figure | Card | Bands | Source |
| --- | --- | --- | --- |
| Blood oxygen | Blood oxygen and breathing | low under 90%, slightly low to 95%, normal above | general adult range at sea level |
| Breathing rate | Blood oxygen and breathing | low under 12, normal 12–15, above normal over 15 | chosen; stricter than the 11.8–19.2 that held 90% of Fitbit users in sleep [1] |
| Resting heart rate | That day | superior, excellent, good, fair, poor, lower being better: cut at the 5th, 25th, 75th and 95th percentiles, by age and sex | NHANES 1999–2008 [2] |
| Nightly HRV | That day | low, normal, above normal: normal is the 25th to 75th percentile, by age and sex | Fitbit users at 6–7 am [3] |
| Time asleep | The night | short under 6 h, slightly short to 7 h, recommended 7–9 h (7–8 h from 65), long above | National Sleep Foundation [4] |

- **Age and sex** come from the profile the dashboard asks for in a pop-up each
  time it opens, until they are given. Until then, the three figures that need
  them show an "Add your details" button. The account menu changes
  or deletes them.
- **Prefer not to say** uses limits wide enough for both sexes. No range is shown
  for an age the source does not cover, except HRV, whose table runs from 20 to
  60 and uses the nearest age beyond that.
- **Limits of the sources:** the NHANES pulse was taken awake and seated, so a
  watch usually reads lower. The HRV table is from the study's preprint, measured
  over one hour of the morning and not the whole night. "Learn more" says both.
- **Left out:** oxygen spread, which has no accepted normal range, and skin
  temperature, which is read against its own baseline.

1. Natarajan et al. 2021, [Measurement of respiratory rate using wearable devices](https://www.nature.com/articles/s41746-021-00493-6)
2. NCHS report 41, [Resting pulse rate reference data](https://www.cdc.gov/nchs/data/nhsr/nhsr041.pdf), tables 2 and 3
3. Natarajan et al. 2019, [Heart rate variability with photoplethysmography in 8 million individuals](https://www.biorxiv.org/content/10.1101/772285v1), table S2
4. Hirshkowitz et al. 2015, [National Sleep Foundation's sleep duration recommendations](https://pubmed.ncbi.nlm.nih.gov/29073412/)

### Lanes

On a single day, minutes per category become lanes, one per category, midnight
to midnight. Back-to-back buckets with minutes in a category merge into one
block, so twelve five-minute "light" buckets read as one hour of light. Lanes
rather than one strip because a single bucket often spans two categories, and a
strip would have to hide one. Hovering a block shows its times and minutes.

The same lanes show idle periods on Activity, and sessions by type and runs on
Exercise.

## Colour

Colours live in `client/src/colors.css`, each with a value for the light page and
one for the dark. `client/src/dashboard/theme.js` gives them to the charts by
name.

- **Light, dark or system,** chosen in the account menu and remembered by the
  browser in `localStorage`; the default follows the computer. Only the choice
  is stored there, never a health value.
- **The browser swaps the colours,** because SVG accepts a custom property as a
  colour, so nothing re-renders. A canvas does not: `Bars` draws one past 400
  bars, with the colours resolved first. MUI needs plain colours for its
  palette, so `muiTheme.js` repeats the six page colours.
- **Dark keeps each chart's hue,** brighter where it would sink into the page.

- **Each chart has its own colour,** kept the same at every range and bucket
  size, and no two charts on one tab share one.
- **Zones always use the same scale:** light blue, moderate green, vigorous
  yellow, peak red. Google's Active Zone Minutes map fat burn to green, cardio
  to yellow and peak to red. Activity levels use sedentary grey, light blue,
  moderate green and very active red. Red and green are hard to tell apart for
  many people, so every zone also carries its name in the sub-tab, lane and
  tooltip: colour is never the only cue.
- **Sleep stages:** deep dark blue, light pale blue, REM violet, awake orange,
  in the bars, the stage step line and the breathing-by-stage lines alike.
- **Magnitude** (heatmaps, the calendar, older-to-newer runs) uses one blue
  ramp, running away from the page: darker is more on the light page, brighter is
  more on the dark one, and the charts' notes say which.

## Deferred

- **Scores on the home page:** stress, recovery, strain and a sleep score,
  calculated from the measurements already stored, in a row of their own above
  the tiles. After the home page settles.
- **Recovery check:** each day's training load against the next morning's HRV.
  Noisy without months of data. Revisit with the ML work.
- **Expected values from an ML model:** expected lines or ranges overlaid on the
  charts, to show how a day compares with what was expected. Nothing is built
  for it; with nivo it is a series or a custom layer added later. See
  [Decisions](decisions.md#deferred).
- **Stored summaries for the other raw-sample routes.** HRV and SpO₂
  samples, activity level and zone minutes still read raw rows, so they are
  never preloaded: each would read hundreds of thousands of rows. Heart rate and
  time in zone read stored hourly summaries at hourly and daily buckets (see
  [Data model](data-model.md#stored-summaries)), so they preload, and the heart
  rate chart has a personal range.
- **A table view per chart,** for reading exact values without hovering.
- **Splitting the bundle per tab.** nivo and MUI make the production bundle
  about 1.1 MB (350 KB gzipped). Fine for one self-hosted user; split if it
  becomes a problem.

## Rejected

| Proposal | Why not |
| --- | --- |
| Shaded lowest-to-highest band behind each line | Added clutter and no insight; the dashed max and min lines, and the bucket range on hover, say it better |
| Sleep-stage share donut | It repeats the stacked sleep bar |
| Fitness trend (run VO₂ max against resting heart rate) | Two measures on two y-axes misleads; both have their own chart already |
| Caching responses in `localStorage` | Leaves decrypted health values on disk |
| A charting library's default look, or hand-rolled controls | Use nivo and MUI, restyled to the page |

## Open decisions this touches

- [Combining sources](decisions.md#open-decisions): reads keep `FITBIT` and
  `GOOGLE_HEALTH` only, so Nike Run Club copies of runs are dropped.
- [How `client/` is served in production](decisions.md#open-decisions): settled
  at step 9 — Caddy, from its own image.
- [A table for daily summaries](decisions.md#open-decisions): not needed; the
  daily routes read fine from `unknown_data_points`.
