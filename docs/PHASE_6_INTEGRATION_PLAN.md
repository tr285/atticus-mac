# SIYA Phase 6 Integration Plan

**Date:** 2026-12-12  
**Status:** Planning  
**Based on:** Repository audit, existing test results, code inspection  

---

## Current State Summary

### What Works (Verified)
- ✅ 11/11 SIYA module unit tests pass
- ✅ 109/109 original Agent tests pass
- ✅ 283/284 original Atticus tests pass (1 pre-existing flaky Devin test)
- ✅ All original CLI commands work (`--fast`, `--state`, `--check`, `--connectors`, `--me`, `--remember`, etc.)
- ✅ Original `atticus.py` is completely unmodified

### New SIYA Modules (Ready for Integration)
| Module | Path | Lines | Key Exports |
|--------|------|-------|-------------|
| Config | `siya/config.py` | 180 | `DIR`, `CATEGORIES`, `ensure_dirs`, `private_json`, `agent_gate_dir` |
| Providers | `siya/providers/__init__.py` | 580 | `ProviderRegistry`, `NVIDIANIMAdapter`, `AnthropicCompatibleAdapter`, `LocalModelAdapter`, `create_provider_from_config` |
| Memory | `siya/memory/__init__.py` | 685 | `MemorySystem`, `ProfileMemory`, `RulesMemory`, `WorkflowsMemory`, `SkillsMemory`, `ChatsMemory` |
| Semantic Memory | `siya/memory/semantic.py` | 350 | `SemanticMemory`, `MemoryIndexer` |
| Orchestrator | `siya/core/orchestrator.py` | 497 | `RequestOrchestrator`, `ModelRouter`, `RequestContext` |
| Agent Runtime | `siya/agents/runtime.py` | 680 | `AgentRuntime`, `AgentTask` |

---

## Integration Architecture

### Communication Flow (Current)
```
Swift (Atticus.app) 
    │
    ├── py(["--wait"], env) ──► atticus.py --wait (stdin/stdout)
    ├── py(["--local-servers"]) ──► JSON output
    ├── py(["--models"]) ──► JSON output
    ├── py(["--fast", "cmd"]) ──► instant response
    ├── py(["--look"]) ──► screenshot paths
    ├── py(["--window", "app"]) ──► window text
    ├── py(["--web", "read", "url"]) ──► page content
    ├── py(["--hands", ...]) ──► native actions
    └── py(["--state"]) ──► full state JSON
```

### Target Integration Flow
```
Swift (Atticus.app)
    │
    ├── Legacy CLI commands (unchanged) ──► atticus.py
    │
    ├── New: py(["--siya", "chat", "task"]) ──► SIYA orchestrator
    ├── New: py(["--siya", "providers"]) ──► Provider registry
    ├── New: py(["--siya", "memory", "find", "query"]) ──► Semantic memory
    ├── New: py(["--siya", "agent", "start", ...]) ──► Agent runtime
    └── New: py(["--siya", "models", "list"]) ──► Model listing
```

---

## Step-by-Step Integration Plan

### Phase 6A: Provider Registry Integration (Week 1)

#### 6A.1: Add SIYA Provider CLI Commands
**File:** `atticus.py` (append to main(), non-breaking)
```python
# In main(), after existing --local-servers handling (around line 10023)
if args == ['--siya', 'providers']:
    registry = get_registry()
    return print(json.dumps({'providers': registry.list_providers()}))

if args[:2] == ['--siya', 'provider-health']:
    registry = get_registry()
    provider = registry.get(args[2]) if len(args) > 2 else registry.default_provider
    if provider:
        health = asyncio.run(provider.health_check())
        return print(json.dumps({'healthy': health.healthy, 'latency_ms': health.latency_ms, 'error': health.error}))
    return print(json.dumps({'error': 'Provider not found'}))
```

**Test:** `python3 atticus.py --siya providers` → `["anthropic"]`

#### 6A.2: NVIDIA NIM Configuration in Settings
**File:** `ui/settings.html` - Add NIM section
- API Key input (password type, stored in Keychain)
- Base URL input (default: `https://integrate.api.nvidia.com/v1`)
- Organization ID input (optional)
- Model dropdown (populated from `/v1/models`)

**File:** `atticus.py` - Add NIM config loading in orchestrator `_load_provider_configs()`

#### 6A.3: Provider Fallback Chain
**Integration:** Modify `RequestOrchestrator._execute_with_provider()` to use registry fallback chain
**Test:** Simulate NIM failure → verify fallback to Anthropic/local

---

### Phase 6B: Memory Integration (Week 1-2)

