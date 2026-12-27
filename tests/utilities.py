"""Test utilities for flext-oracle-oic.

Provides TestsFlextOracleOicUtilities, combining TestsFlextUtilities with
FlextOracleOicUtilities for test-specific utility definitions.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Generator, Mapping, MutableSequence, Sequence
from contextlib import contextmanager
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs

from flext_tests import FlextTestsUtilities

from tests import FlextOracleOicUtilities, t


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

        class OicResourceHandler(BaseHTTPRequestHandler):
            """Serve authenticated OIC resources over a loopback connection."""

            basic_header: str
            token_form: Mapping[str, Sequence[str]]
            token_status: int
            token_payload: bytes
            requests_seen: MutableSequence[
                tuple[str, str, str | None, str | None, bytes]
            ]
            bearer: str
            resource_status: int
            payload_data: t.JsonMapping

            def send_payload(
                self,
                status: int,
                payload: bytes,
                content_type: str = "application/json",
            ) -> None:
                """Write a response through the local HTTP connection.

                Args:
                    status: HTTP response status.
                    payload: Exact bytes returned to the client.
                    content_type: Media type of the returned bytes.

                """
                self.send_response(status)
                if status == HTTPStatus.NO_CONTENT:
                    self.end_headers()
                    return
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def respond_resource(self, body: bytes) -> None:
                """Require Bearer authentication and preserve JSON value types.

                Args:
                    body: Exact request bytes received by the peer.

                """
                if self.headers.get("Authorization") != f"Bearer {self.bearer}":
                    self.send_error(401, "Invalid resource authorization")
                    return
                if self.command in {"POST", "PUT"} and (
                    self.headers.get("Content-Type") != "application/json"
                    or u.json_mapping_adapter().validate_json(body) != self.payload_data
                ):
                    self.send_error(400, "Invalid resource JSON")
                    return
                resource_status = self.resource_status
                if resource_status == HTTPStatus.FORBIDDEN:
                    self.send_payload(resource_status, b'{"error":"forbidden"}')
                elif self.path.endswith("/invalid-json"):
                    self.send_payload(resource_status, b"{")
                elif self.path.endswith("/binary"):
                    self.send_payload(
                        resource_status,
                        b"\xff",
                        "application/octet-stream",
                    )
                elif "/scripted" in self.path:
                    reads = sum("/scripted" in entry[1] for entry in self.requests_seen)
                    script = u.json_list_adapter().validate_python(
                        self.payload_data["pages"]
                    )
                    self.send_payload(
                        resource_status, json.dumps(script[reads - 1]).encode()
                    )
                elif self.path.endswith("/disconnect"):
                    self.close_connection = True
                elif self.command in {"POST", "PUT"}:
                    self.send_payload(resource_status, body)
                else:
                    self.send_payload(
                        resource_status,
                        json.dumps(self.payload_data).encode(),
                    )

            def record_request(self) -> bytes:
                """Read and retain the request bytes actually received.

                Returns:
                    Exact body bytes read from the request.

                """
                length = self.headers.get("Content-Length")
                body = self.rfile.read(int(length)) if length is not None else b""
                self.requests_seen.append((
                    self.command,
                    self.path,
                    self.headers.get("Authorization"),
                    self.headers.get("Content-Type"),
                    body,
                ))
                return body

            def do_POST(self) -> None:
                """Validate the token form or receive a resource JSON request."""
                body = self.record_request()
                if self.path != "/oauth/token":
                    self.respond_resource(body)
                    return
                if not u.Tests.accept_oauth_form(
                    self, body, self.basic_header, self.token_form
                ):
                    return
                payload = (
                    self.token_payload
                    if self.token_status == HTTPStatus.OK
                    else b'{"error":"invalid_client"}'
                )
                self.send_payload(self.token_status, payload)

            def do_GET(self) -> None:
                """Receive a resource request through the real connection."""
                self.respond_resource(self.record_request())

            def do_PUT(self) -> None:
                """Receive a resource update on the real connection."""
                self.respond_resource(self.record_request())

            def do_DELETE(self) -> None:
                """Receive a deletion and return its status without content."""
                self.respond_resource(self.record_request())

        @staticmethod
        @contextmanager
        def oic_http_server(
            expected_basic: str,
            expected_form: Mapping[str, Sequence[str]],
            expected_data: t.JsonMapping,
            status_codes: tuple[int, int],
            seen: MutableSequence[tuple[str, str, str | None, str | None, bytes]],
        ) -> Generator[tuple[str, str]]:
            """Serve the OAuth and resource peer for the public OIC client.

            Args:
                expected_basic: Basic authorization independently computed by the test.
                expected_form: OAuth form values accepted by the peer.
                expected_data: JSON object accepted and returned for the resource.
                status_codes: Token and resource response status codes.
                seen: Requests observed on the local HTTP connection.

            Yields:
                The loopback base URL and access token issued by this peer.

            """
            access_value = secrets.token_urlsafe()
            access_payload = json.dumps({
                "access_token": access_value,
                "token_type": "Bearer",
                "expires_in": 3600,
            }).encode()

            class Handler(u.Tests.OicResourceHandler):
                """Validate OAuth forms and observe authenticated resource requests."""

                basic_header = expected_basic
                token_form = expected_form
                token_status = status_codes[0]
                token_payload = access_payload
                requests_seen = seen
                bearer = access_value
                resource_status = status_codes[1]
                payload_data = expected_data

            with u.Tests.peer(Handler) as base_url:
                yield base_url, access_value

        @staticmethod
        @contextmanager
        def peer(handler: type[BaseHTTPRequestHandler]) -> Generator[str]:
            """Serve ``handler`` on a loopback port, without environment proxies.

            Yields:
                The base URL of the peer.

            """
            host = "127.0.0.1"
            with (
                u.Tests.env_vars_context(
                    vars_to_clear=(
                        "HTTP_PROXY",
                        "HTTPS_PROXY",
                        "ALL_PROXY",
                        "http_proxy",
                        "https_proxy",
                        "all_proxy",
                    ),
                ),
                ThreadingHTTPServer((host, 0), handler) as server,
            ):
                # The default poll makes every shutdown wait up to half a second.
                thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
                thread.start()
                try:
                    yield f"http://{host}:{server.server_port}"
                finally:
                    server.shutdown()
                    thread.join()


u = TestsFlextOracleOicUtilities
__all__: list[str] = ["TestsFlextOracleOicUtilities", "u"]
