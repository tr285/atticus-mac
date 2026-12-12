# SIYA Master Architecture Document

**Version:** 1.0  
**Date:** 2026-12-12  
**Status:** Phase 6 Foundation Complete  

---

## System Overview

SIYA is an autonomous personal AI assistant for macOS (with cross-platform vision), built by decomposing the Atticus codebase into a modular, maintainable architecture.

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        SIYA APPLICATION                             │
├─────────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌───────────┐  │
│  │   Swift     │  │   Python    │  │   SQLite    │  │  Vector   │  │
│  │   Frontend  │◄─┤  Orchestrator│─►│  (FTS5)     │  │  (Embed.) │  │
│  │  (WebKit)   │  │  (Core)     │  │  + Files    │  │  (Optional)│  │
│  └─────────────┘  └──────┬──────┘  └─────────────┘  └───────────┘  │
│                         │                                          │
│         ┌───────────────┼───────────────┐                          │
│         ▼               ▼               ▼                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │
│  │  Providers  │  │   Agents    │  │   Memory    │                │
│  │  (Registry) │  │  (Runtime)  │  │  (System)   │                │
│  └─────────────┘  └─────────────┘  └─────────────┘                │
│         │               │               │                          │
│         ▼               ▼               ▼                          │
│  ┌─────────────────────────────────────────────┐                  │
│  │           Tool System & Security            │                  │
│  │  (Gate, Validation, Sandbox, Permissions)   │                  │
│  └─────────────────────────────────────────────┘                  │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Module Catalog

### Core Modules (`siya/core/`)
| Module | Responsibility | Key Classes |
|--------|---------------|-------------|
| `orchestrator.py` | Request lifecycle, routing, provider execution | `RequestOrchestrator`, `ModelRouter`, `RequestContext` |

### Provider Modules (`siya/providers/`)
| Module | Responsibility | Key Classes |
|--------|---------------|-------------|
| `__init__.py` | All provider adapters + registry | `ProviderAdapter`, `NVIDIANIMAdapter`, `AnthropicCompatibleAdapter`, `OpenAICompatibleAdapter`, `LocalModelAdapter`, `CodexAdapter`, `ProviderRegistry` |

### Memory Modules (`siya/memory/`)
| Module | Responsibility | Key Classes |
|--------|---------------|-------------|
| `__init__.py` | Profile, rules, workflows, skills, chats | `ProfileMemory`, `RulesMemory`, `WorkflowsMemory`, `SkillsMemory`, `ChatsMemory`, `MemorySystem` |
| `semantic.py` | Hybrid semantic search (FTS5 + vectors) | `SemanticMemory`, `MemoryIndexer` |

### Agent Modules (`siya/agents/`)
| Module | Responsibility | Key Classes |
|--------|---------------|-------------|
| `runtime.py` | Background agent lifecycle | `AgentRuntime`, `AgentTask` |

### Integration Modules (`siya/integrations/`)
| Module | Responsibility | Status |
|--------|---------------|--------|
| `mcp.py` | MCP server framework | 📋 Planned |
| `github.py` | GitHub MCP integration | 📋 Planned |
| `filesystem.py` | Filesystem MCP | 📋 Planned |

### Multimodal Modules (`siya/multimodal/`)
| Module | Responsibility | Status |
|--------|---------------|--------|
| `voice.py` | Streaming voice I/O | 📋 Planned |
| `vision.py` | Image understanding | 📋 Planned |
| `ocr.py` | OCR pipeline | 📋 Planned |
| `documents.py` | Document intelligence | 📋 Planned |

### Automation Modules (`siya/automation/`)
| Module | Responsibility | Status |
|--------|---------------|--------|
| `workflows.py` | Conditional workflow engine | 📋 Planned |
| `triggers.py` | Event-triggered automation | 📋 Planned |
| `notifications.py` | Notification system | 📋 Planned |
| `monitoring.py` | Project monitoring | 📋 Planned |

