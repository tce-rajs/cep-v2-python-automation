# Independent Technical Review – Frontend, API & Backend Observability Plan

**Scope:** Read-only architectural and feasibility review of the proposed 9-phase Frontend, API & Backend Observability Plan for `D:\Projects\cep-v2-python-automation` (213 current tests: 172 baseline + 41 expansion, QA & Ultra environments).

---

## 1. Overall Verdict

**Verdict: Approved with Changes**

The existing framework (`conftest.py`, `utils/report_builder.py`, `utils/ui_mode.py`, `config/test_data.py`) already has a working foundation for passive `console`, `pageerror`, `response`, and `requestfailed` capture plus Playwright tracing and failure-moment screenshots. However, **three critical adjustments** are required before implementation:
1. **Re-order Phases:** Move **Reporting Compatibility & Redaction** before **Action-to-API Correlation**, and decouple **Backend Integration (Phase 5)** from the core Playwright rollout (it depends on backend-team `X-Request-ID` / `Server-Timing` headers).
2. **Fix Security & Coverage Gaps First:** `config/test_data.py::redact_secrets()` is currently **not applied** to `network_logs`, `console_logs`, or `evidence.json` in `conftest.py`, and direct-launch tests (`test_03`, `test_04`, `test_13`) bypass the `client` fixture's listeners entirely.
3. **Bound Collection Overhead:** Do not collect response bodies on passing tests or large/binary assets (PDF/video/images); collect metadata + `request.timing` passively, and capture JSON error bodies only for `status >= 400` or explicit API validation tests.

---

## 2. Current Architecture Compatibility

| Framework Area | Current Implementation | Compatibility & Gaps |
|---|---|---|
| **Network Events** | `conftest.py` (`L235–267`) attaches `page.on("response")` and `page.on("requestfailed")` inside the `client` fixture. | **Partial:** Captures `status`, `method`, `type`, `url`, but lacks `request.timing`, `duration_ms`, `requestfinished` completion, and `request_id`. |
| **Multi-Window & Electron Main Process** | Listeners attach only to `app_client.page` (the Teach webview window). | **Gap:** Misses popup windows (e.g., Print preview in `test_tm_pdf_06`), `app.asar` shell window calls, and Electron main-process `net.request` / auto-updater traffic. Moving to `app_client.context.on("response")` covers all renderer windows; main-process calls require Electron instrumentation. |
| **WebSocket Traffic** | Not monitored in `conftest.py`. | **Supported via Playwright:** `page.on("websocket")` can log `framesent` / `framereceived` / `close` metadata passively. |
| **Direct-Launch Tests** | `test_03` (`test_tm_wlb_01`), `test_04` (`test_st_wb_01/02`, `test_smk_wb_21/22/32/38`), `test_13` (`test_st_jrn_01`) call `launch_electron_client(pw)` directly. | **Gap:** Bypass `client` fixture completely — zero `console_logs`, `network_logs`, or `tracing` are collected for these tests. Extracting an `attach_observability(page, node)` helper in `conftest.py` resolves this cleanly. |
| **Auth & Session Handling** | `test_16_session_continuous.py` tracks `/sso/extend`, `/sso/token`, `/sso/revoke`, and `ctoken` via `page.on("request")` / `page.on("response")`. | **Compatible:** Passive `context`-level monitoring must use read-only listeners and never intercept/mutate `/sso/*` headers unless inside explicit Phase 8 fault tests. |
| **Single-Worker & Env Switching** | Enforced in `conftest.py::pytest_configure` (`L64–70`) and `run_suite.py` (`L205–207`); `utils/env_switcher.py` switches QA/Ultra/localhost. | **Compatible:** Single-worker execution eliminates cross-worker log interleaving; baselines must be keyed by `get_env_name()` (`qa` vs `ultra`). |
| **Tracing & Failure Evidence** | `conftest.py` captures `failure-moment.png` in `pytest_runtest_makereport` (`L133–153`), `trace.zip` and `evidence.json` (`L281–348`), then runs `_cleanups` and `app_client.close()`. | **Compatible:** Adding timing/correlation metadata to `evidence.json` and `LAST_RESULTS_FILE` preserves evidence ordering before teardown. |

---

## 3. Technical Feasibility Matrix

