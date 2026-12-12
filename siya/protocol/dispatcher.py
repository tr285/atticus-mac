"""SIYA JSON-RPC 2.0 Protocol - Request Dispatcher and Method Registry."""

import threading
import uuid
from typing import Dict, Any, Callable, Optional, Awaitable, List
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor

from .messages import (
    JSONRPCRequest, JSONRPCResponse, JSONRPCMessage,
    JSONRPCError, ErrorCode, JSONRPCVersion
)
from .parser import JSONLParser, ParseError


MethodHandler = Callable[[Dict[str, Any]], Any]
AsyncMethodHandler = Callable[[Dict[str, Any]], Awaitable[Any]]


@dataclass
class MethodInfo:
    """Metadata about a registered method."""
    name: str
    handler: MethodHandler
    is_async: bool = False
    params_schema: Optional[Dict] = None
    description: str = ""
    deprecated: bool = False


class MethodRegistry:
    """Registry of JSON-RPC methods."""

    def __init__(self):
        self._methods: Dict[str, MethodInfo] = {}
        self._lock = threading.RLock()

    def register(
        self,
        name: str,
        handler: MethodHandler,
        *,
        is_async: bool = False,
        params_schema: Dict = None,
        description: str = "",
        deprecated: bool = False
    ):
        """Register a method handler."""
        with self._lock:
            if name in self._methods:
                raise ValueError(f"Method already registered: {name}")
            self._methods[name] = MethodInfo(
                name=name,
                handler=handler,
                is_async=is_async,
                params_schema=params_schema,
                description=description,
                deprecated=deprecated
            )

    def unregister(self, name: str) -> bool:
        """Unregister a method."""
        with self._lock:
            if name in self._methods:
                del self._methods[name]
                return True
            return False

    def get(self, name: str) -> Optional[MethodInfo]:
        """Get method info."""
        with self._lock:
            return self._methods.get(name)

    def list_methods(self) -> List[Dict[str, Any]]:
        """List all registered methods."""
        with self._lock:
            return [
                {
                    "name": info.name,
                    "description": info.description,
                    "deprecated": info.deprecated,
                    "async": info.is_async
                }
                for info in self._methods.values()
            ]

    def validate_params(self, name: str, params: Dict) -> Optional[JSONRPCError]:
        """Validate parameters against schema (basic check)."""
        info = self.get(name)
        if not info or not info.params_schema:
            return None
        # Basic required field check
        required = info.params_schema.get("required", [])
        for field in required:
            if field not in params:
                return JSONRPCError.from_code(ErrorCode.INVALID_PARAMS, f"Missing required parameter: {field}")
        return None


class CancellationRegistry:
    """Tracks cancellable operations."""

    def __init__(self):
        self._cancelled: Dict[str, bool] = {}
        self._lock = threading.RLock()

    def cancel(self, request_id: str):
        """Mark a request as cancelled."""
        with self._lock:
            self._cancelled[request_id] = True

    def is_cancelled(self, request_id: str) -> bool:
        """Check if a request is cancelled."""
        with self._lock:
            return self._cancelled.get(request_id, False)

    def clear(self, request_id: str):
        """Clear cancellation status."""
        with self._lock:
            self._cancelled.pop(request_id, None)


class RequestDispatcher:
    """Dispatches JSON-RPC requests to registered handlers."""

    def __init__(self, registry: MethodRegistry, cancellation: CancellationRegistry = None):
        self.registry = registry
        self.cancellation = cancellation or CancellationRegistry()
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="jsonrpc-")
        self._pending: Dict[str, threading.Event] = {}
        self._results: Dict[str, Any] = {}
        self._lock = threading.RLock()

    def dispatch(self, request: JSONRPCRequest) -> JSONRPCResponse:
        """Dispatch a request synchronously."""
        # Check cancellation
        if self.cancellation.is_cancelled(str(request.id)):
            return JSONRPCResponse.error_response(
                request.id,
                JSONRPCError.from_code(ErrorCode.REQUEST_CANCELLED)
            )

        # Find handler
        method_info = self.registry.get(request.method)
        if not method_info:
            return JSONRPCResponse.error_response(
                request.id,
                JSONRPCError.from_code(ErrorCode.METHOD_NOT_FOUND, f"Method not found: {request.method}")
            )

        # Validate params
        error = self.registry.validate_params(request.method, request.params)
        if error:
            return JSONRPCResponse.error_response(request.id, error)

        # Check if method is ready
        if hasattr(method_info.handler, '_service_ready') and not method_info.handler._service_ready:
            return JSONRPCResponse.error_response(
                request.id,
                JSONRPCError.from_code(ErrorCode.METHOD_NOT_READY, f"Service for {request.method} not ready")
            )

        try:
            if method_info.is_async:
                # Run async handler in thread pool
                future = self._executor.submit(self._run_async, method_info.handler, request.params)
                result = future.result(timeout=300)  # 5 min max
            else:
                result = method_info.handler(request.params)

            return JSONRPCResponse.success(request.id, result)

        except Exception as e:
            return JSONRPCResponse.error_response(
                request.id,
                JSONRPCError.from_code(ErrorCode.INTERNAL_ERROR, str(e), {"method": request.method})
            )

    def _run_async(self, handler: AsyncMethodHandler, params: Dict) -> Any:
        """Run async handler in new event loop."""
        import asyncio
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(handler(params))
        finally:
            loop.close()

    def dispatch_notification(self, message: JSONRPCMessage) -> None:
        """Handle a notification (no response expected)."""
        method_info = self.registry.get(message.method)
        if not method_info:
            return  # Silently ignore unknown notifications

        try:
            if method_info.is_async:
                self._executor.submit(self._run_async, method_info.handler, message.params)
            else:
                method_info.handler(message.params)
        except Exception:
            pass  # Notifications don't return errors

    def shutdown(self):
        """Shutdown the dispatcher."""
        self._executor.shutdown(wait=True)