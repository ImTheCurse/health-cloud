# health-cloud — design context

Agreed 2026-09-22. This records *what was decided and why*, so the reasoning
survives past the conversation that produced it.

## What it is

A self-hosted personal pipeline that ingests Google Health data from compatible
devices (Fitbit trackers, Pixel Watch, other Google Health app devices), stores
it in Postgres, and displays it in a React dashboard.

Single user. Runs locally during development, then on an existing self-hosted
server.

## The pipeline

```mermaid
flowchart TD
    G["Google Health"]
    R["Receiver<br/>verify signature, audit row,<br/>publish, 204"]
    N["NATS JetStream<br/>file storage, work queue"]
    F["Prefect flow<br/>pull, refresh token, list<br/>dataPoints, upsert, then ack"]
    DB[("Postgres<br/>3 tables by time shape<br/>+ segments + unknown")]
    API["FastAPI read API"]
    UI["React dashboard"]

    G -- webhook: change pointers --> R
    R -- one message per pointer --> N
    R -. payload-free doorbell, after the 204 .-> F
    N -- durable pull consumer --> F
    F -- "list dataPoints" --> G
    F --> DB
    DB --> API
    API --> UI
```

**The webhook does not deliver health data** — it delivers change pointers, and
the values must then be fetched from the Health API. That is the constraint the
whole design follows from; see [Ingestion](ingestion.md) for the payload shape
and the endpoint's obligations.

The receiver is deliberately dumb and fast: verify, record, publish,
acknowledge, nothing else. All fragile work (token refresh, pagination, rate limits) lives in
workers, where retries are free.

## Stack

| Concern | Choice |
| --- | --- |
| Language | Python 3.13 (backend), JavaScript (frontend — not TypeScript) |
| Web framework | FastAPI |
| ORM / models | SQLModel, reaching into SQLAlchemy only where SQLModel re-exports nothing usable — see [the stack](stack.md) |
| Migrations | **None.** `SQLModel.metadata.create_all()` only |
| Database | Postgres, plain (no TimescaleDB) |
| DB driver | `psycopg` (sync) |
| Concurrency | Synchronous — SQLModel has no async engine |
| Outbound HTTP | `requests` |
| OAuth flow | `google-auth-oauthlib` |
| Crypto | `cryptography` AES-256-GCM for tokens at rest and, with a separate key, for health values at rest (step 6); PyJWT HS256 for session cookies; Tink **only** for Google's webhook signature keyset (step 3) |
| Message queue | NATS JetStream, file storage, drained by a Prefect pull consumer |
| Orchestration | Prefect 3, self-hosted; triggered over its REST API, never imported by the web process |
| Flow code | `server/flows/`, `prefect` in its own dependency group |
| Frontend | React, nivo for charts, MUI for controls — see [Charting](charting.md) |
| Layout | Monorepo: `server/` + `client/`, separate deploy artifacts |
| Config | `.env` |
| Deployment | Docker Compose; app images published to GHCR by CI, served by Caddy for the client — see [Operations](operations.md#containers) |
| Tests | pytest |

Why each row was chosen, and the conventions that follow from it, are in
[Stack rationale and conventions](stack.md).

## Design docs

The detail lives in the documents below, one per area. **Open the one covering
the area you are about to touch** — each holds the decisions already made there,
and the reasoning is what stops a settled question being reopened by accident.

| Document | Read it when |
| --- | --- |
| [Stack rationale and conventions](stack.md) | Choosing a library, or writing code that has to match the house style |
| [Ingestion](ingestion.md) | Touching the webhook receiver, the payload parser, or signature verification |
| [Orchestration](orchestration.md) | Touching NATS, the Prefect flows, or anything that must not lose a notification |
| [Data model](data-model.md) | Adding a table or column, or writing anything that upserts |
| [Authentication and token lifetime](auth.md) | Touching OAuth, sessions, cookies, or token storage |
| [Encryption at rest](encryption.md) | Adding a column, reading measurements, or anything that touches stored health values |
| [Observability](observability.md) | Adding logging, or handling an error on a path that sees health data |
| [Testing](testing.md) | Writing tests, or building a fixture |
| [Operations](operations.md) | Registering a subscriber, changing the public URL, deploying, or touching the containers and images |
| [Decisions: open, deferred, rejected](decisions.md) | Before proposing anything — it records what is undecided and what was already turned down |
| [Charting](charting.md) | Touching `client/`: a chart, a control, a colour, or how data is fetched and cached |
| [Next features](next-features.md) | Choosing what to build after the build order, or starting heart-rate recovery or any ML model |
| [Skills](skills.md) | Choosing or adding an agent skill, or when a skill's advice seems to contradict a decision here |

## Build order

Progress marker — tick a box only when the step is genuinely complete.
**Each step requires explicit confirmation before implementation.**

- [x] **1. Project skeleton** — monorepo `server/` + `client/`, docker-compose
      Postgres, `.env` scaffold, add `.env` to `.gitignore`
- [x] **2. Google OAuth end to end** — consent flow, encrypted token storage,
      JWT cookie session, one-click re-consent
- [x] **3. Webhook receiver** — signature verification, 200/401 handshake,
      audit row, publish to NATS JetStream, 204 ack, **with pytest coverage**
      — *done 2026-09-25.* `raw_notifications` holds one row per delivery with
      the payload as `jsonb`; one message per change pointer goes to
      `health.notifications.<dataType>` on a file-backed work-queue stream, and
      the 204 waits on both. Verified end to end against a booted app: a batched
      delivery produced one audit row with `pointer_count: 2` and two messages in
      the stream. Readiness reports both dependencies. 143 tests, including
      integration tests against real Postgres and real NATS in CI.
- [x] **4. Subscriber CLI + ngrok static domain** — register a real subscriber,
      confirm live notifications land
      — *done 2026-09-24.* The subscriber named in `SUBSCRIBER_ID` was
      registered on the project in `GCP_PROJECT_NUMBER` against an ngrok static
      domain; Google's handshake was observed passing from its own IPs (401 then
      200), and real `sleep` / `distance` notifications acknowledged with 204.
      Identifiers live in `.env`, never here.
