# RTVS2 Technical Debt and Risk Register

## Assessment approach

This is a static, source-grounded engineering review of branch `bug-fixes` at `a5e54661bc43cbb6b39e8cb23f178b60951cec82` on 2026-12-22. No live application, test suite, release workflow, customer data, or production system was used. Severity is a prioritization aid, not a statement of exploitability. Findings are classified as **CONFIRMED** when the behavior is directly visible in source, **RISK** when impact depends on execution context, and **IMPROVEMENT** where evidence indicates maintainability/coverage work rather than a defect.

## Prioritized findings

### RTVS-TD-01 - Debug entry point raises immediately

- **Priority:** P1 / High
- **Classification:** CONFIRMED defect
- **Evidence:** `run_debug.py:1-3` creates a dictionary with one key and immediately indexes a different, absent key.
- **Impact:** Running the documented debug entry point terminates with `KeyError` before any useful debug behavior.
- **Recommendation:** Replace the inconsistent lookup with validated input/configuration or remove the stale entry point; add a safe unit test that checks its intended input behavior.

### RTVS-TD-02 - Browser tab helper always reports failure

- **Priority:** P1 / High
- **Classification:** CONFIRMED defect
- **Evidence:** `core/base_page.py:320-329` closes the current tab, calls `switch_tab`, sleeps, and unconditionally returns `False`.
- **Impact:** Callers cannot distinguish a successful switch from failure using the return value.
- **Recommendation:** Return the actual switch result or define a clear exception/return contract; test successful and failed target-tab transitions with a mocked driver.

### RTVS-TD-03 - Selenium helpers can hide interaction failures

- **Priority:** P1 / High
- **Classification:** CONFIRMED behavior; impact is a reliability risk
- **Evidence:** `core/base_page.py:59-84` catches broad exceptions around clickability and normal click, then falls back to direct lookup and JavaScript click. Boolean helpers at `116-158` also convert broad exceptions into `False`.
- **Impact:** A stale, intercepted, non-interactable, or otherwise broken interaction can be converted into a successful-looking action or a generic false result. This weakens diagnostic quality and can create false positives.
- **Recommendation:** Catch only expected Selenium exceptions, preserve the original error when fallback is not explicitly justified, and make any known fallback bounded, observable and separately testable. Prefer waiting for the correct interactable state.

### RTVS-TD-04 - MFA profile update interpolates SQL values

- **Priority:** P1 / High
- **Classification:** CONFIRMED unsafe SQL construction; exploitability/context not assessed
- **Evidence:** `config/rtvsdb.py:552-570` constructs profile/MFA update SQL using interpolated values rather than binding both values as parameters.
- **Impact:** Quotes or malformed values can break updates; untrusted input reaching the call would also create an injection risk.
- **Recommendation:** Use placeholders for every SQL value and test with quote-containing synthetic profile/timestamp strings. Keep this as a source correction, not a reason to inspect production records.

### RTVS-TD-05 - Live environment is the default configuration

- **Priority:** P1 / High
- **Classification:** CONFIRMED default; operational risk
- **Evidence:** `core/config.py:49,86` defaults `BASE_URL` to the Cozeva production URL and `TEST_ENV` to `PROD`; `rtvs_tests.py:24-113` is a direct browser/login workflow and includes fixed navigation/customer selection behavior.
- **Impact:** Misconfigured or accidental invocation can target a live application. The repository instructions require explicit approval for live tests and application mutations.
- **Recommendation:** Add an explicit preflight/confirmation boundary in execution flows and require a deliberately selected approved environment; do not silently infer that production is safe. Keep all new tests offline/mock-first.

### RTVS-TD-06 - Test suite is not executed in CI

- **Priority:** P1 / High
- **Classification:** CONFIRMED validation gap
- **Evidence:** `.github/workflows/build-python-app.yml` installs dependencies, verifies Selenium imports and builds PyInstaller; no pytest command is present. Package/runtime behavior is therefore not exercised by this workflow.
- **Impact:** Test collection failures, marker/package drift, test regressions, and many runtime defects can pass CI while the executable builds.
- **Recommendation:** Add a safe CI tier for syntax, marker consistency and test collection using mocks/non-live fixtures. Keep live Cozeva validation in an explicitly authorized separate workflow.

