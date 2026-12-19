"""OpenAI-compatible LLM adapter with disk cache, usage tracking and budget guard.

Defaults target SubQ Savant, but everything is env-configurable so Blindspot
runs against any OpenAI-compatible endpoint:

    SUBQ_API_KEY     API key (falls back to OPENAI_API_KEY)
    SUBQ_BASE_URL    default https://api.subq.ai/v1
    SUBQ_MODEL       default subq-savant-1.4
    TOKEN_BUDGET     max input tokens allowed for the whole project

Every request is cached on disk keyed by a hash of the full request, so reruns
are free. `data/usage.json` records real API-reported token counts after every
call, and calls are refused once 95% of TOKEN_BUDGET is spent.
"""
from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import random
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = Path(os.environ.get("BLINDSPOT_CACHE", ROOT / "data" / "cache"))
USAGE_PATH = Path(os.environ.get("BLINDSPOT_USAGE", ROOT / "data" / "usage.json"))

# SubQ Savant list prices (docs.subq.ai, Models & pricing).
PRICE_INPUT_PER_M = 0.10
PRICE_CACHED_INPUT_PER_M = 0.01
PRICE_OUTPUT_PER_M = 0.50

DEFAULT_BASE_URL = "https://api.subq.ai/v1"
DEFAULT_MODEL = "subq-savant-1.4"

_encoder = None
_encoder_lock = threading.Lock()


class BudgetExceeded(RuntimeError):
    """Raised before a call that would push spend past 95% of TOKEN_BUDGET."""


class MissingConfig(RuntimeError):
    """Raised when the endpoint or key is not configured."""


def _env_int(name: str) -> int | None:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return None
    return int(float(raw))


