# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Oracle Oic. Models package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_oracle_oic._models.config import FlextOracleOicModelsConfig
    from flext_oracle_oic._models.domain import FlextOracleOicModelsDomain


__all__: tuple[str, ...] = ("FlextOracleOicModelsConfig", "FlextOracleOicModelsDomain")

install_lazy_exports(
    __name__,
    globals(),
    {"FlextOracleOicModelsConfig": ".config", "FlextOracleOicModelsDomain": ".domain"},
    public_exports=__all__,
    deferred_members=(
        "FlextOracleOicModelsConfig",
        "FlextOracleOicModelsDomain",
    ),
)
