# SIYA Master Baseline Audit Report

**Project:** Atticus (to be transformed into SIYA)  
**Location:** `/Users/tukaramgore/Projects/atticus-mac-original`  
**Audit Date:** 2026-12-12  
**Auditor:** Kilo Chief Engineering Coordinator  

---

## 1. Project Overview

### 1.1 Current Identity
- **Name:** Atticus (macOS AI assistant)
- **Primary Language:** Python (atticus.py - 10,670 lines) + Swift (Atticus.swift - 11,480 lines)
- **UI Framework:** WebKit-based overlay (HTML/JS in `ui/`)
- **Target Platform:** macOS 26+ (Apple Silicon)
- **License:** MIT

### 1.2 Core Architecture
```
┌─────────────────────────────────────────────────────────────┐
│                    Atticus.app (Swift)                      │
│  • Global hotkey (⌃⌥Space) + fn dictation                   │
│  • On-device speech (Apple Speech + Whisper.cpp)            │
│  • WebKit overlay (ui.html + orbs.js + settings.html)       │
│  • ScreenCaptureKit + Vision + PDFKit + QuickLook           │
│  • Accessibility (AX) + AppleScript/JXA automation          │
└─────────────────────┬───────────────────────────────────────┘
                      │ stdin/stdout + env vars
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                   atticus.py (Python)                       │
│  • AI client orchestration (Claude Code, Codex, Devin, Pi)  │
│  • Multi-provider routing (Claude, custom servers, local)   │
│  • Tool gate (safe mode, approvals, sandboxing)             │
│  • Memory system (profile facts + rules + workflows)        │
│  • Background agents (Agents class)                         │
│  • Window management (--place, --front, --window)           │
│  • Browser automation (--web, --hands via AppleScript)      │
│  • Drawing/teaching on screen (--draw, --look)              │
│  • Dictation cleanup (AI-powered)                           │
│  • Meeting Copilot (live transcription + summaries)         │
│  • Watch/routines (scheduled background tasks)              │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Existing Features Inventory

### 2.1 Voice & Speech (✅ OPERATIONAL)
| Feature | Implementation | Status |
|---------|---------------|--------|
| Hold-to-talk hotkey | Swift + Apple Speech | ✅ |
| Press-to-toggle mode | Swift | ✅ |
| Wake word ("Atticus") | Swift + on-device | ✅ |
| Dictation (fn key) | Swift + Apple Speech | ✅ |
| Dictation cleanup | Python + AI | ✅ |
| Whisper.cpp fallback | Swift + whisper.cpp | ✅ |
| Speech synthesis | Swift (AVSpeechSynthesizer) | ✅ |
| Multi-language support | Settings → General | ✅ |

### 2.2 AI Provider System (✅ OPERATIONAL)
| Provider | Models | Status |
|----------|--------|--------|
| Claude Code (Anthropic) | Haiku, Sonnet, Opus | ✅ Primary |
| Codex CLI (OpenAI) | Codex models + reasoning | ✅ |
| Devin CLI | Devin models | ✅ |
| Pi | Pi models | ✅ |
| Custom server (Anthropic-compatible) | Any /v1/models | ✅ |
| Local servers (Ollama, LM Studio, llama.cpp, vLLM) | Auto-discovered | ✅ |

**Routing Modes:** Cheapest / Balanced / Most Capable  
**Model Selection:** Per-task (easy→Haiku, show→draw model, work→work model)

### 2.3 Memory System (✅ OPERATIONAL)
| Component | Storage | Features |
|-----------|---------|----------|
| Profile facts | `~/.config/atticus/me.json` | Categories, sources, sensitive masking, AI import |
| Rules | `~/.config/atticus/memory.md` | Learned shortcuts, procedures, deduplication |
| Workflows | `~/.config/atticus/workflows.json` | Historical guidance, replayable commands |
| Chats | `~/.config/atticus/chats.json` | Q/A history (opt-in) |
| Recent asks | `~/.config/atticus/recent.jsonl` | Last 10 min context |

### 2.4 Screen & Visual Intelligence (✅ OPERATIONAL)
| Feature | Implementation |
|---------|---------------|
| Screenshot capture | ScreenCaptureKit (--look) |
| Point at screen | Mouse trail + crop |
| Draw on screen | Quartz overlay + JSON shapes |
| Teach/explain with drawings | Inline [DRAW:] tags streaming |
| Window text reading | AX + DOM + OCR fallback (--window) |
| Screen context in prompts | Automatic front-window summary |

### 2.5 Window & App Automation (✅ OPERATIONAL)
| Capability | Command |
|------------|---------|
| Move/resize windows | `--place <app> <left|right|full|center> <screen>` |
| Bring app forward | `--front <app> [tab words]` |
| Open behind | `--show --bg <url|path|app>` |
| Native clicks/types | `--hands see|menu|click|scroll|type|drag|press|wait` |
| Web actions | `--web click|fill|type-after|read` |
| Read window text | `--window [app] [--offset N] [--ocr]` |

### 2.6 Background Agents (✅ OPERATIONAL)
| Feature | Implementation |
|---------|----------------|
| Task queue | Agents class (max 3 concurrent) |
| Persistent state | Per-task directory + state.json |
| Resume after restart | Automatic recovery |
| User steering | "Tell the X agent to..." |
| Connectors | MCP via Claude.ai proxy |
| Approval system | Per-task allow/deny + "always for this task" |
| Learning | Shortcuts + workflows from completed tasks |

### 2.7 Browser Automation (✅ OPERATIONAL)
| Feature | Implementation |
|---------|----------------|
| Chrome/Safari/Edge/Arc | AppleScript + JavaScript injection |
| Protocol detection | Live probe (chromium vs webkit) |
| Agent isolation | Separate browser window per task |
| Page reading | DOM + accessibility tree |
| Click/fill/type | JavaScript execution in target tab |

### 2.8 Meeting Copilot (✅ OPERATIONAL)
| Feature | Implementation |
|---------|----------------|
| Live transcription | Apple Speech (on-device) |
| Speaker diarization | Basic (per-app audio) |
| AI summaries | Claude post-meeting |
| Local archive | `~/.config/atticus/meetings/<id>/` |
| Search/history | `--meeting-history` |

### 2.9 Watch & Routines (✅ OPERATIONAL)
| Feature | Implementation |
|---------|----------------|
| Window watching | `--watch <app> <title> <gone|shows|settled> <phrase>` |
| Command watching | `--watch cmd '<shell test>'` |
| Scheduled routines | `--routine add time HH:MM daily|weekdays` |
| Interval routines | `--routine add interval SECONDS` |
| Background execution | No AI while waiting |

### 2.10 Security & Privacy (✅ OPERATIONAL)
| Mechanism | Implementation |
|-----------|----------------|
| Safe mode | Default-on, Claude Code sandbox |
| Approval gate | PreToolUse hook (60s timeout) |
| Risky command detection | Regex patterns (delete, send, buy, write, system) |
| Hard denials | `rm`, `sudo`, `dd`, `diskutil`, `shutdown`, `git push` |
| File sandbox | Scratch folder only (safe mode) |
| Credential handling | Keychain, env vars, never in logs |
| Anonymous telemetry | PostHog (opt-out, no content) |

---

## 3. Architecture Analysis

### 3.1 Strengths
1. **Single-file Python brain** - Easy to audit, no dependency hell
2. **Offline-first** - Works without cloud (local models, instant commands)
3. **Privacy-focused** - Speech on-device, no screen/content in telemetry
4. **Mature agent system** - Persistent, resumable, steerable background tasks
5. **Rich macOS integration** - Deep Accessibility, ScreenCaptureKit, AppleScript
6. **Provider flexibility** - 5+ AI clients + custom/local servers
7. **Comprehensive test suite** - 100+ test files, selftest in main()

### 3.2 Technical Debt & Gaps

#### 3.2.1 Code Organization
- **Monolithic atticus.py** (10,670 lines) - Hard to maintain, test in isolation
- **Mixed concerns** - System prompt, tools, agents, memory, UI protocol all in one file
- **No type hints** - No static analysis, harder refactoring
- **Global state** - Heavy use of `os.environ` for inter-component communication

#### 3.2.2 Missing SIYA Requirements (from Master Prompt)
| SIYA Requirement | Current Status | Gap |
|------------------|---------------|-----|
| NVIDIA NIM first-class provider | ❌ Not implemented | Need NIM adapter |
| Multi-agent collaboration | ⚠️ Single-agent only | No agent-to-agent communication |
| Semantic memory retrieval | ❌ FTS5 only | No vector embeddings |
| Cross-platform (Win/Linux/iOS/Web) | ❌ macOS only | Swift UI is macOS-only |
| Software engineering agent | ⚠️ Partial | Can run tools but no repo understanding |
| GitHub integration | ❌ Not implemented | No MCP GitHub server |
| Document intelligence (PDF/DOCX/XLSX) | ⚠️ Partial | PDFKit only, no OCR pipeline |
| Image understanding | ❌ Not implemented | No vision model integration |
| Proactive automation | ⚠️ Watch/routines only | No conditional/event-driven |
| MCP ecosystem | ❌ Not implemented | Only Claude.ai connectors |
| Advanced reasoning (planning, decomposition) | ❌ Not implemented | Single-turn + continuation only |

#### 3.2.3 Performance Concerns (8GB M1)
- **No model memory management** - No lazy loading, unloading
- **Concurrent agent limit hardcoded** - Max 3, no dynamic adjustment
- **No resource monitoring** - No memory/CPU tracking
- **Screenshot temp files** - Cleaned on exit but accumulate during session

#### 3.2.4 Testing Gaps
- **No integration tests** for multi-provider fallback
- **No agent collaboration tests**
- **No memory persistence tests** across restarts
- **No security penetration tests**
- **No performance benchmarks**

---

## 4. Dependency Analysis

### 4.1 Runtime Dependencies
| Dependency | Purpose | Version Constraint |
|------------|---------|-------------------|
| Python 3.10+ | Core runtime | System |
| Claude Code | Primary AI client | User-installed |
| Codex CLI | Alternative AI | User-installed |
| whisper.cpp | Speech fallback | Homebrew |
| macOS 26+ | Platform APIs | Required |

### 4.2 Python Standard Library Only
**Zero external Python packages** - Excellent for deployment, security, size

### 4.3 Swift Frameworks
- Cocoa, Carbon, AVFoundation, Speech, WebKit, ScreenCaptureKit, Vision, PDFKit, QuickLookThumbnailing, UniformTypeIdentifiers, EventKit, CoreAudio, AudioToolbox, NaturalLanguage

---

## 5. File Ownership Map

| Directory/File | Owner Agent | Description |
|----------------|-------------|-------------|
| `atticus.py` | Backend + AI + Agent + Memory | **Monolith - needs decomposition** |
| `Atticus.swift` | Frontend/macOS | macOS app, overlay, speech |
| `ui/ui.html` | Frontend | Main overlay WebView |
| `ui/settings.html` | Frontend | Settings pages |
| `ui/agents.html` | Frontend | Agent workspace |
| `ui/meeting.html` | Frontend | Meeting Copilot |
| `ui/orbs.js` | Frontend | Thinking animation |
| `ui/web.js` | Browser | JavaScript injection |
| `ui/i18n.js` | Frontend | Internationalization |
| `tests/` | QA | 100+ test files |
| `docs/GUIDE.md` | Docs | User guide |
| `build.sh` | DevOps | Build script |
| `flake.nix` | DevOps | Nix flake |

---

## 6. Risk Register

| ID | Risk | Likelihood | Impact | Mitigation |
|----|------|------------|--------|------------|
| R1 | Monolith refactor breaks existing features | High | High | Incremental extraction with tests |
| R2 | NVIDIA NIM API changes | Medium | Medium | Adapter pattern, version pinning |
| R3 | 8GB M1 memory pressure | High | High | Lazy loading, concurrency limits |
| R4 | Swift UI not portable | High | High | Plan web/Electron alternative |
| R5 | Provider API breaking changes | Medium | High | Adapter abstraction layer |
| R6 | Security gate bypass | Low | Critical | Fuzz testing, audit logging |
| R7 | Agent state corruption on crash | Medium | High | Atomic writes, recovery logic |
| R8 | Prompt injection via web content | Medium | High | Sanitization, untrusted markers |

---

## 7. Task Dependency Graph

```
PHASE 6: Full Functional Integration
├── T6.1: Decompose atticus.py into modules (Backend)
├── T6.2: Implement NVIDIA NIM provider adapter (AI)
├── T6.3: Build provider registry & fallback system (AI)
├── T6.4: Implement semantic memory (vector + FTS5) (Memory)
├── T6.5: Integrate agent runtime with new architecture (Agent)
├── T6.6: Connect Swift UI to new Python modules (Frontend)
├── T6.7: Security verification & penetration testing (Security)
└── T6.8: End-to-end integration tests (QA)