### RTVS-TD-07 - Test package and marker registries have drifted

- **Priority:** P2 / Medium
- **Classification:** CONFIRMED configuration inconsistency
- **Evidence:** `pytest.ini:22-43`, `conftest.py:231-244`, and `assets/test_packages.json:1-95` contain overlapping package/marker declarations. `CozevaComboPack2` is used by tests and registered as a marker but absent from JSON; DATA package names appear in JSON but not marker registrations; home-page marker groups are not package entries.
- **Impact:** GUI selection, marker selection and documentation can expose different test collections or omit tests unexpectedly.
- **Recommendation:** Establish a single authoritative schema or add a consistency check that validates GUI package entries against pytest markers and test usage.

### RTVS-TD-08 - Chart-review detector class is duplicated

- **Priority:** P2 / Medium
- **Classification:** CONFIRMED duplication
- **Evidence:** A `CozevaChartReviewPage` declaration appears in `cozeva_chart_review_page.py` and is repeated in nine other app-module files (see `RTVS2_TEST_CATALOG.md`).
- **Impact:** The same page concept has multiple definitions that can drift; imports may select different implementations depending on module.
- **Recommendation:** Keep one canonical implementation and import it where needed, after checking public import compatibility and package discovery.

### RTVS-TD-09 - Partial-wait behavior is ambiguous in shared helpers

- **Priority:** P2 / Medium
- **Classification:** CONFIRMED implementation; reliability risk
- **Evidence:** `BasePage.find_element/find_elements` wait for presence only when searching from the driver, while root-element searches ignore `timeout` (`core/base_page.py:36-57`). `ajax_preloader_wait` waits for disappearance only if a preloader appears during a short appearance window (`207-283`).
- **Impact:** The same helper may wait or return immediately depending on root; a fast/asynchronous preloader can be missed, and callers may proceed before the actual page state is ready.
- **Recommendation:** Document and test root-vs-driver semantics; prefer waits on specific destination/readiness elements and make appearance optionality explicit.

### RTVS-TD-10 - Screenshot/configured output paths are inconsistent

- **Priority:** P2 / Medium
- **Classification:** CONFIRMED path discrepancy; privacy risk depends on use
- **Evidence:** `Config.SCREENSHOTS_DIR` is configurable (`core/config.py:99-101,134-135`), while `Helpers.take_screenshot()` writes to relative `screenshots/` under the current working directory (`core/helpers.py:13-35`). Report GUI handlers also construct output paths independently of `REPORTS_DIR` (`config/controller_gui.py:2628-2718`).
- **Impact:** Screenshots/reports may land in an unexpected or repository-local directory, bypass intended data-root policy or be picked up by source control. Screenshots from healthcare workflows can contain sensitive data.
- **Recommendation:** Route output through the configured directories, make destinations explicit, and enforce redaction/approval before screenshot capture.

### RTVS-TD-11 - SQLite connection lifetime may be incomplete in lane building

- **Priority:** P2 / Medium
- **Classification:** RISK (close not evident in inspected function)
- **Evidence:** `core/rtvs_runner.py:115-124` opens `RTVSDB()` for role lookup; no close was evident along this function path in the inspected implementation.
- **Impact:** Repeated lane construction may retain connections/locks longer than intended.
- **Recommendation:** Use a context manager or `try/finally` close pattern and test cleanup on both successful and failed role lookup.

### RTVS-TD-12 - Environment/configuration definitions exceed confirmed consumers

- **Priority:** P2 / Medium
- **Classification:** CONFIRMED declared values; consumer status UNKNOWN
- **Evidence:** `core/config.py:89-104` declares `PAGE_LOAD_TIMEOUT`, `IMPLICIT_WAIT`, `REASON_FOR_LOGIN`, `SCREENSHOT_ON_FAILURE`, `LOG_LEVEL` and other values. Consumers for several were not established in the audit. `Config` reads values at class initialization while `get_credentials()` re-reads selected environment keys (`127-131`).
- **Impact:** Operators may assume a setting works when it is unused, or encounter inconsistent precedence.
- **Recommendation:** Trace every setting, remove obsolete keys or wire them consistently, and document precedence and validation.

