# SIYA JSON-RPC 2.0 Communication Protocol v1

**Version:** 1.0  
**Date:** 2026-12-12  
**Status:** Draft — For Implementation

---

## 1. Overview

This document specifies the JSON-RPC 2.0 based communication protocol between the SIYA Swift frontend and the SIYA Python backend. The protocol uses newline-delimited JSON (JSONL) over stdin/stdout of a long-running Python subprocess.

### Design Principles

- **JSON-RPC 2.0 Compliant** — Standard request/response with IDs, notifications without IDs
- **Transport Agnostic** — Initially stdin/stdout; can evolve to Unix sockets or WebSocket
- **Async First** — Notifications for progress, approvals, agent events
- **Resilient** — Handles malformed messages, timeouts, process restarts
- **Secure** — No secrets in logs; API keys never transmitted over protocol

---

## 2. Transport

### 2.1 Initial Transport: Stdio JSONL

- Python process launched as child of Swift app
- Communication via `stdin` (Swift → Python) and `stdout` (Python → Swift)
- Each message = one line of valid UTF-8 JSON, terminated by `\n`
- `stderr` reserved for Python diagnostics/logs (never protocol messages)

### 2.2 Message Framing

```
{JSON-RPC Request}\n
{JSON-RPC Response}\n
{JSON-RPC Notification}\n
```

- Maximum message size: **1 MB** (1,048,576 bytes)
- Lines exceeding limit → parse error, connection reset
- Empty lines ignored

### 2.3 Process Lifecycle

1. Swift launches Python with `siya --protocol jsonrpc`
2. Python sends `system.initialized` notification when ready
3. Swift sends `system.initialize` request
4. Normal operation begins
5. Either side may send `system.shutdown` notification
6. Process terminates gracefully

---

## 3. JSON-RPC 2.0 Base Structures

### 3.1 Request

```json
{
  "jsonrpc": "2.0",
  "id": "unique-request-id",
  "method": "method.name",
  "params": { }
}
```

- `id`: String or number (not null). UUID v4 recommended.
- `method`: String, namespaced (e.g., `assistant.ask`)
- `params`: Object (required, may be empty)

### 3.2 Response (Success)

```json
{
  "jsonrpc": "2.0",
  "id": "unique-request-id",
  "result": { }
}
```

### 3.3 Response (Error)

```json
{
  "jsonrpc": "2.0",
  "id": "unique-request-id",
  "error": {
    "code": -32600,
    "message": "Invalid Request",
    "data": { }
  }
}
```

### 3.4 Notification

```json
{
  "jsonrpc": "2.0",
  "method": "event.name",
  "params": { }
}
```

- No `id` field
- Fire-and-forget; no response expected

---

## 4. Error Codes

| Code | Name | Meaning |
|------|------|---------|
| -32700 | Parse Error | Invalid JSON received |
| -32600 | Invalid Request | Not a valid JSON-RPC request |
| -32601 | Method Not Found | Method doesn't exist |
| -32602 | Invalid Params | Parameter validation failed |
| -32603 | Internal Error | Unexpected server error |
| -32000 | Server Error | Generic application error |
| -32001 | Method Not Ready | Backing service not initialized |
| -32002 | Request Cancelled | Request was cancelled by client |
| -32003 | Timeout | Request timed out |
| -32004 | Resource Exhausted | Memory/CPU limits exceeded |
| -32010 | Auth Required | Operation needs authentication |
| -32011 | Permission Denied | Operation denied by policy |
| -32020 | Agent Not Found | Agent task doesn't exist |
| -32021 | Agent Busy | Agent already processing |
| -32030 | Provider Unavailable | No healthy provider for model |
| -32040 | Memory Error | Memory system failure |

---

## 5. Protocol Version Handshake

### 5.1 `system.initialize` (Request)

**Direction:** Swift → Python  
**Purpose:** Initialize protocol, negotiate version, get capabilities

**Parameters:**
```json
{
  "protocol_version": "1.0",
  "client_info": {
    "name": "Siya",
    "version": "1.0.0",
    "platform": "macOS 26.0"
  },
  "capabilities": {
    "streaming": true,
    "notifications": true,
    "cancellation": true
  }
}
```

