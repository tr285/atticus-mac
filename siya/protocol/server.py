"""SIYA JSON-RPC 2.0 Protocol - Main Server Loop."""

import sys
import threading
import json
import signal
import os
from typing import Optional, Dict, Any, Callable, TextIO
from dataclasses import dataclass, field

from .messages import (
    JSONRPCRequest, JSONRPCResponse, JSONRPCMessage,
    JSONRPCError, ErrorCode, JSONRPCVersion, parse_message
)
from .parser import JSONLParser, ParseError
from .dispatcher import RequestDispatcher, MethodRegistry, CancellationRegistry
from .events import ProtocolEventEmitter


@dataclass
class ServiceStatus:
    """Status of a backend service."""
    name: str
    ready: bool = False
    error: Optional[str] = None


class ProtocolServer:
    """
    JSON-RPC 2.0 protocol server.
    Reads from stdin, writes to stdout, logs to stderr.
    """

    def __init__(
        self,
        stdin: TextIO = None,
        stdout: TextIO = None,
        stderr: TextIO = None,
        service_initializer: Callable[[], Dict[str, ServiceStatus]] = None
    ):
        self.stdin = stdin or sys.stdin
        self.stdout = stdout or sys.stdout
        self.stderr = stderr or sys.stderr

        # Core components
        self.registry = MethodRegistry()
        self.cancellation = CancellationRegistry()
        self.dispatcher = RequestDispatcher(self.registry, self.cancellation)
        self.events = ProtocolEventEmitter()
        self.parser = JSONLParser()

        # Service management
        self.service_initializer = service_initializer
        self.services: Dict[str, ServiceStatus] = {}
        self._initialized = False

        # Runtime state
        self._running = False
        self._read_thread: Optional[threading.Thread] = None
        self._shutdown_event = threading.Event()

        # Register built-in methods
        self._register_builtin_methods()

        # Setup signal handlers
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)

    def _register_builtin_methods(self):
        """Register built-in system methods."""

        def system_initialize(params: Dict) -> Dict:
            protocol_version = params.get("protocol_version", "1.0")
            if protocol_version != "1.0":
                raise JSONRPCError.from_code(ErrorCode.INVALID_PARAMS, f"Unsupported protocol version: {protocol_version}")

            self._initialized = True
            return {
                "protocol_version": "1.0",
                "server_info": {"name": "siya-core", "version": "1.0.0"},
                "capabilities": {
                    "streaming": True,
                    "notifications": True,
                    "cancellation": True,
                    "max_message_size": 1048576
                },
                "services": {name: svc.ready for name, svc in self.services.items()}
            }

        def system_get_status(params: Dict) -> Dict:
            return {
                "status": "ready" if self._initialized else "initializing",
                "services": {name: {"ready": svc.ready, "error": svc.error} for name, svc in self.services.items()},
                "active_requests": 0,  # Could track this
            }

        def system_list_methods(params: Dict) -> Dict:
            return {"methods": self.registry.list_methods()}

        def system_shutdown(params: Dict) -> Dict:
            reason = params.get("reason", "unknown")
            self._shutdown_event.set()
            return {"shutdown": True, "reason": reason}

        def assistant_cancel(params: Dict) -> Dict:
            request_id = params.get("request_id")
            if request_id:
                self.cancellation.cancel(request_id)
            return {"cancelled": True, "request_id": request_id}

        def agent_cancel(params: Dict) -> Dict:
            task_id = params.get("task_id")
            # Handled by agent service
            return {"cancelled": True, "task_id": task_id}

        # Register all built-in methods
        self.registry.register("system.initialize", system_initialize, description="Initialize protocol")
        self.registry.register("system.get_status", system_get_status, description="Get system status")
        self.registry.register("system.list_methods", system_list_methods, description="List available methods")
        self.registry.register("system.shutdown", system_shutdown, description="Shutdown server")
        self.registry.register("assistant.cancel", assistant_cancel, description="Cancel assistant request")
        self.registry.register("agent.cancel", agent_cancel, description="Cancel agent task")

    def _signal_handler(self, signum, frame):
        self._shutdown_event.set()

    def initialize_services(self):
        """Initialize backend services."""
        if self.service_initializer:
            self.services = self.service_initializer()
        else:
            # Default: no services ready
            self.services = {
                "assistant": ServiceStatus("assistant", ready=False, error="Not implemented"),
                "agents": ServiceStatus("agents", ready=False, error="Not implemented"),
                "memory": ServiceStatus("memory", ready=False, error="Not implemented"),
                "providers": ServiceStatus("providers", ready=False, error="Not implemented"),
            }

    def write_response(self, response: JSONRPCResponse):
        """Write a response to stdout."""
        line = response.to_json() + "\n"
        self.stdout.write(line)
        self.stdout.flush()

    def write_notification(self, method: str, params: Dict):
        """Write a notification to stdout."""
        msg = JSONRPCRequest.notification(method, params)
        line = json.dumps(msg.to_dict(), ensure_ascii=False) + "\n"
        self.stdout.write(line)
        self.stdout.flush()

    def log(self, message: str, level: str = "INFO"):
        """Log to stderr (never stdout)."""
        self.stderr.write(f"[{level}] {message}\n")
        self.stderr.flush()

    def handle_message(self, message: JSONRPCMessage):
        """Process a single message."""
        if message.is_request:
            request = JSONRPCRequest(
                id=message.request_id,
                method=message.method,
                params=message.params
            )
            response = self.dispatcher.dispatch(request)
            self.write_response(response)

        elif message.is_notification:
            self.dispatcher.dispatch_notification(message)

        elif message.is_response:
            # Responses to our requests (if we ever make any)
            pass

    def run(self):
        """Main server loop."""
        self.log("Starting SIYA JSON-RPC server")
        self.initialize_services()

        # Send initialized notification
        self.events.start_async_delivery()
        self.write_notification("system.initialized", {
            "protocol_version": "1.0",
            "services_ready": [name for name, svc in self.services.items() if svc.ready],
            "services_pending": [name for name, svc in self.services.items() if not svc.ready]
        })

        self._running = True

        try:
            for line in self.stdin:
                if self._shutdown_event.is_set():
                    break

                line = line.rstrip('\n')
                if not line:
                    continue

                try:
                    for message in self.parser.feed(line + '\n'):
                        self.handle_message(message)
                except ParseError as e:
                    self.log(f"Parse error: {e.error.message}", "ERROR")
                    # Send error response if it was a request
                    if e.error.code == ErrorCode.PARSE_ERROR.value:
                        # Can't respond to parse errors without request ID
                        pass

                # Check for async events to emit
                # (Events are emitted via separate mechanism)

        except KeyboardInterrupt:
            pass
        except Exception as e:
            self.log(f"Server error: {e}", "ERROR")
        finally:
            self.shutdown()

    def shutdown(self):
        """Graceful shutdown."""
        self.log("Shutting down SIYA JSON-RPC server")
        self._running = False
        self.events.stop_async_delivery()
        self.dispatcher.shutdown()
        self._shutdown_event.set()


def create_server(
    service_initializer: Callable[[], Dict[str, ServiceStatus]] = None,
    stdin: TextIO = None,
    stdout: TextIO = None,
    stderr: TextIO = None
) -> ProtocolServer:
    """Factory function to create a protocol server."""
    return ProtocolServer(
        stdin=stdin,
        stdout=stdout,
        stderr=stderr,
        service_initializer=service_initializer
    )