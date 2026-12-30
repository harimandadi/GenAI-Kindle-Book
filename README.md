# GenAI Engineering: Build Production AI Applications

Code for the book by Harikrishna Mandadi (Hari). One running project:
a Banking Loan Assistant. All data and policy rules are fictional.

## Setup

    python -m venv .venv
    .venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
    pip install -r requirements.txt -r requirements-serve.txt pytest
    copy .env.example .env          # Linux/macOS: cp .env.example .env

## Run the tests

    pytest -q

The tests use scripted models, so they need no API key. Postgres tests are
skipped unless TEST_DATABASE_URL is set.

## Layout

- `chNN_*.py` — listings for chapter NN
- `tests/test_chNN*.py` — tests for chapter NN
- `bank_docs/`, `bank_pdfs/`, `loan_policy.txt` — sample data
- `gateway/`, `compose.yaml`, `Dockerfile` — deployment files