def estimate_tokens(text: str) -> int:
    """Local token estimate, only used for planning and drift checks."""
    global _encoder
    with _encoder_lock:
        if _encoder is None:
            try:
                import tiktoken

                _encoder = tiktoken.get_encoding("cl100k_base")
            except Exception:  # pragma: no cover - offline fallback
                _encoder = False
    if _encoder:
        return len(_encoder.encode(text))
    return max(1, len(text) // 4)


def cost_usd(prompt_tokens: int, cached_tokens: int, completion_tokens: int) -> float:
    uncached = max(0, prompt_tokens - cached_tokens)
    return (
        uncached * PRICE_INPUT_PER_M
        + cached_tokens * PRICE_CACHED_INPUT_PER_M
        + completion_tokens * PRICE_OUTPUT_PER_M
    ) / 1_000_000


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class UsageTracker:
    """Thread- and process-safe token accounting persisted to JSON."""

    def __init__(self, path: Path | str = USAGE_PATH, budget: int | None = None):
        self.path = Path(path)
        self.lock_path = self.path.with_suffix(self.path.suffix + ".lock")
        self.budget = budget if budget is not None else _env_int("TOKEN_BUDGET")
        self._mutex = threading.RLock()

    @staticmethod
    def _empty() -> dict:
        return {
            "budget_tokens": None,
            "input_tokens": 0,
            "cached_input_tokens": 0,
            "output_tokens": 0,
            "api_calls": 0,
            "cache_hits": 0,
            "estimated_cost_usd": 0.0,
            "by_family": {},
            "calls": [],
            "updated_at": None,
        }

    def _load(self) -> dict:
        try:
            data = json.loads(self.path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            data = self._empty()
        base = self._empty()
        base.update(data)
        return base

    def _save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data["updated_at"] = now_iso()
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1))
        os.replace(tmp, self.path)

    @contextlib.contextmanager
    def _locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._mutex:
            with open(self.lock_path, "a+") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                try:
                    data = self._load()
                    yield data
                    self._save(data)
                finally:
                    fcntl.flock(lock, fcntl.LOCK_UN)

    def check_budget(self, planned_input_tokens: int = 0) -> None:
        if not self.budget:
            return
        with self._locked() as data:
            spent = data["input_tokens"]
            if spent + planned_input_tokens > 0.95 * self.budget:
                raise BudgetExceeded(
                    f"budget guard: {spent} spent + {planned_input_tokens} planned "
                    f"> 95% of TOKEN_BUDGET={self.budget}"
                )

    def record(
        self,
        *,
        task_id: str,
        family: str,
        prompt_tokens: int,
        completion_tokens: int,
        cached_tokens: int,
        latency_s: float,
        model: str,
        cache_hit: bool = False,
        meta: dict | None = None,
    ) -> dict:
        with self._locked() as data:
            if self.budget:
                data["budget_tokens"] = self.budget
            entry = {
                "ts": now_iso(),
                "task_id": task_id,
                "family": family,
                "model": model,
                "prompt_tokens": prompt_tokens,
                "cached_tokens": cached_tokens,
                "completion_tokens": completion_tokens,
                "latency_s": round(latency_s, 3),
                "cache_hit": cache_hit,
                "cost_usd": 0.0
                if cache_hit
                else round(cost_usd(prompt_tokens, cached_tokens, completion_tokens), 6),
            }
            if meta:
                entry.update(meta)
            if cache_hit:
                data["cache_hits"] += 1
            else:
                data["input_tokens"] += prompt_tokens
                data["cached_input_tokens"] += cached_tokens
                data["output_tokens"] += completion_tokens
                data["api_calls"] += 1
                data["estimated_cost_usd"] = round(
                    data["estimated_cost_usd"] + entry["cost_usd"], 6
                )
                fam = data["by_family"].setdefault(
                    family, {"input_tokens": 0, "output_tokens": 0, "calls": 0}
                )
                fam["input_tokens"] += prompt_tokens
                fam["output_tokens"] += completion_tokens
                fam["calls"] += 1
            data["calls"].append(entry)
            return entry

    def summary(self) -> dict:
        with self._locked() as data:
            return json.loads(json.dumps(data))

    def budget_state(self) -> dict:
        data = self.summary()
        budget = self.budget or data.get("budget_tokens")
        spent = data["input_tokens"]
        return {
            "budget": budget,
            "spent_input_tokens": spent,
            "remaining_input_tokens": None if not budget else budget - spent,
            "pct_used": None if not budget else round(100 * spent / budget, 2),
            "output_tokens": data["output_tokens"],
            "estimated_cost_usd": data["estimated_cost_usd"],
        }


