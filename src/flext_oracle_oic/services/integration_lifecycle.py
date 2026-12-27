"""FLEXT Oracle OIC Integration Lifecycle - Activate/Deactivate operations.

Mixin providing integration lifecycle management for the FlextOracleOicService facade.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

from flext_oracle_oic import FlextOracleOicServiceBase, c, p, r, t


class FlextOracleOicIntegrationLifecycle(FlextOracleOicServiceBase):
    """Mixin providing integration lifecycle operations for the OIC service."""

    def activate_integration(self, integration_id: str) -> p.Result[bool]:
        """Activate an Oracle OIC integration.

        Args:
            integration_id: The integration identifier.

        Returns:
            Result indicating success or failure.

        """
        return self._change_status(
            integration_id, c.OracleOic.Integration.Status.ACTIVATED
        )

    def deactivate_integration(self, integration_id: str) -> p.Result[bool]:
        """Deactivate an Oracle OIC integration.

        Args:
            integration_id: The integration identifier.

        Returns:
            Result indicating success or failure.

        """
        return self._change_status(
            integration_id, c.OracleOic.Integration.Status.CONFIGURED
        )

    def _change_status(
        self, integration_id: str, status: c.OracleOic.Integration.Status
    ) -> p.Result[bool]:
        """Ask the service to move one integration to ``status``.

        Oracle publishes the operation as ``POST`` with the ``PATCH`` override.

        Args:
            integration_id: Identifier of the integration.
            status: Status that the integration must reach.

        Returns:
            Result holding ``True`` when the service accepts the change.

        """
        api = c.OracleOic.API
        return (
            self
            ._get_client()
            .flat_map(
                lambda client: client.request_integration(
                    api.Method.POST,
                    integration_id,
                    json={"status": status.value},
                    headers={api.HEADER_METHOD_OVERRIDE: api.Method.PATCH.value},
                )
            )
            .flat_map(self._activation_outcome)
        )

    @staticmethod
    def _activation_outcome(answer: t.JsonMapping) -> p.Result[bool]:
        """Read the integration that answers a status change.

        The schema of Oracle names the status ``activation-status``; its example
        writes names in camel case and has ``status``.

        Returns:
            Result holding ``True``, or the failure that the service reports.

        """
        failed = c.OracleOic.Integration.Status.FAILEDACTIVATION
        names = ("status", "activation-status", "activationStatus")
        if any(answer.get(name) == failed for name in names):
            return r[bool].fail("The service reports a failed activation")
        return r[bool].ok(value=True)

    def test_connection(self) -> p.Result[bool]:
        """Test the connection to the Oracle OIC instance.

        Returns:
            Result holding the connection test verdict.

        """
        try:
            return self._test_connection()
        except c.EXC_NETWORK_TYPE as e:
            self.logger.exception("Connection test failed")
            return r[bool].fail_op("Connection test", e)

    def _test_connection(self) -> p.Result[bool]:
        """Test the Oracle OIC connection without exception translation.

        Returns:
            Result holding ``True`` when the instance answers one integration
            page to this client, or the reason why it does not.

        """
        return self._get_client().flat_map(
            lambda client: next(
                client.read_pages("/integrations", page_size=c.OracleOic.MIN_PAGE_SIZE)
            ).map(lambda _page: True)
        )


__all__: list[str] = ["FlextOracleOicIntegrationLifecycle"]
