import os
from typing import Any, Optional

import httpx


class MonolithClient:
    def __init__(self, cookie_header: str | None = None):
        self.base_url = os.getenv("MONOLITH_BASE_URL", "http://datakru-app-service")
        self.cookie_header = cookie_header or ""
        self.timeout = float(os.getenv("VOICE_MONOLITH_TIMEOUT_SECONDS", "300"))

    def _headers(self, request_id: Optional[str] = None) -> dict[str, str]:
        headers: dict[str, str] = {}
        if self.cookie_header:
            headers["Cookie"] = self.cookie_header
        if request_id:
            headers["X-Voice-Request-Id"] = request_id
        return headers

    async def _request(
        self,
        method: str,
        path: str,
        *,
        request_id: Optional[str] = None,
        params: Optional[dict[str, Any]] = None,
        json_body: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        async with httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout) as client:
            response = await client.request(
                method,
                path,
                headers=self._headers(request_id),
                params=params,
                json=json_body,
            )
        try:
            payload = response.json()
        except ValueError:
            payload = {"raw": response.text}
        if response.status_code >= 400:
            detail = payload.get("detail", payload)
            raise httpx.HTTPStatusError(str(detail), request=response.request, response=response)
        return payload

    async def run_quality_checks(self, file_path: str, request_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/quality/run-quality-checks",
            request_id=request_id,
            json_body={"file_path": file_path, "checks": None},
        )

    async def run_pipeline(self, file_path: str, request_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/pipeline/run-pipeline",
            request_id=request_id,
            json_body={"file_path": file_path, "pipeline_config": None},
        )

    async def search_lineage(self, file_name: str, request_id: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/api/lineage/search",
            request_id=request_id,
            params={"file_name": file_name},
        )

    async def run_auto_eda(self, file_path: str, request_id: str) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/eda/run-auto-eda",
            request_id=request_id,
            json_body={"file_path": file_path},
        )

    async def list_dashboards(self, request_id: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/api/dashboards/list",
            request_id=request_id,
        )

    async def get_dashboard_embed_url(self, dashboard_id: int, request_id: str) -> dict[str, Any]:
        return await self._request(
            "GET",
            f"/api/dashboards/{dashboard_id}/embed",
            request_id=request_id,
            params={"theme": "transparent"},
        )

    async def list_recent_files(self, request_id: str) -> dict[str, Any]:
        return await self._request("GET", "/api/ingestion/recent-files", request_id=request_id)

    async def create_job(
        self,
        job_type: str,
        parameters: dict[str, Any],
        request_id: str,
        triggered_by: str = "agent",
    ) -> dict[str, Any]:
        return await self._request(
            "POST",
            "/api/jobs",
            request_id=request_id,
            json_body={
                "job_type": job_type,
                "parameters": parameters,
                "run_async": True,
                "triggered_by": triggered_by,
            },
        )

    async def get_job(self, job_id: str, request_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/api/jobs/{job_id}", request_id=request_id)

    async def list_jobs(self, request_id: str, limit: int = 10) -> dict[str, Any]:
        return await self._request(
            "GET",
            "/api/jobs",
            request_id=request_id,
            params={"limit": limit},
        )
