"""Ollama transport and the provider contract."""
import ipaddress
import json
import os
from typing import Protocol
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class ProviderError(Exception):
    """The provider was unavailable or returned an unusable response."""


class Provider(Protocol):
    mode: str

    def complete(self, messages: list[dict], tools: list[dict]) -> dict: ...


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Ollama:
    mode = "ollama"

    def __init__(self):
        self.base_url = os.getenv("IT_SUPPORT_OLLAMA_URL", "http://127.0.0.1:11434")
        address = urlsplit(self.base_url)
        if (
            address.scheme != "http"
            or address.username is not None
            or address.path not in ("", "/")
            or address.query
            or address.fragment
        ):
            raise ValueError("Ollama requires a plain HTTP loopback origin.")
        try:
            loopback = ipaddress.ip_address(address.hostname or "").is_loopback
        except ValueError:
            loopback = False
        if not loopback:
            raise ValueError("Use a numeric loopback address for Ollama.")
        self.base_url = self.base_url.rstrip("/")
        self.model = os.getenv("IT_SUPPORT_OLLAMA_MODEL", "qwen3.5:4b")
        if not self.model or self.model.lower().endswith((":cloud", "-cloud")):
            raise ValueError("Select an installed local Ollama model.")
        self.context = int(os.getenv("IT_SUPPORT_CONTEXT", "8192"))
        self.predict = int(os.getenv("IT_SUPPORT_PREDICT", "512"))
        self.timeout = int(os.getenv("IT_SUPPORT_TIMEOUT", "60"))
        if not (1024 <= self.context <= 16384 and 1 <= self.predict <= 2048 and 1 <= self.timeout <= 180):
            raise ValueError("Ollama context, generation or timeout is outside the supported range.")
        self.keep_alive = os.getenv("IT_SUPPORT_KEEP_ALIVE", "2m")
        self.http = build_opener(ProxyHandler({}), NoRedirect())

    def request(self, path: str, payload: dict | None = None) -> dict:
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(self.base_url + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with self.http.open(request, timeout=self.timeout) as response:
                raw = response.read(1024 * 1024 + 1)
            if len(raw) > 1024 * 1024:
                raise ProviderError("Ollama response exceeded the size limit.")
            result = json.loads(raw)
        except (URLError, OSError, ValueError, RecursionError) as error:
            raise ProviderError("Ollama request failed. Check the local server and model.") from error
        if not isinstance(result, dict) or "error" in result:
            raise ProviderError("Ollama returned an unusable response.")
        return result

    def verify_model(self) -> dict:
        models = self.request("/api/tags").get("models", [])
        if not isinstance(models, list):
            raise ProviderError("Ollama returned an invalid model inventory.")
        for model in models:
            if (
                isinstance(model, dict)
                and model.get("name") == self.model
                and type(model.get("size")) is int
                and model.get("size", 0) > 0
                and not (model.get("remote_model") or model.get("remote_host"))
            ):
                return model
        raise ProviderError("The configured model is absent from the local Ollama model inventory.")

    def complete(self, messages: list[dict], tools: list[dict]) -> dict:
        result = self.request("/api/chat", {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "think": False,
            "keep_alive": self.keep_alive,
            "options": {"num_ctx": self.context, "num_predict": self.predict, "temperature": 0},
        })
        if not isinstance(result.get("message"), dict):
            raise ProviderError("Ollama returned an invalid chat message.")
        return result
