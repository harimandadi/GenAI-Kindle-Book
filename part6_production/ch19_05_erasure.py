"""Erase one customer's chats and traces, and record that you did."""
import httpx

def erase_chats(pool, saver, user_id):
    with pool.connection() as db:
        rows = db.execute(
            "SELECT DISTINCT thread_id FROM checkpoints "
            "WHERE starts_with(thread_id, %s)",
            (f"{user_id}:",)).fetchall()
    for row in rows:
        saver.delete_thread(row["thread_id"])
    return len(rows)

def erase_traces(http, project_id, user_id):
    """Ask LangSmith to delete runs that carry this user_id."""
    reply = http.post("/api/v1/runs/delete", json={
        "session_id": project_id,
        "metadata": {"user_id": user_id}})
    reply.raise_for_status()

def erase(user_id, pool, saver, audit, http, project_id, who):
    audit.add(who, "erasure.started", user_id, "")
    chats = erase_chats(pool, saver, user_id)
    erase_traces(http, project_id, user_id)
    audit.add(who, "erasure.requested", user_id, f"{chats} chats")
    return chats

if __name__ == "__main__":
    import os
    import sys
    from langsmith import Client
    from ch18_01_postgres import checkpointer, open_pool
    from ch19_03_audit import PostgresAudit
    project = Client().read_project(
        project_name=os.environ["LANGSMITH_PROJECT"])
    endpoint = os.getenv("LANGSMITH_ENDPOINT",
                         "https://api.smith.langchain.com")
    key = {"x-api-key": os.environ["LANGSMITH_API_KEY"]}
    with open_pool(os.environ["DATABASE_URL"], 2) as pool, \
            httpx.Client(base_url=endpoint, headers=key) as http:
        print(erase(sys.argv[1], pool, checkpointer(pool),
                    PostgresAudit(pool), http, str(project.id),
                    sys.argv[2]), "chats erased")
