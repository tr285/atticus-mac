"""SIYA JSON-RPC 2.0 Protocol - JSONL Parser with size limits."""

import json
from typing import Optional, Iterator
from io import StringIO

from .messages import JSONRPCMessage, parse_message, validate_request, JSONRPCError, ErrorCode, JSONRPCResponse


class ParseError(Exception):
    """Raised when a message cannot be parsed."""
    def __init__(self, error: JSONRPCError, raw_line: str = ""):
        self.error = error
        self.raw_line = raw_line
        super().__init__(error.message)


class JSONLParser:
    """
    Parses newline-delimited JSON (JSONL) messages.
    Enforces maximum message size and handles partial reads.
    """

    MAX_MESSAGE_SIZE = 1048576  # 1 MB
    MAX_BUFFER_SIZE = 10 * 1024 * 1024  # 10 MB total buffer

    def __init__(self):
        self._buffer = StringIO()
        self._buffer_size = 0

    def feed(self, data: str) -> Iterator[JSONRPCMessage]:
        """Feed data into parser, yield complete messages."""
        self._buffer.write(data)
        self._buffer_size += len(data)

        if self._buffer_size > self.MAX_BUFFER_SIZE:
            raise ParseError(
                JSONRPCError.from_code(ErrorCode.RESOURCE_EXHAUSTED, "Buffer exceeded maximum size"),
                ""
            )

        self._buffer.seek(0)
        content = self._buffer.getvalue()

        lines = content.split('\n')
        # Keep last partial line in buffer
        for line in lines[:-1]:
            if len(line) > self.MAX_MESSAGE_SIZE:
                yield JSONRPCMessage(raw={
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": JSONRPCError.from_code(ErrorCode.RESOURCE_EXHAUSTED, "Message exceeds maximum size").to_dict()
                })
                continue

            msg = parse_message(line)
            if msg is None:
                yield JSONRPCMessage(raw={
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": JSONRPCError.from_code(ErrorCode.PARSE_ERROR, "Invalid JSON").to_dict()
                })
                continue

            # Validate requests
            if msg.is_request:
                error = validate_request(msg)
                if error:
                    yield JSONRPCMessage(raw={
                        "jsonrpc": "2.0",
                        "id": msg.request_id,
                        "error": error.to_dict()
                    })
                    continue

            yield msg

        # Keep last line (may be incomplete)
        last_line = lines[-1]
        self._buffer = StringIO()
        self._buffer.write(last_line)
        self._buffer_size = len(last_line)

    def flush(self) -> Iterator[JSONRPCMessage]:
        """Flush remaining buffer as a message."""
        self._buffer.seek(0)
        remaining = self._buffer.getvalue()
        if remaining.strip():
            yield from self.feed(remaining + '\n')
        self._buffer = StringIO()
        self._buffer_size = 0