- [x] **5. Fetcher flow** — a Prefect flow that pulls from JetStream, refreshes
      the token, `list`s the notified interval, upserts idempotently and **then**
      acknowledges, **plus one-off backfill CLI**
      — *done 2026-09-28.* Measurements land in five tables keyed on Google's three
      time structures rather than on data type names. The receiver rings a
      payload-free doorbell at Prefect from a background task after the 204; the
      flow drains a durable pull consumer and acks only after each upsert commits.
      Verified against the live API, not just against fixtures: 36,000 heart-rate
      samples, 991 step and distance intervals, and a sleep session with 74 stages
      written, and a second identical backfill left the row count unchanged. The
      catch-all earned its place immediately: `daily-resting-heart-rate` turned out
      to carry a fourth time shape and landed there intact.
      Correcting the reference against real traffic was most of the work — kebab-case
      type ids, no `name` on a dataPoint, `sleep` filtering on `end_time`, a ~5000
      page cap, and seven types with no `list` at all. 299 tests.
- [x] **6. Encryption at rest** — application-level AES-256-GCM on every
      health value (`value_numeric`, `value_unit`, `value`, `raw`, segment
      `label` and `value`, `raw_notifications.body`) through a `TypeDecorator`,
      structure left in plaintext; versioned format, zlib on the JSON columns; a
      minimal decrypting read repository; an integration test that reads raw rows
      and finds no plaintext; `db reset-measurements` CLI.
      See [Encryption at rest](encryption.md)
      — *done 2026-11-01.* The existing rows were re-encrypted in place in one
      transaction rather than reset and re-backfilled: the backfill cannot reach
      heart-rate older than about a week, so a reset would have lost most of it.
      Nothing was lost, the audit log included. Verified on the real database: no
      plaintext found in any value, and every row read back decrypted. A
      dropped-encryption mutation of one column fails 6 tests. 345 tests.
- [x] **7. Read API routes** — FastAPI query routes over the read repository,
      selecting only the columns a chart needs; aggregation in Python, since
      encrypted values cannot be summed in SQL
      — *done 2026-11-12.* 24 session-protected `/data/*` routes covering heart
      rate, oxygen saturation, breathing, sleep, activity, exercise, nutrition,
      hydration and body, reading only `FITBIT` and `GOOGLE_HEALTH` sources.
      Verified by hand against the real database with a live session. 453 tests.
- [x] **8. React dashboard** — a home page of the day's key figures against
      the past week, opening into every `/data/*` route grouped by type into
      tabs as compact previews, each with a full chart page, over a day, a
      week, a month, three months or a custom span. See [Charting](charting.md)
      — *done 2026-11-17.* Seven tabs (heart, breathing, sleep, activity,
      running, exercise, food and body) over nivo charts and MUI controls, with
      the view held in the URL. Tabs other than the open one preload two at a
      time once it has its data, never the raw-sample routes, and the API runs
      with three workers so one long read does not block the rest. Spans over
      seven days are bucketed daily.