#### 6B.1: Semantic Memory CLI
**File:** `atticus.py` (append to main())
```python
if args[:2] == ['--siya', 'memory', 'search']:
    query = ' '.join(args[2:])
    memory = get_memory()
    results = memory.semantic.search_hybrid(query, limit=10)
    return print(json.dumps([{'id': r.id, 'content': r.content[:200], 'source': r.source, 'score': 1.0} for r in results]))

if args[:2] == ['--siya', 'memory', 'add']:
    content = ' '.join(args[2:])
    memory = get_memory()
    entry_id = memory.semantic.add(content, 'manual', {'cli': True})
    return print(f'Added: {entry_id}')
```

#### 6B.2: Memory Persistence Verification
**Test Sequence:**
1. `python3 atticus.py --siya memory add "User prefers dark mode"`
2. Restart Python process
3. `python3 atticus.py --siya memory search "dark mode"` → should return the fact

#### 6B.3: Profile/Rules/Workflows Integration
**Current:** Already works via `--me`, `--remember`, `--forget` commands
**Enhancement:** Add semantic indexing of new facts/rules automatically
**Integration:** Hook into `ProfileMemory.add_fact()`, `RulesMemory.add_rule()`, `WorkflowsMemory.remember()` to call `MemoryIndexer`

---

### Phase 6C: Orchestrator & Model Routing (Week 2)

#### 6C.1: SIYA Chat CLI Command
**File:** `atticus.py` (append to main())
```python
if args[:1] == ['--siya', 'chat'] and len(args) > 1:
    task = ' '.join(args[1:])
    orchestrator = get_orchestrator()
    result = orchestrator.process_request(task)
    return print(json.dumps(result, ensure_ascii=False))
```

#### 6C.2: Model Routing Verification
**Test Cases:**
| Task | Expected Route | Expected Model |
|------|----------------|----------------|
| "open Notes" | easy | haiku |
| "explain how git works" | show | sonnet/opus |
| "write a python script" | work | sonnet |
| "what's 2+2" | easy | haiku |

**Integration:** Add routing debug output to verify decisions

#### 6C.3: Provider Selection
**Test:** Configure NIM → verify NIM selected for compatible models
**Test:** Disable NIM → verify fallback to Anthropic

---

### Phase 6D: Agent Runtime Integration (Week 2-3)

#### 6D.1: Agent CLI Commands
**File:** `atticus.py` (append to main())
```python
if args[:2] == ['--siya', 'agent', 'start']:
    brief = {'title': args[2] if len(args) > 2 else 'Task', 'brief': ' '.join(args[3:])}
    runtime = get_agent_runtime()
    task = runtime.prepare(brief)
    return print(json.dumps({'id': task.id, 'status': task.status.value}))

if args[:2] == ['--siya', 'agent', 'list']:
    runtime = get_agent_runtime()
    tasks = [{'id': t.id, 'title': t.title, 'status': t.status.value, 'step': t.step} for t in runtime.tasks.values()]
    return print(json.dumps(tasks))

if args[:3] == ['--siya', 'agent', 'cancel']:
    runtime = get_agent_runtime()
    runtime.cancel(args[2])
    return print(f'Cancelled {args[2]}')
```

#### 6D.2: Agent Lifecycle Test
**Test Sequence:**
1. Start agent with `--siya agent start "Research" "Find info on X"`
2. List agents → verify RUNNING
3. Cancel agent → verify STOPPED
4. Restart Python → verify agent state recovered

---

### Phase 6E: Swift UI Bridge (Week 3)

#### 6E.1: JSON-RPC Bridge Protocol
**Protocol Definition:**
```json
// Request from Swift
{"jsonrpc": "2.0", "method": "siya.chat", "params": {"task": "..."}, "id": 1}

// Response to Swift
{"jsonrpc": "2.0", "result": {"reply": "...", "model": "sonnet", "provider": "anthropic", "usage": {...}}, "id": 1}

// Event (server push)
{"jsonrpc": "2.0", "method": "siya.event", "params": {"event": "agent.state", "data": {...}}}
```

**Python Side:** Add `--siya server` command that reads JSON-RPC from stdin, writes to stdout
**Swift Side:** Modify `spawn()` to use new bridge when `ATTICUS_SIYA=1` env var set

#### 6E.2: Feature Flags
- `ATTICUS_SIYA=1` - Enable SIYA bridge
- `ATTICUS_SIYA_PROVIDERS=1` - Use SIYA provider registry
- `ATTICUS_SIYA_MEMORY=1` - Use semantic memory
- `ATTICUS_SIYA_AGENTS=1` - Use SIYA agent runtime

---

## Integration Commands Summary

