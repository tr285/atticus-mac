"""SIYA JSON-RPC 2.0 Protocol - Message definitions and validation."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from enum import Enum
import uuid
import json


class JSONRPCVersion(str, Enum):
    V2 = "2.0"


class ErrorCode(int, Enum):
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603
    SERVER_ERROR = -32000
    METHOD_NOT_READY = -32001
    REQUEST_CANCELLED = -32002
    TIMEOUT = -32003
    RESOURCE_EXHAUSTED = -32004
    AUTH_REQUIRED = -32010
    PERMISSION_DENIED = -32011
    AGENT_NOT_FOUND = -32020
    AGENT_BUSY = -32021
    PROVIDER_UNAVAILABLE = -32030
    MEMORY_ERROR = -32040


@dataclass
class JSONRPCError:
    code: int
    message: str
    data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {"code": self.code, "message": self.message}
        if self.data is not None:
            result["data"] = self.data
        return result

    @classmethod
    def from_code(cls, code: ErrorCode, message: str = None, data: Dict = None) -> "JSONRPCError":
        default_messages = {
            ErrorCode.PARSE_ERROR: "Parse error",
            ErrorCode.INVALID_REQUEST: "Invalid request",
            ErrorCode.METHOD_NOT_FOUND: "Method not found",
            ErrorCode.INVALID_PARAMS: "Invalid parameters",
            ErrorCode.INTERNAL_ERROR: "Internal error",
            ErrorCode.METHOD_NOT_READY: "Method not ready",
            ErrorCode.REQUEST_CANCELLED: "Request cancelled",
            ErrorCode.TIMEOUT: "Request timeout",
            ErrorCode.RESOURCE_EXHAUSTED: "Resource exhausted",
            ErrorCode.AUTH_REQUIRED: "Authentication required",
            ErrorCode.PERMISSION_DENIED: "Permission denied",
            ErrorCode.AGENT_NOT_FOUND: "Agent not found",
            ErrorCode.AGENT_BUSY: "Agent busy",
            ErrorCode.PROVIDER_UNAVAILABLE: "Provider unavailable",
            ErrorCode.MEMORY_ERROR: "Memory error",
        }
        return cls(code=code.value, message=message or default_messages.get(code, "Server error"), data=data)


@dataclass
class JSONRPCRequest:
    jsonrpc: str = "2.0"
    id: Union[str, int, None] = None
    method: str = ""
    params: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        result = {"jsonrpc": self.jsonrpc, "method": self.method, "params": self.params}
        if self.id is not None:
            result["id"] = self.id
        return result

    @classmethod
    def create(cls, method: str, params: Dict = None, request_id: Union[str, int] = None) -> "JSONRPCRequest":
        if request_id is None:
            request_id = str(uuid.uuid4())
        return cls(id=request_id, method=method, params=params or {})

    @classmethod
    def notification(cls, method: str, params: Dict = None) -> "JSONRPCRequest":
        return cls(method=method, params=params or {})


@dataclass
class JSONRPCResponse:
    jsonrpc: str = "2.0"
    id: Union[str, int, None] = None
    result: Any = None
    error: Optional[JSONRPCError] = None

    def to_dict(self) -> Dict[str, Any]:
        result = {"jsonrpc": self.jsonrpc}
        if self.id is not None:
            result["id"] = self.id
        if self.error is not None:
            result["error"] = self.error.to_dict()
        else:
            result["result"] = self.result
        return result

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def success(cls, request_id: Union[str, int], result: Any) -> "JSONRPCResponse":
        return cls(id=request_id, result=result)

    @classmethod
    def error_response(cls, request_id: Union[str, int], error: JSONRPCError) -> "JSONRPCResponse":
        return cls(id=request_id, error=error)


@dataclass
class JSONRPCMessage:
    """Union type for request/response/notification."""
    raw: Dict[str, Any]

    @property
    def is_request(self) -> bool:
        return "method" in self.raw and "id" in self.raw

    @property
    def is_notification(self) -> bool:
        return "method" in self.raw and "id" not in self.raw

    @property
    def is_response(self) -> bool:
        return "id" in self.raw and "method" not in self.raw

    @property
    def request_id(self) -> Union[str, int, None]:
        return self.raw.get("id")

    @property
    def method(self) -> Optional[str]:
        return self.raw.get("method")

    @property
    def params(self) -> Dict[str, Any]:
        return self.raw.get("params", {})

    @property
    def result(self) -> Any:
        return self.raw.get("result")

    @property
    def error(self) -> Optional[Dict[str, Any]]:
        return self.raw.get("error")


def parse_message(line: str) -> Optional[JSONRPCMessage]:
    """Parse a JSONL line into a message."""
    line = line.strip()
    if not line:
        return None
    try:
        data = json.loads(line)
        if not isinstance(data, dict):
            return None
        return JSONRPCMessage(raw=data)
    except json.JSONDecodeError:
        return None


def validate_request(message: JSONRPCMessage) -> Optional[JSONRPCError]:
    """Validate a request message."""
    if message.raw.get("jsonrpc") != "2.0":
        return JSONRPCError.from_code(ErrorCode.INVALID_REQUEST, "jsonrpc must be '2.0'")
    if not message.method or not isinstance(message.method, str):
        return JSONRPCError.from_code(ErrorCode.INVALID_REQUEST, "method is required and must be a string")
    if "params" in message.raw and not isinstance(message.raw["params"], dict):
        return JSONRPCError.from_code(ErrorCode.INVALID_PARAMS, "params must be an object")
    return None