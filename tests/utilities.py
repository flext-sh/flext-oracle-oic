"""Test utilities for flext-oracle-oic.

Provides TestsFlextOracleOicUtilities, combining TestsFlextUtilities with
FlextOracleOicUtilities for test-specific utility definitions.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import json
from collections.abc import Generator, Mapping, MutableSequence, Sequence
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs

from flext_tests import FlextTestsUtilities

from tests import FlextOracleOicUtilities, c, t


class TestsFlextOracleOicUtilities(FlextTestsUtilities, FlextOracleOicUtilities):
    """Test utilities combining TestsFlextUtilities with flext-oracle-oic utilities."""

    class Tests(FlextTestsUtilities.Tests):
        """Internal tests declarations."""

        @staticmethod
        def accept_oauth_form(
            request: BaseHTTPRequestHandler,
            body: bytes,
            expected_basic: str,
            expected_form: Mapping[str, Sequence[str]],
        ) -> bool:
            """Validate an OAuth request and send its HTTP rejection when invalid.

            Args:
                request: Request received by the local OAuth peer.
                body: Exact body bytes received on the connection.
                expected_basic: Independently computed Basic authorization.
                expected_form: OAuth form values accepted by the peer.

            Returns:
                Whether credentials and form match the declared OAuth contract.

            """
            if request.headers.get("Authorization") != expected_basic:
                request.send_error(401, "Invalid client authorization")
                return False
            try:
                form = parse_qs(body.decode(), strict_parsing=True)
            except ValueError:
                request.send_error(400, "Invalid OAuth form")
                return False
            if (
                request.headers.get("Content-Type")
                != "application/x-www-form-urlencoded"
                or form != expected_form
            ):
                request.send_error(400, "Invalid OAuth form")
                return False
            return True

        @staticmethod
        @contextmanager
        def oic_http_server(
            expected_basic: str,
            expected_form: Mapping[str, Sequence[str]],
            expected_data: t.JsonMapping,
            status_codes: tuple[int, int],
            seen: MutableSequence[tuple[str, str, str | None, str | None, bytes]],
        ) -> Generator[str]:
            """Serve the OAuth and resource peer for the public OIC client.

            Args:
                expected_basic: Basic authorization independently computed by the test.
                expected_form: OAuth form values accepted by the peer.
                expected_data: JSON object accepted and returned for the resource.
                status_codes: Token and resource response status codes.
                seen: Requests observed on the local HTTP connection.

            Yields:
                The loopback base URL of the listening OIC peer.

            """
            token_status, resource_status = status_codes
            access_value = c.Tests.GENERIC_SECRET
            access_payload = json.dumps({
                "access_token": access_value,
                "token_type": "Bearer",
            }).encode()
            response_payload = json.dumps(expected_data).encode()

            class Handler(BaseHTTPRequestHandler):
                """Validate OAuth forms and observe authenticated resource requests."""

                def record_request(self) -> bytes:
                    """Read and retain the request bytes actually received.

                    Returns:
                        Exact body bytes read from the request.

                    """
                    body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                    seen.append((
                        self.command,
                        self.path,
                        self.headers.get("Authorization"),
                        self.headers.get("Content-Type"),
                        body,
                    ))
                    return body

                def send_payload(self, status: int, payload: bytes) -> None:
                    """Write a response through the local HTTP connection.

                    Args:
                        status: HTTP response status.
                        payload: JSON bytes returned to the client.

                    """
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)

                def respond_resource(self, body: bytes) -> None:
                    """Require Bearer authentication and preserve JSON value types.

                    Args:
                        body: Exact request bytes received by the peer.

                    """
                    if self.headers.get("Authorization") != f"Bearer {access_value}":
                        self.send_error(401, "Invalid resource authorization")
                        return
                    if self.command == "POST" and (
                        self.headers.get("Content-Type") != "application/json"
                        or u.json_mapping_adapter().validate_json(body) != expected_data
                    ):
                        self.send_error(400, "Invalid resource JSON")
                        return
                    payload = (
                        response_payload
                        if resource_status == c.OracleOic.API.HTTP_STATUS_OK
                        else b'{"error":"forbidden"}'
                    )
                    self.send_payload(resource_status, payload)

                def do_POST(self) -> None:
                    """Validate the token form or receive a resource JSON request."""
                    body = self.record_request()
                    if self.path != "/oauth/token":
                        self.respond_resource(body)
                        return
                    if not u.Tests.accept_oauth_form(
                        self, body, expected_basic, expected_form
                    ):
                        return
                    payload = (
                        access_payload
                        if token_status == c.OracleOic.API.HTTP_STATUS_OK
                        else b'{"error":"invalid_client"}'
                    )
                    self.send_payload(token_status, payload)

                def do_GET(self) -> None:
                    """Receive a resource request through the real connection."""
                    self.respond_resource(self.record_request())

            host = "127.0.0.1"
            with ThreadingHTTPServer((host, 0), Handler) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    yield f"http://{host}:{server.server_port}"
                finally:
                    server.shutdown()
                    thread.join()


u = TestsFlextOracleOicUtilities
__all__: list[str] = ["TestsFlextOracleOicUtilities", "u"]
