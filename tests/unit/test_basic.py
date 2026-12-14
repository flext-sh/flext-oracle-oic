"""Behavioral tests for flext-oracle-oic public settings and config models.

Exercises the observable public contract of FlextOracleOicSettings (ADR-005:
flat scalars namespaced under ``settings.OracleOic.*``) and the
OICAuthConfig / OICConnectionConfig domain models (range/enum validation lives
at this boundary, not in settings): default values, explicit overrides, secret
handling, validation error paths, and idempotence.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import secrets

import flext_infra

from flext_oracle_oic import FlextOracleOicSettings
from tests import c, m, t, tm


class TestsFlextOracleOicBasic:
    """Behavioral contract of settings and config models."""

    @staticmethod
    def test_settings_apply_defaults_when_empty() -> None:
        """Empty input yields fully-defaulted, usable settings."""
        settings = FlextOracleOicSettings.model_validate({})
        ns = settings.OracleOic

        tm.that(ns.base_url, eq=c.OracleOic.DEFAULT_BASE_URL)
        tm.that(ns.api_version, eq=c.OracleOic.DEFAULT_API_VERSION)
        tm.that(ns.request_timeout, eq=c.DEFAULT_TIMEOUT_SECONDS)
        tm.that(ns.max_retries, eq=c.MAX_RETRY_ATTEMPTS)
        tm.ok(ns.verify_ssl)

    @staticmethod
    def test_settings_preserve_explicit_overrides() -> None:
        """Explicit values override defaults on the namespaced fields."""
        settings = FlextOracleOicSettings.model_validate({
            "OracleOic": {
                "base_url": "https://test.integration.ocp.oraclecloud.com",
                "oauth_client_id": "test_client_id",
                "oauth_client_secret": secrets.token_urlsafe(),
                "oauth_token_url": c.OracleOic.DEFAULT_TOKEN_URL,
            },
        })
        ns = settings.OracleOic

        tm.that(ns.base_url, eq="https://test.integration.ocp.oraclecloud.com")
        tm.that(ns.oauth_client_id, eq="test_client_id")
        tm.that(ns.oauth_token_url, eq=c.OracleOic.DEFAULT_TOKEN_URL)

    @staticmethod
    def test_settings_ignore_unknown_keys() -> None:
        """Unknown keys are ignored per the extra=ignore contract."""
        settings = FlextOracleOicSettings.model_validate({
            "not_a_real_setting": "value",
        })

        tm.that(settings.model_dump(), lacks="not_a_real_setting")
        tm.that(settings.OracleOic.base_url, eq=c.OracleOic.DEFAULT_BASE_URL)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("raw", "expected"),
        [("v1", c.OracleOic.OICApiVersion.V1), ("v2", c.OracleOic.OICApiVersion.V2)],
    )
    def test_settings_preserve_api_version_scalar(
        raw: str,
        expected: c.OracleOic.OICApiVersion,
    ) -> None:
        """api_version is a plain scalar; the enum contract lives in c."""
        settings = FlextOracleOicSettings.model_validate({
            "OracleOic": {"api_version": raw},
        })

        tm.that(settings.OracleOic.api_version, eq=raw)
        tm.that(settings.OracleOic.api_version, eq=expected)

    @staticmethod
    def test_settings_accept_unvalidated_scalars() -> None:
        """Settings carry raw scalars; range checks live at the domain boundary."""
        settings = FlextOracleOicSettings.model_validate({
            "OracleOic": {"request_timeout": -1},
        })

        tm.that(settings.OracleOic.request_timeout, eq=-1)

    @staticmethod
    def test_settings_secret_is_plain_scalar() -> None:
        """At the settings layer the OAuth secret is an env-provided plain str."""
        client_secret = secrets.token_urlsafe()
        settings = FlextOracleOicSettings.model_validate({
            "OracleOic": {"oauth_client_secret": client_secret},
        })

        tm.that(settings.OracleOic.oauth_client_secret, eq=client_secret)

    @staticmethod
    def test_default_construction_is_deterministic() -> None:
        """Default construction yields stable, equal settings."""
        first = FlextOracleOicSettings.model_validate({})
        second = FlextOracleOicSettings.model_validate({})

        tm.that(first.OracleOic.base_url, eq=c.OracleOic.DEFAULT_BASE_URL)
        tm.that(first.OracleOic.api_version, eq=c.OracleOic.OICApiVersion.V1)
        tm.that(first.model_dump(), eq=second.model_dump())

    @staticmethod
    def test_auth_config_exposes_provided_credentials() -> None:
        """OICAuthConfig surfaces credentials via its public fields."""
        client_secret = secrets.token_urlsafe()
        auth = m.OracleOic.OICAuthConfig.model_validate({
            "oauth_client_id": "test_client_id",
            "oauth_client_secret": t.SecretStr(client_secret),
            "oauth_token_url": c.OracleOic.DEFAULT_TOKEN_URL,
        })

        tm.that(auth.oauth_client_id, eq="test_client_id")
        tm.that(auth.oauth_client_secret.get_secret_value(), eq=client_secret)
        tm.that(auth.oauth_client_aud, none=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "missing",
        ["oauth_client_id", "oauth_client_secret", "oauth_token_url"],
    )
    def test_auth_config_requires_mandatory_fields(missing: str) -> None:
        """Each required auth field is enforced at validation time."""
        payload = {
            "oauth_client_id": "id",
            "oauth_client_secret": t.SecretStr(secrets.token_urlsafe()),
            "oauth_token_url": c.OracleOic.DEFAULT_TOKEN_URL,
        }
        del payload[missing]

        with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
            m.OracleOic.OICAuthConfig.model_validate(payload)

    @staticmethod
    def test_connection_config_applies_defaults() -> None:
        """OICConnectionConfig defaults optional fields, keeps overrides."""
        conn = m.OracleOic.OICConnectionConfig.model_validate({
            "base_url": "https://test.integration.ocp.oraclecloud.com",
            "api_version": "v1",
            "request_timeout": 30,
        })

        tm.that(conn.base_url, eq="https://test.integration.ocp.oraclecloud.com")
        tm.that(conn.request_timeout, eq=30)
        tm.that(conn.max_retries, eq=3)
        tm.ok(conn.verify_ssl)

    @staticmethod
    def test_connection_config_rejects_non_positive_timeout() -> None:
        """request_timeout on the connection model enforces its constraint."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(c.ValidationError):
            m.OracleOic.OICConnectionConfig.model_validate({
                "base_url": "https://test.integration.ocp.oraclecloud.com",
                "request_timeout": 0,
            })
