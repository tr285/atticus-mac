# SIYA Risk Register

**Generated:** 2026-12-12  
**Methodology:** ISO 31000-aligned, reviewed per phase gate  

---

## Risk Categories

| Category | Code | Description |
|----------|------|-------------|
| Technical | TECH | Architecture, performance, scalability |
| Security | SEC | Vulnerabilities, data protection, access control |
| Operational | OPS | Deployment, monitoring, reliability |
| Resource | RES | Memory, CPU, model availability, cost |
| Schedule | SCH | Dependencies, delays, scope creep |
| Quality | QUA | Bugs, regressions, test coverage |

---

## Risk Matrix (Phase 6 Focus)

| ID | Risk | Category | Likelihood | Impact | Score | Owner | Mitigation | Status |
|----|------|----------|------------|--------|-------|-------|------------|--------|
| R1 | Monolith decomposition breaks existing features | TECH | High | Critical | 20 | Backend (2) | Incremental extraction, selftest after each module, Git worktree isolation | **ACTIVE** |
| R2 | NVIDIA NIM API incompatible/rate limited | TECH | Medium | High | 12 | AI (4) | Adapter pattern, mock provider for tests, fallback chain to local/Claude | **PLANNED** |
| R3 | 8GB M1 memory exhaustion with multiple models | RES | High | Critical | 20 | All | Lazy loading, model unloading, concurrency limits (2 max), quantized models only | **ACTIVE** |
| R4 | Swift UI protocol mismatch with new Python modules | TECH | Medium | High | 12 | Frontend (3) | Define JSON-RPC schema v1, version negotiation, integration tests | **PLANNED** |
| R5 | Agent state corruption on crash/power loss | OPS | Medium | High | 12 | Agent (5) | Atomic writes (temp + rename), WAL mode SQLite, recovery on startup | **PLANNED** |
| R6 | Prompt injection via web content/browser | SEC | Medium | Critical | 16 | Security (11) | Untrusted content markers, delimiter validation, output sanitization | **PLANNED** |
| R7 | Provider fallback loops (A→B→A) | TECH | Low | High | 8 | AI (4) | Circuit breaker, max 2 fallbacks, explicit chain ordering | **PLANNED** |
| R8 | Semantic memory embedding model too large | RES | Medium | Medium | 9 | Memory (7) | Optional feature, lazy load, 4-bit quantized (~50MB), fallback to FTS5-only | **PLANNED** |
| R9 | Test flakiness in E2E suite | QUA | High | Medium | 12 | QA (12) | Hermetic test env, retries, VM isolation, deterministic mocks | **PLANNED** |
| R10 | Scope creep in Phase 6 | SCH | High | Medium | 12 | Architect (1) | Fixed acceptance criteria, phase gate reviews, no new features | **ACTIVE** |
| R11 | Git worktree conflicts during parallel work | OPS | Medium | Medium | 9 | All | File ownership map, PR reviews, Architect merges | **ACTIVE** |
| R12 | Swift build failures on CI | TECH | Low | High | 8 | Frontend (3) | Local build verification, xcodebuild in CI, dependency pinning | **PLANNED** |
| R13 | User data loss during migration | SEC | Low | Critical | 16 | Backend (2) | Read-only migration, backup before write, rollback plan | **PLANNED** |
| R14 | Accessibility permission changes break --hands | OPS | Medium | High | 12 | Frontend (3) | Graceful degradation, clear error messages, test matrix | **PLANNED** |
| R15 | Local model (Ollama) not available on user machine | RES | High | Medium | 12 | AI (4) | Auto-discovery, clear setup UI, cloud fallback default | **PLANNED** |

---

## Risk Scores

**Score = Likelihood × Impact**
- Likelihood: Low=1, Medium=2, High=3, Critical=4
- Impact: Low=1, Medium=2, High=3, Critical=4

| Score Range | Rating | Action |
|-------------|--------|--------|
| 16-25 | Critical | Immediate mitigation, daily tracking |
| 9-15 | High | Mitigation before phase start, weekly tracking |
| 4-8 | Medium | Mitigation planned, bi-weekly tracking |
| 1-3 | Low | Monitor, document |

---

## Phase 6 Critical Risks (Score ≥16)

### R1: Monolith Decomposition (Score: 20)
**Trigger:** Extracting modules breaks imports, globals, or runtime behavior  
**Detection:** `python3 atticus.py --selftest` fails  
**Response:** 
1. Revert module, extract smaller piece
2. Add integration test for broken behavior
3. Use feature flags for gradual rollout

### R3: Memory Exhaustion (Score: 20)
**Trigger:** Multiple agents + models loaded simultaneously  
**Detection:** `memory_pressure` events, OOM kills, >6GB RSS  
**Response:**
1. Enforce concurrency limit (2 model tasks)
2. Implement model unloading (reference counting)
3. Add memory monitor → auto-pause non-critical tasks

### R6: Prompt Injection (Score: 16)
**Trigger:** Malicious web content overrides system instructions  
**Detection:** Security audit, penetration testing  
**Response:**
1. All external content wrapped in `<untrusted>` tags
2. System prompt uses unique delimiters
3. Output validation before tool execution

### R13: User Data Loss (Score: 16)
**Trigger:** Migration script corrupts me.json, memory.md  
**Detection:** Pre/post migration checksums  
**Response:**
1. Migration is read-only (new files only)
2. Original files backed up with timestamp
3. Rollback = delete new files, restore symlinks

---

## Mitigation Tracking

| Risk | Mitigation Task | Owner | Due | Status |
|------|-----------------|-------|-----|--------|
| R1 | T6.1 incremental extraction plan | Backend | Week 1 | **IN PROGRESS** |
| R1 | Module interface contracts documented | Architect | Week 1 | **TODO** |
| R3 | Memory monitor daemon | Backend | Week 2 | **TODO** |
| R3 | Model reference counting | AI | Week 2 | **TODO** |
| R6 | Untrusted content wrapper | Security | Week 2 | **TODO** |
| R6 | Prompt delimiter validation | Security | Week 2 | **TODO** |
| R13 | Migration backup/restore script | Backend | Week 3 | **TODO** |
| R8 | Quantized embedding model download | Memory | Week 3 | **TODO** |
| R9 | Hermetic test environment setup | QA | Week 2 | **TODO** |
| R11 | Git worktree setup per agent | All | Week 1 | **TODO** |

---

## Phase Gate Risk Review

### Phase 6 Entry (Week 0)
- [ ] R1 mitigation plan approved
- [ ] R10 scope freeze confirmed
- [ ] R11 worktrees created
- [ ] Baseline performance measured

### Phase 6 Mid (Week 3)
- [ ] R1: All modules extracted, selftest passes
- [ ] R3: Memory monitor running, limits enforced
- [ ] R2: NIM adapter functional, fallback tested
- [ ] R4: UI protocol defined, mock server working

### Phase 6 Exit (Week 6)
- [ ] All 19 acceptance tests pass
- [ ] R6: Penetration test clean
- [ ] R13: Migration tested on real user data
- [ ] R9: E2E suite stable (0 flakes in 10 runs)
- [ ] Performance within budget

---

## Risk Communication

| Audience | Channel | Frequency |
|----------|---------|-----------|
| All agents | Board (this) | Real-time updates |
| Coordinator | Weekly summary | Monday 9am |
| User (stakeholder) | Phase gate reports | Per phase |

---

*Review and update at each phase gate. New risks added as discovered.*