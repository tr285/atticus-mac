# SIYA Phase 6A — Current Baseline Audit

**Repository:** https://github.com/tr285/atticus-mac
**Local Path:** `/Users/tukaramgore/Projects/atticus-mac-original`
**Branch:** `main` (commit e9b7c98)
**Date:** 2026-12-12
**Auditor:** Kilo Chief Engineering Coordinator

---

## 1. Executive Summary

The repository contains a **mature, functional macOS AI assistant (Atticus)** with sophisticated voice, vision, agent, and automation capabilities. A **SIYA modular architecture has been decomposed** into `siya/` packages but **remains disconnected from the original application**. The original `atticus.py` (10,830 lines) and `Atticus.swift` (11,480 lines) continue to operate independently.

**Key Finding:** SIYA modules exist as a parallel implementation — they pass unit tests but are not wired into the actual request flow, UI, or agent system used by the shipping application.

---

## 2. What Genuinely Works (Production-Ready)

| Component | Location | Status | Evidence |
|-----------|----------|--------|----------|
| **Voice & Speech** | Swift + Python | ✅ Operational | Hold-to-talk, wake word, dictation, Whisper.cpp fallback, TTS |
| **Screen Intelligence** | Swift + Python | ✅ Operational | ScreenCaptureKit screenshots, point-at-screen, draw-on-screen, window text reading |
| **Window/App Automation** | Swift + Python | ✅ Operational | Move/resize, bring forward, native clicks/types, web actions |
| **AI Providers** | Python (atticus.py) | ✅ Operational | Claude Code, Codex, Devin, Pi, custom servers, local (Ollama/LM Studio) |
| **Routing Modes** | Python | ✅ Operational | Cheapest/Balanced/Capable with task classification |
| **Memory System** | Python | ✅ Operational | Profile facts (me.json), rules (memory.md), workflows, skills, chats |
| **Background Agents** | Python | ✅ Operational | Persistent tasks, resume after restart, steering, connectors, approvals, learning |
| **Browser Automation** | Python | ✅ Operational | Chrome/Safari/Edge/Arc via AppleScript + JS injection |
| **Meeting Copilot** | Swift + Python | ✅ Operational | Live transcription, speaker diarization, AI summaries, local archive |
| **Watch & Routines** | Python | ✅ Operational | Window/command watching, scheduled/interval routines |
| **Security Gates** | Python | ✅ Operational | Safe mode, approval gate (60s), hard denials, file sandbox, Keychain |
| **Test Suite** | Python | ✅ 283 pass | `python3 atticus.py --selftest` + unittest discover |

---

## 3. What Exists Only as SIYA Modules (Disconnected)

| Module | File | Lines | Implements | Connected to Atticus? |
|--------|------|-------|------------|----------------------|
| Config | `siya/config.py` | 180 | Paths, constants, env, utilities | ❌ No |
| Providers | `siya/providers/__init__.py` | 767 | Adapter base, NIM, Anthropic, OpenAI, Local, Codex, Registry | ❌ No |
| Memory | `siya/memory/__init__.py` | 684 | Profile, Rules, Workflows, Skills, Chats, Unified `MemorySystem` | ❌ No |
| Semantic | `siya/memory/semantic.py` | 350 | SQLite + FTS5 + optional embeddings (BM25 + vector RRF) | ❌ No |
| Orchestrator | `siya/core/orchestrator.py` | 519 | RequestContext, ModelRouter, RequestOrchestrator | ❌ No |
| Agent Runtime | `siya/agents/runtime.py` | 1014 | AgentTask, AgentRuntime (Claude Code subprocess) | ❌ No |

**SIYA Tests:** 11 pass (`tests/test_siya_modules.py`) — but these test modules in isolation, not integration.

---

## 4. What Is Connected to Original Application

The **original application uses ONLY `atticus.py` and `Atticus.swift`**:

```
Swift (Atticus.swift) → stdin/stdout + env vars → Python (atticus.py)
```

**Communication Protocol:**
- Swift spawns `Process` with `/bin/sh` → `atticus.py` args
- Environment variables: `ATTICUS_DIR`, `ATTICUS_ASK`, `ATTICUS_SPARE`, `ATTICUS_FOCUS_REQUESTED`, etc.
- File-based coordination: `request` file, `state.json`, `log.jsonl`, `question` files, gate files
- JSON events printed to stdout (Swift reads lines)

