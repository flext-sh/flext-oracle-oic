"""FLEXT Oracle OIC Orchestration - scheduled integration runs.

Mixin providing orchestration execution operations for the FlextOracleOicService facade.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

from flext_oracle_oic import FlextOracleOicServiceBase, p, t


class FlextOracleOicOrchestration(FlextOracleOicServiceBase):
    """Mixin providing orchestration execution for FlextOracleOicService facade."""

    def execute_scheduled_orchestration(
        self,
        integration_id: str,
        schedule_config: t.JsonMapping,
    ) -> p.Result[bool]:
        """Run a scheduled integration now.

        Args:
            integration_id: Identifier of the scheduled integration.
            schedule_config: Fields of the schedule job, such as ``parameters``.

        Returns:
            Result holding ``True`` when the service accepts the run, or why the
            client is unavailable or the request was refused.

        """
        return self._get_client().flat_map(
            lambda client: client.execute_scheduled_orchestration(
                integration_id, schedule_config
            )
        )


__all__: list[str] = ["FlextOracleOicOrchestration"]