**Response (Success):**
```json
{
  "protocol_version": "1.0",
  "server_info": {
    "name": "siya-core",
    "version": "1.0.0"
  },
  "capabilities": {
    "streaming": true,
    "notifications": true,
    "cancellation": true,
    "max_message_size": 1048576
  },
  "services": {
    "assistant": true,
    "agents": true,
    "memory": true,
    "providers": true
  }
}
```

### 5.2 `system.initialized` (Notification)

**Direction:** Python → Swift (sent automatically on startup)  
**Purpose:** Signal readiness without waiting for request

**Params:**
```json
{
  "protocol_version": "1.0",
  "services_ready": ["assistant", "memory"],
  "services_pending": ["agents", "providers"]
}
```

### 5.3 `system.get_status` (Request)

**Direction:** Swift → Python  
**Purpose:** Query current system state

**Parameters:** `{}`

**Response:**
```json
{
  "status": "ready",
  "uptime_seconds": 123.45,
  "active_requests": 0,
  "active_agents": 2,
  "memory_usage_mb": 450,
  "providers": {
    "healthy": ["anthropic", "local-ollama"],
    "unhealthy": ["nvidia-nim"]
  }
}
```

### 5.4 `system.shutdown` (Notification)

**Direction:** Both ways  
**Purpose:** Graceful shutdown request

**Params:**
```json
{
  "reason": "user_quit" | "update" | "error",
  "graceful": true
}
```

---

## 6. Assistant Methods

### 6.1 `assistant.ask` (Request)

**Direction:** Swift → Python  
**Purpose:** Send a user request for AI processing

**Parameters:**
```json
{
  "task": "What's on my screen?",
  "request_id": "req-uuid-v4",
  "context": {
    "front_app": "Safari",
    "front_window": "GitHub - tr285/atticus-mac",
    "screens": [
      {"name": "Built-in Retina Display", "width": 1470, "height": 956, "builtin": true, "x": 0, "y": 0}
    ],
    "selected_text": "",
    "images": []
  },
  "options": {
    "model": "sonnet",
    "routing": "balanced",
    "stream": true,
    "max_tokens": 4096,
    "temperature": 0.7
  }
}
```

**Response (Success):**
```json
{
  "request_id": "req-uuid-v4",
  "status": "accepted",
  "stream": true
}
```

**Events (Notifications):**
- `assistant.response` — Streaming text chunks
- `assistant.error` — Error during processing
- `assistant.done` — Final result

#### `assistant.response` (Notification)
```json
{
  "request_id": "req-uuid-v4",
  "type": "text" | "tool_start" | "tool_end" | "thinking",
  "content": "Partial response text...",
  "tool": {"name": "Bash", "input": {"command": "ls"}},
  "is_final": false
}
```

#### `assistant.done` (Notification)
```json
{
  "request_id": "req-uuid-v4",
  "success": true,
  "reply": "Full response text",
  "model": "sonnet",
  "provider": "anthropic",
  "usage": {"input": 150, "output": 800},
  "cost_usd": 0.0012,
  "duration_ms": 3450
}
```

#### `assistant.error` (Notification)
```json
{
  "request_id": "req-uuid-v4",
  "error": {
    "code": -32030,
    "message": "No healthy provider for model",
    "data": {"model": "opus", "fallback_tried": ["anthropic", "local-ollama"]}
  }
}
```

### 6.2 `assistant.cancel` (Request)

**Direction:** Swift → Python  
**Purpose:** Cancel an in-flight request

**Parameters:**
```json
{
  "request_id": "req-uuid-v4"
}
```

**Response:**
```json
{
  "cancelled": true,
  "request_id": "req-uuid-v4"
}
```

---

## 7. Agent Methods

### 7.1 `agent.create` (Request)

**Direction:** Swift → Python  
**Purpose:** Create a new background agent task

**Parameters:**
```json
{
  "brief": "Refactor the authentication module",
  "title": "Auth Refactor",
  "context": "Current auth uses JWT...",
  "connectors": ["github", "filesystem"],
  "destination": "code",
  "model": "sonnet",
  "focus": false,
  "folder": "/Users/.../project",
  "files": ["auth.py", "models.py"]
}
```

**Response:**
```json
{
  "task_id": "task-uuid-v4",
  "status": "offered"
}
```