PHASE 7: Production Hardening
├── T7.1: Reliability patterns (retry, circuit breaker) (Backend)
├── T7.2: Advanced reasoning (planning, decomposition) (Agent)
├── T7.3: Multi-agent collaboration protocol (Agent)
├── T7.4: Performance optimization & monitoring (QA)
├── T7.5: Security audit & hardening (Security)
└── T7.6: Memory consolidation & deduplication (Memory)

PHASE 8: Integrations
├── T8.1: MCP server framework (Automation)
├── T8.2: GitHub MCP integration (Automation)
├── T8.3: Filesystem MCP (Automation)
├── T8.4: Document processing pipeline (Multimodal)
├── T8.5: Productivity connectors (Automation)
└── T8.6: Development ecosystem tools (Software Eng)

PHASE 9: Multimodal Intelligence
├── T9.1: Voice streaming & cancellation (Multimodal)
├── T9.2: Image understanding (vision models) (Multimodal)
├── T9.3: OCR pipeline (Multimodal)
├── T9.4: PDF/DOCX/XLSX intelligence (Multimodal)
├── T9.5: Screen understanding (Multimodal)
└── T9.6: Cross-modal context fusion (Multimodal)

PHASE 10: Proactive Intelligence
├── T10.1: Conditional workflow engine (Automation)
├── T10.2: Event-triggered automation (Automation)
├── T10.3: Project monitoring & deadlines (Automation)
├── T10.4: Notification system (Automation)
├── T10.5: Recurring summaries (Automation)
└── T10.6: Workflow history & audit (Automation)

