# SIYA Multi-Agent Work Allocation

**Generated:** 2026-12-12  
**Based on:** SIYA_MASTER_BASELINE_AUDIT.md + SIYA_TASK_DEPENDENCY_GRAPH.md  

---

## Agent Assignments

### Agent 1: Chief Architect (Coordinator)
**Role:** Technical leadership, architecture decisions, integration approval  
**Capacity:** 1 concurrent task (oversight)

| Phase | Tasks | Deliverables |
|-------|-------|--------------|
| 6 | T6.1 (lead), T6.5 (review) | Module boundaries doc, integration spec |
| 7 | T7.2 (design), T7.3 (design) | Reasoning architecture, collaboration protocol |
| 8 | T8.1 (design) | MCP framework spec |
| 9 | T9.6 (design) | Cross-modal fusion architecture |
| 10 | T10.1 (design) | Workflow engine architecture |
| 11 | T11.5 (lead) | Release criteria, final architecture doc |

**Key Decisions Required:**
- Module boundary definitions (T6.1)
- Provider adapter interface (T6.2)
- Agent communication protocol (T7.3)
- MCP tool schema standard (T8.1)
- Memory consolidation strategy (T7.6)

---

### Agent 2: Backend Engineering
**Role:** Python services, APIs, core orchestration  
**Capacity:** 2 concurrent tasks

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 6 | T6.1 (extract), T6.5 (integrate) | `siya/core/`, `siya/config.py` |
| 7 | T7.1 (reliability) | `siya/core/reliability.py` |
| 8 | T8.1 (MCP framework), T8.3 (Filesystem MCP) | `siya/integrations/mcp.py`, `filesystem.py` |
| 10 | T10.1 (workflow engine) | `siya/automation/workflows.py` |

**Dependencies:** 
- T6.1 blocks T6.5, T7.1, T8.1
- T8.1 blocks T8.2, T8.3, T8.5, T8.6

**Tech Stack:** Python 3.10+, stdlib only, asyncio for concurrency

---

### Agent 3: Frontend & macOS Engineering
**Role:** Swift app, WebKit overlay, macOS integrations  
**Capacity:** 1 concurrent task (Swift compilation)

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 6 | T6.6 (UI bridge) | `Atticus.swift`, `ui/` |
| 11 | T11.1 (integration) | All UI files |

**Current Stack:**
- Swift 5.9+, macOS 26 SDK
- WebKit (WKWebView) for overlay
- ScreenCaptureKit, Vision, PDFKit, QuickLook
- JavaScriptCore for UI↔Python bridge

**Bridge Protocol (NEW for SIYA):**
```
WebSocket/stdio JSON-RPC 2.0
- Request: {method, params, id}
- Response: {result/error, id}
- Events: {event, data} (server push)
```

---

### Agent 4: AI & Model Engineering
**Role:** Provider adapters, model routing, inference optimization  
**Capacity:** 2 concurrent tasks (model loading)

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 6 | T6.2 (NIM adapter), T6.3 (registry) | `siya/providers/` |
| 9 | T9.2 (vision models) | `siya/multimodal/vision.py` |

**Provider Adapter Interface:**
```python
class ProviderAdapter:
    async def chat_completion(self, messages, model, **kwargs) -> Completion
    async def list_models(self) -> List[ModelInfo]
    async def health_check(self) -> HealthStatus
    def get_capabilities(self, model) -> ModelCapabilities
```

**NVIDIA NIM Specifics:**
- Base URL: configurable (default: NVIDIA hosted)
- Auth: API key from settings
- Models: Nemotron, Llama, etc. (query /v1/models)
- Streaming: SSE compatible

---

### Agent 5: Autonomous Agent Engineering
**Role:** Task planning, goal decomposition, agent coordination  
**Capacity:** 2 concurrent tasks

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 6 | T6.5 (runtime integration) | `siya/agents/runtime.py`, `state.py` |
| 7 | T7.2 (reasoning), T7.3 (collaboration) | `siya/agents/planning.py`, `collaboration.py` |
| 10 | T10.1 (workflow engine), T10.2 (triggers) | `siya/automation/workflows.py`, `triggers.py` |

**Agent Runtime Enhancements:**
- Persistent task state (SQLite)
- Dependency graph execution
- Checkpoint/resume
- Multi-agent message bus
- Approval workflow integration

---

### Agent 6: Software Engineering Agent
**Role:** Repository analysis, code generation, debugging, testing  
**Capacity:** 1 concurrent task (heavy model use)

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 8 | T8.2 (GitHub MCP), T8.6 (dev tools) | `siya/integrations/github.py` |
| 11 | T11.2 (QA suite contribution) | Test infrastructure |

**Capabilities Needed:**
- Git operations (libgit2/pygit2)
- Language servers (LSP client)
- Test runner integration
- Code analysis (tree-sitter)

---

### Agent 7: Memory & Knowledge Engineering
**Role:** Persistent memory, semantic retrieval, knowledge indexing  
**Capacity:** 2 concurrent tasks

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 6 | T6.4 (semantic memory) | `siya/memory/semantic.py` |
| 7 | T7.6 (consolidation) | `siya/memory/consolidation.py` |
| 9 | T9.4 (document intelligence) | `siya/multimodal/documents.py` |