| Proposed Capability | Feasibility Classification | Reasoning & Code Basis |
|---|---|---|
| Passive HTTP request/response status, URL, method, duration, and `requestfailed` | **Fully supported by existing framework** | `conftest.py` (`L235–267`) already captures `response` & `requestfailed`; adding `requestfinished` + `request.timing` requires ~20 lines. |
| Frontend `console.error`, `pageerror`, and renderer crash capture | **Fully supported by existing framework** | Already wired in `conftest.py` (`L222–247`) via `page.on("console")` & `page.on("pageerror")`. |
| WebSocket frame metadata & timing (`framesent` / `framereceived`) | **Supported with additional implementation** | Playwright Python supports `page.on("websocket")`; needs a lightweight passive listener with size caps. |
| Action-to-API correlation (mapping `log_step()` to triggered API calls) | **Supported with additional implementation** | `conftest.py::log_step()` (`L94–108`) already timestamps steps in `.current_test.json`; correlating request timestamps `[step_start, step_end]` or attaching an active-step tag is straightforward. |
| API functional & schema validation (status + JSON structure + error body) | **Supported with additional implementation** | Can validate `response.json()` for targeted `xhr`/`fetch` endpoints on error (`>= 400`) or in dedicated API-contract assertions. |
| Controlled fault injection (offline, 503, timeout, slow response) | **Fully supported by existing framework** | Already proven in `tests/test_15_action_island.py` (`test_island_04b`, `test_island_07`) and `tests/test_18_reliability_and_performance.py` (`test_rel_01`–`03`). |
| Electron main-process network & IPC observability | **Requires Electron/application instrumentation** | Playwright `BrowserContext` listeners only observe renderer traffic, not Node/main-process `net` calls inside `Tata ClassEdge School.exe`. |
| Frontend long-task / Angular digest / memory metrics | **Supported with additional implementation** *(or app instrumentation)* | `PerformanceObserver` (`longtask`, `paint`) can be injected via `context.add_init_script()`, though Angular-specific zone metrics require app hooks. |
| Backend log correlation (`X-Request-ID`, `traceparent`, `Server-Timing`, DB latency) | **Requires backend-team support** | Playwright cannot inspect server-side CPU, queue wait, or SQL query durations unless the CEP backend emits `Server-Timing` / `X-Request-ID` headers and exposes log/APM access. |
| Automatic root-cause proof of DB vs backend code slowness from client alone | **Not currently feasible** | Without `Server-Timing` or backend APM traces, client TTFB (`responseStart - requestStart`) only isolates server+network wait from frontend rendering. |

---

## 4. Reporting Compatibility (`utils/report_builder.py` & `utils/ui_mode.py`)

`utils/report_builder.py` and `utils/ui_mode.py` depend on stable JSON contracts in `reports/.last_run_results.json` and `reports/<run>/evidence/<test>/evidence.json`.

- **Safe Additive Extensions (Non-Breaking):**
  - Keep existing fields unchanged: `status`, `method`, `type`, `url` in `network_logs`; `console_logs`, `console_errors`, `failed_requests`, `page_errors`, `steps`, `error`.
  - Add optional fields per network entry: `duration_ms`, `ttfb_ms`, `dns_ms`, `connect_ms`, `step_label`, `request_id` (from response header if present).
  - Add an optional `diagnostics_summary` object in `evidence.json` (`slowest_requests`, `api_error_count`, `frontend_error_count`, `suspected_layer`).
- **Preserving Existing Report Features:**
  - `classify_failure()` (`utils/report_builder.py:82–99`) can optionally inspect `diagnostics_summary` while retaining its current 4 categories (`Environment / Server`, `Automation / Selector / Timeout`, `Test Data`, `Product Defect`) so `history.json` trend charts remain consistent.
  - `run_suite.py` (`L237–253`) interrupted-run handling (`run_type="interrupted"`), `failure-moment.png`, `trace.zip`, and `LATEST-*-RUN-REPORT.md` remain completely unaffected if all new fields use `.get(...)` defaults.

---

## 5. Performance, Security & Reliability Risks

| Risk | Cause | Practical Safeguard |
|---|---|---|
| **Sensitive data leakage in reports** | `redact_secrets()` (`config/test_data.py:107`) is not called on `network_logs`, `console_logs`, `url` query strings, or `evidence.json`. | Run `redact_secrets()` on every URL, console message, error body, and header before appending to `network_logs` / `console_logs` / `evidence.json`. |
| **Test slowdown & memory bloat** | Calling `await response.body()` / `response.json()` on every passing request (especially PDFs, videos, SVGs, bundles). | Only read response bodies when `status >= 400` and `content-type` includes `json`/`text`, capped at `2 KB` per body. |
| **Teardown hangs from async body reads** | Reading `response.text()` during `page` close or after Electron renderer teardown. | Guard body reads with `try/except`, skip binary/media MIME types, and detach listeners before `app_client.close()`. |
| **Truncated history in long tests** | `conftest.py` slices `[-40:]` for `network_logs`/`console_logs` (`L190, L342`), losing early auth/load requests in `test_16` (15m) or `test_18`. | Store a bounded summary (`total_requests`, `slowest_top_5`, `all_4xx_5xx`, plus `recent_30`) instead of dropping errors/slow calls. |
| **Duplicate records across redirects / retries** | Counting both intermediate 302s and final 200s, or multiple `page.on` registrations on reused pages. | Key in-flight requests by Playwright `id(request)` and register listeners once per `page` via a `_obs_attached` guard. |
| **Missing requests in popups/direct-launch tests** | `app_client.page.on(...)` misses Print preview pages and `launch_electron_client(pw)` tests. | Attach listeners at `context` level (`context.on("response")`) and provide a shared helper for direct-launch tests. |

---

## 6. Diagnostic Attribution Accuracy (Frontend vs API vs Network vs Backend vs DB)

A slow API response or test timeout **must not** automatically be blamed on the backend. Attribution requires multi-signal triangulation using Playwright's `request.timing`:

