"""Oracle OIC connection validation utilities mixin.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_core import r

from flext_oracle_oic import p


class FlextOracleOicUtilitiesConnectionValidation:
    """Oracle OIC connection validation utilities."""

    @staticmethod
    def validate_base_url(base_url: p.AttributeProbe) -> p.Result[str]:
        """Validate an Oracle OIC base URL.

        Args:
            base_url: Base URL to validate.

        Returns:
            Result wrapping the validated URL.

        """
        match base_url:
            case str():
                pass
            case _:
                return r[str].fail("Base URL must be a string")
        base_url = base_url.strip()
        if not base_url:
            return r[str].fail("Base URL cannot be empty")
        if not base_url.startswith(("http://", "https://")):
            return r[str].fail("Base URL must start with http:// or https://")
        return r[str].ok(base_url)


__all__: list[str] = ["FlextOracleOicUtilitiesConnectionValidation"]
