"""SIYA JSON-RPC 2.0 Protocol - Event Emitter for Notifications."""

import threading
from typing import Dict, List, Callable, Any, Optional
from dataclasses import dataclass, field
from queue import Queue, Empty
import time


EventCallback = Callable[[Dict[str, Any]], None]


@dataclass
class EventSubscription:
    event_name: str
    callback: EventCallback
    filter_fn: Optional[Callable[[Dict], bool]] = None
    once: bool = False


class EventEmitter:
    """Thread-safe event emitter for JSON-RPC notifications."""

    def __init__(self, max_queue_size: int = 1000):
        self._subscriptions: Dict[str, List[EventSubscription]] = {}
        self._lock = threading.RLock()
        self._event_queue: Queue = Queue(maxsize=max_queue_size)
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None

    def on(self, event_name: str, callback: EventCallback, *, filter_fn: Callable[[Dict], bool] = None) -> Callable[[], None]:
        """Subscribe to an event. Returns unsubscribe function."""
        sub = EventSubscription(event_name=event_name, callback=callback, filter_fn=filter_fn)
        with self._lock:
            if event_name not in self._subscriptions:
                self._subscriptions[event_name] = []
            self._subscriptions[event_name].append(sub)

        def unsubscribe():
            with self._lock:
                if event_name in self._subscriptions:
                    self._subscriptions[event_name] = [s for s in self._subscriptions[event_name] if s.callback != callback]
        return unsubscribe

    def once(self, event_name: str, callback: EventCallback, *, filter_fn: Callable[[Dict], bool] = None) -> Callable[[], None]:
        """Subscribe to an event once."""
        sub = EventSubscription(event_name=event_name, callback=callback, filter_fn=filter_fn, once=True)
        with self._lock:
            if event_name not in self._subscriptions:
                self._subscriptions[event_name] = []
            self._subscriptions[event_name].append(sub)
        return lambda: None  # Auto-unsubscribes after first fire

    def off(self, event_name: str, callback: EventCallback) -> bool:
        """Unsubscribe from an event."""
        with self._lock:
            if event_name in self._subscriptions:
                before = len(self._subscriptions[event_name])
                self._subscriptions[event_name] = [s for s in self._subscriptions[event_name] if s.callback != callback]
                return len(self._subscriptions[event_name]) < before
        return False

    def emit(self, event_name: str, params: Dict[str, Any]) -> int:
        """Emit an event to all subscribers. Returns number of callbacks called."""
        subscriptions = []
        with self._lock:
            subscriptions = list(self._subscriptions.get(event_name, []))

        if not subscriptions:
            return 0

        called = 0
        to_remove = []
        for sub in subscriptions:
            try:
                if sub.filter_fn is None or sub.filter_fn(params):
                    sub.callback(params)
                    called += 1
                    if sub.once:
                        to_remove.append(sub)
            except Exception:
                pass  # Don't let one bad callback break others

        if to_remove:
            with self._lock:
                if event_name in self._subscriptions:
                    self._subscriptions[event_name] = [s for s in self._subscriptions[event_name] if s not in to_remove]

        return called

    def emit_async(self, event_name: str, params: Dict[str, Any]) -> None:
        """Queue event for async delivery."""
        try:
            self._event_queue.put_nowait((event_name, params, time.time()))
        except:
            pass  # Queue full, drop event

    def start_async_delivery(self):
        """Start background thread for async event delivery."""
        if self._running:
            return
        self._running = True
        self._worker_thread = threading.Thread(target=self._delivery_loop, daemon=True, name="jsonrpc-events")
        self._worker_thread.start()

    def stop_async_delivery(self):
        """Stop background delivery thread."""
        self._running = False
        if self._worker_thread:
            self._worker_thread.join(timeout=1.0)

    def _delivery_loop(self):
        while self._running:
            try:
                event_name, params, _ = self._event_queue.get(timeout=0.1)
                self.emit(event_name, params)
            except Empty:
                continue
            except Exception:
                pass

    def get_subscriber_count(self, event_name: str) -> int:
        with self._lock:
            return len(self._subscriptions.get(event_name, []))


class ProtocolEventEmitter(EventEmitter):
    """Extended emitter with protocol-specific events."""

    # Standard event names
    SYSTEM_INITIALIZED = "system.initialized"
    SYSTEM_STATUS_CHANGED = "system.status_changed"
    ASSISTANT_RESPONSE = "assistant.response"
    ASSISTANT_DONE = "assistant.done"
    ASSISTANT_ERROR = "assistant.error"
    AGENT_CREATED = "agent.created"
    AGENT_STARTED = "agent.started"
    AGENT_PROGRESS = "agent.progress"
    AGENT_APPROVAL_REQUIRED = "agent.approval_required"
    AGENT_COMPLETED = "agent.completed"
    AGENT_FAILED = "agent.failed"
    AGENT_CANCELLED = "agent.cancelled"
    PROVIDER_CHANGED = "provider.changed"

    def emit_assistant_response(self, request_id: str, content: str, msg_type: str = "text", is_final: bool = False, tool: Dict = None):
        """Emit assistant response chunk."""
        self.emit_async(self.ASSISTANT_RESPONSE, {
            "request_id": request_id,
            "type": msg_type,
            "content": content,
            "tool": tool,
            "is_final": is_final
        })

    def emit_assistant_done(self, request_id: str, success: bool, reply: str = "", **kwargs):
        """Emit assistant completion."""
        self.emit_async(self.ASSISTANT_DONE, {
            "request_id": request_id,
            "success": success,
            "reply": reply,
            **kwargs
        })

    def emit_assistant_error(self, request_id: str, error: Dict):
        """Emit assistant error."""
        self.emit_async(self.ASSISTANT_ERROR, {
            "request_id": request_id,
            "error": error
        })

    def emit_agent_event(self, event: str, task_id: str, **params):
        """Emit agent event with task_id."""
        self.emit_async(event, {"task_id": task_id, **params})