# CEP v2 Python Playwright – Coverage Expansion Plan (15 Gaps)

## Scope & Objective
This documentation defines **implementation-ready test cases** to close the **15 identified automation coverage gaps** across the Tata ClassEdge School (`CEP v2`) Python Playwright + Electron suite (`D:\Projects\cep-v2-python-automation`), aligned with the JavaScript reference (`D:\Projects\cep-v2-test-case-rebuild`) and the current **172-test baseline**.

> **Phase Notice:** This is a **test-case preparation phase only**. No Python test files, page objects, fixtures, or configurations have been modified or executed.

---

## Documentation Index
- [coverage-matrix.md](file:///d:/Projects/cep-v2-python-automation/docs/coverage-expansion/coverage-matrix.md) — Maps all 15 gaps to existing 172-test coverage, missing scenarios, proposed test IDs, priorities, and automation feasibility.
- [01-whiteboard-test-cases.md](file:///d:/Projects/cep-v2-python-automation/docs/coverage-expansion/01-whiteboard-test-cases.md) — Gaps 1–5 (Magnet Tool, Notice/Area Select, Resize & Rotate, Additional Shapes, Complete Text Formatting).
- [02-playlist-and-resource-test-cases.md](file:///d:/Projects/cep-v2-python-automation/docs/coverage-expansion/02-playlist-and-resource-test-cases.md) — Gaps 6–9 (Playlist Reorder, Audio-only Resources, Annotation on Players, Reset Playlist Confirm/Cancel).
- [03-device-and-session-test-cases.md](file:///d:/Projects/cep-v2-python-automation/docs/coverage-expansion/03-device-and-session-test-cases.md) — Gaps 10–11 (Touch/IFP Interactions, Concurrent/Multi-Device Sessions).
- [04-reliability-and-performance-test-cases.md](file:///d:/Projects/cep-v2-python-automation/docs/coverage-expansion/04-reliability-and-performance-test-cases.md) — Gaps 12–14 (Network Resilience, Whiteboard Save Failure Recovery, Performance Edge Cases).
- [05-ebook-test-cases.md](file:///d:/Projects/cep-v2-python-automation/docs/coverage-expansion/05-ebook-test-cases.md) — Gap 15 (E-Book Zoom & Search).

---

## Coverage Summary

| Category | Gaps Covered | Proposed New Test Cases | Fully Automatable | Controlled Conditions | Manual IFP Required |
|---|---|---:|---:|---:|---:|
| **A. Whiteboard** | Gaps 1–5 | 10 | 10 | 0 | 0 |
| **B. Playlist & Resources** | Gaps 6–9 | 8 | 7 | 1 | 0 |
| **C. Device & Session** | Gaps 10–11 | 5 | 0 | 3 | 2 |
| **D. Reliability & Performance** | Gaps 12–14 | 6 | 1 | 5 | 0 |
| **E. E-Book** | Gap 15 | 3 | 3 | 0 | 0 |
| **Total** | **15 Gaps** | **32** | **21** | **9** | **2** |

---

## Quality & Design Principles
1. **No Duplicates:** Every proposed test complements (rather than repeats) the existing 172 tests.
2. **Behavioral & Persistence Assertions:** Tests verify actual DOM/SVG/API/persisted state after save or reload, never just UI element visibility.
3. **No Silent-Pass Guards:** All assertions are unconditional; build-gated features are explicitly flagged for product/build confirmation.
4. **Reliable Cleanup:** Every test creating board strokes, text boxes, shapes, or playlist items registers cleanup via `cleanup(...)` before mutation.
5. **Realistic Feasibility:** Multi-touch and palm rejection are classified as **Manual IFP Validation Required** rather than faked with desktop mouse events.
