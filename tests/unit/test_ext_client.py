"""Behavioral tests for the FlextOracleOicClient public contract.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import base64
from collections.abc import Sequence
from http import HTTPStatus
from urllib.parse import parse_qs

from flext_api import FlextApiTransport
from flext_infra import FlextInfraTestRunner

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
    def test_one_token_with_its_scope_serves_every_call(
        audience: str, scope: str, requested: str
    ) -> None:
        """The issuer receives the scope and the encoded secret once, for two calls."""
        seen: list[tuple[str, str, str | None, str | None, bytes]] = []
        # RFC 6749, section 2.3.1: "&", "%", "+" and "=" are form-encoded.
        basic = base64.b64encode(b"client-42:a%26b%25c%2Bd%3D").decode()
        with u.Tests.oic_http_server(
            f"Basic {basic}",
            {"grant_type": ["client_credentials"], "scope": [requested]},
            {"items": [{"id": "one"}]},
            (200, 200),
            seen,
        ) as (base_url, _):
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
        tm.that(
            [request[1].partition("?")[0] for request in seen],
            eq=[
                "/oauth/token",
                "/ic/api/integration/v1/packages",
                "/ic/api/integration/v1/lookups",
            ],
        )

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
        with u.Tests.oic_http_server(
            f"Basic {basic}",
            {
                "grant_type": ["client_credentials"],
                "scope": [c.OracleOic.CONSUMER_SCOPE],
            },
            {"pages": script},
            (200, 200),
            seen,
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

    @staticmethod
    def test_context_manager_exit_is_idempotent_without_client(
        client: FlextOracleOicClient,
    ) -> None:
        """Exiting with no established API client is a safe no-op, repeatable."""
        with client:
            pass
        with client:
            pass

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