- [x] **8a. Hourly heart-rate summaries** — a stored hourly
      rollup per user (min, mean, max, count, and time in each zone),
      written by the fetcher flow and the backfill, so 30- and 90-day views
      read about 720 rows instead of a million decrypted samples. The day view
      keeps reading raw samples. See
      [Data model](data-model.md#stored-summaries) and
      [Orchestration](orchestration.md#the-rollup-flow)
      — *done 2026-11-21.* `heart_rate_hours` holds one encrypted summary per
      user, source and local hour, rebuilt by the `rollup-heart-rate` flow. A
      heart-rate message is acked only once its rollup run exists in Prefect.
      History was filled with `rollup rebuild --days 130`: 1,361 hours. Checked
      against the real database: every hour matches its 699,555 samples and
      78,473 time-in-zone windows, and chart buckets from the summaries equal
      those from samples. A 90-day read went from 664,358 rows in 27 s to 1,336
      in 0.07 s. A backfill's rollup run was seen completing in Prefect. 501
      tests.
- [x] **9. Containers and published images** — the API,
      the Prefect worker and the client in `docker-compose.yml`; versioned
      images published to GHCR by CI; health checks that restart a hung
      container; the receiver finding the fetcher deployment by name. See
      [Operations](operations.md#containers) — *done 2026-11-24.*
- [x] **10. Cutover to cloudflared** — the self-hosted server receives
      webhooks through the cloudflared tunnel; the server's update timer and
      boot unit are kept with its other services — *done 2026-11-24.* The
      production subscriber is `health-cloud-prod`, created fresh against the
      tunnelled URL. Repointing an existing subscriber with PATCH passes the
      handshake, but Google keeps delivering some of that subscriber's
      notifications to the old endpoint for hours, and a repointed subscriber
      can stop receiving deliveries altogether; a newly created one received
      deliveries within three minutes. Moving the endpoint therefore means
      creating a new subscriber and deleting the old one. Every delivery is
      visible in Cloud Logging under
      `logs/health.googleapis.com%2Fwebhook_notification`, labelled by
      `subscriber_id`: successes at INFO, failures at WARNING.
- [ ] **11. Prefect schedule** — **in progress.** The hourly backfill is
      built: `backfill-recent` fetches the last 24 hours every hour on a
      Prefect schedule, so data whose notification never arrived is fetched
      anyway. See
      [Orchestration](orchestration.md#the-scheduled-backfill). Webhooks are the fast path
      and the schedule is the safety net: notifications sent to a dead or stale
      endpoint are lost once Google stops retrying, and a new subscriber is
      never notified about data that synced before it existed. Plus a daily
      7-day `:reconcile` flow that also rebuilds the last 7 days of hourly
      heart-rate summaries, and push alerting on token expiry and on failed or
      crashed rollup runs

Step 3 precedes step 4 deliberately: verification logic is tested against
fixtures before Google is ever pointed at the endpoint.

**That ordering was deviated from**, by choice, on 2026-09-24: step 4 was done
against a log-only receiver so that real deliveries could be seen before
persistence was built. It was the right call for an unrelated reason — real
traffic immediately exposed the payload-shape error that fixtures had not.
Persistence landed the following day, within Google's 7-day retry window, so
nothing delivered in between was lost.

**The schedule was moved behind the cutover** on 2026-11-24, by choice:
containers and the move to the server come first, and the schedule with its
alerts follows as step 11.

Encryption precedes the read API, and the read API the dashboard, because
encrypted values cannot be filtered or aggregated in SQL: routes written against
the plaintext schema would have to be rewritten. The dashboard precedes the
recurring schedule by choice; the backfill CLI in
step 5 exists so the dashboard has real data to draw before it is built.

## References

- [Google Health API setup](https://developers.google.com/health/setup)
- [Webhook subscriptions](https://developers.google.com/health/webhooks)
- [projects.subscribers](https://developers.google.com/health/reference/rest/v4/projects.subscribers)
- [Data management](https://developers.google.com/health/data-management)
- [OAuth scopes](https://developers.google.com/health/scopes)
- [App verification](https://developers.google.com/health/app-verification)
- [Rate limits](https://developers.google.com/health/rate-limits)