### New CLI Commands (Safe, Non-Breaking)
```bash
# Provider management
python3 atticus.py --siya providers
python3 atticus.py --siya provider-health [provider_name]

# Memory
python3 atticus.py --siya memory search "query"
python3 atticus.py --siya memory add "content"

# Chat with routing
python3 atticus.py --siya chat "task description"

# Agent management
python3 atticus.py --siya agent start "Title" "Brief"
python3 atticus.py --siya agent list
python3 atticus.py --siya agent cancel <id>

# Model listing
python3 atticus.py --siya models list
```

---

## Test Matrix

| Test | Command | Expected Result |
|------|---------|-----------------|
| Provider list | `--siya providers` | `["anthropic"]` |
| NIM health (no config) | `--siya provider-health` | error or degraded |
| Local servers | `--siya provider-health local-ollama` | healthy if Ollama running |
| Memory add/search | `--siya memory add "x"` → `--siya memory search "x"` | Returns "x" |
| Memory persistence | Add → restart → search | Returns "x" |
| Routing: easy | `--siya chat "open Notes"` | model=haiku, route=easy |
| Routing: show | `--siya chat "explain git"` | model=sonnet, route=show |
| Routing: work | `--siya chat "write script"` | model=sonnet, route=work |
| Agent start/list/cancel | `--siya agent start...` → list → cancel | Lifecycle works |
| Agent persistence | Start → restart → list | Agent recovered |

---

## Regression Test Checklist

After each integration step, run:
```bash
# SIYA module tests
python3 -m pytest tests/test_siya_modules.py -v

# Original agent tests
ATTICUS_DIR=/tmp/atticus-test python3 -m pytest tests/test_agents.py -v

# Original atticus tests
ATTICUS_DIR=/tmp/atticus-test python3 -m pytest tests/test_atticus.py -v

# CLI smoke tests
ATTICUS_DIR=/tmp/atticus-test python3 atticus.py --fast "open Notes"
ATTICUS_DIR=/tmp/atticus-test python3 atticus.py --fast "what's 2+2"
ATTICUS_DIR=/tmp/atticus-test python3 atticus.py --state
ATTICUS_DIR=/tmp/atticus-test python3 atticus.py --check
ATTICUS_DIR=/tmp/atticus-test python3 atticus.py --connectors
ATTICUS_DIR=/tmp/atticus-test python3 atticus.py --me find
ATTICUS_DIR=/tmp/atticus-test python3 atticus.py --remember "test rule"
ATTICUS_DIR=/tmp/atticus-test python3 atticus.py --forget "test"
```

---

## Security Considerations

1. **API Keys:** Never in source code. Use macOS Keychain via `security` command or Settings UI
2. **NIM API Key:** Store in `~/Library/Keychains/` or Settings → Intelligence → NVIDIA NIM
3. **Log Redaction:** Ensure `LOG_FILE` never contains API keys (already implemented in Atticus)
4. **Provider Config:** Validate URLs, reject localhost in production unless explicitly allowed
5. **Agent Sandbox:** Reuse existing `gate()` and `--hands` approval system

---

## Rollback Strategy

Since `atticus.py` is unmodified:
- All new commands are additive (`--siya ...`)
- Original functionality completely preserved
- Rollback = simply don't use `--siya` commands
- SIYA modules can be removed without affecting Atticus

---

## Dependencies

| Dependency | Purpose | Status |
|------------|---------|--------|
| `sentence-transformers` | Semantic embeddings | Optional (lazy-loaded) |
| `torch` | Embedding model runtime | Optional (lazy-loaded) |
| All stdlib | Core functionality | ✅ No new deps |

---

## Timeline

| Week | Focus | Deliverable |
|------|-------|-------------|
| 1 | Provider registry, NIM config, Memory CLI | `--siya providers`, `--siya memory`, NIM in Settings |
| 2 | Orchestrator chat, Routing, Agent CLI | `--siya chat`, `--siya agent`, routing verified |
| 3 | Swift bridge, Feature flags | JSON-RPC bridge, `ATTICUS_SIYA=1` |
| 4 | Integration testing, Live provider verification | All 19 acceptance criteria tested |

---

## Success Criteria

- [ ] All regression tests pass (283+ original, 11 SIYA)
- [ ] NIM authentication works with real API key
- [ ] Local provider fallback verified (Ollama → Anthropic)
- [ ] Memory persists across restarts
- [ ] Semantic search returns relevant results
- [ ] Task routing matches expected models
- [ ] Agent lifecycle: start → run → cancel → recover
- [ ] Swift bridge passes basic chat
- [ ] No API keys in logs or source
- [ ] Original Atticus commands unchanged

---

*Next: Begin Phase 6A.1 - Add SIYA Provider CLI Commands*