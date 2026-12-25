# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_oracle_oic/_protocols/field_validation
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_auth import FlextAuthProtocols
from pydantic import JsonValue

if TYPE_CHECKING:
    from flext_auth import p


class FlextOracleOicProtocolsFieldValidation:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class FieldValidationPlan(FlextAuthProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def field_name(self) -> str:
            """Name of the field to validate."""
            ...

        @property
        def label(self) -> str:
            """Human-readable label for the field."""
            ...

        @property
        def required(self) -> bool:
            """Whether the field is required."""
            ...

        @property
        def required_message(self) -> str:
            """Error message when required field is missing."""
            ...

        @property
        def validator(self) -> Callable[[str], p.Result[str]]:
            """Validation function for the field value."""
            ...

    @runtime_checkable
    class Config(FlextAuthProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def api(self) -> Mapping[str, JsonValue]:
            """Structural member projected from the owning model."""
            ...

        @property
        def integration(self) -> Mapping[str, JsonValue]:
            """Structural member projected from the owning model."""
            ...

        @property
        def validation(self) -> Mapping[str, JsonValue]:
            """Structural member projected from the owning model."""
            ...

        @property
        def monitoring(self) -> Mapping[str, JsonValue]:
            """Structural member projected from the owning model."""
            ...


__all__: list[str] = [
    "FlextOracleOicProtocolsFieldValidation",
]
