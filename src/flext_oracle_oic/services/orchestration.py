"""FLEXT Oracle OIC Orchestration - scheduled integration runs.

Mixin providing orchestration execution operations for the FlextOracleOicService facade.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

from flext_oracle_oic import FlextOracleOicServiceBase, c, p, r, t


class FlextOracleOicOrchestration(FlextOracleOicServiceBase):
    """Mixin providing orchestration execution for FlextOracleOicService facade."""

    def execute_scheduled_orchestration(
        self,
        integration_id: str,
        schedule_config: t.JsonMapping,
    ) -> p.Result[t.JsonMapping]:
        """Execute the scheduled orchestration pattern.

        Args:
            integration_id: Identifier of the target integration.
            schedule_config: Schedule configuration.

        Returns:
            Result wrapping the scheduled orchestration execution output, or a
            failure result when the client is unavailable or the request raises.

        """
        try:
            client_result = self._get_client()
            if client_result.failure:
                error_msg = client_result.error or "Client initialization failed"
                return r[t.JsonMapping].fail(error_msg)
            return r[t.JsonMapping].ok(
                client_result.value.execute_scheduled_orchestration(
                    integration_id, schedule_config
                )
            )
        except c.EXC_NETWORK_TYPE as exc:
            self.logger.exception(
                "Scheduled orchestration failed for %s", integration_id
            )
            return r[t.JsonMapping].fail(f"Scheduled orchestration failed: {exc!s}")


__all__: list[str] = ["FlextOracleOicOrchestration"]