def _request_hash(base_url: str, payload: dict) -> str:
    blob = json.dumps({"base_url": base_url, "payload": payload}, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


class LLMClient:
    """One fixed, cacheable chat interface used by every probe."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        budget: int | None = None,
        cache_dir: Path | str | None = None,
        usage_path: Path | str | None = None,
        max_retries: int = 5,
        timeout: float = 900.0,
        max_tokens: int | None = None,
        temperature: float | None = None,
        reasoning_effort: str | None = None,
    ):
        self.api_key = (
            api_key
            or os.environ.get("SUBQ_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
            or ""
        )
        self.base_url = (
            base_url or os.environ.get("SUBQ_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        self.model = model or os.environ.get("SUBQ_MODEL") or DEFAULT_MODEL
        self.cache_dir = Path(cache_dir) if cache_dir else CACHE_DIR
        self.usage = UsageTracker(usage_path or USAGE_PATH, budget=budget)
        self.max_retries = max_retries
        self.timeout = timeout
        self.max_tokens = (
            max_tokens
            if max_tokens is not None
            else _env_int("LLM_MAX_TOKENS") or 16384
        )
        temp_env = os.environ.get("LLM_TEMPERATURE")
        self.temperature = (
            temperature if temperature is not None else (float(temp_env) if temp_env else None)
        )
        self.reasoning_effort = reasoning_effort or os.environ.get(
            "LLM_REASONING_EFFORT"
        )

    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / key[:2] / f"{key}.json.gz"

    def _cache_get(self, key: str) -> dict | None:
        path = self._cache_path(key)
        if not path.exists():
            return None
        import gzip

        with gzip.open(path, "rt") as fh:
            return json.load(fh)

    def _cache_put(self, key: str, entry: dict) -> None:
        import gzip

        path = self._cache_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with gzip.open(tmp, "wt") as fh:
            json.dump(entry, fh)
        os.replace(tmp, path)

    def _post(self, payload: dict) -> dict:
        if not self.api_key:
            raise MissingConfig(
                "no API key: set SUBQ_API_KEY (or OPENAI_API_KEY) to run live calls"
            )
        url = f"{self.base_url}/chat/completions"
        body = json.dumps(payload).encode()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        last_err: Exception | None = None
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode())
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode(errors="replace")[:2000]
                last_err = RuntimeError(f"HTTP {exc.code} from {url}: {detail}")
                if exc.code == 429 or exc.code >= 500:
                    retry_after = float(exc.headers.get("Retry-After") or 0)
                    delay = retry_after or min(60, 2**attempt) + random.random()
                    time.sleep(delay)
                    continue
                raise last_err
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                last_err = exc
                time.sleep(min(60, 2**attempt) + random.random())
        raise RuntimeError(f"request failed after retries: {last_err}")

    def chat(
        self,
        messages: list[dict],
        *,
        task_id: str = "adhoc",
        family: str = "adhoc",
        max_tokens: int | None = None,
        prompt_cache_key: str | None = None,
        response_format: dict | None = None,
        temperature: float | None = None,
        reasoning_effort: str | None = None,
        meta: dict | None = None,
    ) -> dict:
        """Send one chat request. Returns text + real usage. Cached by full request."""
        payload: dict = {"model": self.model, "messages": messages}
        cap = max_tokens if max_tokens is not None else self.max_tokens
        if cap:
            payload["max_tokens"] = cap
        temp = temperature if temperature is not None else self.temperature
        if temp is not None:
            payload["temperature"] = temp
        effort = reasoning_effort or self.reasoning_effort
        if effort:
            payload["reasoning_effort"] = effort
        if prompt_cache_key:
            payload["prompt_cache_key"] = prompt_cache_key
        if response_format:
            payload["response_format"] = response_format

        key = _request_hash(self.base_url, payload)
        cached = self._cache_get(key)
        if cached is not None:
            usage = cached.get("usage", {})
            self.usage.record(
                task_id=task_id,
                family=family,
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                cached_tokens=usage.get("cached_tokens", 0),
                latency_s=0.0,
                model=self.model,
                cache_hit=True,
                meta=meta,
            )
            return {
                "text": cached["text"],
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
                "cached_tokens": usage.get("cached_tokens", 0),
                "latency_s": 0.0,
                "cache_hit": True,
                "model": self.model,
            }

        est = sum(estimate_tokens(m.get("content", "")) for m in messages)
        self.usage.check_budget(est)

        started = time.time()
        raw = self._post(payload)
        latency = time.time() - started
        usage = raw.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        completion_tokens = int(
            usage.get("completion_tokens") or usage.get("output_tokens") or 0
        )
        details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details") or {}
        cached_tokens = int(details.get("cached_tokens") or 0)
        choice = (raw.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        text = message.get("content") or ""

        entry = {
            "text": text,
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cached_tokens": cached_tokens,
            },
            "model": raw.get("model", self.model),
            "created_at": now_iso(),
            "estimated_prompt_tokens": est,
        }
        self._cache_put(key, entry)
        self.usage.record(
            task_id=task_id,
            family=family,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cached_tokens=cached_tokens,
            latency_s=latency,
            model=self.model,
            meta=meta,
        )
        return {
            "text": text,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "cached_tokens": cached_tokens,
            "latency_s": latency,
            "cache_hit": False,
            "model": raw.get("model", self.model),
        }
