"""Remove personal data before a trace leaves your machine."""
from langsmith import Client
from langsmith.anonymizer import create_anonymizer

RULES = [
    {"pattern": r"[\w.+-]+@[\w-]+\.[\w.]+", "replace": "<email>"},
    {"pattern": r"\b(?:\d[ -]?){13,16}\b", "replace": "<card>"},
    {"pattern": r"\b[6-9]\d{9}\b", "replace": "<phone>"},
    {"pattern": r"\b[A-Z]{5}\d{4}[A-Z]\b", "replace": "<pan>"},
]

def safe_client(**options):
    """Use options such as hide_metadata or a test session."""
    return Client(anonymizer=create_anonymizer(RULES), **options)

if __name__ == "__main__":
    clean = create_anonymizer(RULES)
    print(clean({"input": "Mail ravi@example.com, "
                          "phone 9876543210, PAN ABCDE1234F"}))