**Events:** `agent.created` notification

### 7.2 `agent.list` (Request)

**Direction:** Swift → Python  
**Purpose:** List all agent tasks

**Parameters:**
```json
{
  "status": "all" | "running" | "queued" | "done" | "failed" | "offered",
  "limit": 50,
  "offset": 0
}
```

**Response:**
```json
{
  "tasks": [
    {
      "id": "task-uuid",
      "title": "Auth Refactor",
      "brief": "Refactor the authentication module",
      "status": "running",
      "step": "Analyzing auth.py",
      "created": 1702345678.123,
      "started": 1702345680.0,
      "cost": 0.0045,
      "model": "sonnet",
      "progress": 0.3
    }
  ],
  "total": 1
}
```

### 7.3 `agent.get` (Request)

**Direction:** Swift → Python  
**Purpose:** Get detailed task state

**Parameters:**
```json
{
  "task_id": "task-uuid-v4"
}
```

**Response:**
```json
{
  "id": "task-uuid-v4",
  "title": "Auth Refactor",
  "brief": "Refactor the authentication module",
  "context": "Current auth uses JWT...",
  "status": "running",
  "step": "Analyzing auth.py",
  "steps": ["Starting...", "Reading auth.py", "Analyzing auth.py"],
  "timeline": [
    {"tool": "Read", "text": "Reading auth.py", "at": 1702345681.0},
    {"tool": "Grep", "text": "Searching for JWT", "at": 1702345685.0}
  ],
  "created": 1702345678.123,
  "started": 1702345680.0,
  "cost": 0.0045,
  "model": "sonnet",
  "plan": ["Read auth files", "Identify issues", "Propose changes", "Apply fixes", "Run tests"],
  "completed": 1,
  "sources": [],
  "made": [],
  "result": "",
  "question": null
}
```

### 7.4 `agent.cancel` (Request)

**Direction:** Swift → Python  
**Purpose:** Cancel a running or queued agent task

**Parameters:**
```json
{
  "task_id": "task-uuid-v4"
}
```

**Response:**
```json
{
  "cancelled": true,
  "task_id": "task-uuid-v4"
}
```

**Events:** `agent.cancelled` notification

### 7.5 `agent.resume` (Request)

**Direction:** Swift → Python  
**Purpose:** Resume a stopped/failed task with additional input

**Parameters:**
```json
{
  "task_id": "task-uuid-v4",
  "input": "Continue with the test fixes",
  "evidence": "User asked to continue"
}
```

**Response:**
```json
{
  "resumed": true,
  "task_id": "task-uuid-v4",
  "status": "running"
}
```

**Events:** `agent.started` notification

### 7.6 `agent.answer` (Request)

**Direction:** Swift → Python  
**Purpose:** Answer an approval question from an agent

**Parameters:**
```json
{
  "task_id": "task-uuid-v4",
  "question_id": "question-uuid",
  "answer": "Allow",
  "option_index": 0
}
```

**Response:**
```json
{
  "answered": true,
  "task_id": "task-uuid-v4"
}
```

---

## 8. Agent Event Notifications

All agent events include `"task_id"` field.

### 8.1 `agent.created`
```json
{
  "task_id": "task-uuid",
  "title": "Auth Refactor",
  "status": "offered",
  "created": 1702345678.123
}
```

### 8.2 `agent.started`
```json
{
  "task_id": "task-uuid",
  "status": "running",
  "step": "Starting...",
  "started": 1702345680.0
}
```

### 8.3 `agent.progress`
```json
{
  "task_id": "task-uuid",
  "step": "Analyzing auth.py",
  "steps": ["Starting...", "Reading auth.py", "Analyzing auth.py"],
  "tools_used": ["Read", "Grep"],
  "progress": 0.3
}
```

### 8.4 `agent.approval_required`
```json
{
  "task_id": "task-uuid",
  "question_id": "question-uuid",
  "type": "permission" | "connector" | "confirmation",
  "prompt": "Allow Bash command: rm -rf build/",
  "command": "rm -rf build/",
  "options": ["Allow", "Deny", "Always Allow"],
  "details": "This will delete the build directory"
}
```