### Security Modules (`siya/security/`)
| Module | Responsibility | Status |
|--------|---------------|--------|
| `permissions.py` | Permission model | 📋 Planned |
| `sandbox.py` | Filesystem sandbox | 📋 Planned |
| `audit.py` | Audit logging | 📋 Planned |

---

## Data Flow

### Request Lifecycle
```
User Input (Voice/Type)
        │
        ▼
Swift Frontend (WebKit Overlay)
        │
        ▼
Python Orchestrator (RequestOrchestrator)
        │
        ├──► Create RequestContext (screens, apps, selection, pointer)
        │
        ▼
ModelRouter (classify task → select model/provider)
        │
        ▼
Build Prompt (context + memory + rules + workflows)
        │
        ▼
ProviderRegistry (get provider → execute)
        │
        ├──► Primary provider (NIM/Claude/Codex/Local)
        │
        ├──► Fallback chain on failure
        │
        ▼
Post-process (triggers, escalation, learning)
        │
        ▼
Log Turn (log.jsonl)
        │
        ▼
Response → Swift Frontend → User
```

### Agent Lifecycle
```
User Request → AgentRuntime.prepare()
                    │
                    ▼
            Create/Resume AgentTask
                    │
                    ▼
            AgentRuntime.start()
                    │
                    ▼
            Warm process (Claude Code)
                    │
                    ▼
            Send prompt + context
                    │
                    ▼
            Read loop (tools, text, stream)
                    │
                    ▼
            Handle results / approvals
                    │
                    ▼
            Finish (done/failed/needs-you)
                    │
                    ▼
            Persist state, emit events
```

---

## Provider Architecture

### Adapter Interface
```python
class ProviderAdapter(ABC):
    @property
    def provider_name(self) -> str: ...
    
    @property
    def base_url(self) -> str: ...
    
    async def chat_completion(
        self, messages, model, temperature=0.7, max_tokens=4096,
        stream=False, tools=None, **kwargs
    ) -> Completion: ...
    
    async def list_models(self) -> List[ModelInfo]: ...
    
    async def health_check(self) -> HealthStatus: ...
```

### Supported Providers
| Provider | Adapter | Models | Auth | Status |
|----------|---------|--------|------|--------|
| NVIDIA NIM | `NVIDIANIMAdapter` | Nemotron, Llama, etc. | API Key | ✅ |
| Anthropic (Claude) | `AnthropicCompatibleAdapter` | Haiku, Sonnet, Opus | API Key | ✅ |
| Custom Server | `AnthropicCompatibleAdapter` | Any | API Key | ✅ |
| Local (Ollama/LM Studio) | `LocalModelAdapter` | Any loaded | None | ✅ |
| Codex CLI | `CodexAdapter` | Codex models | Login | ✅ |
| OpenAI-compatible | `OpenAICompatibleAdapter` | Any | API Key | 📋 |

### Routing Logic
```
Task Classification:
  ├─ "show/teach/explain/how do I" → route=show → draw_model (Sonnet/Opus)
  ├─ Simple (greeting, math, open app) → route=easy → Haiku
  └─ Complex → route=work → work_model (Sonnet/Opus)

Routing Modes:
  ├─ Cheapest → Always Haiku
  ├─ Balanced → Route-based (above)
  └─ Capable → Always work_model
```

---

## Memory Architecture

### Storage Layers
| Layer | Technology | Purpose | Persistence |
|-------|------------|---------|-------------|
| Profile Facts | JSON (`me.json`) | User identity, preferences | Permanent |
| Rules | Markdown (`memory.md`) | Learned shortcuts | Permanent |
| Workflows | JSON (`workflows.json`) | Procedures | Permanent |
| Skills | JSON (`skills.json`) | Replayable shortcuts | Permanent |
| Chats | JSON (`chats.json`) | Conversation history | Permanent (opt-in) |
| Semantic | SQLite + FTS5 | Hybrid search | Permanent |
| Vectors | SQLite BLOB | Embeddings | Permanent |

