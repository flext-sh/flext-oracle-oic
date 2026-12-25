# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Oracle Oic. Protocols package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_oracle_oic._protocols.base import FlextOracleOicProtocolsBase
    from flext_oracle_oic._protocols.config import FlextOracleOicProtocolsConfig
    from flext_oracle_oic._protocols.domain import FlextOracleOicProtocolsDomain
    from flext_oracle_oic._protocols.field_validation import (
        FlextOracleOicProtocolsFieldValidation,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextOracleOicProtocolsBase": ".base",
    "FlextOracleOicProtocolsConfig": ".config",
    "FlextOracleOicProtocolsDomain": ".domain",
    "FlextOracleOicProtocolsFieldValidation": ".field_validation",
}
__all__ = (
    "FlextOracleOicProtocolsBase",
    "FlextOracleOicProtocolsConfig",
    "FlextOracleOicProtocolsDomain",
    "FlextOracleOicProtocolsFieldValidation",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