### RTVS-TD-13 - Python support and dependency compatibility are underspecified

- **Priority:** P2 / Medium
- **Classification:** DOCUMENTED discrepancy
- **Evidence:** README says Python 3.8+ (`README.md:22`); workflow uses Python 3.14 (`.github/workflows/build-python-app.yml:18,34`). Runtime/development requirements are unpinned and current CI has no version matrix.
- **Impact:** The supported minimum and dependency compatibility range are unclear; local behavior can differ from packaged CI.
- **Recommendation:** Declare a tested support range based on actual runtime validation and use CI to exercise the supported interpreter(s), without introducing arbitrary obsolete pins.

### RTVS-TD-14 - Feature tests may mutate external state

- **Priority:** P1 / High operational caution
- **Classification:** CONFIRMED test intent; live impact not executed
- **Evidence:** `FileUploadFeaturePage` exposes ticket creation, deletion, attachments and replies (`pages/cozeva_file_upload_feature_page.py:243-908`); export tests submit/inspect/download exports; HCC validation writes workbooks. Tests use authenticated session fixtures.
- **Impact:** Running tests can create/delete application records, request exports, download data or produce sensitive local artifacts.
- **Recommendation:** Add explicit live-run allowlisting and synthetic/de-identified test data; inspect target tests/fixtures before every live invocation and obtain approval for environment/account/scope.

### RTVS-TD-15 - Documentation and implementation differ

- **Priority:** P3 / Low to Medium
- **Classification:** CONFIRMED documentation drift
- **Evidence:** README describes Python 3.8+ and a simpler project layout; the build workflow targets 3.14 and includes a larger package set. `config/template/README.md` references `report.html` while `ReportGenerator` uses `report_template_combinedco.html`. `WHYRTVS2.md` presents some parallelism/architecture as goals rather than verified implementation.
- **Impact:** Contributors can follow stale setup, packaging or template instructions.
- **Recommendation:** Update docs from current source/workflow and label roadmap/intent separately from implemented behavior.

### RTVS-TD-16 - Dynamically generated case IDs prevent exhaustive static reconciliation

- **Priority:** P3 / Low
- **Classification:** CONFIRMED auditability limitation
- **Evidence:** Export dashboard test passes case IDs through variables/helpers (`tests/test_export_dashboard_feature.py:84,99`); file upload test generates row-based IDs (`tests/test_file_upload_feature.py:373-375`); analytics worksheet IDs depend on runtime rows (`tests/test_analytics.py:529,568`).
- **Impact:** A static test catalog cannot enumerate every runtime case without executing against configured data; dashboards may not have stable case-level coverage accounting.
- **Recommendation:** Centralize ID templates and document deterministic case-generation rules, without inventing expected data-dependent counts.

### RTVS-TD-17 - Report charts depend on a remote script

- **Priority:** P3 / Low to Medium
- **Classification:** CONFIRMED dependency; operational risk
- **Evidence:** `config/template/report_template_combinedco.html:8-9` loads Chart.js from jsDelivr.
- **Impact:** Report charts may not load when the report is opened without network access; the remote asset also creates an external runtime dependency.
- **Recommendation:** Decide whether offline report support is required; if it is, bundle an approved version of the chart library and validate the generated report offline.

## Recommended remediation order

1. Correct the immediate deterministic defects (TD-01, TD-02) and parameterize SQL values (TD-04).
2. Reduce silent browser interaction fallbacks and formalize waits/return contracts (TD-03, TD-09).
3. Guard live execution and sensitive artifacts (TD-05, TD-10, TD-14).
4. Add offline CI checks and package/marker consistency validation (TD-06, TD-07).
5. Consolidate duplicate page classes and close database resources deterministically (TD-08, TD-11).
6. Reconcile config consumers, supported Python/dependency policy and documentation (TD-12, TD-13, TD-15).
7. Improve test-case ID traceability (TD-16).
8. Decide and document the report's offline/external asset policy (TD-17).

No remediation in this list has been implemented as part of this audit.
