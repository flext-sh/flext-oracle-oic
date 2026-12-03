"""Read-only contracts for the Oracle OIC business configuration namespace.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_auth import FlextAuthProtocols
from pydantic import JsonValue

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from flext_auth import p


class FlextOracleOicProtocolsConfig:
    """Config contracts composed into the Oracle OIC protocol facade."""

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


__all__: list[str] = ["FlextOracleOicProtocolsConfig"]
