# SIYA Task Dependency Graph

**Generated:** 2026-12-12  
**From:** SIYA_MASTER_BASELINE_AUDIT.md  

---

## Phase 6: Full Functional Integration

### Critical Path (Sequential)
```
T6.1 Decompose atticus.py
    ↓
T6.2 NVIDIA NIM Provider Adapter
    ↓
T6.3 Provider Registry & Fallback
    ↓
T6.4 Semantic Memory (Vector + FTS5)
    ↓
T6.5 Agent Runtime Integration
    ↓
T6.6 Swift UI Connection
    ↓
T6.7 Security Verification
    ↓
T6.8 E2E Integration Tests
```

### Parallel Groups (After T6.1)

**Group A (Can start after T6.1 module boundaries defined):**
- T6.2 NIM Adapter (AI/Model Engineering)
- T6.4 Semantic Memory (Memory/Knowledge Engineering)
- T6.7 Security Verification (Security Engineering) - can audit modules as created

**Group B (After T6.2 + T6.3):**
- T6.5 Agent Runtime (Autonomous Agent Engineering)
- T6.6 Swift UI Bridge (Frontend/macOS Engineering)

**Group C (After T6.5):**
- T6.8 E2E Tests (QA/Performance Engineering)

---

## Phase 7: Production Hardening

### Dependencies
```
T7.1 Reliability Patterns ← T6.1 (modules)
T7.2 Advanced Reasoning ← T6.5 (agent runtime)
T7.3 Multi-Agent Collaboration ← T6.5, T7.2
T7.4 Performance Optimization ← T6.8 (baselines)
T7.5 Security Hardening ← T6.7 (audit results)
T7.6 Memory Consolidation ← T6.4 (semantic memory)
```

### Parallel Groups
- T7.1, T7.4, T7.5, T7.6 can run in parallel after Phase 6
- T7.2 → T7.3 sequential

---

## Phase 8: Integrations

### Dependencies
```
T8.1 MCP Framework ← T6.1 (tool system)
T8.2 GitHub MCP ← T8.1
T8.3 Filesystem MCP ← T8.1
T8.4 Document Pipeline ← T6.4 (memory) + T9.3 (OCR)
T8.5 Productivity Connectors ← T8.1
T8.6 Dev Ecosystem Tools ← T8.1, T8.2
```

### Parallel Groups
- T8.1 (foundation) → T8.2, T8.3, T8.5, T8.6 parallel
- T8.4 waits for T9.3 (Phase 9)

---

## Phase 9: Multimodal Intelligence

### Dependencies
```
T9.1 Voice Streaming ← T6.1 (audio pipeline)
T9.2 Image Understanding ← T6.2 (provider registry)
T9.3 OCR Pipeline ← T9.2
T9.4 Document Intelligence ← T9.3, T6.4 (memory)
T9.5 Screen Understanding ← T9.2, existing --look
T9.6 Cross-Modal Fusion ← T9.1-T9.5
```

### Parallel Groups
- T9.1, T9.2 can start after Phase 6
- T9.3 after T9.2
- T9.4 after T9.3
- T9.5 after T9.2
- T9.6 last (integration)

---

## Phase 10: Proactive Intelligence

### Dependencies
```
T10.1 Conditional Workflow Engine ← T8.1 (MCP), T7.3 (multi-agent)
T10.2 Event-Triggered Automation ← T10.1
T10.3 Project Monitoring ← T6.4 (memory), T8.6 (dev tools)
T10.4 Notification System ← T10.1
T10.5 Recurring Summaries ← T10.1, T6.4
T10.6 Workflow History & Audit ← T10.1, T7.5 (security)
```

### Parallel Groups
- T10.1 (foundation) → T10.2, T10.3, T10.4, T10.5, T10.6 parallel

---

## Phase 11: Final Product Transformation

### Dependencies (All Phase 6-10 complete)
```
T11.1 Complete UI/Backend Integration ← All phases
T11.2 QA & Regression Suite ← T6.8, T7.4, T11.1
T11.3 Privacy Compliance ← T7.5, T11.1
T11.4 Installation & Backup ← T11.1
T11.5 Release Readiness & Docs ← All
T11.6 SIYA Rebranding ← T11.1
```

---

## File Ownership Map (Post-Decomposition)

