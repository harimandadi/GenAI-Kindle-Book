"""Move the trusted records from a local file to Postgres."""
import loan_records as records

TABLES = [
    "CREATE TABLE IF NOT EXISTS status"
    "(id text PRIMARY KEY, state text, note text)",
    "CREATE TABLE IF NOT EXISTS approvals"
    "(id text PRIMARY KEY, amount double precision)",
    "CREATE TABLE IF NOT EXISTS letters(id text PRIMARY KEY)",
    "CREATE TABLE IF NOT EXISTS audit(n bigserial PRIMARY KEY, "
    "at text, actor text, action text, subject text, "
    "detail text, previous text, hash text)",
]

def create_tables(pool):
    with pool.connection() as db:
        for statement in TABLES:
            db.execute(statement)

def use_postgres(pool):
    """Point every replica at the same records."""
    def run(sql, *values):
        with pool.connection() as db:
            cursor = db.execute(sql, values)
            rows = cursor.fetchall() if cursor.description else []
            return rows, cursor.rowcount

    def set_status(application_id, state, note):
        run("INSERT INTO status VALUES (%s, %s, %s) "
            "ON CONFLICT (id) DO UPDATE SET "
            "state = excluded.state, note = excluded.note",
            application_id, state, note)

    def get_status(application_id):
        rows, _ = run("SELECT state, note FROM status "
                      "WHERE id = %s", application_id)
        if not rows:
            return ("NOT STARTED", "")
        return rows[0]["state"], rows[0]["note"]

    def record_approval(application_id, amount):
        run("INSERT INTO approvals VALUES (%s, %s) "
            "ON CONFLICT DO NOTHING", application_id, amount)

    def approved_amount(application_id):
        rows, _ = run("SELECT amount FROM approvals WHERE id = %s",
                      application_id)
        return rows[0]["amount"] if rows else None

    def release_letter(application_id):
        _, changed = run("INSERT INTO letters VALUES (%s) "
                         "ON CONFLICT DO NOTHING", application_id)
        return changed == 1

    for function in (set_status, get_status, record_approval,
                     approved_amount, release_letter):
        setattr(records, function.__name__, function)
