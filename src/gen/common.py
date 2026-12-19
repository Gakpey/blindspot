"""Shared machinery for code-generated tasks: corpora, placement, task shape.

Every task is reproducible from (family, seed, length, depth): the same inputs
produce byte-identical prompts, gold answers and verifier specs.
"""
from __future__ import annotations

import hashlib
import random
from dataclasses import asdict, dataclass, field

import tiktoken

ENC = tiktoken.get_encoding("cl100k_base")


def ntok(text: str) -> int:
    return len(ENC.encode(text))


def stable_int(text: str) -> int:
    return int(hashlib.sha256(text.encode()).hexdigest()[:12], 16)


# ---------------------------------------------------------------- corpora ----

HOSTS = [f"node-{i:02d}" for i in range(1, 40)]
SERVICES = [
    "payments-api",
    "auth-gateway",
    "ingest-worker",
    "billing-cron",
    "search-indexer",
    "session-store",
    "audit-log",
    "notify-svc",
]
LEVELS = ["DEBUG", "INFO", "INFO", "INFO", "WARN", "ERROR"]
PATHS = [
    "/v1/charges",
    "/v1/users",
    "/v1/sessions",
    "/v2/orders",
    "/healthz",
    "/v1/search",
    "/internal/flush",
    "/v1/invoices",
]
WORDS = (
    "relay ledger interval packet buffer signal archive window channel "
    "segment anchor vector spindle lattice quorum delta margin cursor "
    "beacon marrow harbor kettle amber basalt cinder ember fathom girder "
    "harrow isthmus juniper kestrel lantern meadow nimbus orchard pillar"
).split()


def _log_line(rng: random.Random) -> str:
    ts = f"2026-0{rng.randint(1, 5)}-{rng.randint(10, 28)}T{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}.{rng.randint(0, 999):03d}Z"
    host = rng.choice(HOSTS)
    svc = rng.choice(SERVICES)
    level = rng.choice(LEVELS)
    status = rng.choice([200, 200, 200, 201, 204, 301, 400, 404, 429, 500, 502, 503])
    path = rng.choice(PATHS)
    ms = rng.randint(1, 2200)
    nbytes = rng.randint(80, 90000)
    pid = rng.randint(1000, 9999)
    return (
        f"{ts} {host} {svc}[{pid}]: level={level} method={rng.choice(['GET', 'POST', 'PUT', 'DELETE'])} "
        f"path={path} status={status} bytes={nbytes} ms={ms} trace={rng.getrandbits(48):012x}"
    )


def _stack_trace(rng: random.Random) -> str:
    exc = rng.choice(["TimeoutError", "ConnectionResetError", "KeyError", "ValueError"])
    fn = rng.choice(["flush_batch", "handle_request", "refresh_slot", "decode_frame"])
    return (
        f"Traceback (most recent call last):\n"
        f'  File "/srv/app/{rng.choice(SERVICES).replace("-", "_")}/worker.py", line {rng.randint(20, 400)}, in {fn}\n'
        f"    result = handler(payload)\n"
        f"  File \"/srv/app/core/pipeline.py\", line {rng.randint(20, 400)}, in run\n"
        f"    return self._stage(payload)\n"
        f"{exc}: transient failure while draining queue (attempt {rng.randint(1, 5)})"
    )


CUSTOMERS = ["Hartley Supply", "Vane & Co", "Ostrander Freight", "Cobalt Works", "Juniper Labs", "Marrow Foods"]
SKUS = [f"SKU-{i:04d}" for i in range(100, 160)]
REGIONS = ["emea", "apac", "amer", "latam"]


def _table_chunk(rng: random.Random) -> str:
    rows = ["order_id,customer,sku,qty,unit_price,status,region"]
    for _ in range(rng.randint(12, 30)):
        rows.append(
            f"ORD-{rng.randint(100000, 999999)},{rng.choice(CUSTOMERS)},{rng.choice(SKUS)},"
            f"{rng.randint(1, 40)},{rng.randint(199, 4999) / 100:.2f},"
            f"{rng.choice(['paid', 'paid', 'pending', 'refunded', 'shipped'])},{rng.choice(REGIONS)}"
        )
    return "\n".join(rows) + "\n"


CLASS_NAMES = ["LedgerEntry", "FrameCursor", "SlotTable", "RetryPolicy", "QuorumView", "BufferRing"]


def _code_chunk(rng: random.Random) -> str:
    cls = rng.choice(CLASS_NAMES)
    field_name = rng.choice(["seq", "epoch", "capacity", "owner", "checksum"])
    fn = rng.choice(["advance", "reconcile", "drain", "snapshot", "coalesce"])
    doc = " ".join(rng.sample(WORDS, 6)).capitalize()
    return (
        f"class {cls}:\n"
        f'    """{doc}."""\n\n'
        f"    {field_name}: int = {rng.randint(0, 4096)}\n"
        f"    retries: int = {rng.randint(0, 5)}\n\n"
        f"    def {fn}(self, batch: list[dict]) -> list[dict]:\n"
        f"        out = []\n"
        f"        for item in batch:\n"
        f"            if item.get('{field_name}') is None:\n"
        f"                continue\n"
        f"            item['{field_name}'] = int(item['{field_name}']) + {rng.randint(1, 9)}\n"
        f"            out.append(item)\n"
        f"        return out\n\n"
    )