**SIYA modules are NOT imported anywhere in `atticus.py` or `Atticus.swift`.**

---

## 5. What Is Mocked / Placeholder

| Item | Location | Reality |
|------|----------|---------|
| `NVIDIANIMAdapter.list_models()` | `siya/providers/__init__.py:381` | Returns `[]` on error; no real NIM API call tested |
| `NVIDIANIMAdapter.chat_completion()` | `siya/providers/__init__.py:421` | Uses `urllib` sync; no streaming; no real auth tested |
| `CodexAdapter.chat_completion()` | `siya/providers/__init__.py:531` | `raise NotImplementedError("Codex uses CLI execution")` |
| `MockProvider` | `siya/providers/__init__.py:686` | Canned responses for testing only |
| `SemanticMemory` embeddings | `siya/memory/semantic.py` | Lazy-loads `sentence-transformers`; optional; not benchmarked on M1 |
| `RequestOrchestrator._execute_with_provider()` | `siya/core/orchestrator.py:404` | Uses `asyncio.run()` on sync `urllib`; blocks event loop |
| `AgentRuntime._default_launch()` | `siya/agents/runtime.py:126` | Calls `start_claude()` which is **undefined** (placeholder) |
| `ModelRouter._select_provider()` | `siya/core/orchestrator.py:148` | Falls back to `'anthropic'` even without API key |

---

## 6. What Is Broken / Missing

| Issue | Severity | Location |
|-------|----------|----------|
| `start_claude()` undefined | Critical | `siya/agents/runtime.py:129` |
| No Swift ↔ SIYA bridge protocol | Critical | Missing entirely |
| `RequestOrchestrator` not wired to CLI entry points | Critical | `atticus.py` uses its own logic |
| `AgentRuntime` not wired to existing `Agents` class | Critical | Two parallel agent systems |
| `SemanticMemory` not integrated into `MemorySystem.get_relevant_context()` | High | `siya/memory/__init__.py:640` has lazy property but unused |
| No NIM API key configuration in Settings UI | High | Swift settings don't know about `nimApiKey` |
| Provider health checks not used in routing fallback | High | `ModelRouter` builds chain but doesn't check health before use |
| `asyncio.run()` inside sync context blocks | Medium | `siya/core/orchestrator.py:413, 443` |
| No integration tests for provider fallback | Medium | Tests only mock |
| `AgentRuntime._message_blocks()` etc. are stubs | Medium | `siya/agents/runtime.py:950-977` |

---

## 7. Required Changes for Integration

### 7.1 Critical Path (Must Do First)

1. **Define Swift ↔ Python JSON-RPC Protocol**
   - Replace stdin/stdout line protocol with structured JSON-RPC 2.0
   - Events: `request`, `response`, `progress`, `approval`, `error`, `done`
   - Bi-directional: Swift can send `cancel`, `answer`, `steer`

2. **Wire `RequestOrchestrator` into `atticus.py` CLI Entry Points**
   - Replace `run_main()` logic with `orchestrator.process_request()`
   - Preserve all existing flags (`--place`, `--look`, `--draw`, `--web`, etc.)

3. **Wire `AgentRuntime` into Existing `Agents` Class**
   - Single agent system, not two
   - Migrate state persistence format if needed

4. **Implement `start_claude()` for `AgentRuntime`**
   - Spawn `claude` CLI with proper args, env, stdio pipes
   - Handle MCP initialization protocol

### 7.2 Provider Integration

5. **Complete NVIDIA NIM Adapter**
   - Test real API calls with user-provided key
   - Implement streaming (`stream=True`)
   - Add proper error mapping (rate limit, auth, model not found)

6. **Health-Check-Aware Fallback**
   - `ModelRouter` should call `health_check()` before using provider
   - Cache health for 60s; skip unhealthy in fallback chain

7. **Local Server Auto-Discovery in Orchestrator**
   - Call `LocalModelAdapter.discover_servers()` on init
   - Register discovered servers in `ProviderRegistry`

### 7.3 Memory Integration

