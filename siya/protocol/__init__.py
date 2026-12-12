"""SIYA JSON-RPC 2.0 Protocol Package."""

from .messages import (
    JSONRPCRequest,
    JSONRPCResponse,
    JSONRPCMessage,
    JSONRPCError,
    ErrorCode,
    parse_message,
    validate_request,
)

from .parser import JSONLParser, ParseError
from .dispatcher import RequestDispatcher, MethodRegistry, CancellationRegistry
from .events import EventEmitter, ProtocolEventEmitter
from .server import ProtocolServer, ServiceStatus, create_server
from .services import create_service_initializer, register_all_methods

__all__ = [
    # Messages
    "JSONRPCRequest",
    "JSONRPCResponse",
    "JSONRPCMessage",
    "JSONRPCError",
    "ErrorCode",
    "parse_message",
    "validate_request",
    # Parser
    "JSONLParser",
    "ParseError",
    # Dispatcher
    "RequestDispatcher",
    "MethodRegistry",
    "CancellationRegistry",
    # Events
    "EventEmitter",
    "ProtocolEventEmitter",
    # Server
    "ProtocolServer",
    "ServiceStatus",
    "create_server",
    # Services
    "create_service_initializer",
    "register_all_methods",
]

__version__ = "1.0.0"