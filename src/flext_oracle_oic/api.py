"""FLEXT Oracle OIC Extension API - Thin Facade Pattern.

FLEXT Unified Module Pattern: Thin facade exposing all domain functionality
through complete flext-core integration. Provides single entry point for all
Oracle OIC operations with enterprise patterns.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Self, override

from flext_oracle_oic import FlextOracleOicSettings, p, r, t
from flext_oracle_oic.services import FlextOracleOicService


class FlextOracleOicApi(FlextOracleOicService):
    """Thin facade for Oracle OIC operations with complete FLEXT integration.

    Integrates:
    - FlextBus: Event emission for OIC operations
    - FlextContainer: Dependency injection for OIC services
    - FlextContext: Operation context management
    - FlextDispatcher: Message routing for OIC patterns
    - FlextRegistry: Component registration for OIC extensions
    - `u.fetch_logger(...)` / `p.Logger`: Structured logging for OIC operations

    Provides unified access to all Oracle OIC functionality:
    - Integration records (list, get, delete) and connections
    - Integration lifecycle (activate, deactivate) and scheduled runs
    - Connection testing
    """

    def __init__(self, settings: FlextOracleOicSettings | None = None) -> None:
        """Initialize the FlextOracleOic facade with ecosystem integration.

        Args:
            settings: Oracle OIC configuration. If None, uses global instance.

        """
        if settings is None:
            settings = FlextOracleOicSettings.model_validate({})
        super().__init__(oic_settings=settings)
        self._oic_config: FlextOracleOicSettings = settings
        self._service = FlextOracleOicService(oic_settings=self._oic_config)

    def __aenter__(self) -> Self:
        """Async context manager entry.

        Returns:
            The facade instance itself.

        """
        self.logger.info(
            "Oracle OIC service started",
            extra_info=str(self.fetch_connection_context().value),
        )
        return self

    def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: t.JsonValue,
    ) -> None:
        """Async context manager exit.

        Args:
            exc_type: Exception type if the body raised, else ``None``.
            exc_val: Exception instance if the body raised, else ``None``.
            exc_tb: Traceback if the body raised, else ``None``.

        """
        self.logger.info(
            "Oracle OIC service stopped",
            extra_info=str(self.fetch_connection_context().value),
        )

    @override
    def execute(
        self,
        **kwargs: t.Scalar,
    ) -> p.Result[Sequence[p.OracleOic.OICIntegrationInfo]]:
        """Execute Oracle OIC API operations - delegates to service.

        Args:
            **kwargs: Operation parameters forwarded to the service.

        Returns:
            Result wrapping the list of OIC integrations.

        """
        return self._service.execute(**kwargs)

    @override
    def execute_scheduled_orchestration(
        self,
        integration_id: str,
        schedule_config: t.JsonMapping,
    ) -> p.Result[bool]:
        """Run a scheduled integration now.

        Args:
            integration_id: The integration identifier.
            schedule_config: Fields of the schedule job, such as ``parameters``.

        Returns:
            Result holding ``True`` when the service accepts the run.

        """
        return self._service.execute_scheduled_orchestration(
            integration_id,
            schedule_config,
        )

    def fetch_auth_context(self) -> p.Result[t.JsonMapping]:
        """Return the current authentication configuration context (ENFORCE-056).

        Returns:
            Result wrapping the authentication context mapping.

        """
        return r[t.JsonMapping].ok({
            "oauth_client_id": self._oic_config.OracleOic.oauth_client_id,
            "oauth_token_url": self._oic_config.OracleOic.oauth_token_url,
            "oauth_scope": self._oic_config.OracleOic.oauth_scope,
        })

    def fetch_connection_context(self) -> p.Result[t.JsonMapping]:
        """Return the current connection configuration context (ENFORCE-056).

        Returns:
            Result wrapping the connection context mapping.

        """
        return r[t.JsonMapping].ok({
            "base_url": self._oic_config.OracleOic.base_url,
            "api_version": self._oic_config.OracleOic.api_version,
            "request_timeout": self._oic_config.OracleOic.request_timeout,
        })

    def fetch_features_context(self) -> p.Result[t.JsonMapping]:
        """Return the current features configuration context (ENFORCE-056).

        Returns:
            Result wrapping the feature flags mapping.

        """
        return r[t.JsonMapping].ok({
            "use_ssl": self._oic_config.OracleOic.use_ssl,
            "verify_ssl": self._oic_config.OracleOic.verify_ssl,
        })

    @override
    def fetch_integration(
        self,
        integration_id: str,
    ) -> p.Result[p.OracleOic.OICIntegrationInfo]:
        """Get a specific Oracle OIC integration by ID.

        Args:
            integration_id: The integration identifier.

        Returns:
            Result wrapping the integration information.

        """
        return self._service.fetch_integration(integration_id)

    @override
    def list_integrations(self) -> p.Result[Sequence[p.OracleOic.OICIntegrationInfo]]:
        """List all Oracle OIC integrations.

        Returns:
            Result wrapping the list of integration information.

        """
        return self._service.list_integrations()

    @override
    def test_connection(self) -> p.Result[bool]:
        """Test the connection to the Oracle OIC instance.

        Returns:
            Result holding the connection test verdict.

        """
        return self._service.test_connection()


oracle_oic: FlextOracleOicApi
"""The process-wide oracle_oic facade singleton; resolved on first read."""


def __getattr__(name: str) -> FlextOracleOicApi:
    """Resolve the oracle_oic singleton only when it is read.

    Returns:
        The validated process-wide singleton.

    Raises:
        AttributeError: For any other name.

    """
    if name == "oracle_oic":
        return FlextOracleOicApi.fetch_global()
    raise AttributeError(name)


__all__: list[str] = ["FlextOracleOicApi", "oracle_oic"]
