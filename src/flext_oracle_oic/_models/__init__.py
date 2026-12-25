# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Oracle Oic. Models package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_oracle_oic._models.domain import FlextOracleOicModelsDomain
    from flext_oracle_oic._models.field_validation import (
        FlextOracleOicModelsFieldValidation,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextOracleOicModelsDomain": ".domain",
    "FlextOracleOicModelsFieldValidation": ".field_validation",
}
__all__ = ("FlextOracleOicModelsDomain", "FlextOracleOicModelsFieldValidation")

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
