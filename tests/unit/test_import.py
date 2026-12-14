"""Behavioral contract tests for the flext_oracle_oic public package surface.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import flext_infra

import flext_oracle_oic
from flext_oracle_oic import FlextOracleOicSettings, main
from tests import tm


class TestsFlextOracleOicImport:
    """Public-contract behavior for the flext_oracle_oic package facade."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "export_name",
        [
            "FlextOracleOicApi",
            "FlextOracleOicConstants",
            "FlextOracleOicModels",
            "FlextOracleOicProtocols",
            "FlextOracleOicServiceBase",
            "FlextOracleOicSettings",
            "FlextOracleOicTypes",
            "FlextOracleOicUtilities",
            "main",
        ],
    )
    def test_package_publishes_documented_export(export_name: str) -> None:
        """Every advertised name in __all__ resolves to a real attribute."""
        tm.that(flext_oracle_oic.__all__, has=export_name)
        tm.that(getattr(flext_oracle_oic, export_name), none=False)

    @staticmethod
    def test_package_entrypoint_is_callable() -> None:
        """The published main entrypoint is invocable."""
        tm.that(callable(main), truth=True)

    @staticmethod
    def test_version_metadata_matches_version_info_tuple() -> None:
        """__version__ string is consistent with the __version_info__ tuple."""
        info = flext_oracle_oic.__version_info__
        tm.that(info, is_=tuple)
        tm.that(
            flext_oracle_oic.__version__.startswith(
                ".".join(str(part) for part in info[:3]),
            ),
            truth=True,
        )

    @staticmethod
    def test_settings_construct_with_defaults() -> None:
        """Default settings expose a stable namespaced field contract."""
        settings = FlextOracleOicSettings()
        dumped = settings.OracleOic.model_dump()
        tm.that(
            {
                "base_url",
                "api_version",
                "request_timeout",
                "max_retries",
                "verify_ssl",
            }
            <= dumped.keys(),
            truth=True,
        )
        tm.that(settings.OracleOic.request_timeout > 0, truth=True)
        tm.that(settings.OracleOic.max_retries >= 0, truth=True)

    @staticmethod
    def test_settings_override_public_fields() -> None:
        """Explicit values override defaults and are readable via the public API."""
        settings = FlextOracleOicSettings.model_validate({
            "OracleOic": {
                "base_url": "https://tenant.example.com",
                "request_timeout": 99,
                "max_retries": 7,
            },
        })
        tm.that(settings.OracleOic.base_url, eq="https://tenant.example.com")
        tm.that(settings.OracleOic.request_timeout, eq=99)
        tm.that(settings.OracleOic.max_retries, eq=7)

    @staticmethod
    def test_settings_round_trip_via_model_dump() -> None:
        """model_dump output re-validates into an equivalent settings instance."""
        original = FlextOracleOicSettings.model_validate({
            "OracleOic": {"request_timeout": 45, "max_retries": 2},
        })
        restored = FlextOracleOicSettings.model_validate(original.model_dump())
        tm.that(
            restored.OracleOic.request_timeout,
            eq=original.OracleOic.request_timeout,
        )
        tm.that(restored.OracleOic.max_retries, eq=original.OracleOic.max_retries)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("invalid_timeout", [-5, 0])
    def test_settings_accept_raw_scalars_without_range_checks(
        invalid_timeout: int,
    ) -> None:
        """Settings carry raw scalars; range validation lives at the domain boundary."""
        settings = FlextOracleOicSettings.model_validate({
            "OracleOic": {"request_timeout": invalid_timeout},
        })
        tm.that(settings.OracleOic.request_timeout, eq=invalid_timeout)