**Semantic Memory Stack:**
- SQLite + FTS5 (primary, always available)
- Optional: sentence-transformers (quantized, ~50MB)
- Embedding model: all-MiniLM-L6-v2 or similar
- Hybrid search: BM25 + vector (reciprocal rank fusion)

---

### Agent 8: Browser & Research Engineering
**Role:** Playwright integration, web research, source extraction  
**Capacity:** 1 concurrent task (browser memory)

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 9 | T9.3 (OCR pipeline) | `siya/multimodal/ocr.py` |
| 10 | T10.3 (project monitoring) | `siya/automation/monitoring.py` |

**Note:** Current browser automation uses AppleScript + JS injection. Phase 9 may add Playwright for more robust scraping.

---

### Agent 9: Multimodal Engineering
**Role:** Voice, vision, OCR, document processing  
**Capacity:** 2 concurrent tasks (model memory)

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 9 | T9.1 (voice streaming), T9.2 (vision), T9.3 (OCR), T9.4 (docs), T9.5 (screen) | `siya/multimodal/` |

**Model Requirements (8GB M1):**
- Whisper.cpp (already integrated) - voice input
- Kokoro/TTS - voice output (lightweight)
- LLaVA/Phi-3-Vision - image understanding (quantized 4-bit)
- Tesseract/PaddleOCR - OCR
- LayoutLM/Donut - document intelligence

---

### Agent 10: Automation & Integration Engineering
**Role:** MCP, connectors, scheduled workflows, notifications  
**Capacity:** 2 concurrent tasks

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 8 | T8.4 (doc pipeline - with Agent 7), T8.5 (productivity) | `siya/integrations/` |
| 10 | T10.4 (notifications), T10.5 (summaries), T10.6 (audit) | `siya/automation/` |

**MCP Servers to Implement:**
1. Filesystem (read/write/list)
2. GitHub (issues, PRs, repos)
3. SIYA Internal (agents, memory, tools)
4. Calendar/Reminders (EventKit)
5. Browser (Playwright)

---

### Agent 11: Security Engineering
**Role:** Permissions, sandboxing, credential protection, audit  
**Capacity:** 1 concurrent task

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 6 | T6.7 (verification) | `siya/security/` |
| 7 | T7.5 (hardening) | `siya/security/audit.py` |
| 10 | T10.6 (workflow audit) | `siya/automation/audit.py` |

**Security Checklist:**
- [ ] Default-deny permissions
- [ ] Filesystem sandbox (allowlist paths)
- [ ] Network restrictions (allowlist domains)
- [ ] Credential redaction in logs
- [ ] Prompt injection defense (delimiter + validation)
- [ ] Dependency audit (pip-audit equivalent for stdlib)
- [ ] Audit log tamper-evidence

---

### Agent 12: QA & Performance Engineering
**Role:** Testing, benchmarks, regression, verification  
**Capacity:** 2 concurrent tasks

| Phase | Tasks | Files Owned |
|-------|-------|-------------|
| 6 | T6.8 (E2E tests) | `tests/`, `siya/testing/` |
| 7 | T7.4 (performance) | Benchmarks, memory profiles |
| 11 | T11.2 (QA suite) | Full regression suite |

**Test Categories:**
| Category | Target | Tools |
|----------|--------|-------|
| Unit | >90% coverage | unittest, pytest |
| Integration | Critical paths | Custom harness |
| E2E | 19 acceptance tests | Playwright + mock AI |
| Performance | <6s median, <$0.002 | Custom benchmarks |
| Memory | <2GB steady state | objc/memory_profiler |
| Security | 0 critical findings | Bandit, manual |

---

## Coordination Protocol

### Daily Sync (Async via Board)
- Each agent posts: **Completed**, **In Progress**, **Blocked**
- Coordinator reviews, resolves conflicts, approves integrations

### Integration Points
| From Agent | To Agent | Artifact | Review |
|------------|----------|----------|--------|
| Backend (2) | All | Module interfaces | Chief Architect |
| AI (4) | Agent (5), Multimodal (9) | Provider registry | Chief Architect |
| Memory (7) | Agent (5), Automation (10) | Semantic API | Chief Architect |
| Security (11) | All | Audit reports | Chief Architect |
| QA (12) | All | Test results | Chief Architect |

### Conflict Resolution
1. **File conflicts:** Git worktrees per agent, PR review
2. **API conflicts:** Chief Architect decides, documents in ADR
3. **Resource conflicts:** Coordinator schedules, enforces limits

---

## Communication Channels

| Channel | Purpose | Participants |
|---------|---------|--------------|
| Board (this) | Coordination, decisions | All agents |
| Git PRs | Code review | Author + Architect + QA |
| Shared docs | Architecture, specs | All agents |

---

## Escalation Path

```
Agent blocked
    ↓
Post to Board (ASK type)
    ↓
Chief Architect responds (4h SLA)
    ↓
If architectural: Architect decides
If resource: Coordinator schedules
If external: Escalate to user
```

---

*Next: Begin T6.1 - Decompose atticus.py (Backend + Architect)*