PHASE 11: Final Product Transformation
├── T11.1: Complete UI/backend integration (Frontend)
├── T11.2: Quality assurance & regression suite (QA)
├── T11.3: Privacy compliance verification (Security)
├── T11.4: Installation & backup system (DevOps)
├── T11.5: Release readiness & documentation (All)
└── T11.6: SIYA branding & rebrand (All)
```

---

## 8. Multi-Agent Work Allocation

| Agent | Phase 6 Tasks | Phase 7 Tasks | Phase 8 Tasks | Phase 9 Tasks | Phase 10 Tasks |
|-------|---------------|---------------|---------------|---------------|----------------|
| **Chief Architect** | T6.1, T6.5 | T7.2, T7.3 | T8.1 | T9.6 | T10.1 |
| **Backend Engineering** | T6.1, T6.5 | T7.1 | T8.1, T8.3 | - | T10.1 |
| **Frontend/macOS** | T6.6 | - | - | - | - |
| **AI/Model Engineering** | T6.2, T6.3 | - | - | T9.2 | - |
| **Autonomous Agent** | T6.5 | T7.2, T7.3 | - | - | T10.1, T10.2 |
| **Software Engineering** | - | - | T8.2, T8.6 | - | - |
| **Memory/Knowledge** | T6.4 | T7.6 | - | T9.4 | - |
| **Browser/Research** | - | - | - | T9.3 | T10.3 |
| **Multimodal** | - | - | T8.4 | T9.1, T9.2, T9.3, T9.4, T9.5 | - |
| **Automation/Integration** | - | - | T8.2, T8.3, T8.5 | - | T10.1-T10.6 |
| **Security** | T6.7 | T7.5 | - | - | T10.6 |
| **QA/Performance** | T6.8 | T7.4 | - | - | - |

**Concurrency Strategy (8GB M1):**
- Max 2 model-heavy tasks concurrent (AI + Multimodal)
- Backend/Frontend/Security/QA can run in parallel
- Use Git worktrees for conflicting changes

---

## 9. Implementation Sequence (Phase 6 Priority)

### Week 1-2: Foundation
1. **T6.1** - Decompose `atticus.py` into modules:
   - `siya/config.py` - Settings, paths, constants
   - `siya/providers/` - Provider registry, adapters (Claude, Codex, NIM, Local)
   - `siya/agents/` - Agent runtime, queue, state
   - `siya/memory/` - Profile, rules, workflows, semantic
   - `siya/tools/` - Tool definitions, gate, validation
   - `siya/security/` - Permissions, sandbox, audit
   - `siya/core/` - Main orchestration, routing

2. **T6.2** - NVIDIA NIM adapter:
   - Implement `NIMProvider` class
   - Model registry with capability detection
   - Health monitoring + fallback

### Week 3-4: Integration
3. **T6.3** - Provider registry & routing
4. **T6.4** - Semantic memory (SQLite + FTS5 + optional embeddings)
5. **T6.5** - Agent runtime integration
6. **T6.6** - Swift UI connection (WebSocket/stdio bridge)

### Week 5-6: Verification
7. **T6.7** - Security testing
8. **T6.8** - E2E tests for all acceptance criteria

---

## 10. Acceptance Criteria (Phase 6)

| # | Test | Status | Evidence Required |
|---|------|--------|-------------------|
| 1 | SIYA starts successfully | ❌ | Process launch + UI appears |
| 2 | User request → NVIDIA response | ❌ | Log showing NIM API call + response |
| 3 | Provider failure → fallback | ❌ | Simulated NIM down → local/Claude |
| 4 | Memory persists across restart | ❌ | Restart + query returns saved fact |
| 5 | Project info retrieval | ❌ | `--me find` returns project facts |
| 6 | Browser research → real URLs | ❌ | `--search` returns clickable links |
| 7 | Repo analysis | ❌ | Agent reads + summarizes codebase |
| 8 | Bug detection | ❌ | Introduced bug found + reported |
| 9 | Patch proposal | ❌ | Diff generated for test bug |
| 10 | Approval wait | ❌ | Gate shows Allow/Deny card |
| 11 | Patch application | ❌ | Approved diff applied |
| 12 | Test execution | ❌ | `python -m pytest` runs |
| 13 | Test failure reporting | ❌ | Failures shown in agent output |
| 14 | Project creation | ❌ | New dir + files created |
| 15 | Task cancellation | ❌ | Running agent stops on cancel |
| 16 | Failure recovery | ❌ | Agent restarts + continues |
| 17 | Offline operation | ❌ | Works with NIM down, local only |
| 18 | Unauthorized rejection | ❌ | `rm -rf` blocked by gate |
| 19 | Restart persistence | ❌ | Task state survives restart |

---

## 11. Immediate Next Steps

### Action 1: Repository Audit Complete ✅
**This report** serves as the baseline audit.

### Action 2: Start Independent Audits (Parallel)
- Backend audit: Module boundaries, coupling analysis
- Frontend audit: Swift/UI coupling, WebView protocol
- Provider audit: Current routing, extension points
- Security audit: Gate coverage, attack surface

### Action 3: Highest Priority Implementation
**T6.1 - Decompose atticus.py** - This unblocks all other work by creating clean module boundaries.

### Action 4: Integration & Testing
After T6.1-T6.3 complete, run integration tests continuously.

### Action 5: Phase-by-Phase Delivery
Produce verification reports after each phase with actual test evidence.

---

## 12. Configuration & Environment

### Required for Development
```bash
# Environment
export ATTICUS_DIR=~/Library/Caches/Atticus/test  # Isolated test config
export ATTICUS_POSTHOG_KEY=""  # Disable telemetry

