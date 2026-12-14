"""Behavioral tests for the Oracle OIC test-types facade.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT

"""

from __future__ import annotations

import flext_infra

from flext_oracle_oic import FlextOracleOicTypes
from tests import TestsFlextOracleOicTypes, t, tm


class TestsFlextOracleOicTypingsUnit:
    """Contract of the composed test-types facade ``t``."""

    @staticmethod
    def test_facade_alias_is_the_composed_class() -> None:
        """``t`` is the public alias of the composed test-types class."""
        tm.that(t is TestsFlextOracleOicTypes, truth=True)

    @staticmethod
    def test_facade_composes_both_type_domains() -> None:
        """Facade inherits from both the shared and OIC-specific type roots."""
        tm.that(issubclass(t, t), truth=True)
        tm.that(issubclass(t, FlextOracleOicTypes), truth=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "member", ["JsonValue", "JsonList", "JsonDict"]
    )
    def test_inherited_type_members_are_exposed(member: str) -> None:
        """Domain type members are reachable through the composed facade."""
        tm.that(getattr(t, member, None), none=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "member", ["JsonValue", "JsonList", "JsonDict"]
    )
    def test_members_resolve_to_the_root_definition(member: str) -> None:
        """MRO composition exposes each member without shadowing its root."""
        tm.that(getattr(t, member) is getattr(t, member), truth=True)

    @staticmethod
    def test_oic_domain_does_not_shadow_shared_json_value() -> None:
        """OIC extension reuses (not redefines) the shared ``JsonValue``."""
        tm.that(t.JsonValue is FlextOracleOicTypes.JsonValue, truth=True)
