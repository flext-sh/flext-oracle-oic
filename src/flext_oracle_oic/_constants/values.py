"""Scalar constants for flext-oracle-oic.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from enum import StrEnum, unique
from typing import ClassVar

from flext_core import t


class FlextOracleOicConstantsValues:
    """Scalar constants composed into the Oracle OIC constants facade.

    Every scalar, compiled pattern, enum and nested namespace of the Oracle OIC
    domain is owned here and inherited through the facade namespace
    (``c.OracleOic``).
    """

    API_BASE_PATH: ClassVar[str] = "/ic/api/integration"
    CONSUMER_SCOPE: ClassVar[str] = "urn:opc:resource:consumer::all"
    DEFAULT_API_VERSION: ClassVar[str] = "v1"
    DEFAULT_PAGE_SIZE: ClassVar[int] = 100
    MIN_PAGE_SIZE: ClassVar[int] = 1
    MIN_REQUEST_TIMEOUT: ClassVar[int] = 1
    DEFAULT_VERIFY_SSL: ClassVar[bool] = True

    class Auth:
        """Oracle OIC Authentication scalar constants."""

        DEFAULT_OAUTH_SCOPE: ClassVar[str] = ""

    class OICApiVersion:
        """OIC API version enumeration."""

        V1: ClassVar[str] = "v1"
        V2: ClassVar[str] = "v2"

    class Integration:
        """Oracle OIC Integration scalar constants."""

        DEFAULT_VERSION: ClassVar[str] = "01.00.0000"
        DEFAULT_VERSION_FALLBACK: ClassVar[str] = "01.00.0000"

        @unique
        class Status(StrEnum):
            """Integration status values that Oracle publishes."""

            ACTIVATED = "ACTIVATED"
            CONFIGURED = "CONFIGURED"
            INPROGRESS = "INPROGRESS"
            FAILEDACTIVATION = "FAILEDACTIVATION"

    class Connection:
        """Oracle OIC Connection scalar constants."""

        DEFAULT_TIMEOUT_SECONDS: ClassVar[int] = 30
        DEFAULT_MAX_RETRIES: ClassVar[int] = 3

        @unique
        class Status(StrEnum):
            """Connection status values."""

            ACTIVE = "ACTIVE"
            INACTIVE = "INACTIVE"
            ERROR = "ERROR"
            UNKNOWN = "unknown"

    class API:
        """Oracle OIC API scalar constants."""

        HEADER_CONTENT_TYPE: ClassVar[str] = "Content-Type"
        HEADER_AUTHORIZATION: ClassVar[str] = "Authorization"
        HEADER_ACCEPT: ClassVar[str] = "Accept"
        HEADER_METHOD_OVERRIDE: ClassVar[str] = "X-HTTP-Method-Override"

        @unique
        class Method(StrEnum):
            """HTTP method values."""

            GET = "GET"
            POST = "POST"
            PUT = "PUT"
            DELETE = "DELETE"
            PATCH = "PATCH"

    class OracleOicValidation:
        """Oracle OIC validation scalar constants."""

        CLIENT_ID_RE: ClassVar[t.RegexPattern] = re.compile(r"^[a-zA-Z0-9_\-\.]+$")
        MIN_CLIENT_ID_LENGTH: ClassVar[int] = 1
        MIN_CLIENT_SECRET_LENGTH: ClassVar[int] = 8

    class Cli:
        """Oracle OIC CLI scalar constants."""

        APP_NAME: ClassVar[str] = "flext-oracle-oic-ext"
        APP_HELP: ClassVar[str] = (
            "FLEXT Oracle OIC Extension CLI - Enterprise Oracle "
            "Integration Cloud operations"
        )


__all__: list[str] = ["FlextOracleOicConstantsValues"]