# Run tests
python3 atticus.py --selftest
python3 -m unittest discover -s tests -v

# Build macOS app
./build.sh
```

### Key Paths
- User config: `~/.config/atticus/`
- Agent data: `~/.config/atticus/agents/`
- Memory: `~/.config/atticus/me.json`, `memory.md`, `workflows.json`
- Logs: `~/.config/atticus/log.jsonl`

---

## 13. Conclusion

The Atticus codebase is a **mature, functional macOS AI assistant** with sophisticated voice, vision, agent, and automation capabilities. It provides an excellent foundation for SIYA but requires:

1. **Architectural decomposition** - Break the monolith for maintainability
2. **NVIDIA NIM integration** - First-class provider per requirements
3. **Semantic memory** - Vector search + FTS5 hybrid
4. **Multi-agent collaboration** - Beyond single-agent background tasks
5. **Cross-platform vision** - Web/Electron for non-macOS
6. **Software engineering depth** - Repo understanding, GitHub integration
7. **Multimodal pipeline** - Vision, OCR, document intelligence
8. **Proactive automation** - Event-driven, conditional workflows

**Recommendation:** Begin with T6.1 (decomposition) immediately, as it enables parallel workstreams and reduces integration risk. Use the existing test infrastructure (`--selftest`, unittest) for regression protection throughout.

---

*Report generated by Kilo Chief Engineering Coordinator*  
*Next: Parallel audit tasks → T6.1 decomposition*