### 8.5 `agent.completed`
```json
{
  "task_id": "task-uuid",
  "status": "done",
  "summary": "Refactored auth module to use OAuth2",
  "changes": "Modified auth.py, added oauth2.py, updated tests",
  "links": ["file:///Users/.../auth.py"],
  "cost": 0.0123,
  "duration_seconds": 145.2,
  "learned": "oauth-setup"
}
```

### 8.6 `agent.failed`
```json
{
  "task_id": "task-uuid",
  "error": "Test suite failed: 3 tests failing",
  "step": "Running tests",
  "cost": 0.0089,
  "recoverable": true
}
```

### 8.7 `agent.cancelled`
```json
{
  "task_id": "task-uuid",
  "reason": "user_requested"
}
```

---

## 9. Memory Methods

### 9.1 `memory.search` (Request)

**Direction:** Swift → Python  
**Purpose:** Search memory (profile, rules, workflows, semantic)

**Parameters:**
```json
{
  "query": "dark mode preference",
  "types": ["profile", "rules", "workflows", "semantic"],
  "limit": 20
}
```

**Response:**
```json
{
  "results": [
    {
      "type": "profile",
      "category": "preferences",
      "kind": "theme",
      "value": "dark mode",
      "source": "you",
      "score": 1.0
    },
    {
      "type": "rule",
      "content": "Always use dark mode in apps",
      "score": 0.85
    }
  ]
}
```

### 9.2 `memory.add` (Request)

**Direction:** Swift → Python  
**Purpose:** Add a fact, rule, or workflow

**Parameters:**
```json
{
  "type": "profile" | "rule" | "workflow" | "skill",
  "data": {
    "category": "preferences",
    "kind": "theme",
    "value": "dark mode",
    "source": "you"
  }
}
```

**Response:**
```json
{
  "added": true,
  "id": "fact-uuid",
  "message": "saved"
}
```

---

## 10. Provider Methods

### 10.1 `provider.list` (Request)

**Direction:** Swift → Python  
**Purpose:** List all available models across providers

**Parameters:**
```json
{
  "include_local": true,
  "capabilities": ["chat", "tools", "vision"]
}
```

**Response:**
```json
{
  "models": [
    {
      "id": "claude-3-5-sonnet-20241022",
      "name": "Claude 3.5 Sonnet",
      "provider": "anthropic",
      "capabilities": {"chat": true, "tools": true, "vision": true, "streaming": true},
      "context_window": 200000,
      "max_output_tokens": 8192
    },
    {
      "id": "nemotron-3-ultra",
      "name": "Nemotron 3 Ultra",
      "provider": "nvidia-nim",
      "capabilities": {"chat": true, "tools": true, "vision": false, "streaming": true},
      "context_window": 128000,
      "max_output_tokens": 4096
    }
  ]
}
```

### 10.2 `provider.health` (Request)

**Direction:** Swift → Python  
**Purpose:** Check provider health status

**Parameters:**
```json
{
  "provider": "nvidia-nim"
}
```

**Response:**
```json
{
  "provider": "nvidia-nim",
  "healthy": true,
  "latency_ms": 145,
  "model_count": 12,
  "last_check": 1702345678.0,
  "error": null
}
```

### 10.3 `provider.select` (Request)

**Direction:** Swift → Python  
**Purpose:** Set default provider/model for routing

**Parameters:**
```json
{
  "model": "nemotron-3-ultra",
  "routing": "capable",
  "fallback_chain": ["nvidia-nim", "anthropic", "local-ollama"]
}
```

**Response:**
```json
{
  "selected": true,
  "effective_model": "nemotron-3-ultra",
  "effective_provider": "nvidia-nim"
}
```

---

## 11. System Event Notifications

### 11.1 `provider.changed`
```json
{
  "provider": "nvidia-nim",
  "healthy": false,
  "error": "Authentication failed"
}
```

### 11.2 `system.status_changed`
```json
{
  "status": "degraded",
  "reason": "provider_nvidia_nim_unhealthy",
  "message": "NVIDIA NIM unavailable, using fallback"
}
```

---

## 12. Cancellation Protocol

### 12.1 Request Cancellation