| Module | Owner Agent | Files |
|--------|-------------|-------|
| `siya/config.py` | Backend | Settings, paths, constants |
| `siya/providers/__init__.py` | AI/Model | Base classes, registry |
| `siya/providers/claude.py` | AI/Model | Claude Code integration |
| `siya/providers/codex.py` | AI/Model | Codex CLI integration |
| `siya/providers/nim.py` | AI/Model | **NEW** NVIDIA NIM |
| `siya/providers/local.py` | AI/Model | Ollama, LM Studio, etc. |
| `siya/providers/openai_compat.py` | AI/Model | Custom server adapter |
| `siya/agents/runtime.py` | Autonomous Agent | Agent class, queue |
| `siya/agents/state.py` | Autonomous Agent | Persistence, recovery |
| `siya/agents/collaboration.py` | Autonomous Agent | **NEW** Multi-agent |
| `siya/agents/planning.py` | Autonomous Agent | **NEW** Planning/decomposition |
| `siya/memory/profile.py` | Memory | Profile facts (me.json) |
| `siya/memory/rules.py` | Memory | Rules (memory.md) |
| `siya/memory/workflows.py` | Memory | Workflows |
| `siya/memory/semantic.py` | Memory | **NEW** Vector + FTS5 |
| `siya/memory/consolidation.py` | Memory | **NEW** Deduplication |
| `siya/tools/definitions.py` | Backend | Tool schemas |
| `siya/tools/gate.py` | Security | Approval gate |
| `siya/tools/validation.py` | Security | Input validation |
| `siya/security/permissions.py` | Security | Permission model |
| `siya/security/sandbox.py` | Security | Filesystem sandbox |
| `siya/security/audit.py` | Security | Audit logging |
| `siya/core/orchestrator.py` | Backend | Main loop, routing |
| `siya/core/routing.py` | Backend | Model/task routing |
| `siya/core/session.py` | Backend | Request lifecycle |
| `siya/integrations/mcp.py` | Automation | **NEW** MCP framework |
| `siya/integrations/github.py` | Automation | **NEW** GitHub MCP |
| `siya/integrations/filesystem.py` | Automation | **NEW** Filesystem MCP |
| `siya/multimodal/voice.py` | Multimodal | **NEW** Streaming voice |
| `siya/multimodal/vision.py` | Multimodal | **NEW** Image understanding |
| `siya/multimodal/ocr.py` | Multimodal | **NEW** OCR pipeline |
| `siya/multimodal/documents.py` | Multimodal | **NEW** Doc intelligence |
| `siya/automation/workflows.py` | Automation | **NEW** Conditional workflows |
| `siya/automation/triggers.py` | Automation | **NEW** Event triggers |
| `siya/automation/notifications.py` | Automation | **NEW** Notification system |
| `siya/automation/monitoring.py` | Automation | **NEW** Project monitoring |

---

## Concurrency Limits (8GB M1)

| Resource | Limit | Rationale |
|----------|-------|-----------|
| Concurrent model-heavy tasks | 2 | Each ~2-3GB with model loaded |
| Concurrent agent processes | 3 | Existing limit, matches memory |
| Background Python workers | 4 | System + 3 agents |
| Swift UI memory | ~500MB | WebKit + overlay |
| Available for models | ~4GB | After OS + app baseline |

### Scheduling Strategy
```
Time →
[Backend Decomp] ████████████
[AI: NIM Adapter]      ████████████
[Memory: Semantic]        ████████████
[Security: Audit]              ████████████
[Agent: Runtime]                    ████████████
[Frontend: Bridge]                      ████████████
[QA: E2E Tests]                              ████████████
```

---

## Risk Mitigation per Task

| Task | Risk | Mitigation |
|------|------|------------|
| T6.1 | Breaking changes | Extract one module at a time, run selftest after each |
| T6.2 | NIM API changes | Version pin, adapter interface, mock tests |
| T6.3 | Routing loops | Circuit breaker, max retries, explicit fallback chain |
| T6.4 | Embedding model size | Optional, lazy load, quantized models only |
| T6.5 | Agent state loss | Atomic writes, WAL, recovery on startup |
| T6.6 | UI protocol mismatch | Define JSON schema, versioned protocol |
| T6.7 | Missed vulnerabilities | Automated scans + manual review |
| T6.8 | Flaky E2E tests | Hermetic test env, retry logic, VM isolation |

---

## Milestone Checkpoints

| Milestone | Target | Criteria |
|-----------|--------|----------|
| M1: Modules Extract | Week 2 | All modules import, selftest passes |
| M2: NIM Working | Week 3 | NIM chat completion + fallback |
| M3: Semantic Memory | Week 4 | Vector search + FTS5 hybrid works |
| M4: Agent Integration | Week 5 | Background tasks run on new runtime |
| M5: UI Connected | Week 6 | Overlay shows agent status, sends requests |
| M6: Phase 6 Complete | Week 6 | All 19 acceptance tests pass |

---

*Next: Begin T6.1 - Decompose atticus.py into modules*