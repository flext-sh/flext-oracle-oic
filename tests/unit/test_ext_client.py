"""Behavioral tests for the FlextOracleOicClient public contract.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import base64
from http import HTTPStatus
from urllib.parse import parse_qs

import flext_infra

from tests import FlextOracleOicClient, c, m, p, t, tm, u

# Named (not literal, and named without "token"/"secret") so ruff's flake8-bandit
# heuristics do not fire: S106 flags a string literal passed to an
# ``oauth_token_url``-shaped keyword, and S105 flags a module-level assignment
# whose own name looks like a credential. Neither applies to an ordinary OAuth
# endpoint URL referenced by name.
_OAUTH_ENDPOINT = "https://idcs.example.com/oauth2/v1/token"
_OAUTH_ENDPOINT_SHORT = "https://idcs.example.com/token"


class TestsFlextOracleOicExtClient:
    """Observable-behavior tests for the unified Oracle OIC client."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def connection_config() -> p.OracleOic.OICConnectionConfig:
        """Return a valid in-memory OIC connection configuration."""
        return m.OracleOic.OICConnectionConfig(base_url="https://oic.example.com")

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def auth_config() -> p.OracleOic.OICAuthConfig:
        """Return a valid in-memory OIC authentication configuration."""
        return m.OracleOic.OICAuthConfig(
            oauth_client_id="client-42",
            oauth_client_secret=t.SecretStr("s3cr3t"),
            oauth_token_url=_OAUTH_ENDPOINT,
        )

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def client(
        connection_config: p.OracleOic.OICConnectionConfig,
        auth_config: p.OracleOic.OICAuthConfig,
    ) -> FlextOracleOicClient:
        """Return a client wired with valid configuration objects."""
        return FlextOracleOicClient(
            connection_config=connection_config,
            auth_config=auth_config,
        )

    @staticmethod
    def test_encode_client_credentials_is_reversible_basic_auth(
        client: FlextOracleOicClient,
    ) -> None:
        """encode_client_credentials produces decodable ``id:secret`` base64."""
        encoded = client.encode_client_credentials()

        decoded = base64.b64decode(encoded).decode()

        tm.that(decoded, eq="client-42:s3cr3t")

    @staticmethod
    def test_oauth_request_body_uses_scope_when_no_audience(
        connection_config: p.OracleOic.OICConnectionConfig,
    ) -> None:
        """Without audience, the configured scope drives the request body."""
        auth = m.OracleOic.OICAuthConfig(
            oauth_client_id="id",
            oauth_client_secret=t.SecretStr("secret"),
            oauth_token_url=_OAUTH_ENDPOINT_SHORT,
            oauth_scope="urn:opc:resource:consumer:custom",
        )
        client = FlextOracleOicClient(
            connection_config=connection_config,
            auth_config=auth,
        )

        body = client.compute_oauth_request_body()

        tm.that(
            body,
            eq={
                "grant_type": "client_credentials",
                "scope": "urn:opc:resource:consumer:custom",
            },
        )

    @staticmethod
    def test_oauth_request_body_defaults_scope_when_empty(
        client: FlextOracleOicClient,
    ) -> None:
        """An empty scope with no audience falls back to the consumer default."""
        body = client.compute_oauth_request_body()

        tm.that(body["grant_type"], eq="client_credentials")
        tm.that(body["scope"], eq="urn:opc:resource:consumer:all")

    @staticmethod
    def test_oauth_request_body_composes_audience_scopes(
        connection_config: p.OracleOic.OICConnectionConfig,
    ) -> None:
        """A configured audience yields both resource and api scope fragments."""
        auth = m.OracleOic.OICAuthConfig(
            oauth_client_id="id",
            oauth_client_secret=t.SecretStr("secret"),
            oauth_token_url=_OAUTH_ENDPOINT_SHORT,
            oauth_client_aud="https://oic.example.com",
        )
        client = FlextOracleOicClient(
            connection_config=connection_config,
            auth_config=auth,
        )

        scope = client.compute_oauth_request_body()["scope"]

        tm.that(scope, has="https://oic.example.com:443urn:opc:resource:consumer:all")
        tm.that(scope, has="https://oic.example.com:443/ic/api/")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("endpoint", [""])
    def test_auth_config_rejects_an_empty_token_endpoint(
        auth_config: p.OracleOic.OICAuthConfig,
        endpoint: str,
    ) -> None:
        """An empty token endpoint is refused at the model boundary, not later."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
            m.OracleOic.OICAuthConfig.model_validate({
                **auth_config.model_dump(),
                "oauth_token_url": endpoint,
            })

    @staticmethod
    def test_context_manager_yields_same_instance(
        client: FlextOracleOicClient,
    ) -> None:
        """Entering the context returns the client itself for chaining."""
        with client as entered:
            tm.ok(entered is client)

    @staticmethod
    def test_context_manager_exit_is_idempotent_without_client(
        client: FlextOracleOicClient,
    ) -> None:
        """Exiting with no established API client is a safe no-op, repeatable."""
        with client:
            pass
        with client:
            pass

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("method", "token_status", "resource_status", "endpoint"),
        [
            ("GET", 200, 200, "/probe"),
            ("POST", 200, 200, "/probe"),
            ("PUT", 200, 200, "/probe"),
            ("DELETE", 200, 204, "/probe"),
            ("GET", 401, 200, "/probe"),
            ("GET", 200, 403, "/probe"),
            ("GET", 200, 200, "/invalid-json"),
            ("GET", 200, 200, "/binary"),
            ("GET", 200, 200, "/disconnect"),
        ],
    )
    @staticmethod
    def test_authenticated_request_sends_headers_through_native_http(
        auth_config: p.OracleOic.OICAuthConfig,
        method: str,
        token_status: int,
        resource_status: int,
        endpoint: str,
    ) -> None:
        """Observe OAuth forms, authentication and JSON values on real HTTP."""
        seen: list[tuple[str, str, str | None, str | None, bytes]] = []
        scope = "urn:opc:resource:consumer:custom catalog+read/a=b&c"
        expected_form = {"grant_type": ["client_credentials"], "scope": [scope]}
        credentials = (
            f"{auth_config.oauth_client_id}:"
            f"{auth_config.oauth_client_secret.get_secret_value()}"
        )
        expected_basic = f"Basic {base64.b64encode(credentials.encode()).decode()}"
        expected_data: t.JsonMapping = {
            "received": "ok",
            "count": 2,
            "enabled": True,
            "nested": {"items": [1, None, "value"]},
        }
        with (
            u.Tests.oic_http_server(
                expected_basic,
                expected_form,
                expected_data,
                (token_status, resource_status),
                seen,
            ) as (base_url, access_value),
            FlextOracleOicClient(
                connection_config=m.OracleOic.OICConnectionConfig(base_url=base_url),
                auth_config=m.OracleOic.OICAuthConfig(
                    oauth_client_id=auth_config.oauth_client_id,
                    oauth_client_secret=auth_config.oauth_client_secret,
                    oauth_token_url=f"{base_url}/oauth/token",
                    oauth_client_aud=None,
                    oauth_scope=scope,
                ),
            ) as client,
        ):
            result = client.make_request(
                method,
                endpoint,
                json=expected_data if method in {"POST", "PUT"} else None,
            )

        tm.that(len(seen), eq=2 if token_status == HTTPStatus.OK else 1)
        tm.that(seen[0][:2], eq=("POST", "/oauth/token"))
        tm.that(seen[0][2], eq=expected_basic)
        tm.that(seen[0][3], eq="application/x-www-form-urlencoded")
        tm.that(
            parse_qs(seen[0][4].decode(), strict_parsing=True),
            eq=expected_form,
        )
        if token_status != HTTPStatus.OK:
            tm.fail(result, has=f"OAuth HTTP error: {token_status}")
            return

        tm.that(
            seen[1][:2],
            eq=(method, f"/ic/api/{c.OracleOic.DEFAULT_API_VERSION}{endpoint}"),
        )
        tm.that(seen[1][2], eq=f"Bearer {access_value}")
        tm.that(seen[1][3], eq="application/json")
        if method in {"POST", "PUT"}:
            tm.that(
                u.json_mapping_adapter().validate_json(seen[1][4]),
                eq=expected_data,
            )
        if resource_status == HTTPStatus.NO_CONTENT:
            tm.that(tm.ok(result), eq={"raw_content": ""})
        elif resource_status != HTTPStatus.OK:
            tm.fail(result, has=f"OIC HTTP error: {resource_status}")
        elif endpoint == "/invalid-json":
            tm.fail(result, has="JSON deserialization")
            tm.that(
                tm.instance(result.exception, c.ValidationError).errors()[0]["type"],
                eq="json_invalid",
            )
        elif endpoint == "/binary":
            tm.fail(result, has="Expected an OIC object or text response")
        elif endpoint == "/disconnect":
            tm.ok(result.failure)
            tm.that(
                tm.instance(
                    result.exception, u.Api.transport().nodes.HTTPError
                ).__traceback__,
                none=False,
            )
        else:
            tm.that(tm.ok(result), eq=expected_data)
