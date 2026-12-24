# AGENTS.md — flext-oracle-oic

Law: `~/.agents/rules/law.md`. Workspace contract: the branch-matched
[FLEXT root](https://github.com/flext-sh/flext/blob/0.12.0-dev/AGENTS.md)
(`../AGENTS.md` inside the workspace). This file holds only this package's facts.

**Package:** `flext_oracle_oic` · deps: `flext-api`, `flext-auth`, `flext-cli`,
`flext-core`

## Overview

Oracle Integration Cloud (OIC) extension library — integration CRUD, orchestration,
monitoring. Base for `flext-tap-oracle-oic` and `flext-target-oracle-oic`.

## Structure

```text
src/flext_oracle_oic/
├── api.py                # FlextOracleOicApi facade (async context manager)
├── ext_client.py         # FlextOracleOicClient
├── service.py main.py __main__.py
├── services/             # integration CRUD, lifecycle, orchestration,
│                         # monitoring, authentication mixins
├── constants.py typings.py protocols.py models.py utilities.py   # AUTO-GENERATED facets
└── _utilities/
```

## Code Map

| Symbol                          | Kind  | Location                       | Role                                                                |
| ------------------------------- | ----- | ------------------------------ | ------------------------------------------------------------------- |
| `FlextOracleOicApi`             | class | `api.py`                       | facade: integration CRUD, orchestration, health/metrics, auth/token |
| `FlextOracleOicClient`          | class | `ext_client.py`                | OIC REST client                                                     |
| `FlextOracleOicService`         | class | `service.py`                   | service layer                                                       |
| `FlextOracleOicIntegrationCrud` | class | `services/integration_crud.py` | CRUD mixin                                                          |

## Conventions (specific to this package)

- `FlextOracleOicApi` is an **async context manager** and depends on `flext-auth` for
  authentication/token handling.
- Config/settings canonical pattern: ADR-005 (SSOT) and ADR-024 (DI config contract).
- Codemod governance (ast-grep + make mod): ADR-014.

## Anti-Patterns / Gotchas

- Authentication lifecycle is separate from the service mixins — go through the facade's
  auth/token operations.

## Commands

Run from the workspace root (selector-free; the root dispatcher routes to every
member — `PROJECT=` is not a root Make variable):

```bash
make check
make tests
```