| Layer | Observable Signal | Required Evidence |
|---|---|---|
| **Network / DNS / TLS** | High `domainLookupEnd - domainLookupStart`, `connectEnd - connectStart`, `secureConnectionStart`, or `net::ERR_*` in `requestfailed`. | `request.timing` network phase > baseline (`> 300ms`) or OS/network disconnect. |
| **API / Payload Transfer** | Low TTFB (`responseStart - requestStart`), high download (`responseEnd - responseStart`), or 4xx contract mismatch. | Large `content-length` + long `receive` phase, or 400/404/422 payload error. |
| **Backend / Server** | High TTFB (`responseStart - requestStart`) with normal DNS/TLS, or 500/502/503/504 status. | `ttfb_ms` above environment P95 baseline + `X-Request-ID` / server log error. |
| **Database** | High backend TTFB specifically on DB-backed endpoints (`/serve/wb`, `/playlist`, `/qb`). | **Requires backend `Server-Timing` (`db;dur=...`) or backend APM/slow-query log** correlated via `X-Request-ID`. |
| **Frontend Rendering / UI** | All API calls return `200` within baseline, yet UI locator times out or `step_duration >> sum(api_durations)`. | `pageerror` / `[ERROR]` console log, Long Task > `200ms`, or Angular spinner stuck after API `200`. |
| **Multi-Factor** | High TTFB **plus** frontend `pageerror` or retry storm. | Report both primary signals (`API 503` + `Frontend unhandled rejection`) rather than forcing a single guess. |

---

## 7. Missing Requirements Identified in the Plan

1. **Secret Redaction Enforcement:** Wiring `redact_secrets()` into `conftest.py` before any observability data is persisted (especially for `ctoken`, PINs, and `/sso/token` payloads).
2. **Direct-Launch Test Coverage:** Refactoring `attach_observability` so `test_03`, `test_04`, and `test_13` direct-launch tests are monitored identically to `client` fixture tests.
3. **Environment-Specific Baseline Storage:** Separate baseline JSON files (`config/baselines_qa.json`, `config/baselines_ultra.json`) with P50/P95 thresholds rather than hardcoding single numbers across QA (cloud) and Ultra (LAN `172.18.2.85`).
4. **Feature Flag / Opt-In Controls:** Environment toggle (e.g., `OBS_CAPTURE_BODIES=0/1`, `OBS_WS=0/1`) so heavy diagnostics can be disabled during 40-minute session tests (`test_16`).
5. **Cleanup & Error-Log Separation:** Distinguishing expected fault-injection errors (e.g., `test_island_04b`, `test_rel_02`, `test_rel_03` intentional 503/abort) from genuine unexpected failures so `failed_requests` does not misclassify controlled fault tests.

---

## 8. Backend-Team Dependencies (for Phase 5)

Phase 5 cannot be completed by QA automation alone; it requires the CEP backend team to provide:
1. **`X-Request-ID` / `traceparent` Response Header** on all `/tce-teach-api/*`, `/plan/*`, and `/sso/*` responses.
2. **`Server-Timing` Header** (e.g., `app;dur=42, db;dur=18`) on key endpoints to separate application processing from DB query time without log scraping.
3. **Read-only Log / APM Query Access** (or structured correlation endpoint) in QA and Ultra for failed request IDs.

---

## 9. Recommended Implementation Sequence & Pilot Workflow

The proposed 9 phases should be **re-sequenced** so value is delivered incrementally without risking the 172-test baseline:

1. **Phase 1 – Audit & Security Redaction (`conftest.py` + `test_data.py`):** Audit existing listeners, extract `attach_observability(context, node)` for direct-launch tests, and enforce `redact_secrets()`.
2. **Phase 2 – Passive Timing & WebSocket Metadata:** Add `requestfinished` + `request.timing` (`dns`, `connect`, `ttfb`, `receive`, `total_ms`) and bounded error-body capture (`>= 400` JSON only).
3. **Phase 3 – Action-to-API Correlation:** Tag requests with active `log_step()` label and compute `step_duration` vs `api_duration` gap.
4. **Phase 4 – Diagnostic Reporting (`report_builder.py` & `ui_mode.py`):** Surface `slowest_requests` and `suspected_layer` in `evidence.json`, `evidence/index.html`, and UI Mode.
5. **Phase 5 – Pilot Validation (Small Controlled Scope):** Run pilot on **10 representative tests** across `test_02` (auth), `test_04` (board save), `test_06` (playlist), `test_07` (video), and `test_11` (upload) on both **QA** and **Ultra**; verify `< 5%` overhead, zero teardown hangs, and zero leaked secrets.
6. **Phase 6 – Full-Suite Rollout (172+ tests) & Separate QA/Ultra Baselines:** Capture P50/P95 baselines per environment after pilot sign-off.
7. **Phase 7 – API Functional Validation & Controlled Fault Tests:** Expand `test_18` and schema assertions once passive baselines are stable.
8. **Phase 8 – Backend Integration (Parallel / Optional):** Enable `X-Request-ID` / `Server-Timing` correlation once backend team exposes headers.

Stopping here as requested. Ready for your review before any observability implementation begins.