8. **Connect Semantic Memory**
   - `MemorySystem.get_relevant_context()` → call `semantic.search_hybrid()`
   - Index profile facts, rules, workflows on write

9. **Unify Profile Storage**
   - SIYA uses `~/.config/siya/me.json`, Atticus uses `~/.config/atticus/me.json`
   - Choose one; migrate or symlink

### 7.4 UI Integration

10. **Add NIM Settings to Swift UI**
    - `nimApiKey`, `nimBaseUrl`, `nimOrganization` in settings.json
    - Secure storage (Keychain) for API key

11. **Real-Time Progress Events**
    - Orchestrator emits `progress` events for Swift UI
    - Agent runtime emits `tool`, `text`, `approval` events

---

## 8. Dependency Graph

```
┌─────────────────────────────────────────────────────────────────┐
│                      ATTICUS.SWIFT (UI)                         │
│  Hotkey, Speech, WebKit Overlay, ScreenCaptureKit, AX, etc.    │
└──────────────────────────┬──────────────────────────────────────┘
                           │ JSON-RPC / stdin-stdout / env / files
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│                      ATTICUS.PY (MONOLITH)                      │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │  Providers  │  │   Memory    │  │   Agents    │             │
│  │ (Claude,    │  │ (Profile,   │  │ (Background │             │
│  │  Codex,     │  │  Rules,     │  │  Tasks,     │             │
│  │  Local...)  │  │  Workflows) │  │  Learning)  │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
└──────────────────────────┬──────────────────────────────────────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
    ┌─────────────────┐         ┌─────────────────┐
    │   SIYA MODULES  │         │  LEGACY LOGIC   │
    │  (DISCONNECTED) │         │  (ACTIVE)       │
    │                 │         │                 │
    │ siya/config     │         │ config inline   │
    │ siya/providers  │         │ provider funcs  │
    │ siya/memory     │         │ memory funcs    │
    │ siya/core       │         │ orchestrator    │
    │ siya/agents     │         │ Agents class    │
    └─────────────────┘         └─────────────────┘
```

**Current State:** Two parallel implementations. **Target State:** Single implementation using SIYA modules.

---

## 9. File Ownership Map

| File/Directory | Current Owner | SIYA Target Owner | Migration Status |
|----------------|---------------|-------------------|------------------|
| `atticus.py` | Backend (monolith) | **Decompose** | 0% |
| `Atticus.swift` | Frontend/macOS | Keep (rename Siya.swift) | 0% |
| `siya/config.py` | SIYA Config | ✅ Complete | 100% |
| `siya/providers/__init__.py` | SIYA Providers | ✅ Complete | 100% |
| `siya/memory/__init__.py` | SIYA Memory | ✅ Complete | 100% |
| `siya/memory/semantic.py` | SIYA Memory | ✅ Complete | 100% |
| `siya/core/orchestrator.py` | SIYA Core | ✅ Module done, **integration 0%** | 30% |
| `siya/agents/runtime.py` | SIYA Agents | ✅ Module done, **integration 0%** | 30% |
| `ui/` | Frontend | Keep | N/A |
| `tests/` | QA | Extend for integration | 10% |

---

## 10. Integration Risks

| Risk ID | Risk | Likelihood | Impact | Mitigation |
|---------|------|------------|--------|------------|
| R1 | Monolith refactor breaks existing features | High | High | Incremental extraction: wire one subsystem at a time, run full test suite after each |
| R2 | Swift ↔ Python protocol mismatch | High | High | Define JSON-RPC schema first; implement Swift side in parallel with Python |
| R3 | NVIDIA NIM API incompatible | Medium | Medium | Adapter pattern; mock provider for dev; test with real key early |
| R4 | 8GB M1 memory pressure | High | High | Lazy-load embeddings; max 2 concurrent models; max 3 agents; monitor RSS |
| R5 | Provider API breaking changes | Medium | High | Adapter abstraction; version pinning in settings; fallback to local |
| R6 | Agent state corruption on crash | Medium | High | Atomic writes (temp + replace); fcntl locks; recovery on startup |
| R7 | Prompt injection via web content | Medium | High | Sanitize tool outputs; mark untrusted content; never execute raw |
| R8 | Dual config directories (siya vs atticus) | Medium | Medium | Migrate to single `~/.config/siya`; symlink legacy paths |
| R9 | `start_claude()` implementation complexity | High | High | Use existing `atticus.py` Claude spawning logic as reference |
| R10 | Semantic embeddings too slow on M1 8GB | Medium | Medium | Make embeddings optional; FTS5-only default; benchmark `all-MiniLM-L6-v2` quantized |

