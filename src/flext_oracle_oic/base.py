"""FLEXT Oracle OIC Service Base - Shared infrastructure for service mixins.

Provides client management, value normalization, and component initialization
shared across all service mixins.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Annotated, Self, override

from flext_api import FlextApi, FlextApiSettings
from flext_core import FlextService

from flext_oracle_oic import (
    FlextOracleOicClient,
    FlextOracleOicSettings,
    c,
    m,
    p,
    r,
    t,
    u,
)

if TYPE_CHECKING:
    from types import TracebackType


class FlextOracleOicServiceBase(FlextService[Sequence[p.OracleOic.OICIntegrationInfo]]):
    """Base service providing shared infrastructure for all OIC service mixins.

    Provides:
    - Client lifecycle management (_get_client, _initialize_components)
    - Value normalization helpers (_as_text, _to_general_value)
    - Context manager support
    - Settings access
    """

    oic_settings: Annotated[
        FlextOracleOicSettings,
        m.Field(
            description="Settings injected by the composition root.",
        ),
    ] = m.Field(default_factory=FlextOracleOicSettings.fetch_global)
    _client: FlextOracleOicClient | None = m.PrivateAttr(default=None)
    _monitoring_client: FlextApi | None = m.PrivateAttr(default=None)
    _authenticator: t.JsonValue | None = m.PrivateAttr(default=None)

    @override
    def model_post_init(self, __context: Mapping[str, t.Scalar] | None, /) -> None:
        """Initialize private client state from the validated settings."""
        super().model_post_init(__context)
        self._initialize_components()

    def __enter__(self) -> Self:
        """Enter the service session; the OIC client is created on first use.

        Returns:
            The service instance itself.

        """
        return self

    def __exit__(
        self,
        _error_type: type[BaseException] | None,
        _error: BaseException | None,
        _error_traceback: TracebackType | None,
    ) -> None:
        """Close the OIC client session this service owns."""
        if self._client is not None:
            self._client.close()
            self._client = None

    @staticmethod
    def _as_text(value: t.JsonValue, default: str = "") -> str:
        """Normalize an optional OIC value into a string for model construction.

        Args:
            value: Value to normalize.
            default: Value returned when the input is ``None``.

        Returns:
            The normalized string.

        """
        match value:
            case str():
                return value
            case _:
                pass
        if value is None:
            return default
        return str(value)

    @staticmethod
    def _to_general_value(
        value: t.JsonValue | t.Scalar | Mapping[str, t.Scalar] | Sequence[t.Scalar],
    ) -> t.JsonValue:
        """Normalize an arbitrary runtime value into a JSON-compatible value.

        Args:
            value: Value to normalize.

        Returns:
            The normalized JSON-compatible value.

        """
        if isinstance(value, bytes):
            return value.decode(errors=c.MergeStrategy.REPLACE)
        if isinstance(value, c.PRIMITIVES_TYPES) or value is None:
            return value
        if isinstance(value, Mapping):
            return {
                k: FlextOracleOicServiceBase._to_general_value(v)
                for k, v in value.items()
            }
        match value:
            case list() | tuple():
                return [FlextOracleOicServiceBase._to_general_value(v) for v in value]
            case _:
                pass
        return str(value)

    def _build_integration_info(
        self,
        data: t.JsonMapping,
        *,
        fallback_id: str,
        default_status: str,
    ) -> p.OracleOic.OICIntegrationInfo:
        """Build a normalized integration model from an API payload mapping.

        Args:
            data: API payload mapping to read fields from.
            fallback_id: Integration ID used when the payload has no ``id``.
            default_status: Status used when the payload has no ``status``.

        Returns:
            The constructed integration information model.

        """
        return m.OracleOic.OICIntegrationInfo(
            integration_id=self._as_text(data.get("id"), fallback_id),
            name=self._as_text(data.get("name"), ""),
            description=self._as_text(data.get("description"), ""),
            integration_version=self._as_text(
                data.get("version"),
                c.OracleOic.Integration.DEFAULT_VERSION_FALLBACK,
            ),
            status=self._as_text(data.get("status"), default_status),
            created_by=self._as_text(data.get("createdBy"), ""),
            last_updated=self._as_text(data.get("lastUpdated"), ""),
        )

    @override
    def execute(self: Self) -> p.Result[Sequence[p.OracleOic.OICIntegrationInfo]]:
        """Execute the main service operation - list all integrations.

        Returns:
            Result wrapping the list of OIC integrations.

        """
        return self.list_integrations()

    @property
    @override
    def settings(self) -> FlextOracleOicSettings:
        """The typed Oracle OIC settings namespace."""
        return self.oic_settings

    def list_integrations(self) -> p.Result[Sequence[p.OracleOic.OICIntegrationInfo]]:
        """List all Oracle OIC integrations.

        Returns:
            Result wrapping the list of integration information.

        """
        try:
            return self._list_integrations()
        except c.EXC_NETWORK_TYPE as exc:
            u.fetch_logger(__name__).exception("Failed to list integrations")
            return r[Sequence[p.OracleOic.OICIntegrationInfo]].fail_op(
                "Integration listing",
                exc,
            )

    def _list_integrations(self) -> p.Result[Sequence[p.OracleOic.OICIntegrationInfo]]:
        """List all Oracle OIC integrations without exception translation.

        Returns:
            Result wrapping the list of integration information.

        """
        client_result = self._get_client()
        if client_result.failure:
            error_msg = client_result.error or "Client initialization failed"
            return r[Sequence[p.OracleOic.OICIntegrationInfo]].fail(error_msg)
        client = client_result.value
        integrations_result = client.fetch_integrations()
        if integrations_result.failure:
            error_msg = integrations_result.error or "Failed to get integrations"
            return r[Sequence[p.OracleOic.OICIntegrationInfo]].fail(error_msg)
        integrations_data = integrations_result.value
        integrations: list[p.OracleOic.OICIntegrationInfo] = []
        for item in integrations_data:
            integration = self._build_integration_info(
                item,
                fallback_id="",
                default_status=c.OracleOic.Connection.Status.UNKNOWN,
            )
            integrations.append(integration)
        return r[Sequence[p.OracleOic.OICIntegrationInfo]].ok(integrations)

    def _get_client(self) -> p.Result[FlextOracleOicClient]:
        """Get or create the Oracle OIC client instance.

        Returns:
            Result wrapping the client instance.

        """
        try:
            return self._get_or_create_client()
        except c.EXC_NETWORK_TYPE as exc:
            self.logger.exception("Failed to create OIC client")
            return r[FlextOracleOicClient].fail_op("Client creation", exc)

    def _get_or_create_client(self) -> p.Result[FlextOracleOicClient]:
        """Get or create the Oracle OIC client without exception translation.

        Returns:
            Result wrapping the client instance, or a failure result when
            business-rule validation fails.

        """
        if self._client is None:
            validation_result = self.validate_business_rules()
            if validation_result.failure:
                return r[FlextOracleOicClient].fail(validation_result.error)
            connection_config = m.OracleOic.OICConnectionConfig(
                base_url=self.oic_settings.OracleOic.base_url,
                api_version=self.oic_settings.OracleOic.api_version,
                request_timeout=self.oic_settings.OracleOic.request_timeout,
                max_retries=self.oic_settings.OracleOic.max_retries,
                verify_ssl=self.oic_settings.OracleOic.verify_ssl,
            )
            auth_config = m.OracleOic.OICAuthConfig(
                oauth_client_id=self.oic_settings.OracleOic.oauth_client_id,
                oauth_client_secret=t.SecretStr(
                    self.oic_settings.OracleOic.oauth_client_secret,
                ),
                oauth_token_url=self.oic_settings.OracleOic.oauth_token_url,
                oauth_client_aud=self.oic_settings.OracleOic.oauth_client_aud,
                oauth_scope=self.oic_settings.OracleOic.oauth_scope,
            )
            self._client = FlextOracleOicClient(
                connection_config=connection_config,
                auth_config=auth_config,
            )
        return r[FlextOracleOicClient].ok(self._client)

    def validate_business_rules(self) -> p.Result[bool]:
        """Validate the Oracle OIC service business rules.

        Returns:
            Result indicating validation success or failure.

        """
        settings = self.oic_settings
        base_url_validation: p.Result[bool] = (
            u.OracleOic
            .validate_base_url(settings.OracleOic.base_url)
            .map(lambda _: True)
            .lash(lambda error: r[bool].fail(f"Base URL validation: {error}"))
        )
        client_id_validation: p.Result[bool] = (
            u.OracleOic
            .validate_oauth_client_id(settings.OracleOic.oauth_client_id)
            .map(lambda _: True)
            .lash(lambda error: r[bool].fail(f"OAuth client ID validation: {error}"))
        )
        client_secret_validation: p.Result[bool] = (
            u.OracleOic
            .validate_oauth_client_secret(
                t.SecretStr(settings.OracleOic.oauth_client_secret),
            )
            .map(lambda _: True)
            .lash(
                lambda error: r[bool].fail(f"OAuth client secret validation: {error}"),
            )
        )
        token_url_validation: p.Result[bool] = (
            u.OracleOic
            .validate_base_url(settings.OracleOic.oauth_token_url)
            .map(lambda _: True)
            .lash(lambda error: r[bool].fail(f"OAuth token URL validation: {error}"))
        )
        return (
            base_url_validation
            .flat_map(lambda _: client_id_validation)
            .flat_map(lambda _: client_secret_validation)
            .flat_map(lambda _: token_url_validation)
        )

    def _initialize_components(self) -> None:
        """Initialize service components.

        Raises:
            EXC_NETWORK_TYPE: Re-raised when monitoring client initialization
                fails.

        """
        try:
            self._initialize_monitoring_client()
        except c.EXC_NETWORK_TYPE:
            u.fetch_logger(__name__).exception(
                "Failed to initialize service components",
            )
            raise

    def _initialize_monitoring_client(self) -> None:
        """Initialize the monitoring client when monitoring is enabled."""
        if not self.oic_settings.OracleOic.enable_monitoring:
            return
        auth_token: str | None = None
        if self._authenticator:
            refresh_fn = getattr(self._authenticator, "refresh_token", None)
            if callable(refresh_fn):
                refreshed = refresh_fn()
                auth_token = refreshed if isinstance(refreshed, str) else None
        auth_headers: t.JsonMapping = {
            "Authorization": f"Bearer {auth_token or ''}",
            "Content-Type": "application/json",
        }
        api_config = FlextApiSettings.model_validate({
            "Api": {
                "base_url": self.oic_settings.OracleOic.base_url,
                "timeout": self.oic_settings.OracleOic.request_timeout,
                "max_retries": self.oic_settings.OracleOic.max_retries,
                "verify_ssl": self.oic_settings.OracleOic.verify_ssl,
                "default_headers": auth_headers,
                "log_requests": False,
                "log_responses": False,
            },
        })
        self._monitoring_client = FlextApi(runtime_settings=api_config)


s = FlextOracleOicServiceBase

__all__: list[str] = ["FlextOracleOicServiceBase", "s"]
