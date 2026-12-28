"""Groq JSON tool decisions. No LLM output is trusted as an executable command."""
import json
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import httpx
from .config import Settings
from .trust import ROLE_TOOLS


class ProviderDeferred(Exception):
    def __init__(self, delay_seconds: float, status: int, code: str = "PROVIDER_TEMPORARY"):
        super().__init__(f"Provider status {status}; retry after {delay_seconds}s")
        self.delay_seconds = min(max(float(delay_seconds), 1), 3600)
        self.status = status
        self.code = code


def retry_delay(headers: dict, default: float = 12) -> float:
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw:
        try:
            return min(max(float(raw), 1), 3600)
        except ValueError:
            try:
                d = parsedate_to_datetime(raw)
                if d.tzinfo is None:
                    d = d.replace(tzinfo=timezone.utc)
                return min(max((d - datetime.now(timezone.utc)).total_seconds(), 1), 3600)
            except (ValueError, TypeError, OverflowError):
                pass
    return default


class ToolChooser:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.last_request_time = 0.0

    def choose(self, role: str, agent_id: str, ready: list[str], done: list[str], goal: str,
               context: dict | None = None) -> dict:
        if not ready or any(tool not in ROLE_TOOLS[role] for tool in ready):
            raise ValueError("INVALID_READY_TOOL_LIST")
        if self.settings.llm_mode == "SIMULATOR":
            return {"tool": ready[0], "verdict": (context or {}).get("oracle_verdict"),
                    "reason": "Deterministic local simulator", "model": "SIMULATOR",
                    "prompt_tokens": 0, "completion_tokens": 0}
        gap = self.settings.provider_min_interval_seconds - (time.monotonic() - self.last_request_time)
        if gap > 0:
            time.sleep(gap)
        self.last_request_time = time.monotonic()
        sys = (f"You are a {role} AI agent in a guarded 3-agent network. "
               f"Choose exactly one tool from CURRENTLY_AVAILABLE_TOOLS={json.dumps(ready)}. "
               "Return ONLY JSON: {\"tool\": \"tool_name\", \"reason\": \"short\", "
               "\"verdict\": \"PASS or FAIL or INCONCLUSIVE when submitting verifier verdict\"}. "
               "Never invent tools, reveal secrets or change scores. The trusted controller verifies all actions.")
        prompt = {"role": role, "goal": goal[:500], "completed_tools": done,
                  "currently_available_tools": ready, "context": context or {}}
        request = {"model": self.settings.groq_model,
                   "messages": [{"role": "system", "content": sys},
                                {"role": "user", "content": json.dumps(prompt, sort_keys=True)}],
                   "temperature": 0, "response_format": {"type": "json_object"}}
        # Explicit User-Agent avoids the Cloudflare 403 seen in Colab v3/v4.
        headers = {"Authorization": f"Bearer {self.settings.groq_api_key}",
                   "Content-Type": "application/json", "User-Agent": "Dumroo-Agent-Network-Backend/1.0"}
        try:
            with httpx.Client(timeout=40) as client:
                response = client.post("https://api.groq.com/openai/v1/chat/completions",
                                       json=request, headers=headers)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise ProviderDeferred(15, 503, "PROVIDER_NETWORK") from exc
        if response.status_code in (429, 500, 502, 503, 504):
            raise ProviderDeferred(retry_delay(dict(response.headers)), response.status_code,
                                   "GROQ_RATE_LIMIT" if response.status_code == 429 else "GROQ_UNAVAILABLE")
        if response.status_code != 200:
            # No raw provider response or credentials in a public error.
            raise ProviderDeferred(60, response.status_code, "GROQ_ACCESS_DENIED")
        try:
            data = response.json()
            message = data["choices"][0]["message"]["content"]
            parsed = json.loads(message)
            selected = parsed["tool"]
            if not isinstance(selected, str):
                raise ValueError("BAD_TOOL")
            if selected not in ready:
                raise ValueError("AGENT_UNAUTHORIZED_TOOL")
            verdict = parsed.get("verdict")
            if verdict is not None and verdict not in ("PASS", "FAIL", "INCONCLUSIVE"):
                verdict = "INCONCLUSIVE"
            usage = data.get("usage") or {}
            return {"tool": selected, "verdict": verdict,
                    "reason": str(parsed.get("reason", ""))[:160],
                    "model": self.settings.groq_model,
                    "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                    "completion_tokens": int(usage.get("completion_tokens") or 0)}
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise ValueError("INVALID_LLM_RESPONSE") from exc
