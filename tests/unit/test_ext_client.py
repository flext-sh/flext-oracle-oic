"""Behavioral tests for the FlextOracleOicClient public contract.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from flext_oracle_oic import FlextOracleOicClient
from tests import c, m, p, t, tm, u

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

    @staticmethod
    def test_authenticated_request_sends_headers_through_native_http(
        auth_config: p.OracleOic.OICAuthConfig,
    ) -> None:
        """The public client sends OAuth and resource headers over real HTTP."""
        seen: list[tuple[str, str, str | None]] = []
        access_value = c.Tests.GENERIC_SECRET
        access_payload = json.dumps({"access_token": access_value}).encode()
        response_payload = b'{"received":"ok"}'

        class Handler(BaseHTTPRequestHandler):
            """Observe the public client's token and resource requests."""

            def do_POST(self) -> None:
                """Return the local token response through native HTTP."""
                seen.append((
                    self.command,
                    self.path,
                    self.headers.get("Authorization"),
                ))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(access_payload)))
                self.end_headers()
                self.wfile.write(access_payload)

            def do_GET(self) -> None:
                """Record resource authentication and return its response."""
                seen.append((
                    self.command,
                    self.path,
                    self.headers.get("Authorization"),
                ))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_payload)))
                self.end_headers()
                self.wfile.write(response_payload)

        host = "127.0.0.1"
        with ThreadingHTTPServer((host, 0), Handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base_url = f"http://{host}:{server.server_port}"
                connection = m.OracleOic.OICConnectionConfig(base_url=base_url)
                auth = m.OracleOic.OICAuthConfig.model_validate({
                    **auth_config.model_dump(),
                    "oauth_token_url": f"{base_url}/oauth/token",
                })
                with FlextOracleOicClient(
                    connection_config=connection,
                    auth_config=auth,
                ) as client:
                    expected_basic = f"Basic {client.encode_client_credentials()}"
                    result = client.make_request("GET", "/probe")
            finally:
                server.shutdown()
                thread.join()

        tm.that(tm.ok(result), eq={"received": "ok"})
        tm.that(
            seen,
            eq=[
                ("POST", "/oauth/token", expected_basic),
                (
                    "GET",
                    f"/ic/api/{connection.api_version}/probe",
                    f"Bearer {access_value}",
                ),
            ],
        )
