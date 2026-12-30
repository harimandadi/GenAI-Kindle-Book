"""Scheduled maintenance: one replica at a time."""
import sys
from ch18_02_locks import Busy

def waiting_approvals(pool):
    """Cases a manager has not decided yet."""
    with pool.connection() as db:
        rows = db.execute("SELECT id FROM status WHERE state = "
                          "'WAITING' ORDER BY id").fetchall()
    return [row["id"] for row in rows]

def prune_chats(pool, saver, days):
    """Delete idle chats. Loan cases are records: never here."""
    with pool.connection() as db:
        rows = db.execute(
            "SELECT thread_id FROM checkpoints "
            "WHERE thread_id LIKE '%%:%%' GROUP BY thread_id "
            "HAVING max((checkpoint->>'ts')::timestamptz) "
            "< now() - make_interval(days => %s)",
            (days,)).fetchall()
    for row in rows:
        saver.delete_thread(row["thread_id"])
    return len(rows)

def run_once(locks, name, job):
    """Skip if another replica is already running this job."""
    try:
        with locks.hold(f"job:{name}"):
            return job()
    except Busy:
        return "skipped"

if __name__ == "__main__":
    import os
    from ch12_04_persistent import open_index
    from ch18_01_postgres import checkpointer, open_pool
    from ch18_02_locks import PostgresLocks
    url = os.environ["DATABASE_URL"]
    with open_pool(url, 2) as pool, open_pool(url, 2) as lock_pool:
        jobs = {
            "waiting": lambda: waiting_approvals(pool),
            "prune": lambda: prune_chats(
                pool, checkpointer(pool), days=30),
            "reindex": lambda: open_index()[1],
        }
        name = sys.argv[1]
        print(name, run_once(PostgresLocks(lock_pool), name,
                             jobs[name]))
