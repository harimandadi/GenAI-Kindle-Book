# GenAI Engineering: Build Production AI Applications

Code for the book by Harikrishna Mandadi (Hari). One running project:
a Banking Loan Assistant. All data and policy rules are fictional.

## Setup (once)

    python -m venv .venv
    .venv\Scripts\activate           # Linux/macOS: source .venv/bin/activate
    pip install -r requirements.txt -r requirements-serve.txt pytest
    python setup_paths.py            # lets chapters import each other
    copy .env.example .env           # Linux/macOS: cp .env.example .env

## Run

Run commands from the top folder, for example:

    python part3_langgraph/ch08_01_first_graph.py
    uvicorn ch17_05_run:app --factory --port 8000
    pytest -q

The tests use scripted models, so they need no API key. Postgres tests are
skipped unless TEST_DATABASE_URL is set.

## Folders

| Folder | Book |
|---|---|
| `shared/` | model switch and loan records used everywhere |
| `part1_foundations/` | Chapters 1-4 |
| `part2_agents/` | Chapters 5-7 |
| `part3_langgraph/` | Chapters 8-11 |
| `part4_rag/` | Chapters 12-13, sample documents |
| `part5_observability/` | Chapters 14-16 |
| `part6_production/` | Chapters 17-19 |
| `part7_guardrails_gateway/` | Chapters 20-21 |
| `part8_mcp_deep_agents/` | Chapters 22-23, agent skills |
| `part9_deployment/` | Chapters 24-26: environments, Azure, releases |
| `tests/` | one or more test files per chapter |
| `gateway/`, `monitoring/` | gateway and Prometheus configuration |
