"""Sync client.

  >>> client = Kranth(api_key="kr_live_…")
  >>> sim = client.sims.create(idea_text="…", persona_count=50, model_id="claude-sonnet-4-6")
  >>> for ev in client.sims.stream(sim.sim_id):
  ...     ...
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any, Iterator

import httpx

from kranth._models import (
    ApiKey,
    CreateApiKeyResponse,
    CreateSimResponse,
    ListSimsResponse,
    Me,
    ModelInfo,
    SimEvent,
    SimSummary,
    Usage,
)
from kranth._transport import DEFAULT_BASE_URL, build_headers, raise_for_status


class Kranth:
    """Synchronous Kranth API client.

    Wraps an httpx.Client; resource sub-clients hang off `sims`, `api_keys`,
    `models`, `billing`.
    """

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str | None = None,
        timeout: float = 30.0,
        client: httpx.Client | None = None,
    ):
        if not api_key:
            raise ValueError("api_key is required")
        self.api_key = api_key
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._owns_client = client is None
        self._http = client or httpx.Client(timeout=timeout)
        self.sims = _Sims(self)
        self.api_keys = _ApiKeys(self)
        self.models = _Models(self)
        self.billing = _Billing(self)

    # ── context manager ────────────────────────────────────────
    def __enter__(self) -> "Kranth":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    # ── thin verbs (used by resource classes) ──────────────────
    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any | None = None,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        resp = self._http.request(
            method,
            f"{self.base_url}{path}",
            headers=build_headers(self.api_key, idempotency_key),
            json=json_body,
            params=params,
        )
        raise_for_status(resp)
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    def me(self) -> Me:
        return Me(**self._request("GET", "/v1/me"))


# ─── resources ─────────────────────────────────────────────────


class _Sims:
    def __init__(self, parent: Kranth):
        self._p = parent

    def create(
        self,
        *,
        idea_text: str,
        persona_count: int,
        model_id: str,
        training_opt_in: bool | None = None,
        idempotency_key: str | None = None,
    ) -> CreateSimResponse:
        body: dict[str, Any] = {
            "idea_text": idea_text,
            "persona_count": persona_count,
            "model_id": model_id,
        }
        if training_opt_in is not None:
            body["training_opt_in"] = training_opt_in
        data = self._p._request("POST", "/v1/sims", json_body=body, idempotency_key=idempotency_key)
        return CreateSimResponse(**data)

    def get(self, sim_id: str) -> SimSummary:
        return SimSummary(**self._p._request("GET", f"/v1/sims/{sim_id}"))

    def list(
        self,
        *,
        status: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
    ) -> ListSimsResponse:
        params: dict[str, Any] = {}
        if status is not None:
            params["status"] = status
        if cursor is not None:
            params["cursor"] = cursor
        if limit is not None:
            params["limit"] = limit
        data = self._p._request("GET", "/v1/sims", params=params)
        return ListSimsResponse(
            sims=[SimSummary(**s) for s in data["sims"]],
            next_cursor=data.get("next_cursor"),
        )

    def cancel(self, sim_id: str) -> dict[str, Any]:
        return self._p._request("POST", f"/v1/sims/{sim_id}/cancel")

    def export(self, sim_id: str) -> dict[str, Any]:
        return self._p._request("GET", f"/v1/sims/{sim_id}/export")

    def stream(self, sim_id: str) -> Iterator[SimEvent]:
        """Subscribe to the sim's SSE event stream.

        Yields one [`SimEvent`][kranth.SimEvent] per server frame. Terminal
        kinds are `sim.complete` and `sim.failed` — the iterator naturally
        ends when the server closes the stream.
        """
        token_resp = self._p._request("POST", f"/v1/sims/{sim_id}/stream-token")
        token = token_resp["token"]
        url = f"{self._p.base_url}/v1/sims/{sim_id}/events"
        with self._p._http.stream(
            "GET",
            url,
            params={"token": token},
            headers={"accept": "text/event-stream"},
        ) as resp:
            raise_for_status(resp)
            buf: list[str] = []
            for raw in resp.iter_lines():
                if raw == "":
                    # End of an SSE frame — flush.
                    payload = "\n".join(l[5:].lstrip() for l in buf if l.startswith("data:"))
                    buf = []
                    if not payload:
                        continue
                    try:
                        obj = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    yield SimEvent(
                        kind=obj.get("kind", ""),
                        sim_id=obj.get("sim_id", sim_id),
                        data=obj.get("data") or {},
                    )
                else:
                    buf.append(raw)


class _ApiKeys:
    def __init__(self, parent: Kranth):
        self._p = parent

    def create(self, name: str, *, env: str = "live") -> CreateApiKeyResponse:
        data = self._p._request("POST", "/v1/api-keys", json_body={"name": name, "env": env})
        return CreateApiKeyResponse(**data)

    def list(self) -> list[ApiKey]:
        data = self._p._request("GET", "/v1/api-keys")
        return [ApiKey(**k) for k in data["keys"]]

    def revoke(self, key_id: str) -> None:
        self._p._request("DELETE", f"/v1/api-keys/{key_id}")


class _Models:
    def __init__(self, parent: Kranth):
        self._p = parent

    def list(self) -> list[ModelInfo]:
        data = self._p._request("GET", "/v1/models")
        return [ModelInfo(**m) for m in data["models"]]


class _Billing:
    def __init__(self, parent: Kranth):
        self._p = parent

    def usage(self) -> Usage:
        return Usage(**self._p._request("GET", "/v1/usage"))

    def checkout_url(
        self,
        plan: str,
        *,
        billing_period: str = "monthly",
        success_url: str | None = None,
        cancel_url: str | None = None,
    ) -> str:
        body: dict[str, Any] = {"plan": plan, "billing_period": billing_period}
        if success_url:
            body["success_url"] = success_url
        if cancel_url:
            body["cancel_url"] = cancel_url
        return self._p._request("POST", "/v1/billing/checkout", json_body=body)["url"]

    def portal_url(self, return_url: str | None = None) -> str:
        body: dict[str, Any] = {}
        if return_url:
            body["return_url"] = return_url
        return self._p._request("POST", "/v1/billing/portal", json_body=body)["url"]
