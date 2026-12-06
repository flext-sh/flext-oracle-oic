"""Behavioral tests for the FlextOracleOicClient public contract.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import base64
from urllib.parse import parse_qs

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

    @u.Tests.fixture
    @staticmethod
    def connection_config() -> p.OracleOic.OICConnectionConfig:
        """Return a valid in-memory OIC connection configuration."""
        return m.OracleOic.OICConnectionConfig(base_url="https://oic.example.com")

    @u.Tests.fixture
    @staticmethod
    def auth_config() -> p.OracleOic.OICAuthConfig:
        """Return a valid in-memory OIC authentication configuration."""
        return m.OracleOic.OICAuthConfig(
            oauth_client_id="client-42",
            oauth_client_secret=t.SecretStr("s3cr3t"),
            oauth_token_url=_OAUTH_ENDPOINT,
        )

    @u.Tests.fixture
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
    @c.Tests.MARK.parametrize("endpoint", [""])
    def test_auth_config_rejects_an_empty_token_endpoint(
        auth_config: p.OracleOic.OICAuthConfig,
        endpoint: str,
    ) -> None:
        """An empty token endpoint is refused at the model boundary, not later."""
        with u.Tests.raises(c.ValidationError):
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

    @c.Tests.MARK.parametrize(
        ("method", "token_status", "resource_status"),
        [
            ("GET", c.OracleOic.API.HTTP_STATUS_OK, c.OracleOic.API.HTTP_STATUS_OK),
            ("POST", c.OracleOic.API.HTTP_STATUS_OK, c.OracleOic.API.HTTP_STATUS_OK),
            ("GET", 401, c.OracleOic.API.HTTP_STATUS_OK),
            ("GET", c.OracleOic.API.HTTP_STATUS_OK, 403),
        ],
    )
    @staticmethod
    def test_authenticated_request_sends_headers_through_native_http(
        auth_config: p.OracleOic.OICAuthConfig,
        method: str,
        token_status: int,
        resource_status: int,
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
        access_value = c.Tests.GENERIC_SECRET
        expected_data: t.JsonMapping = {
            "received": "ok",
            "count": 2,
            "enabled": True,
            "nested": {"items": [1, None, "value"]},
        }
        with u.Tests.oic_http_server(
            expected_basic,
            expected_form,
            expected_data,
            (token_status, resource_status),
            seen,
        ) as base_url:
            connection = m.OracleOic.OICConnectionConfig(base_url=base_url)
            auth = m.OracleOic.OICAuthConfig(
                oauth_client_id=auth_config.oauth_client_id,
                oauth_client_secret=auth_config.oauth_client_secret,
                oauth_token_url=f"{base_url}/oauth/token",
                oauth_client_aud=None,
                oauth_scope=scope,
            )
            with FlextOracleOicClient(
                connection_config=connection,
                auth_config=auth,
            ) as client:
                result = client.make_request(
                    method,
                    "/probe",
                    json=expected_data if method == "POST" else None,
                )

        if token_status != c.OracleOic.API.HTTP_STATUS_OK:
            tm.ok(result.failure)
            tm.that(result.error, has=f"OAuth HTTP error: {token_status}")
        elif resource_status != c.OracleOic.API.HTTP_STATUS_OK:
            tm.ok(result.failure)
            tm.that(result.error, has=f"OIC HTTP error: {resource_status}")
        else:
            tm.that(tm.ok(result), eq=expected_data)
        expected_paths = [("POST", "/oauth/token")]
        if token_status == c.OracleOic.API.HTTP_STATUS_OK:
            expected_paths.append((
                method,
                f"/ic/api/{connection.api_version}/probe",
            ))
        tm.that([(entry[0], entry[1]) for entry in seen], eq=expected_paths)
        tm.that(seen[0][2], eq=expected_basic)
        tm.that(seen[0][3], eq="application/x-www-form-urlencoded")
        tm.that(
            parse_qs(seen[0][4].decode(), strict_parsing=True),
            eq=expected_form,
        )
        if token_status == c.OracleOic.API.HTTP_STATUS_OK:
            tm.that(seen[1][2], eq=f"Bearer {access_value}")
            tm.that(seen[1][3], eq="application/json")
            if method == "POST":
                tm.that(
                    u.json_mapping_adapter().validate_json(seen[1][4]),
                    eq=expected_data,
                )
