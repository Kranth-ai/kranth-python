"""Async client.

  >>> async with AsyncKranth(api_key="kr_live_…") as client:
  ...     models = await client.models.list()
  ...     sim = await client.sims.create(idea_text="…", persona_count=50, model_id="claude-sonnet-4-6")
  ...     async for ev in client.sims.stream(sim.sim_id):
  ...         ...
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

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


class AsyncKranth:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str | None = None,
        timeout: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ):
        if not api_key:
            raise ValueError("api_key is required")
        self.api_key = api_key
        self.base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._owns_client = client is None
        self._http = client or httpx.AsyncClient(timeout=timeout)
        self.sims = _AsyncSims(self)
        self.api_keys = _AsyncApiKeys(self)
        self.models = _AsyncModels(self)
        self.billing = _AsyncBilling(self)

    async def __aenter__(self) -> "AsyncKranth":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if self._owns_client:
            await self._http.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any | None = None,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        resp = await self._http.request(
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

    async def me(self) -> Me:
        return Me(**await self._request("GET", "/v1/me"))


class _AsyncSims:
    def __init__(self, parent: AsyncKranth):
        self._p = parent

    async def create(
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
        data = await self._p._request("POST", "/v1/sims", json_body=body, idempotency_key=idempotency_key)
        return CreateSimResponse(**data)

    async def get(self, sim_id: str) -> SimSummary:
        return SimSummary(**await self._p._request("GET", f"/v1/sims/{sim_id}"))

    async def list(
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
        data = await self._p._request("GET", "/v1/sims", params=params)
        return ListSimsResponse(
            sims=[SimSummary(**s) for s in data["sims"]],
            next_cursor=data.get("next_cursor"),
        )

    async def cancel(self, sim_id: str) -> dict[str, Any]:
        return await self._p._request("POST", f"/v1/sims/{sim_id}/cancel")

    async def export(self, sim_id: str) -> dict[str, Any]:
        return await self._p._request("GET", f"/v1/sims/{sim_id}/export")

    async def stream(self, sim_id: str) -> AsyncIterator[SimEvent]:
        token_resp = await self._p._request("POST", f"/v1/sims/{sim_id}/stream-token")
        token = token_resp["token"]
        url = f"{self._p.base_url}/v1/sims/{sim_id}/events"
        async with self._p._http.stream(
            "GET",
            url,
            params={"token": token},
            headers={"accept": "text/event-stream"},
        ) as resp:
            raise_for_status(resp)
            buf: list[str] = []
            async for raw in resp.aiter_lines():
                if raw == "":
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


class _AsyncApiKeys:
    def __init__(self, parent: AsyncKranth):
        self._p = parent

    async def create(self, name: str, *, env: str = "live") -> CreateApiKeyResponse:
        data = await self._p._request("POST", "/v1/api-keys", json_body={"name": name, "env": env})
        return CreateApiKeyResponse(**data)

    async def list(self) -> list[ApiKey]:
        data = await self._p._request("GET", "/v1/api-keys")
        return [ApiKey(**k) for k in data["keys"]]

    async def revoke(self, key_id: str) -> None:
        await self._p._request("DELETE", f"/v1/api-keys/{key_id}")


class _AsyncModels:
    def __init__(self, parent: AsyncKranth):
        self._p = parent

    async def list(self) -> list[ModelInfo]:
        data = await self._p._request("GET", "/v1/models")
        return [ModelInfo(**m) for m in data["models"]]


class _AsyncBilling:
    def __init__(self, parent: AsyncKranth):
        self._p = parent

    async def usage(self) -> Usage:
        return Usage(**await self._p._request("GET", "/v1/usage"))

    async def checkout_url(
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
        data = await self._p._request("POST", "/v1/billing/checkout", json_body=body)
        return data["url"]

    async def portal_url(self, return_url: str | None = None) -> str:
        body: dict[str, Any] = {}
        if return_url:
            body["return_url"] = return_url
        data = await self._p._request("POST", "/v1/billing/portal", json_body=body)
        return data["url"]
