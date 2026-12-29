#!/usr/bin/env bash
# Runs mutation testing over the areas below and fails if any change to them
# goes unnoticed by the unit tests, printing each one.
#
# mutmut itself succeeds whatever survives, so its results are checked here.
# Arguments are passed on to `mutmut run`, such as `--max-children 10`.
set -euo pipefail
cd "$(dirname "$0")/../.."

# Modules or packages where every change must be caught. Add one once it has no
# survivors left; exclude a harmless one in pyproject.toml, with its reason.
AREAS=(
  server.api.auth
  server.api.webhooks
  server.auth
  server.crypto
  server.health.credentials
  server.webhooks.receiver
  server.webhooks.signature
)

# CI sets the variables itself. Locally they come from .env, which mutmut's copy
# of the code cannot see.
run=(uv run)
if [[ -f .env ]]; then
  run+=(--env-file .env)
fi

"${run[@]}" mutmut run "$@" "${AREAS[@]/%/.*}"
results=$(uv run mutmut results --all true)

failed=0
for area in "${AREAS[@]}"; do
  # Lines read `<mutant>: <status>`.
  found=$(sed "s/^ *//" <<<"$results" | grep "^${area//./\\.}\." || true)
  if [[ -z $found ]]; then
    echo "$area: nothing was mutated; is the name right?"
    failed=1
    continue
  fi

  # A timeout is caught: the change made the tests hang.
  missed=$(grep -vE ': (killed|timeout)$' <<<"$found" || true)
  if [[ -z $missed ]]; then
    echo "$area: all $(wc -l <<<"$found") changes caught"
    continue
  fi

  failed=1
  echo "$area: $(wc -l <<<"$missed") of $(wc -l <<<"$found") changes not caught"
  while IFS= read -r line; do
    echo
    echo "$line"
    uv run mutmut show "${line%: *}" </dev/null
  done <<<"$missed"
done
exit "$failed"