1. Swift sends `assistant.cancel` or `agent.cancel` with request/task ID
2. Python marks request as cancelled
3. Python stops processing, terminates subprocess if needed
4. Python sends `assistant.error` or `agent.cancelled` notification
4. Python responds to cancel request with success

### 12.2 Cancellation Token (Future)

For long-running operations, a cancellation token may be passed in params:
```json
{
  "cancellation_token": "token-uuid"
}
```

---

## 13. Timeouts

| Operation | Default Timeout | Configurable |
|-----------|-----------------|--------------|
| `assistant.ask` (non-streaming) | 120s | Yes |
| `assistant.ask` (streaming) | 300s | Yes |
| `agent.create` | 10s | No |
| `agent.cancel` | 5s | No |
| `provider.health` | 10s | No |
| `system.initialize` | 30s | No |
| Request/response matching | 60s | Yes |

---

## 14. Recovery & Resilience

### 14.1 Malformed Message Handling

- Parse error → send error response with `-32700`, continue processing
- Unknown method → send error response with `-32601`, continue
- Invalid params → send error response with `-32602`, continue

### 14.2 Process Restart

1. Swift detects Python process exit (non-zero or unexpected)
2. Swift waits 1s, relaunches Python with same args
3. Swift re-sends `system.initialize`
4. Swift re-registers pending request callbacks
5. In-flight requests return `method_not_ready` or are retried

### 14.3 Message Deduplication

- Request IDs must be unique per session
- Duplicate request ID → error `-32600`
- Swift generates UUID v4 for each request

---

## 15. Security Considerations

1. **No API Keys in Protocol** — Keys stay in Python process env/Keychain
2. **Input Validation** — All params validated against schemas
3. **Path Traversal** — File paths resolved within allowed directories
4. **Command Injection** — Shell commands use argument arrays, never string interpolation
5. **Rate Limiting** — Swift enforces max 10 concurrent requests
6. **Audit Logging** — All requests/responses logged to `log.jsonl` (no sensitive content)

---

## 16. Backward Compatibility

- Protocol version in `system.initialize`/`system.initialized`
- New methods added without breaking existing ones
- Optional params with defaults for new fields
- Deprecated methods marked in response `data.deprecated: true`
- Minimum supported version advertised in capabilities

---

## 17. Implementation Checklist

### Python (`siya/protocol/`)

- [ ] `parser.py` — JSONL parser with size limits
- [ ] `dispatcher.py` — Request routing, method registry
- [ ] `methods/` — Method implementations
- [ ] `events.py` — Event emitter
- [ ] `cancellation.py` — Cancellation registry
- [ ] `server.py` — Main protocol server loop
- [ ] `schemas.py` — Parameter/response validation (dataclasses + validation)
- [ ] `__main__.py` — Entry point `siya --protocol jsonrpc`

### Swift

- [ ] `JSONRPCClient.swift` — Connection, request/response matching
- [ ] `JSONRPCTransport.swift` — Stdio transport
- [ ] `ProtocolMethods.swift` — Typed method wrappers
- [ ] `EventHandler.swift` — Notification routing to UI

---

## 18. Example Session

```
# Swift launches Python
> {"jsonrpc":"2.0","id":"1","method":"system.initialize","params":{"protocol_version":"1.0","client_info":{"name":"Siya","version":"1.0"}}}
< {"jsonrpc":"2.0","id":"1","result":{"protocol_version":"1.0","server_info":{"name":"siya-core"},"capabilities":{"streaming":true},"services":{"assistant":true}}}

< {"jsonrpc":"2.0","method":"system.initialized","params":{"protocol_version":"1.0","services_ready":["assistant"]}}

> {"jsonrpc":"2.0","id":"2","method":"assistant.ask","params":{"task":"2+2","request_id":"req-1","options":{"stream":true}}}
< {"jsonrpc":"2.0","id":"2","result":{"request_id":"req-1","status":"accepted","stream":true}}

< {"jsonrpc":"2.0","method":"assistant.response","params":{"request_id":"req-1","type":"text","content":"2 + 2 = 4","is_final":true}}

< {"jsonrpc":"2.0","method":"assistant.done","params":{"request_id":"req-1","success":true,"reply":"2 + 2 = 4","model":"haiku","usage":{"input":10,"output":5},"cost_usd":0.00001}}
```

---

*End of Specification v1.0*