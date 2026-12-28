# Testing

Part of the [health-cloud design context](CONTEXT.md). Where the coverage is
deliberately concentrated, and the three rules learned from tests that passed
while protecting nothing.

pytest, with priority on the two places where a bug means Google silently
refuses to talk to the service at all:

1. Signature verification (using a locally generated test keyset)
2. The 200/401 verification handshake

Plus replayed notification fixtures and idempotent-upsert tests.

**The client has no tests yet, by choice.** The dashboard was checked by hand in
a browser against real data. Add Vitest for the pure reshaping in
`client/src/dashboard/series.js` first when it is worth it: the half-open date
ranges and the bucket merging are where its bugs would be. These land
**before** a real subscriber is registered — a handshake bug is miserable to
debug live.

**Test behaviour, not logging.** Assert the exception a function raises and the
status a route returns; do not assert that a function logged. The exception is
what the rest of the system reacts to, and a test that pins log wording breaks
on every rewording while protecting nothing. The deliberate exception is a
small set asserting that sensitive values — notification bodies, the shared
secret, the signature, the raw health user id — **never reach a log**, which is
a security property rather than a message format.

**Fixtures must match what Google really sends.** The payload-shape bug above
survived a green suite because the fixture was the shape we imagined. Test
doubles are built from captured live traffic, with every real identifier
replaced by an invented one of the same form (`FAKE_HEALTH_USER_ID`,
`FAKE_PROJECT_NUMBER`, `FAKE_RECORD_ID` in `tests/google_webhook.py`) so no
account, record or sleep time reaches the repository.

**A test that cannot fail is not a test.** Leakage assertions first check that
something *was* logged, or they pass vacuously; a tamper-detection test checks
that the body it altered actually differs. Both guards were added after the
real versions silently stopped testing anything.

## Mutation testing

[mutmut](https://mutmut.readthedocs.io/) applies the rule above to the whole
suite: it makes one small change to the code at a time and checks that some
test fails. A change that no test notices has *survived*, and marks behaviour
the suite runs without checking.

To run it over one area at a time:

```bash
uv run --env-file .env mutmut run "server.crypto*"   # one area; no pattern runs everything
uv run mutmut results | grep -v "not checked"        # what was not caught
uv run mutmut show <mutant>                          # the change itself
uv run mutmut browse                                 # the same, interactively
```

`--env-file` is required. mutmut runs a copy of the code from `mutants/`, where
`Settings` finds no `.env`; loading the variables into the process keeps the
secrets out of that copy. `not checked` marks a change no run has reached yet.

Delete `mutants/` after changing `[tool.mutmut]` in `pyproject.toml`. mutmut
reuses the files it generated there, so a new exclusion otherwise has no effect.

**In CI.** The `mutation` job runs `.github/scripts/mutation.sh` on every pull
request into `main`, every push to `main` and every version tag, and a failure
blocks the release. The script lists the areas it checks and fails if any change
to them survives or is reached by no test; a timeout counts as caught. It prints
each change that was missed, and runs the same way locally.

An area joins the list once it has no survivors left. A harmless survivor is
excluded in `[tool.mutmut]` with its reason, so the rule stays at none rather
than a percentage.

**What it covers.** All of `server/` is configured. The areas worth running are
the ones that compute or decide something: `aggregation/`, `rollup/`,
`crypto/`, `webhooks/` and `health/`. mutmut does not change module-level code,
or functions with a decorator other than a lone `staticmethod` or
`classmethod`, so routes, flows, table definitions and constants are mostly out
of its reach.

**Integration tests are excluded.** They would run altered code against the
real Postgres and NATS, and the workers could share one test database. Code
proven only by those tests, such as much of `db/`, shows as `no tests` or
survived without being untested.

**Reading a survivor.** Ask whether the change would matter if someone made it
by accident:

- It changes a result, a boundary, or whether something is rejected: a missing
  assertion. Add one to the test of that behaviour.
- It changes nothing observable, such as a default that is always overridden:
  leave it.
- It changes only the wording of a message: leave it, for the reason given
  above under *Test behaviour, not logging*.

Logger calls, the messages of `raise ...Error(...)`, and changes to the case of a
string are not mutated, because they would only add survivors of that last kind.

**There is no target score** for an area outside the CI list. Some survivors are harmless, and chasing a number
leads to tests that pin wording and implementation detail.
