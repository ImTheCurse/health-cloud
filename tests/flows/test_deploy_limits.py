"""How many runs the worker lets loose at once.

A burst of webhooks rings the doorbell once per delivery, and every run the
worker starts is its own Python process. These limits are what keep that burst a
queue of runs rather than a crowd of processes, so they are checked on what
``deploy()`` hands to ``serve()``, without a Prefect server.
"""

import pytest

from server.config.settings import get_settings
from server.flows import fetch
from server.orchestration.const import (
    BACKFILL_DEPLOYMENT_NAME,
    FETCHER_DEPLOYMENT_NAME,
    ROLLUP_DEPLOYMENT_NAME,
)


@pytest.fixture
def served(monkeypatch):
    """What deploy() would serve, captured instead of served."""
    monkeypatch.setenv("FETCHER_CONCURRENCY", "4")
    get_settings.cache_clear()
    record: dict = {}

    def fake_serve(*deployments, limit=None, **kwargs):
        record["deployments"] = {d.name: d for d in deployments}
        record["limit"] = limit

    monkeypatch.setattr(fetch, "serve", fake_serve)
    fetch.deploy()
    yield record
    get_settings.cache_clear()


def test_fetcher_runs_are_capped_by_the_setting(served):
    """Runs beyond the cap wait for a slot rather than being cancelled, so a
    queued notification is drained later instead of waiting for the next
    webhook."""
    fetcher = served["deployments"][FETCHER_DEPLOYMENT_NAME]

    assert fetcher.concurrency_limit == 4
    assert fetcher.concurrency_options is None or (
        fetcher.concurrency_options.collision_strategy.value == "ENQUEUE"
    )


def test_the_worker_leaves_room_for_a_backfill_and_a_rollup(served):
    """Fetchers alone cannot fill every slot, so a backlog of them cannot starve
    the hourly backfill or the heart-rate rollups."""
    assert served["limit"] == 4 + 2


def test_the_backfill_still_runs_one_at_a_time(served):
    assert served["deployments"][BACKFILL_DEPLOYMENT_NAME].concurrency_limit == 1


def test_the_rollup_is_still_served(served):
    assert ROLLUP_DEPLOYMENT_NAME in served["deployments"]
