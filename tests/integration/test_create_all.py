"""Creating the tables, against real Postgres."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import inspect
from sqlmodel import SQLModel

from server.db.session import create_all

WORKERS = 4
ROUNDS = 5


def test_workers_starting_together_all_succeed(engine):
    """Each worker looks for missing tables at the same moment."""
    table = SQLModel.metadata.tables["avatars"]

    for _ in range(ROUNDS):
        table.drop(engine)
        together = Barrier(WORKERS)

        def start(together=together):
            together.wait()
            create_all(engine)

        with ThreadPoolExecutor(WORKERS) as workers:
            for started in [workers.submit(start) for _ in range(WORKERS)]:
                started.result()

        assert inspect(engine).has_table("avatars")
