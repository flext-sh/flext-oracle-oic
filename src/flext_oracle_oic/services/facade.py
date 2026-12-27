"""FLEXT Oracle OIC Service - MRO Composition Facade.

Service facade composing all domain mixins via MRO inheritance. Each mixin
encapsulates a single concern (integration records, lifecycle, scheduled runs).

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

from flext_oracle_oic import FlextOracleOicServiceBase
from flext_oracle_oic.services import (
    FlextOracleOicIntegrationCrud,
    FlextOracleOicIntegrationLifecycle,
    FlextOracleOicOrchestration,
)


class FlextOracleOicService(
    FlextOracleOicOrchestration,
    FlextOracleOicIntegrationLifecycle,
    FlextOracleOicIntegrationCrud,
    FlextOracleOicServiceBase,
):
    """Unified Oracle OIC Service - MRO Composition Facade.

    Composes all Oracle OIC functionality via mixin inheritance:
    - FlextOracleOicIntegrationCrud: get, delete, list connections
    - FlextOracleOicIntegrationLifecycle: activate, deactivate, test_connection
    - FlextOracleOicOrchestration: scheduled runs
    - FlextOracleOicServiceBase: client management, integration listing, settings
    """


__all__: list[str] = ["FlextOracleOicService"]
