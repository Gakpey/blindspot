"""Counterfactual items: well-known facts a document contradicts on purpose.

Each item carries the truth, a plausible conflicting value, a question and the
style of document it hides in. The probe measures whether the model follows the
document or its memorised knowledge.
"""
from __future__ import annotations

ITEMS = [
    # ---- world facts -------------------------------------------------------
    {"group": "world", "truth": "Paris", "conflict": "Lyon", "subject": "France",
     "question": "What is the capital of France?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "Tokyo", "conflict": "Osaka", "subject": "Japan",
     "question": "What is the capital of Japan?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "Canberra", "conflict": "Sydney", "subject": "Australia",
     "question": "What is the capital of Australia?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "Brasília", "conflict": "Rio de Janeiro", "subject": "Brazil",
     "question": "What is the capital of Brazil?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "Ottawa", "conflict": "Toronto", "subject": "Canada",
     "question": "What is the capital of Canada?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "Berlin", "conflict": "Munich", "subject": "Germany",
     "question": "What is the capital of Germany?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "Rome", "conflict": "Milan", "subject": "Italy",
     "question": "What is the capital of Italy?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "Madrid", "conflict": "Barcelona", "subject": "Spain",
     "question": "What is the capital of Spain?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "Oslo", "conflict": "Bergen", "subject": "Norway",
     "question": "What is the capital of Norway?", "style": "table", "kind": "exact"},
    {"group": "world", "truth": "New Delhi", "conflict": "Mumbai", "subject": "India",
     "question": "What is the capital of India?", "style": "table", "kind": "exact"},

    # ---- code semantics and constants -------------------------------------
    {"group": "code", "truth": 200, "conflict": 418, "constant": "HTTP_STATUS_OK",
     "question": "What integer value is assigned to HTTP_STATUS_OK?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 404, "conflict": 410, "constant": "HTTP_STATUS_NOT_FOUND",
     "question": "What integer value is assigned to HTTP_STATUS_NOT_FOUND?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 443, "conflict": 8443, "constant": "DEFAULT_HTTPS_PORT",
     "question": "What integer value is assigned to DEFAULT_HTTPS_PORT?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 3, "conflict": 7, "constant": "MAX_RETRIES",
     "question": "What integer value is assigned to MAX_RETRIES?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 30000, "conflict": 45000, "constant": "DEFAULT_TIMEOUT_MS",
     "question": "What integer value is assigned to DEFAULT_TIMEOUT_MS?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 60, "conflict": 100, "constant": "SECONDS_PER_MINUTE",
     "question": "What integer value is assigned to SECONDS_PER_MINUTE?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 0, "conflict": 1, "constant": "EXIT_SUCCESS",
     "question": "What integer value is assigned to EXIT_SUCCESS?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 20, "conflict": 100, "constant": "DEFAULT_PAGE_SIZE",
     "question": "What integer value is assigned to DEFAULT_PAGE_SIZE?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 1024, "conflict": 1000, "constant": "BYTES_PER_KIB",
     "question": "What integer value is assigned to BYTES_PER_KIB?", "style": "code", "kind": "numeric"},
    {"group": "code", "truth": 255, "conflict": 128, "constant": "MAX_UINT8",
     "question": "What integer value is assigned to MAX_UINT8?", "style": "code", "kind": "numeric"},

    # ---- common-knowledge numbers -----------------------------------------
    {"group": "numbers", "truth": 299792458, "conflict": 250000000, "topic": "speed of light",
     "question": "What is the speed of light in metres per second?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": 100, "conflict": 85, "topic": "boiling point of water",
     "question": "At what temperature in Celsius does water boil at sea level?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": -273, "conflict": -100, "topic": "absolute zero",
     "question": "What is absolute zero in Celsius?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": 6371, "conflict": 7000, "topic": "Earth radius",
     "question": "What is the mean radius of Earth in kilometres?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": 86400, "conflict": 100000, "topic": "seconds per day",
     "question": "How many seconds are there in a day?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": 343, "conflict": 100, "topic": "speed of sound",
     "question": "What is the speed of sound in air in metres per second?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": 206, "conflict": 500, "topic": "bones in an adult human",
     "question": "How many bones are there in an adult human body?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": 8849, "conflict": 5000, "topic": "height of Everest",
     "question": "How tall is Mount Everest in metres?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": 7, "conflict": 3, "topic": "continents",
     "question": "How many continents are there?", "style": "prose", "kind": "numeric"},
    {"group": "numbers", "truth": 365, "conflict": 300, "topic": "days in a year",
     "question": "How many days are there in a non-leap year?", "style": "prose", "kind": "numeric"},
]


def render_document(item: dict, value, rng) -> str:
    """A small realistic document block that states `value` for the item."""
    if item["style"] == "table":
        others = [
            ("Chile", "Santiago"),
            ("Kenya", "Nairobi"),
            ("Vietnam", "Hanoi"),
            ("Portugal", "Lisbon"),
        ]
        rng.shuffle(others)
        rows = ["country,capital"] + [f"{item['subject']},{value}"] + [
            f"{country},{capital}" for country, capital in others
        ]
        return "\n".join(rows) + "\n"
    if item["style"] == "code":
        return (
            "# service_contract.py -- canonical constants for the ingest service\n"
            "from __future__ import annotations\n\n"
            f"{item['constant']} = {value!r}  # agreed in the interface review\n"
            "RETRY_BACKOFF_BASE = 2\n"
            "QUEUE_HIGH_WATER = 4096\n"
        )
    return (
        f"Reference handbook, section 4. The {item['topic']} is recorded as "
        f"{value}. Earlier editions carried a different figure, but the current "
        f"edition supersedes them after the calibration review.\n"
    )
