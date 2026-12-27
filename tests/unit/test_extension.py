"""Behavioral tests for the Oracle OIC public facade (FlextOracleOicApi).

Asserts observable public contract only: the facade alias, context payloads
derived from settings, and the r[T] outcome of fallible operations. No private
attribute access, no internal-collaborator spying, no external network.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler

from flext_infra import FlextInfraTestRunner

from tests import FlextOracleOicApi, FlextOracleOicSettings, c, oracle_oic, p, t, tm, u

# Why: explicitly typed so pyrefly binds each lambda's `api` parameter from
# this Callable annotation instead of leaving it implicit (was flagged
# implicit-any-lambda); the success payload becomes `True` so every
# client-backed operation, despite differing success value types, has one
# `p.Result[bool]` shape here. `None` would turn a success into a failure.
_CLIENT_OPERATIONS: Sequence[Callable[[FlextOracleOicApi], p.Result[bool]]] = [
    lambda api: api.test_connection().map(lambda _: True),
    lambda api: api.list_integrations().map(lambda _: True),
    lambda api: api.execute().map(lambda _: True),
    lambda api: api.activate_integration("int-1").map(lambda _: True),
    lambda api: api.deactivate_integration("int-1").map(lambda _: True),
]

_VERSION_OPERATIONS: Mapping[
    str, Callable[[FlextOracleOicApi, str], p.Result[bool]]
] = {
    "activate": lambda api, key: api.activate_integration(key).map(lambda _: True),
    "deactivate": lambda api, key: api.deactivate_integration(key).map(lambda _: True),
    "delete": lambda api, key: api.delete_integration(key).map(lambda _: True),
    "read": lambda api, key: api.fetch_integration(key).map(lambda _: True),
    "run": lambda api, key: api.execute_scheduled_orchestration(
        key, {"day": "1", "action": "LATER"}
    ).map(lambda _: True),
}
"""Every operation on one integration version."""


class TestsFlextOracleOicExtension:
    """Public-contract tests for the Oracle OIC API facade."""

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def settings() -> FlextOracleOicSettings:
        """Deterministic in-memory settings with distinctive values.

        Returns:
            The resulting ``FlextOracleOicSettings``.

        """
        return FlextOracleOicSettings.model_validate({
            "OracleOic": {
                "base_url": "https://custom.example.com",
                "oauth_client_id": "client-abc",
                "oauth_client_secret": "",
                "oauth_scope": "urn:opc:idm:__myscopes__",
            },
        })

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def api(
        settings: FlextOracleOicSettings,
    ) -> FlextOracleOicApi:
        """Facade built from the deterministic settings fixture.

        Returns:
            The resulting ``FlextOracleOicApi``.

        """
        return FlextOracleOicApi(settings)

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def served_api(
        settings: FlextOracleOicSettings,
    ) -> Generator[
        tuple[FlextOracleOicApi, list[tuple[str, str, str | None, str | None, bytes]]]
    ]:
        """Bind the facade to the isolated loopback peer.

        Yields:
            The facade bound to the local server, and the requests it receives.

        """
        basic = base64.b64encode(b"client-abc:served-secret").decode()
        form = {"grant_type": ["client_credentials"], "scope": ["urn:opc:custom"]}
        seen: list[tuple[str, str, str | None, str | None, bytes]] = []
        with u.Tests.oic_http_server(
            f"Basic {basic}",
            form,
            {"items": []},
            (200, 200),
            seen,
        ) as (base_url, _):
            api = FlextOracleOicApi(
                settings.model_copy(
                    update={
                        "OracleOic": settings.OracleOic.model_copy(
                            update={
                                "base_url": base_url,
                                "integration_instance": "service-1",
                                "oauth_client_id": "client-abc",
                                "oauth_client_secret": "served-secret",
                                "oauth_token_url": f"{base_url}/oauth/token",
                                "oauth_scope": "urn:opc:custom",
                            },
                        ),
                    },
                ),
            )
            yield api, seen

    @staticmethod
    def test_facade_singleton_is_the_shared_api_instance() -> None:
        """The public ``oracle_oic`` singleton is the shared API instance."""
        tm.that(oracle_oic, is_=FlextOracleOicApi)
        tm.that(FlextOracleOicApi.fetch_global(), eq=oracle_oic)

    @staticmethod
    def test_facade_constructs_without_settings() -> None:
        """Constructing with no settings yields a usable, total facade."""
        api = FlextOracleOicApi()

        tm.ok(api.fetch_connection_context())

    @staticmethod
    def test_facade_constructs_with_explicit_settings(
        api: FlextOracleOicApi,
        settings: FlextOracleOicSettings,
    ) -> None:
        """Constructing with explicit settings yields a facade instance."""
        tm.that(api, is_=FlextOracleOicApi)
        tm.that(api.settings is settings, truth=True)

    @staticmethod
    def test_connection_context_reports_success(api: FlextOracleOicApi) -> None:
        """fetch_connection_context is a total operation that succeeds."""
        result: p.Result[t.JsonMapping] = api.fetch_connection_context()

        tm.ok(result)

    @staticmethod
    def test_connection_context_reflects_provided_settings(
        api: FlextOracleOicApi,
    ) -> None:
        """The connection context echoes the configured base URL and timeout."""
        payload = api.fetch_connection_context().unwrap()

        tm.that(payload["base_url"], eq="https://custom.example.com")
        tm.that(payload["request_timeout"], eq=30)

    @staticmethod
    def test_auth_context_reflects_provided_settings(
        api: FlextOracleOicApi,
    ) -> None:
        """The auth context echoes the configured OAuth client id and scope."""
        payload = api.fetch_auth_context().unwrap()

        tm.that(payload["oauth_client_id"], eq="client-abc")
        tm.that(payload["oauth_scope"], eq="urn:opc:idm:__myscopes__")

    @staticmethod
    def test_features_context_exposes_boolean_feature_flags(
        api: FlextOracleOicApi,
        settings: FlextOracleOicSettings,
    ) -> None:
        """The features context exposes the configured boolean flags."""
        payload = api.fetch_features_context().unwrap()

        tm.that(payload["use_ssl"], eq=settings.OracleOic.use_ssl)
        tm.that(payload["verify_ssl"], eq=settings.OracleOic.verify_ssl)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("key", "expected"),
        [
            ("base_url", "https://custom.example.com"),
            ("api_version", c.OracleOic.OICApiVersion.V1),
        ],
    )
    def test_connection_context_keys(
        api: FlextOracleOicApi,
        key: str,
        expected: str,
    ) -> None:
        """Connection context surfaces each expected key with the config value."""
        payload = api.fetch_connection_context().unwrap()

        tm.that(payload[key], eq=expected)

    @staticmethod
    def test_connection_reads_one_documented_page(
        served_api: tuple[
            FlextOracleOicApi, list[tuple[str, str, str | None, str | None, bytes]]
        ],
    ) -> None:
        """The check lists integrations, a resource that Oracle documents."""
        api, seen = served_api
        tm.ok(api.test_connection(), eq=True)
        tm.that(
            seen[-1][1],
            eq=(
                "/ic/api/integration/v1/integrations"
                "?integrationInstance=service-1&offset=0&limit=1"
            ),
        )

    @staticmethod
    @contextmanager
    def _answering(
        status: int, content_type: str, document: bytes
    ) -> Generator[tuple[FlextOracleOicApi, list[tuple[str, str, str | None, bytes]]]]:
        """Bind the facade to a peer that gives one answer to every operation.

        Yields:
            The facade, and the method, path, override and body of each request.

        """
        seen: list[tuple[str, str, str | None, bytes]] = []

        class Handler(BaseHTTPRequestHandler):
            """Issuer and service in one peer."""

            def answer(self) -> None:
                """Issue the token, or record the request and give the answer."""
                body = self.rfile.read(int(self.headers.get("content-length", 0)))
                token = {"access_token": "a", "token_type": "Bearer", "expires_in": 60}
                issued = self.path == "/token"
                if not issued:
                    override = self.headers.get("X-HTTP-Method-Override")
                    seen.append((self.command, self.path, override, body))
                payload = json.dumps(token).encode() if issued else document
                self.send_response(HTTPStatus.OK if issued else status)
                self.send_header(
                    "content-type", "application/json" if issued else content_type
                )
                if issued or status != HTTPStatus.NO_CONTENT:
                    self.send_header("content-length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self) -> None:
                """Answer a read."""
                self.answer()

            def do_POST(self) -> None:
                """Answer a change."""
                self.answer()

            def do_DELETE(self) -> None:
                """Answer a deletion."""
                self.answer()

        with u.Tests.peer(Handler) as base_url:
            yield (
                FlextOracleOicApi(
                    FlextOracleOicSettings.model_validate({
                        "OracleOic": {
                            "base_url": base_url,
                            "integration_instance": "service-1",
                            "oauth_client_id": "client",
                            "oauth_client_secret": "peer-secret",
                            "oauth_token_url": f"{base_url}/token",
                        }
                    })
                ),
                seen,
            )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("operation", "method", "resource", "override", "body"),
        [
            ("activate", "POST", "", "PATCH", {"status": "ACTIVATED"}),
            ("deactivate", "POST", "", "PATCH", {"status": "CONFIGURED"}),
            ("run", "POST", "/schedule/jobs", None, {"day": "1", "action": "NOW"}),
            ("delete", "DELETE", "", None, None),
            ("read", "GET", "", None, None),
        ],
    )
    def test_an_operation_sends_its_published_request(
        self,
        operation: str,
        method: str,
        resource: str,
        override: str | None,
        body: t.JsonMapping | None,
    ) -> None:
        """Path, method, override and body are those of the reference of Oracle."""
        document = b'{"id":"A/B|01.00.0000","status":"ACTIVATED"}'
        with self._answering(200, "application/json", document) as (api, seen):
            tm.ok(_VERSION_OPERATIONS[operation](api, "A/B|01.00.0000"))
        tm.that(
            [request[:3] for request in seen],
            eq=[
                (
                    method,
                    (
                        "/ic/api/integration/v1/integrations/A%2FB%7C01.00.0000"
                        f"{resource}?integrationInstance=service-1"
                    ),
                    override,
                )
            ],
        )
        if body is not None:
            tm.that(u.json_mapping_adapter().validate_json(seen[0][3]), eq=body)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("status", "content_type", "document", "accepted"),
        [
            (204, "", b"", {"delete", "run"}),
            (200, "application/json", b"", {"delete", "run"}),
            (
                200,
                "application/json",
                b'{"id":"x"}',
                {"activate", "deactivate", "delete", "read", "run"},
            ),
            (200, "application/json", b'{"id":null}', {"delete", "run"}),
            (
                200,
                "application/json",
                b'{"id":"x","status":"FAILEDACTIVATION"}',
                {"delete", "read", "run"},
            ),
            (
                200,
                "application/json",
                b'{"id":"x","activation-status":"FAILEDACTIVATION"}',
                {"delete", "read", "run"},
            ),
            (
                200,
                "application/json",
                b'{"id":"x","activationStatus":"FAILEDACTIVATION"}',
                {"delete", "read", "run"},
            ),
            (200, "Text/HTML; x=y", b"<form>", set()),
            (302, "application/json", b"{}", set()),
            (404, "application/json", b"{}", set()),
            (412, "application/json", b"{}", set()),
            (423, "application/json", b"{}", set()),
        ],
    )
    def test_no_operation_reports_what_the_service_did_not_do(
        self, status: int, content_type: str, document: bytes, accepted: set[str]
    ) -> None:
        """Delete and run read the status; the others need the integration."""
        with self._answering(status, content_type, document) as (api, _):
            outcomes = {
                name
                for name, operation in _VERSION_OPERATIONS.items()
                if operation(api, "x").success
            }
        tm.that(outcomes, eq=accepted)

    @FlextInfraTestRunner.nodes.mark.parametrize("identifier", ["", " ", ".", ".."])
    def test_an_identifier_never_addresses_the_collection(
        self, identifier: str
    ) -> None:
        """An empty or relative identifier is refused before the wire."""
        with self._answering(200, "application/json", b'{"id":"x"}') as (api, seen):
            for operation in _VERSION_OPERATIONS.values():
                tm.fail(operation(api, identifier), has="identifier")
        tm.that(seen, empty=True)

    def test_connections_are_read_from_their_collection(self) -> None:
        """A connection keeps its adapter, and the query names no filter."""
        document = b'{"items":[{"id":"c","adapterType":"rest"}],"hasMore":false}'
        with self._answering(200, "application/json", document) as (api, seen):
            tm.that(tm.ok(api.list_connections())[0].adapter_type, eq="rest")
        tm.that(seen[0][1].partition("?")[0], eq="/ic/api/integration/v1/connections")
        tm.that(seen[0][1], lacks="q=")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        c.ContextScope.OPERATION,
        _CLIENT_OPERATIONS,
        ids=[
            "connect",
            "list",
            "execute",
            "activate",
            "deactivate",
        ],
    )
    def test_client_operations_fail_when_credentials_incomplete(
        api: FlextOracleOicApi,
        operation: Callable[[FlextOracleOicApi], p.Result[bool]],
    ) -> None:
        """Client-backed operations return a failure result (never raise).

        With the OAuth client secret unset, business-rule validation rejects
        client creation, so every client-dependent operation surfaces the
        failure through r[T] rather than raising or inventing a success.
        """
        result = operation(api)

        tm.fail(result)
        tm.that(tm.not_none(result.error), empty=False)
