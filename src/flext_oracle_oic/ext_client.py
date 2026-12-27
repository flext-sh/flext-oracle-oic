"""FLEXT Oracle OIC Client - Unified Client Pattern.

FLEXT Unified Module Pattern: Single unified client class consolidating
all Oracle OIC client functionality. Implements complete flext-api integration
with railway-oriented error handling.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from http import HTTPStatus
from typing import TYPE_CHECKING, Self
from urllib.parse import quote

from flext_api import FlextApi, FlextApiSettings
from flext_auth import FlextAuthClientCredentials

from flext_oracle_oic import c, m, p, r, t, u

if TYPE_CHECKING:
    from types import TracebackType


class FlextOracleOicClient:
    """Unified Oracle OIC Client consolidating all client functionality.

    FLEXT Unified Module Pattern: Single unified client class consolidating
    all Oracle OIC client functionality including authentication, API operations,
    and enterprise error handling.
    """

    def __init__(
        self,
        connection_config: p.OracleOic.OICConnectionConfig,
        auth_config: p.OracleOic.OICAuthConfig,
    ) -> None:
        """Initialize the unified Oracle OIC client.

        Args:
            connection_config: OIC connection configuration.
            auth_config: OIC authentication configuration. ``verify_ssl`` of the
                connection covers the instance; the token endpoint is always verified.

        """
        self.connection_config = connection_config
        self.auth_config = auth_config
        self._api = FlextApi(
            runtime_settings=FlextApiSettings.model_validate({
                "Api": {
                    "base_url": (
                        f"{connection_config.base_url.rstrip('/')}"
                        f"{c.OracleOic.API_BASE_PATH}/{connection_config.api_version}"
                    ),
                    "timeout": connection_config.request_timeout,
                    "verify_ssl": connection_config.verify_ssl,
                    "default_headers": {
                        c.Api.HEADER_CONTENT_TYPE: c.Api.ContentType.JSON.value,
                        c.Api.HEADER_ACCEPT: c.Api.ContentType.JSON.value,
                    },
                },
            }),
            credentials=FlextAuthClientCredentials(
                token_endpoint=auth_config.oauth_token_url,
                client_id=auth_config.oauth_client_id,
                client_secret=auth_config.oauth_client_secret,
                scope=self._token_scope(auth_config),
            ),
        )

    def __enter__(self) -> Self:
        """Reuse one connection pool until exit.

        Returns:
            The client instance itself.

        """
        self._api.__enter__()
        return self

    def __exit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc_val: BaseException | None,
        _exc_tb: TracebackType | None,
    ) -> None:
        """Exit the context-managed session and close the underlying client."""
        self.close()

    def close(self) -> None:
        """Release the connection pool, if one is open."""
        self._api.close()

    @staticmethod
    def _token_scope(auth_config: p.OracleOic.OICAuthConfig) -> str:
        """Compose the scope the identity service expects for one OIC instance.

        Returns:
            Both fragments of the audience, or the configured scope without one.

        """
        audience = (auth_config.oauth_client_aud or "").rstrip("/")
        if audience:
            resource_aud = f"{audience}:443{c.OracleOic.CONSUMER_SCOPE}"
            return f"{resource_aud} {audience}:443/ic/api/"
        return auth_config.oauth_scope or c.OracleOic.CONSUMER_SCOPE

    def execute_scheduled_orchestration(
        self,
        integration_id: str,
        schedule_config: t.JsonMapping,
    ) -> p.Result[bool]:
        """Run a scheduled integration now.

        Args:
            integration_id: Composite identifier, ``CODE|01.00.0000``.
            schedule_config: Fields of the schedule job, such as ``parameters``.

        Returns:
            Result holding ``True`` when the service accepts the run.

        """
        return self.submit_integration(
            c.OracleOic.API.Method.POST,
            integration_id,
            "/schedule/jobs",
            json={**schedule_config, "action": "NOW"},
        )

    def fetch_connections(
        self, page_size: int = 100
    ) -> p.Result[Sequence[t.JsonMapping]]:
        """Fetch adapter connections from OIC.

        Args:
            page_size: Number of records requested per page.

        Returns:
            Result wrapping the collected connection records.

        """
        return self.paginate_request("/connections", page_size=page_size)

    def fetch_integrations(
        self,
        status_filter: c.OracleOic.Integration.Status | None = None,
        page_size: int = 100,
    ) -> p.Result[Sequence[t.JsonMapping]]:
        """Fetch integration flows from OIC.

        Args:
            status_filter: The one status to filter on; all integrations when
                omitted.
            page_size: Number of records requested per page.

        Returns:
            Result wrapping the collected integration records.

        """
        return self.paginate_request(
            "/integrations",
            page_size=page_size,
            params={"q": f"{{status: '{status_filter}'}}"} if status_filter else None,
        )

    def fetch_lookups(
        self,
        page_size: int = 100,
    ) -> p.Result[Sequence[t.JsonMapping]]:
        """Fetch lookup tables from OIC.

        Args:
            page_size: Number of records requested per page.

        Returns:
            Result wrapping the collected lookup records.

        """
        return self.paginate_request("/lookups", page_size=page_size)

    def fetch_packages(
        self,
        page_size: int = 100,
    ) -> p.Result[Sequence[t.JsonMapping]]:
        """Fetch integration packages from OIC.

        Args:
            page_size: Number of records requested per page.

        Returns:
            Result wrapping the collected package records.

        """
        return self.paginate_request("/packages", page_size=page_size)

    def make_request(
        self,
        method: str,
        endpoint: str,
        json: t.JsonMapping | None = None,
        request_kwargs: t.Api.RequestKwargs | None = None,
    ) -> p.Result[t.JsonMapping]:
        """Make an authenticated request against the OIC API.

        Args:
            method: HTTP method name.
            endpoint: Endpoint path relative to the OIC base URL.
            json: Optional JSON payload.
            request_kwargs: Optional ``headers``, ``params`` and ``timeout``.

        Returns:
            Result wrapping the parsed OIC response payload or an HTTP failure.

        """
        return self.request(method, endpoint, json, request_kwargs).flat_map(
            self._parse_api_response
        )

    def request(
        self,
        method: str,
        endpoint: str,
        json: t.JsonMapping | None = None,
        request_kwargs: t.Api.RequestKwargs | None = None,
    ) -> p.Result[p.Api.HttpResponse]:
        """Send one authenticated request and return the answer as received.

        Args:
            method: HTTP method name.
            endpoint: Path relative to the OIC API, or an absolute URL of the instance.
            json: Optional JSON payload.
            request_kwargs: Optional ``headers``, ``params`` and ``timeout``.

        Returns:
            The response of any status, or the credential or transport failure.

        """
        return (
            self
            ._prepare(method, endpoint, json, request_kwargs)
            .flat_map(self._api.request)
            .map_error(lambda error: f"Request failed: {error}")
        )

    def _prepare(
        self,
        method: str,
        endpoint: str,
        json: t.JsonMapping | None = None,
        request_kwargs: t.Api.RequestKwargs | None = None,
    ) -> p.Result[p.Api.HttpRequest]:
        """Name the service instance and validate one request.

        Returns:
            The request, or the reason why it is not one.

        """
        options = request_kwargs or {}
        instance = self.connection_config.integration_instance
        scoped = {"integrationInstance": instance} if instance else {}
        return u.Api.RequestUtils.extract_query_params(request_kwargs).flat_map(
            lambda params: r[p.Api.HttpRequest].from_validation(
                {
                    "method": method.upper(),
                    "url": endpoint,
                    "body": json,
                    "headers": options.get("headers") or {},
                    "query_params": {**scoped, **params},
                    "timeout": options.get("timeout"),
                },
                m.Api.HttpRequest,
            )
        )

    def request_integration(
        self,
        method: str,
        integration_id: str,
        json: t.JsonMapping | None = None,
        headers: t.StrMapping | None = None,
    ) -> p.Result[t.JsonMapping]:
        """Make one request that Oracle answers with the integration.

        Args:
            method: HTTP method name.
            integration_id: Composite identifier, ``CODE|01.00.0000``; the
                separator is encoded here.
            json: Optional JSON payload.
            headers: Optional headers of this request.

        Returns:
            Result wrapping the document of the integration, or why there is none.

        """
        return (
            self
            ._integration_path(integration_id)
            .flat_map(
                lambda path: self.make_request(
                    method,
                    path,
                    json=json,
                    request_kwargs={"headers": dict(headers or {})},
                )
            )
            .flat_map(
                lambda answer: (
                    r[t.JsonMapping].ok(answer)
                    if answer.get("id")
                    else r[t.JsonMapping].fail("The answer describes no integration")
                )
            )
        )

    def submit_integration(
        self,
        method: str,
        integration_id: str,
        resource: str = "",
        json: t.JsonMapping | None = None,
    ) -> p.Result[bool]:
        """Ask for an operation that Oracle answers with a status and no document.

        Args:
            method: HTTP method name.
            integration_id: Composite identifier, ``CODE|01.00.0000``.
            resource: Path below the integration, or nothing for itself.
            json: Optional JSON payload.

        Returns:
            Result holding ``True`` for a 2xx status, or the reason of the refusal.
            A web page, such as a sign-in form, is not the service.

        """
        return (
            self
            ._integration_path(integration_id)
            .flat_map(lambda path: self._prepare(method, f"{path}{resource}", json))
            .flat_map(self._api.client.request_wire)
            .flat_map(
                lambda answer: (
                    r[bool].ok(value=True)
                    if HTTPStatus.OK <= answer.status_code < HTTPStatus.MULTIPLE_CHOICES
                    and "html" not in answer.headers.get("content-type", "").lower()
                    else r[bool].fail(f"OIC did not accept: {answer.status_code}")
                )
            )
        )

    @staticmethod
    def _integration_path(integration_id: str) -> p.Result[str]:
        """Address one integration version.

        Returns:
            The path, or the refusal of an identifier that names another resource.

        """
        if not integration_id.strip().strip("."):
            return r[str].fail("The integration identifier is empty")
        return r[str].ok(f"/integrations/{quote(integration_id, safe='')}")

    def paginate_request(
        self,
        endpoint: str,
        page_size: int = 100,
        params: Mapping[str, str] | None = None,
    ) -> p.Result[Sequence[t.JsonMapping]]:
        """Read every page of one OIC collection.

        Args:
            endpoint: Endpoint path relative to the OIC base URL.
            page_size: Number of records requested per page.
            params: Optional query parameters applied to every page request.

        Returns:
            Result wrapping all collected records.

        """
        records: list[t.JsonMapping] = []
        for page in self.read_pages(endpoint, page_size, params):
            if page.failure:
                return page
            records.extend(page.value)
        return r[Sequence[t.JsonMapping]].ok(records)

    def read_pages(
        self,
        endpoint: str,
        page_size: int = 100,
        params: Mapping[str, str] | None = None,
    ) -> Iterator[p.Result[Sequence[t.JsonMapping]]]:
        """Read one OIC collection page by page, so that a caller may stop early.

        The flag of the page decides whether records follow; a page without it
        ends on a short page. A read that cannot advance is a failure, never a
        shorter collection.

        Args:
            endpoint: Endpoint path relative to the OIC base URL.
            page_size: Number of records requested per page.
            params: Optional query parameters applied to every page request.

        Yields:
            The records of each page, or the first failure, which is the last.

        """
        if page_size < c.OracleOic.MIN_PAGE_SIZE:
            yield r[Sequence[t.JsonMapping]].fail("The page size must be positive")
            return
        offset = 0
        previous: Sequence[t.JsonMapping] = ()
        while True:
            answer = self.make_request(
                c.OracleOic.API.Method.GET,
                endpoint,
                request_kwargs={
                    "params": {
                        **(params or {}),
                        "offset": str(offset),
                        "limit": str(page_size),
                    }
                },
            ).flat_map(
                lambda body: r[p.OracleOic.OICPage].from_validation(
                    body, m.OracleOic.OICPage
                )
            )
            if answer.failure:
                yield r[Sequence[t.JsonMapping]].from_failure(answer)
                return
            page = answer.value
            more = page.has_more
            if more is None:
                more = len(page.items) >= page_size
            if (more and not page.items) or (page.items and page.items == previous):
                yield r[Sequence[t.JsonMapping]].fail(
                    f"The collection does not advance past record {offset}"
                )
                return
            yield r[Sequence[t.JsonMapping]].ok(page.items)
            if not more:
                return
            previous = page.items
            offset += len(page.items)

    @staticmethod
    def _parse_api_response(
        response: p.Api.HttpResponse,
    ) -> p.Result[t.JsonMapping]:
        """Extract an OIC mapping from the API client's decoded response.

        Args:
            response: HTTP response with its already decoded body.

        Returns:
            Result wrapping the parsed mapping.

        """
        if response.error or response.status_code >= HTTPStatus.MULTIPLE_CHOICES:
            return r[t.JsonMapping].fail(f"OIC HTTP error: {response.status_code}")
        if response.status_code == HTTPStatus.NO_CONTENT and not response.content:
            return r[t.JsonMapping].ok({"raw_content": ""})
        body = response.body
        if isinstance(body, Mapping):
            return r[t.JsonMapping].ok(body)
        content_type = response.headers.get("content-type", "").lower()
        if content_type.startswith((c.Api.ContentType.JSON.value, "application/vnd")):
            return r[t.JsonMapping].fail("JSON response must be an object")
        if isinstance(body, str):
            return r[t.JsonMapping].ok({"raw_content": body})
        return r[t.JsonMapping].fail("Expected an OIC object or text response")


__all__: list[str] = ["FlextOracleOicClient"]
