"""
Simple OpenAI-compatible LLM client for novelWriter
"""
from __future__ import annotations

import json
import urllib.request
import urllib.error
from typing import Any, Dict, List
import re


class LLMClient:
    def __init__(self, base_url: str, api_key: str | None = None, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or ""
        self.timeout = timeout

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def chat(self,
             model: str,
             messages: List[Dict[str, Any]],
             temperature: float | None = None,
             top_p: float | None = None,
             max_tokens: int | None = None) -> str:
        """Call OpenAI-compatible /v1/chat/completions and return text content.
        This uses only the Python standard library to avoid new dependencies.
        """
        payload: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": False,
        }
        if temperature is not None:
            payload["temperature"] = float(temperature)
        if top_p is not None:
            payload["top_p"] = float(top_p)
        if max_tokens is not None and max_tokens > 0:
            payload["max_tokens"] = int(max_tokens)

        req = urllib.request.Request(
            url=f"{self.base_url}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.load(resp)
        except urllib.error.HTTPError as exc:  # pragma: no cover
            try:
                err = exc.read().decode("utf-8")
            except Exception:
                err = str(exc)
            raise RuntimeError(f"LLM HTTPError: {exc.code} {err}")
        except urllib.error.URLError as exc:  # pragma: no cover
            raise RuntimeError(f"LLM URLError: {exc.reason}")

        try:
            raw = str(data["choices"][0]["message"]["content"])  # type: ignore[index]
            return self.clean_text(raw)
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(f"Unexpected LLM response: {data!r}") from exc

    @staticmethod
    def clean_text(s: str) -> str:
        """Clean LLM outputs that may include control tags or hidden channels.

        Rules:
        - If a <|channel|>final<|message|> segment exists, return only its content
          up to the next <|end|> or end of string.
        - Otherwise, strip any <|channel|>...<|message|> segments (analysis/thinking) entirely.
        - Remove <think>...</think> blocks.
        - Remove residual <|...|> control tokens and <|start|>assistant markers.
        """
        if not s:
            return s
        text = s
        # Prefer final channel content if present
        m = re.search(r"(?is)<\|channel\|>\s*final\s*<\|message\|>(.*?)(?:<\|end\|>|$)", text)
        if m:
            text = m.group(1)
        else:
            # Remove any other channel/message blocks (analysis, tool, etc.)
            text = re.sub(r"(?is)<\|channel\|>.*?<\|message\|>.*?(?=(<\|channel\|>|<\|end\|>|$))", "", text)
        # Strip <think> blocks
        text = re.sub(r"(?is)<\s*think\s*>.*?<\s*/\s*think\s*>", "", text)
        # Remove residual control tokens
        text = re.sub(r"(?is)<\|[^>]*\|>", "", text)
        text = re.sub(r"(?is)<\s*start\s*>\s*assistant", "", text)
        return text.strip()