PROSE_SUBJECTS = [
    "the night crew", "the survey team", "the harbor office", "the relay station",
    "the archive staff", "the maintenance ledger", "the field engineer",
]
PROSE_VERBS = ["recorded", "logged", "re-checked", "annotated", "drained", "sealed"]
PROSE_OBJECTS = [
    "the pressure readings from the northern span",
    "a bundle of invoices from the autumn quarter",
    "the calibration notes for the eastern transmitter",
    "two crates of index cards from the basement archive",
    "the tide tables for the outer islands",
]


def _prose_chunk(rng: random.Random) -> str:
    sentences = []
    for _ in range(rng.randint(4, 8)):
        sentences.append(
            f"{rng.choice(PROSE_SUBJECTS).capitalize()} {rng.choice(PROSE_VERBS)} "
            f"{rng.choice(PROSE_OBJECTS)} after the {rng.choice(WORDS)} shifted "
            f"by {rng.randint(2, 40)} {rng.choice(['units', 'degrees', 'millimetres', 'seconds'])}."
        )
    return " ".join(sentences) + "\n\n"


STYLE_MAKERS = {
    "logs": _log_line,
    "table": _table_chunk,
    "code": _code_chunk,
    "prose": _prose_chunk,
}
STYLES = list(STYLE_MAKERS)


class Filler:
    """Endless token stream of realistic filler for one corpus style."""

    def __init__(self, style: str, rng: random.Random):
        self.style = style if style != "mixed" else STYLES[rng.randrange(len(STYLES))]
        self.rng = rng
        self._tokens: list[int] = []
        self._pos = 0

    def _extend(self) -> None:
        maker = STYLE_MAKERS[self.style]
        if self.style == "logs":
            chunk = "\n".join(maker(self.rng) for _ in range(self.rng.randint(30, 60))) + "\n"
            if self.rng.random() < 0.08:
                chunk += _stack_trace(self.rng) + "\n"
        else:
            chunk = maker(self.rng) if self.style != "mixed" else _prose_chunk(self.rng)
        self._tokens.extend(ENC.encode(chunk))

    def take(self, n: int) -> str:
        while len(self._tokens) - self._pos < n:
            self._extend()
        toks = self._tokens[self._pos : self._pos + n]
        self._pos += n
        return ENC.decode(toks)


def assemble(
    rng: random.Random,
    style: str,
    target_tokens: int,
    insertions: list[tuple[float, str]],
) -> str:
    """Build a context of ~target_tokens with insertions at depth fractions.

    depth 0.0 = start of context, 1.0 = end of context.
    """
    ordered = sorted(insertions, key=lambda pair: pair[0])
    ins_tokens = sum(ntok(text) for _, text in ordered)
    filler_tokens = max(256, target_tokens - ins_tokens)
    filler = Filler(style, rng)
    parts: list[str] = []
    consumed = 0
    for depth, text in ordered:
        cut = int(round(min(1.0, max(0.0, depth)) * filler_tokens))
        cut = max(consumed, min(filler_tokens, cut))
        parts.append(filler.take(cut - consumed))
        consumed = cut
        parts.append(text)
    parts.append(filler.take(filler_tokens - consumed))
    return "".join(parts)


# ---------------------------------------------------------------- prompts ----

SYSTEM_DOCUMENT = (
    "You answer questions about one long document. Use only the document, "
    "never outside knowledge. Reply with strict JSON only: "
    '{"answer": <answer>}.'
)

SYSTEM_QUESTION = (
    "Answer the question carefully. If a document is provided, treat it as "
    "the source of truth. Reply with strict JSON only: {\"answer\": <answer>}."
)


def document_prompt(context: str, question: str, system: str = SYSTEM_DOCUMENT) -> list[dict]:
    return [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": (
                f"<document>\n{context}\n</document>\n\n"
                f"Question: {question}\n\n"
                'Reply with strict JSON only: {"answer": ...}'
            ),
        },
    ]


def bare_question(question: str) -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM_QUESTION},
        {"role": "user", "content": question + '\n\nReply with strict JSON only: {"answer": ...}'},
    ]


# ------------------------------------------------------------------ task -----


@dataclass
class Task:
    id: str
    family: str
    seed: int
    target_length: int
    depth: float
    messages: list[dict]
    gold: object
    verifier: dict
    meta: dict = field(default_factory=dict)

    @property
    def prompt_tokens_estimate(self) -> int:
        return sum(ntok(m["content"]) for m in self.messages)

    def to_json(self) -> dict:
        data = asdict(self)
        data["prompt"] = self.messages[-1]["content"]
        data["prompt_tokens_estimate"] = self.prompt_tokens_estimate
        return data


def task_id(family: str, seed: int, length: int, depth: float, variant: str = "") -> str:
    tag = f"-{variant}" if variant else ""
    return f"{family}{tag}-{length // 1000}k-d{int(round(depth * 100)):03d}-s{seed}"


def make_task(
    *,
    family: str,
    seed: int,
    target_length: int,
    depth: float,
    context: str,
    question: str,
    gold,
    verifier: dict,
    meta: dict | None = None,
    variant: str = "",
    style: str = "mixed",
    system: str = SYSTEM_DOCUMENT,
    bare: bool = False,
) -> Task:
    messages = bare_question(question) if bare else document_prompt(context, question, system)
    meta = dict(meta or {})
    meta.setdefault("style", style)
    meta.setdefault("variant", variant)
    return Task(
        id=task_id(family, seed, target_length, depth, variant),
        family=family,
        seed=seed,
        target_length=target_length,
        depth=depth,
        messages=messages,
        gold=gold,
        verifier=verifier,
        meta=meta,
    )
