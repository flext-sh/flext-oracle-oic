"""Behavioral tests for the FlextOracleOicClient public contract.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import base64
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from queue import SimpleQueue
from ssl import PROTOCOL_TLS_SERVER, SSLContext
from threading import Event, Thread
from typing import override
from urllib.parse import parse_qs, parse_qsl

from flext_api import FlextApiTransport
from flext_infra import FlextInfraTestRunner

from tests import FlextOracleOicClient, c, m, p, t, tm, u

# Named (not literal, and named without "token"/"secret") so ruff's flake8-bandit
# heuristics do not fire: S106 flags a string literal passed to an
# ``oauth_token_url``-shaped keyword, and S105 flags a module-level assignment
# whose own name looks like a credential. Neither applies to an ordinary OAuth
# endpoint URL referenced by name.
_OAUTH_ENDPOINT = "https://idcs.example.com/oauth2/v1/token"


class TestsFlextOracleOicExtClient:
    """Observable-behavior tests for the unified Oracle OIC client."""

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def connection_config() -> p.OracleOic.OICConnectionConfig:
        """Return a valid in-memory OIC connection configuration."""
        return m.OracleOic.OICConnectionConfig(base_url="https://oic.example.com")

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def auth_config() -> p.OracleOic.OICAuthConfig:
        """Return a valid in-memory OIC authentication configuration."""
        return m.OracleOic.OICAuthConfig(
            oauth_client_id="client-42",
            oauth_client_secret=t.SecretStr("s3cr3t"),
            oauth_token_url=_OAUTH_ENDPOINT,
        )

    @FlextInfraTestRunner.nodes.fixture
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
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("audience", "scope", "requested"),
        [
            ("", "urn:opc:custom", "urn:opc:custom"),
            ("", "", "urn:opc:resource:consumer::all"),
            (
                "https://oic.example.com/",
                "ignored",
                (
                    "https://oic.example.com:443urn:opc:resource:consumer::all"
                    " https://oic.example.com:443/ic/api/"
                ),
            ),
        ],
    )
    def test_one_token_with_its_scope_serves_every_call_to_the_instance(
        audience: str, scope: str, requested: str
    ) -> None:
        """The issuer is asked once, and another host never receives the token."""
        seen: list[tuple[str, str, str | None, str | None, bytes]] = []
        elsewhere: list[tuple[str, str, str | None, str | None, bytes]] = []
        # RFC 6749, section 2.3.1: "&", "%", "+" and "=" are form-encoded.
        basic = base64.b64encode(b"client-42:a%26b%25c%2Bd%3D").decode()
        with (
            u.Tests.oic_http_server(
                f"Basic {basic}",
                {"grant_type": ["client_credentials"], "scope": [requested]},
                {"items": [{"id": "one"}]},
                (200, 200),
                seen,
            ) as (base_url, _),
            u.Tests.oic_http_server("", {}, {}, (200, 200), elsewhere) as (other, _),
        ):
            client = FlextOracleOicClient(
                connection_config=m.OracleOic.OICConnectionConfig(base_url=base_url),
                auth_config=m.OracleOic.OICAuthConfig(
                    oauth_client_id="client-42",
                    oauth_client_secret=t.SecretStr("a&b%c+d="),
                    oauth_token_url=f"{base_url}/oauth/token",
                    oauth_client_aud=audience,
                    oauth_scope=scope,
                ),
            )
            tm.ok(client.fetch_packages(), eq=[{"id": "one"}])
            tm.ok(client.fetch_lookups(), eq=[{"id": "one"}])
            configured = c.OracleOic.Integration.Status.CONFIGURED
            tm.ok(client.fetch_integrations(configured), eq=[{"id": "one"}])
            tm.that(
                parse_qs(seen[-1][1].partition("?")[2])["q"],
                eq=["{status: 'CONFIGURED'}"],
            )
            query = {"q": "{name: 'a&b'}", "limit": "5"}
            tm.ok(client.make_request("GET", "/x", request_kwargs={"params": query}))
            tm.fail(client.make_request("GET", f"{other}/x"), has="401")
        tm.that(
            [request[1].partition("?")[0] for request in seen],
            eq=[
                "/oauth/token",
                "/ic/api/integration/v1/packages",
                "/ic/api/integration/v1/lookups",
                "/ic/api/integration/v1/integrations",
                "/ic/api/integration/v1/x",
            ],
        )
        tm.that(dict(parse_qsl(seen[-1][1].partition("?")[2])), eq=query)
        tm.that([request[1:3] for request in elsewhere], eq=[("/x", None)])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("pages", "read", "offsets", "failure"),
        [
            ([("ab", True), ("c", False)], ["ab", "c"], [0, 2], None),
            ([("abcd", None), ("e", None)], ["abcd", "e"], [0, 4], None),
            ([("abcdef", None), ("g", None)], ["abcdef", "g"], [0, 6], None),
            ([("abcd", None), ("", None)], ["abcd", ""], [0, 4], None),
            ([("", False)], [""], [0], None),
            ([("ab", True), ("", True)], ["ab"], [0, 2], "does not advance"),
            ([("ab", True), ("ab", True)], ["ab"], [0, 2], "does not advance"),
            ([("ab", "false")], [], [0], "hasMore"),
            ([(None, False)], [], [0], "items"),
        ],
    )
    def test_a_collection_is_read_whole_or_fails(
        pages: Sequence[tuple[str | None, bool | str | None]],
        read: Sequence[str],
        offsets: Sequence[int],
        failure: str | None,
    ) -> None:
        """The flag of the page decides, in both published spellings."""
        script: list[t.JsonValue] = []
        for ids, more in pages:
            spelling = "has-more" if script else "hasMore"
            page: t.JsonDict = {} if more is None else {spelling: more}
            script.append(
                page if ids is None else {**page, "items": [{"id": one} for one in ids]}
            )
        seen: list[tuple[str, str, str | None, str | None, bytes]] = []
        basic = base64.b64encode(b"client-42:secret").decode()
        form = {
            "grant_type": ["client_credentials"],
            "scope": [c.OracleOic.CONSUMER_SCOPE],
        }
        with u.Tests.oic_http_server(
            f"Basic {basic}", form, {"pages": script}, (200, 200), seen
        ) as (base_url, _):
            client = FlextOracleOicClient(
                connection_config=m.OracleOic.OICConnectionConfig(
                    base_url=base_url, integration_instance="service-1"
                ),
                auth_config=m.OracleOic.OICAuthConfig(
                    oauth_client_id="client-42",
                    oauth_client_secret=t.SecretStr("secret"),
                    oauth_token_url=f"{base_url}/oauth/token",
                ),
            )
            answers = list(client.read_pages("/scripted", page_size=4))
        tm.that(
            [
                "".join(str(item["id"]) for item in answer.value)
                for answer in answers
                if answer.success
            ],
            eq=read,
        )
        if failure is not None:
            tm.fail(answers[-1], has=failure)
        tm.that(
            [parse_qs(request[1].partition("?")[2]) for request in seen[1:]],
            eq=[
                {
                    "integrationInstance": ["service-1"],
                    "offset": [str(offset)],
                    "limit": ["4"],
                }
                for offset in offsets
            ],
        )

    @staticmethod
    def test_a_page_size_below_one_is_refused(client: FlextOracleOicClient) -> None:
        """A size that cannot advance fails before any request."""
        tm.fail(client.paginate_request("/packages", page_size=0), has="page size")

    @staticmethod
    @contextmanager
    def _connected(
        closed: SimpleQueue[int], tls: SSLContext | None, *, verify: bool
    ) -> Generator[FlextOracleOicClient]:
        """Connect a client to a token issuer and an instance of their own.

        The instance never answers ``/slow``, and tells ``closed`` how many requests
        each finished connection served.

        Yields:
            The client, not yet entered.

        """
        release = Event()

        class Handler(BaseHTTPRequestHandler):
            """Instance that accepts any bearer token and keeps connections open."""

            protocol_version = "HTTP/1.1"
            served = 0

            @override
            def finish(self) -> None:
                """Report the connection once its peer closed it."""
                super().finish()
                closed.put(self.served)

            def do_GET(self) -> None:
                """Answer with an empty JSON object, late when asked."""
                self.served += 1
                if self.path.endswith("/slow"):
                    release.wait(10)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

        basic = base64.b64encode(b"client-42:value").decode()
        form = {
            "grant_type": ["client_credentials"],
            "scope": [c.OracleOic.CONSUMER_SCOPE],
        }
        with (
            u.Tests.oic_http_server(f"Basic {basic}", form, {}, (200, 200), []) as (
                issuer,
                _,
            ),
            ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
        ):
            if tls is not None:
                server.socket = tls.wrap_socket(server.socket, server_side=True)
            Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
            scheme = "http" if tls is None else "https"
            try:
                yield FlextOracleOicClient(
                    connection_config=m.OracleOic.OICConnectionConfig(
                        base_url=f"{scheme}://127.0.0.1:{server.server_port}",
                        verify_ssl=verify,
                        request_timeout=1,
                    ),
                    auth_config=m.OracleOic.OICAuthConfig(
                        oauth_client_id="client-42",
                        oauth_client_secret=t.SecretStr("value"),
                        oauth_token_url=f"{issuer}/oauth/token",
                    ),
                )
            finally:
                release.set()
                server.shutdown()

    @staticmethod
    def _self_signed(directory: Path) -> SSLContext:
        """Build the TLS context of an instance that no authority signed.

        Returns:
            The server context with its new certificate loaded.

        """
        key, certificate = directory / "peer.pem", directory / "cert.pem"
        tm.ok(
            u.Cli.run([
                "openssl",
                "req",
                "-x509",
                "-nodes",
                "-newkey",
                "rsa:2048",
                "-days",
                "1",
                "-subj",
                "/CN=127.0.0.1",
                "-keyout",
                str(key),
                "-out",
                str(certificate),
            ])
        )
        tls = SSLContext(PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(certificate, key)
        return tls

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("signed", "verify", "endpoint", "failure"),
        [
            (True, True, "/probe", "certificate verify failed"),
            (True, False, "/probe", None),
            (False, True, "/slow", "timed out"),
        ],
    )
    def test_the_connection_policy_reaches_the_instance(
        self,
        tmp_path: Path,
        *,
        signed: bool,
        verify: bool,
        endpoint: str,
        failure: str | None,
    ) -> None:
        """``verify_ssl`` and ``request_timeout`` govern the calls to the instance."""
        tls = self._self_signed(tmp_path) if signed else None
        with self._connected(SimpleQueue(), tls, verify=verify) as client:
            result = client.make_request("GET", endpoint)
        if failure is None:
            tm.ok(result, eq={})
        else:
            tm.fail(result, has=failure)

    def test_each_context_uses_one_connection_and_closes_it(self) -> None:
        """The calls of one ``with`` share a connection that ends with it."""
        closed: SimpleQueue[int] = SimpleQueue()
        with self._connected(closed, None, verify=True) as client:
            for _ in range(2):
                with client:
                    tm.ok(client.make_request("GET", "/first"))
                    tm.ok(client.make_request("GET", "/second"))
                tm.that(closed.get(timeout=1), eq=2)

    @staticmethod
    def test_an_unsupported_method_is_a_failure(client: FlextOracleOicClient) -> None:
        """A method name outside HTTP fails before any request."""
        tm.fail(client.make_request("STEAL", "/probe"), has="method")

    @staticmethod
    def test_an_invalid_header_is_a_failure(client: FlextOracleOicClient) -> None:
        """A value that is no header reaches the caller as a Result."""
        tm.fail(
            client.make_request("GET", "/probe", request_kwargs={"headers": {"a": 1}}),
            has="headers",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("endpoint", [""])
    def test_auth_config_rejects_an_empty_token_endpoint(
        auth_config: p.OracleOic.OICAuthConfig,
        endpoint: str,
    ) -> None:
        """An empty token endpoint is refused at the model boundary, not later."""
        with FlextInfraTestRunner.nodes.raises(c.ValidationError):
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

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("method", "token_status", "resource_status", "endpoint"),
        [
            ("GET", 200, 200, "/probe"),
            ("POST", 200, 200, "/probe"),
            ("PUT", 200, 200, "/probe"),
            ("DELETE", 200, 204, "/probe"),
            ("GET", 401, 200, "/probe"),
            ("GET", 200, 403, "/probe"),
            ("GET", 200, 302, "/probe"),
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
            tm.fail(result, has=f"OAuth 2.0 token request failed: HTTP {token_status}")
            return

        tm.that(
            seen[1][:2],
            eq=(
                method,
                f"/ic/api/integration/{c.OracleOic.DEFAULT_API_VERSION}{endpoint}",
            ),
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
                    result.exception, FlextApiTransport.nodes.HTTPError
                ).__traceback__,
                none=False,
            )
        else:
            tm.that(tm.ok(result), eq=expected_data)