### Retrieval Flow
```
Task Input
     │
     ▼
MemorySystem.get_relevant_context()
     │
     ├─► ProfileMemory.get_context() → Category-matched facts
     │
     ├─► RulesMemory.get_relevant() → Word-matched rules
     │
     ├─► WorkflowsMemory.get() → Pattern-matched procedures
     │
     └─► SemanticMemory.search_hybrid() → BM25 + Vector (RRF)
```

---

## Security Model

### Default-Deny Permissions
| Resource | Policy | Exception Mechanism |
|----------|--------|---------------------|
| Filesystem | Sandbox (scratch only) | Explicit allowlist paths |
| Network | Blocked | Allowlist domains |
| Shell Commands | Gated | User approval (60s timeout) |
| MCP Tools | Read-only by default | Explicit approval per tool |

### Approval Gate
```
Tool Request
     │
     ▼
Gate (PreToolUse hook)
     │
     ├─► Hard Deny (rm, sudo, git push, etc.) → Block
     │
     ├─► Trusted Read → Allow (no sandbox)
     │
     ├─► Safe Mode Off → Allow (with sandbox)
     │
     └─► Risky Pattern → User Approval Card (60s)
           │
           ├─► Allow → Execute outside sandbox
           └─► Deny → Block, report to model
```

---

## Performance Targets (8GB M1)

| Metric | Target | Current |
|--------|--------|---------|
| Median ask latency | <6s | ~5s |
| Median ask cost | <$0.002 | ~$0.001 |
| Memory (steady state) | <2GB | TBD |
| Concurrent models | 2 max | Enforced |
| Agent concurrency | 3 max | Enforced |
| Cold start | <2s | TBD |

---

## Configuration

### Environment Variables
| Variable | Purpose | Default |
|----------|---------|---------|
| `SIYA_DIR` | Config directory | `~/.config/siya` |
| `SIYA_APP` | App binary path | `~/Applications/Siya.app/...` |
| `SIYA_POSTHOG_KEY` | Telemetry key | Disabled if empty |
| `ATTICUS_DIR` | Legacy compat | `~/.config/atticus` |
| `ANTHROPIC_API_KEY` | Claude API | Required for Anthropic |
| `CODEX_HOME` | Codex config | `~/.codex` |

### Settings File (`settings.json`)
```json
{
  "client": "claude",
  "model": "haiku",
  "agentModel": "sonnet",
  "drawModel": "sonnet",
  "routing": "balanced",
  "instant": true,
  "safe": true,
  "learn": true,
  "saveChats": true,
  "nimApiKey": "",
  "nimBaseUrl": "https://integrate.api.nvidia.com/v1",
  "nimOrganization": "",
  "apiBase": "",
  "apiKey": "",
  "apiModel": "",
  "useLocal": false
}
```

---

## Extension Points

### Adding a New Provider
1. Create adapter class extending `ProviderAdapter`
2. Implement `chat_completion()`, `list_models()`, `health_check()`
3. Register in `ProviderRegistry` via `create_provider_from_config()`

### Adding a New Memory Type
1. Create class with `get_relevant()` method
2. Register in `MemorySystem.__init__()`
3. Add to `get_relevant_context()` aggregation

### Adding a New Tool
1. Define tool schema in `siya/tools/definitions.py`
2. Add validation in `siya/tools/validation.py`
3. Register in tool gateway

### Adding an MCP Server
1. Implement in `siya/integrations/mcp.py`
2. Define tool schemas and annotations
3. Register in agent runtime

---

## Migration Path (Atticus → SIYA)

| Atticus Component | SIYA Module | Status |
|-------------------|-------------|--------|
| Global constants | `siya.config` | ✅ |
| Provider logic | `siya.providers` | ✅ |
| Profile/memory | `siya.memory` | ✅ |
| Agent class | `siya.agents.runtime` | ✅ |
| Orchestration | `siya.core.orchestrator` | ✅ |
| Swift UI | `Atticus.swift` → `Siya.swift` | 📋 |
| CLI entry | `atticus.py` → `siya/__main__.py` | 📋 |

---

*Document maintained by Kilo Chief Engineering Coordinator*