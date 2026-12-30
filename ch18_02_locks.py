"""One run per thread, in one process or across many."""
import threading
from contextlib import contextmanager

class Busy(Exception):
    """Another run on this thread has not finished."""

class MemoryLocks:
    """One process only: development and tests."""
    def __init__(self):
        self.held, self.guard = set(), threading.Lock()

    @contextmanager
    def hold(self, thread_id):
        with self.guard:
            if thread_id in self.held:
                raise Busy(thread_id)
            self.held.add(thread_id)
        try:
            yield
        finally:
            with self.guard:
                self.held.discard(thread_id)

class PostgresLocks:
    """Shared by every replica. The pool is only for locks, so
    runs cannot starve the checkpointer of connections."""
    def __init__(self, pool):
        self.pool = pool

    @contextmanager
    def hold(self, thread_id):
        key = "hashtextextended(%s, 0)"
        with self.pool.connection() as db:
            row = db.execute(
                f"SELECT pg_try_advisory_lock({key}) AS got",
                (thread_id,)).fetchone()
            if not row["got"]:
                raise Busy(thread_id)
            try:
                yield
            finally:
                db.execute(f"SELECT pg_advisory_unlock({key})",
                           (thread_id,))
