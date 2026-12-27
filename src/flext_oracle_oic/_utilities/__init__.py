# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Oracle Oic. Utilities package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_oracle_oic._utilities.authentication_validation import (
        FlextOracleOicUtilitiesAuthenticationValidation,
    )
    from flext_oracle_oic._utilities.connection_validation import (
        FlextOracleOicUtilitiesConnectionValidation,
    )
    from flext_oracle_oic._utilities.monitoring import FlextOracleOicUtilitiesMonitoring
    from flext_oracle_oic._utilities.oracle_oic import FlextOracleOicUtilitiesOracleOic


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextOracleOicUtilitiesAuthenticationValidation": ".authentication_validation",
    "FlextOracleOicUtilitiesConnectionValidation": ".connection_validation",
    "FlextOracleOicUtilitiesMonitoring": ".monitoring",
    "FlextOracleOicUtilitiesOracleOic": ".oracle_oic",
}
__all__ = (
    "FlextOracleOicUtilitiesAuthenticationValidation",
    "FlextOracleOicUtilitiesConnectionValidation",
    "FlextOracleOicUtilitiesMonitoring",
    "FlextOracleOicUtilitiesOracleOic",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
