"""Behavioral tests for the Oracle OIC public facade (FlextOracleOicApi).

Asserts observable public contract only: the facade alias, context payloads
derived from settings, and the r[T] outcome of fallible operations. No private
attribute access, no internal-collaborator spying, no external network.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import base64
from collections.abc import Callable, Generator, Sequence

from flext_infra import FlextInfraTestRunner

from tests import FlextOracleOicApi, FlextOracleOicSettings, c, oracle_oic, p, t, tm, u

# Why: explicitly typed so pyrefly binds each lambda's `api` parameter from
# this Callable annotation instead of leaving it implicit (was flagged
# implicit-any-lambda); the success payload is discarded via `.map(lambda
# _: None)` so every client-backed operation, despite differing success
# value types, normalizes to one homogeneous `p.Result[None]` shape here.
_CLIENT_OPERATIONS: Sequence[Callable[[FlextOracleOicApi], p.Result[None]]] = [
    lambda api: api.test_connection().map(lambda _: None),
    lambda api: api.list_integrations().map(lambda _: None),
    lambda api: api.execute().map(lambda _: None),
    lambda api: api.refresh_auth_token().map(lambda _: None),
    lambda api: api.validate_auth_token("some-token").map(lambda _: None),
    lambda api: api.activate_integration("int-1").map(lambda _: None),
    lambda api: api.deactivate_integration("int-1").map(lambda _: None),
]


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
    def monitoring_api(
        settings: FlextOracleOicSettings,
    ) -> Generator[
        tuple[FlextOracleOicApi, list[tuple[str, str, str | None, str | None, bytes]]]
    ]:
        """Keep monitoring active against the isolated loopback peer.

        Yields:
            The facade bound to the local server, and the requests it receives.

        """
        basic = base64.b64encode(b"client-abc:monitor-secret").decode()
        form = {"grant_type": ["client_credentials"], "scope": ["urn:opc:custom"]}
        seen: list[tuple[str, str, str | None, str | None, bytes]] = []
        with u.Tests.oic_http_server(
            f"Basic {basic}",
            form,
            {"items": [], "active_integrations": 3},
            (200, 200),
            seen,
        ) as (base_url, _):
            api = FlextOracleOicApi(
                settings.model_copy(
                    update={
                        "OracleOic": settings.OracleOic.model_copy(
                            update={
                                "base_url": base_url,
                                "enable_monitoring": True,
                                "integration_instance": "service-1",
                                "oauth_client_id": "client-abc",
                                "oauth_client_secret": "monitor-secret",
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

        tm.that(payload["enable_monitoring"], eq=settings.OracleOic.enable_monitoring)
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
    def test_monitoring_health_status_returns_status_payload(
        monitoring_api: tuple[
            FlextOracleOicApi, list[tuple[str, str, str | None, str | None, bytes]]
        ],
    ) -> None:
        """The instance answers the health check, which carries the client token."""
        api, seen = monitoring_api
        health = tm.ok(api.fetch_health_status())

        tm.that(health["status"], eq=c.OracleOic.Monitoring.HealthStatus.HEALTHY.value)
        tm.that(
            seen[-1][1],
            eq="/ic/api/integration/v1/health?integrationInstance=service-1",
        )

    @staticmethod
    def test_connection_reads_one_documented_page(
        monitoring_api: tuple[
            FlextOracleOicApi, list[tuple[str, str, str | None, str | None, bytes]]
        ],
    ) -> None:
        """The check lists integrations, a resource that Oracle documents."""
        api, seen = monitoring_api
        tm.ok(api.test_connection(), eq=True)
        tm.that(
            seen[-1][1],
            eq=(
                "/ic/api/integration/v1/integrations"
                "?integrationInstance=service-1&offset=0&limit=1"
            ),
        )

    @staticmethod
    def test_performance_metrics_returns_metrics_payload(
        monitoring_api: tuple[
            FlextOracleOicApi, list[tuple[str, str, str | None, str | None, bytes]]
        ],
    ) -> None:
        """The metrics come from the instance, not from the zeroed baseline."""
        api, seen = monitoring_api
        metrics = tm.ok(api.fetch_performance_metrics())

        tm.that(metrics["active_integrations"], eq=3)
        tm.that(
            seen[-1][1],
            eq="/ic/api/integration/v1/metrics?integrationInstance=service-1",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        c.ContextScope.OPERATION,
        _CLIENT_OPERATIONS,
        ids=[
            "connect",
            "list",
            "execute",
            "refresh",
            "validate",
            "activate",
            "deactivate",
        ],
    )
    def test_client_operations_fail_when_credentials_incomplete(
        api: FlextOracleOicApi,
        operation: Callable[[FlextOracleOicApi], p.Result[None]],
    ) -> None:
        """Client-backed operations return a failure result (never raise).

        With the OAuth client secret unset, business-rule validation rejects
        client creation, so every client-dependent operation surfaces the
        failure through r[T] rather than raising or inventing a success.
        """
        result = operation(api)

        tm.fail(result)
        tm.that(tm.not_none(result.error), empty=False)
