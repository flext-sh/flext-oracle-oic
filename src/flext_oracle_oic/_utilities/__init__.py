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


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextOracleOicUtilitiesAuthenticationValidation": ".authentication_validation",
    "FlextOracleOicUtilitiesConnectionValidation": ".connection_validation",
}
__all__ = (
    "FlextOracleOicUtilitiesAuthenticationValidation",
    "FlextOracleOicUtilitiesConnectionValidation",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
