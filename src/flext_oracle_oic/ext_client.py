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

    def create_connection(
        self,
        connection_data: t.JsonMapping,
    ) -> p.Result[t.JsonMapping]:
        """Create a connection in OIC.

        Args:
            connection_data: Connection payload sent to the OIC connections
                endpoint.

        Returns:
            Result wrapping the created connection payload.

        """
        json_data = u.json_dict_adapter().validate_python(connection_data)
        return self.make_request(
            c.OracleOic.API.Method.POST,
            "/connections",
            json=json_data,
        )

    def create_integration(
        self,
        integration_data: t.JsonMapping,
    ) -> p.Result[t.JsonMapping]:
        """Create an integration in OIC.

        Args:
            integration_data: Integration payload sent to the OIC integrations
                endpoint.

        Returns:
            Result wrapping the created integration payload.

        """
        return self.make_request(
            c.OracleOic.API.Method.POST,
            "/integrations",
            json=integration_data,
        )

    def execute_file_transfer(
        self,
        integration_id: str,
        file_config: t.JsonMapping,
    ) -> t.JsonMapping:
        """Execute the file transfer pattern for an integration.

        Args:
            integration_id: Identifier of the target integration.
            file_config: File transfer configuration sent to the OIC files
                endpoint.

        Returns:
            The OIC response payload for the file transfer request. The
            underlying result is unwrapped, so a failed request raises
            ``RuntimeError``.

        """
        endpoint = f"/integrations/{integration_id}/files"
        result = self.make_request(
            c.OracleOic.API.Method.POST,
            endpoint,
            json=file_config,
        )
        return result.unwrap()

    def execute_scheduled_orchestration(
        self,
        integration_id: str,
        schedule_config: t.JsonMapping,
    ) -> t.JsonMapping:
        """Execute the scheduled orchestration pattern for an integration.

        Args:
            integration_id: Identifier of the target integration.
            schedule_config: Schedule configuration sent to the OIC schedules
                endpoint.

        Returns:
            The OIC response payload for the schedule request. The underlying
            result is unwrapped, so a failed request raises ``RuntimeError``.

        """
        endpoint = f"/integrations/{integration_id}/schedules"
        result = self.make_request(
            c.OracleOic.API.Method.POST,
            endpoint,
            json=schedule_config,
        )
        return result.unwrap()

    def fetch_connections(
        self,
        type_filter: Sequence[str] | None = None,
        page_size: int = 100,
    ) -> p.Result[Sequence[t.JsonMapping]]:
        """Fetch adapter connections from OIC.

        Args:
            type_filter: Adapter types to filter on; all connections when
                omitted.
            page_size: Number of records requested per page.

        Returns:
            Result wrapping the collected connection records.

        """
        params: t.MutableStrMapping = {}
        if type_filter:
            params["q"] = f"adapterType in ({','.join(type_filter)})"
        return self.paginate_request("/connections", page_size=page_size, params=params)

    def fetch_integrations(
        self,
        status_filter: Sequence[str] | None = None,
        page_size: int = 100,
    ) -> p.Result[Sequence[t.JsonMapping]]:
        """Fetch integration flows from OIC.

        Args:
            status_filter: Integration statuses to filter on; all integrations
                when omitted.
            page_size: Number of records requested per page.

        Returns:
            Result wrapping the collected integration records.

        """
        params: t.MutableStrMapping = {}
        if status_filter:
            params["q"] = f"status in ({','.join(status_filter)})"
        return self.paginate_request(
            "/integrations",
            page_size=page_size,
            params=params,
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
        options = request_kwargs or {}
        instance = self.connection_config.integration_instance
        scoped = {"integrationInstance": instance} if instance else {}
        return (
            u.Api.RequestUtils
            .extract_query_params(request_kwargs)
            .flat_map(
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
            .flat_map(self._api.request)
            .map_error(lambda error: f"Request failed: {error}")
        )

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

        The service may return fewer items than the limit while more remain, so
        the flag of the page decides; a page without it ends on a short page. A
        read that cannot advance is a failure, never a shorter collection.

        Args:
            endpoint: Endpoint path relative to the OIC base URL.
            page_size: Number of records requested per page.
            params: Optional query parameters applied to every page request.

        Yields:
            The records of each page, or the first failure, which is the last.

        """
        if page_size < 1:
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

    def update_integration(
        self,
        integration_id: str,
        integration_data: t.JsonMapping,
    ) -> p.Result[t.JsonMapping]:
        """Update an integration in OIC.

        Args:
            integration_id: Identifier of the target integration.
            integration_data: Updated integration payload.

        Returns:
            Result wrapping the updated integration payload.

        """
        endpoint = f"/integrations/{integration_id}"
        json_data = u.json_dict_adapter().validate_python(integration_data)
        return self.make_request(c.OracleOic.API.Method.PUT, endpoint, json=json_data)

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
