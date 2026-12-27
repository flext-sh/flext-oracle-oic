"""FLEXT Oracle OIC Integration CRUD - read and delete operations.

Mixin providing integration record operations for the FlextOracleOicService facade.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

from collections.abc import MutableSequence, Sequence

from flext_oracle_oic import FlextOracleOicServiceBase, c, m, p, r


class FlextOracleOicIntegrationCrud(FlextOracleOicServiceBase):
    """Mixin providing integration CRUD operations for FlextOracleOicService facade."""

    def _fetch_integration_impl(
        self,
        integration_id: str,
    ) -> p.Result[p.OracleOic.OICIntegrationInfo]:
        """Core implementation for fetch_integration.

        Args:
            integration_id: Identifier of the integration to fetch.

        Returns:
            Result wrapping the matching integration information.

        """
        client_result = self._get_client()
        if client_result.failure:
            return r[p.OracleOic.OICIntegrationInfo].from_failure(client_result)
        integration_result = client_result.value.request_integration(
            c.OracleOic.API.Method.GET, integration_id
        )
        if integration_result.failure:
            return r[p.OracleOic.OICIntegrationInfo].from_failure(integration_result)
        integration = self._build_integration_info(
            integration_result.value,
            fallback_id=integration_id,
            default_status=c.OracleOic.Connection.Status.UNKNOWN,
        )
        return r[p.OracleOic.OICIntegrationInfo].ok(integration)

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
        try:
            return self._fetch_integration_impl(integration_id)
        except c.EXC_NETWORK_TYPE as e:
            self.logger.exception("Failed to get integration %s", integration_id)
            return r[p.OracleOic.OICIntegrationInfo].fail_op("Integration retrieval", e)

    def _delete_integration_impl(self, integration_id: str) -> p.Result[bool]:
        """Core implementation for delete_integration.

        Args:
            integration_id: Identifier of the integration to delete.

        Returns:
            Result holding ``True`` when the delete request succeeds.

        """
        return self._get_client().flat_map(
            lambda client: client.submit_integration(
                c.OracleOic.API.Method.DELETE, integration_id
            )
        )

    def delete_integration(self, integration_id: str) -> p.Result[bool]:
        """Delete an Oracle OIC integration.

        Args:
            integration_id: The integration identifier.

        Returns:
            Result indicating success or failure.

        """
        try:
            return self._delete_integration_impl(integration_id)
        except c.EXC_NETWORK_TYPE as e:
            self.logger.exception("Failed to delete integration %s", integration_id)
            return r[bool].fail_op("Integration deletion", e)

    def _list_connections_impl(
        self,
    ) -> p.Result[Sequence[p.OracleOic.OICConnectionInfo]]:
        """Core implementation for list_connections.

        Returns:
            Result wrapping the connection information list.

        """
        client_result = self._get_client()
        if client_result.failure:
            return r[Sequence[p.OracleOic.OICConnectionInfo]].from_failure(
                client_result,
            )
        client = client_result.value
        connections_result = client.fetch_connections(
            page_size=c.DEFAULT_PAGE_SIZE,
        )
        if connections_result.failure:
            error_msg = connections_result.error or "Failed to get connections"
            return r[Sequence[p.OracleOic.OICConnectionInfo]].fail(error_msg)
        connections_data = connections_result.value
        connections: MutableSequence[p.OracleOic.OICConnectionInfo] = []
        for item in connections_data:
            connection = m.OracleOic.OICConnectionInfo(
                connection_id=self._as_text(item.get("id"), ""),
                name=self._as_text(item.get("name"), ""),
                adapter_type=self._as_text(item.get("adapterType"), ""),
                status=self._as_text(
                    item.get("status"),
                    c.OracleOic.Connection.Status.UNKNOWN,
                ),
                connection_type=self._as_text(item.get("connectionType"), ""),
                description=self._as_text(item.get("description"), ""),
            )
            connections.append(connection)
        return r[Sequence[p.OracleOic.OICConnectionInfo]].ok(connections)

    def list_connections(self) -> p.Result[Sequence[p.OracleOic.OICConnectionInfo]]:
        """List Oracle OIC connections.

        Returns:
            Result wrapping the connection information list.

        """
        try:
            return self._list_connections_impl()
        except c.EXC_NETWORK_TYPE as e:
            self.logger.exception("Failed to list connections")
            return r[Sequence[p.OracleOic.OICConnectionInfo]].fail_op(
                "Connection listing",
                e,
            )


__all__: list[str] = ["FlextOracleOicIntegrationCrud"]