---

## 11. Implementation Sequence (Exact Order)

### Phase 6A: Baseline Audit ✅ COMPLETE
*This document*

### Phase 6B: Provider Integration (Week 1-2)
1. **T6.1** Complete `NVIDIANIMAdapter` with real API tests
2. **T6.2** Implement `start_claude()` in `AgentRuntime`
3. **T6.3** Wire `ProviderRegistry` into `RequestOrchestrator` (load configs, discover local)
4. **T6.4** Health-check-aware fallback in `ModelRouter`
5. **T6.5** Add NIM settings to Swift UI + Keychain storage

### Phase 6C: Memory Integration (Week 2-3)
6. **T6.6** Connect `SemanticMemory` to `MemorySystem.get_relevant_context()`
7. **T6.7** Unify config directory (`~/.config/siya` + symlinks)
8. **T6.8** Index profile/rules/workflows on write

### Phase 6D: Orchestrator + Agent Integration (Week 3-4)
9. **T6.9** Define JSON-RPC v1 protocol (request/response/progress/approval)
10. **T6.10** Implement Swift JSON-RPC client
11. **T6.11** Replace `atticus.py` CLI entry with `RequestOrchestrator.process_request()`
12. **T6.12** Merge `AgentRuntime` into existing `Agents` class (single system)
13. **T6.13** Wire agent events → Swift UI (progress, approval, done)

### Phase 6E: Software Engineering Agent (Week 4-5)
14. **T6.14** Build repo inspection tools (read, grep, glob, structure)
15. **T6.15** Implement task decomposition + planning
16. **T6.16** Add patch generation + application (Git worktree isolation)
17. **T6.17** Test execution + failure diagnosis loop

### Phase 6F: Final Verification (Week 5-6)
18. **T6.18** Run all 18 acceptance tests (Section 12 of Master Baseline)
19. **T6.19** Security penetration testing
20. **T6.20** Performance benchmarks on M1 8GB
21. **T6.21** Produce `PHASE_6F_FINAL_VERIFICATION_REPORT.md`

---

## 12. Test Commands

```bash
# Run SIYA module tests (current)
python3 -m pytest tests/test_siya_modules.py -v

# Run original Atticus selftest
ATTICUS_DIR=~/Library/Caches/Atticus/test ATTICUS_POSTHOG_KEY="" python3 atticus.py --selftest

# Run full original test suite
ATTICUS_DIR=~/Library/Caches/Atticus/test ATTICUS_POSTHOG_KEY="" python3 -m unittest discover -s tests -v

# Test NIM adapter (requires key)
export NIM_API_KEY=xxx
python3 -c "
import asyncio
from siya.providers import NVIDIANIMAdapter
adapter = NVIDIANIMAdapter({'nim_api_key': 'xxx'})
models = asyncio.run(adapter.list_models())
print(f'Models: {[m.id for m in models]}')
completion = asyncio.run(adapter.chat_completion([{'role':'user','content':'2+2'}], models[0].id))
print(f'Reply: {completion.text}')
"
```

---

## 13. Conclusion

**The SIYA foundation is architecturally sound but functionally disconnected.** The original Atticus application remains the only working system. Integration requires:

1. **Protocol definition** (Swift ↔ Python) — unblocks all UI work
2. **Orchestrator wiring** — replaces monolith request flow
3. **Agent system merge** — eliminates duplicate background task systems
4. **Provider completion** — NIM adapter + health-aware fallback
5. **Memory unification** — single config dir + semantic indexing

**Recommendation:** Start with **T6.9 (JSON-RPC protocol)** and **T6.2 (start_claude)** in parallel, as they unblock the most downstream work. Use Git worktrees for isolation. Run full regression suite (`--selftest` + unittest) after each integration step.

---

*Report generated by Kilo Chief Engineering Coordinator*  
*Next: Begin Phase 6B Provider Integration*