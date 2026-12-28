# AGENTS.md

## 1. Project purpose

RTVS2 (Release Team Verification Suite 2) is Cozeva's release-verification and QA automation framework. It is a Python, Selenium and pytest application with a desktop test controller, persistent SQLite run management, and packaged Windows distribution.

The objective is reliable and repeatable verification of application behavior across approved customers, accounts, environments and test packages. Preserve the distinction between an application defect, valid absence of data, test prerequisite failure, and automation infrastructure failure.

## 2. Working agreement

- Read the relevant implementation and any more specific AGENTS.md before editing. The checked-out code, package configuration and CI workflow take precedence over outdated README examples.
- Always read `docs/TEST_FILE_STRUCTURE.md` before writing, editing or reviewing any file in `tests/`. It defines the required feature test file structure.
- Begin by checking `git status --short` and the relevant diff. Preserve the user's existing changes; do not reset, stash, rebase, overwrite or revert unrelated work.
- Make the smallest coherent change that solves the requested problem. Do not modernize or restructure unrelated modules without an explicit request.
- For a feature or fix, trace the complete affected path: page object, test, fixtures/configuration, package registration, runner, logging, persistence, GUI and distribution wherever applicable.
- Keep behavior and interfaces compatible with existing tests unless a contract change is intentional. For contract changes, update and verify every caller.
- Ask before changing public interfaces, database schema semantics, supported environments, authentication policy, release gating, or workflows in ways that have broader consequences.
- Do not commit, push, tag a release, open a pull request, or trigger a deployment unless specifically requested.
- Do not report checks as passed unless they actually ran and passed. Distinguish source inspection, mock testing, collection, packaged-build verification and live application testing.

## 3. Repository map

| Path | Responsibility |
| --- | --- |
| `pages/` | Cozeva Page Object Model implementations, locators and browser interaction methods |
| `tests/` | pytest feature suites, business assertions, subcase logging and test package markers |
| `docs/TEST_FILE_STRUCTURE.md` | Required structure for feature test files; mandatory reading before any `tests/` change |
| `core/base_page.py` | Shared browser interaction and page utilities |
| `core/wait_helpers.py` | Shared wait behavior |
| `core/driver_factory.py` | WebDriver creation, browser options and Chrome profile handling |
| `core/config.py` | Configuration and environment resolution |
| `core/helpers.py` | Shared utilities |
| `core/rtvs_runner.py` | Test execution orchestration |
| `config/config_assists.py` | Run configuration and logging helpers |
| `config/controller_gui.py` | Desktop controller and test management UI |
| `config/rtvsdb.py` | SQLite persistence and schema management |
| `conftest.py` | pytest fixtures, lifecycle hooks and shared setup/teardown |
| `pytest.ini` | Test discovery and marker registration |
| `rtvs2_app.py` | Application entry point |
| `rtvs_tests.py`, `run_debug.py` | Existing test/debug entry points; inspect their side effects before execution |
| `requirements.txt`, `requirements-dev.txt` | Runtime and development dependencies |
| `assets/`, `reports/` | Supporting resources and generated reporting artifacts |
| `.github/workflows/` | CI and packaged application builds |
| `README.md`, `WHYRTVS2.md` | Project orientation and rationale |

Feature suites include patient dashboard, registries, sidebar, app tray, analytics, global search, file upload, export dashboard, HCC v28 validation and general navigation. Locate the corresponding existing suite before creating another file.

## 4. Python and dependencies

- Target the Python version configured in the current build workflow and supported by the project. Recent Windows builds target Python 3.14.
- Use the existing virtual environment and invoke pytest and pip through the intended interpreter (`python -m pytest`, `python -m pip`) to avoid interpreter mismatches.
- Preserve Selenium, pytest, PySide6 and packaged application compatibility.
- Follow the organization's requirement to use supported, current packages. Do not downgrade, freeze obsolete versions, or introduce a permanent version cap merely to work around incompatibility. Diagnose and fix compatibility issues instead; obtain approval for exceptions.
- Use the standard library or existing dependencies where practical. Do not introduce a new framework, test runner or runtime dependency without a clear need.
- Follow existing project style: four-space indentation, descriptive snake_case names, uppercase class-level locator constants, readable docstrings and focused functions.
- Add useful type annotations for new shared contracts when consistent with the surrounding code. Avoid cosmetic refactors, duplicate imports and unnecessary abstraction.

## 5. Selenium and Page Object Model

### Ownership

- Keep selectors and DOM interaction in `pages/`. Page classes inherit from `BasePage`; reuse the existing constructor and helper APIs.
- Keep test orchestration, expected business behavior, pass/fail decisions and case logging in `tests/`.
- Strictly initialize each page object into a descriptively named local variable before calling its methods. Never call a page-object method directly on an inline constructor expression. For example, use `registries_page = CozevaRegistriesPage(driver)` followed by `registries_page.is_registries_page_fully_opened()`, not `CozevaRegistriesPage(driver).is_registries_page_fully_opened()`.
- Use shared base-page helpers rather than duplicating waiting, clicking and navigation logic. Before changing a shared helper, review its callers across the suite.
- Do not create independent WebDrivers inside a feature test. Use the existing session fixture and factory.

### Locators

- Prefer stable unique IDs, semantic attributes and scoped CSS or XPath. Use `(By.ID, "...")`, `(By.CSS_SELECTOR, "...")` or `(By.XPATH, "...")` as class-level constants.
- Scope repeated elements to their parent section, table, card or row. Never assume a reused ID is unique across related sections.
- Use relative XPath (`.//`) for searches rooted at a WebElement.
- Avoid absolute DOM paths, index-based selectors and generated IDs unless necessary and justified by observed markup.
- Derive selectors from provided DOM evidence or verified application markup. Do not invent HTML, attribute values or expected records.
- Distinguish headers, grouping rows, placeholders, collapsed records and actual data rows. Do not count headings or empty-state messages as clinical records.
- When a locator is uncertain, label it unverified and ask for the relevant DOM, especially the empty-state DOM.

### Synchronization

- Prefer explicit waits, deterministic readiness signals and the existing AJAX/preloader helpers. Avoid introducing arbitrary sleeps where a proper condition exists.
- After navigation or an asynchronous update, wait for the relevant loading state to finish before reading the section.
- Distinguish element presence from visibility and clickability. A hidden record can still be present in the DOM; use the condition appropriate to the test.
- Reacquire elements after a DOM refresh. Do not retain stale WebElements across navigation or rerendering.
- Do not use JavaScript clicks, broad retries or exception suppression to conceal real UI failures. If retries are needed for known transient behavior, bound them and log the reason.
- Preserve the configured browser, session and lane ownership rules.

## 6. Writing feature tests

Follow neighboring `tests/test_*_feature.py` files and their fixtures. Typical tests use the existing `session_driver`, `config_assists`, run configuration and page objects.

The required file and case-block structure is defined in [docs/TEST_FILE_STRUCTURE.md](docs/TEST_FILE_STRUCTURE.md). Where it differs from this section, it takes precedence. In particular, write the full `add_log_test_case(...)` call in every pass and fail branch instead of the shared `status` variable shown in the example below, and print every heartbeat and update.

1. Obtain run configuration through the existing helper.
2. Initialize the relevant page objects with the fixture-provided driver.
3. Initialize `failed_cases = 0` for the pytest test function.
4. Log a heartbeat at the start of each logical test case.
5. Execute the steps and verify actual outcomes, not merely absence of exceptions.
6. Record a result through `config_assists.add_log_test_case(...)`, using the existing test case ID, status, driver, timing and comment fields as supported.
7. Increment `failed_cases` exactly once for each logged failed logical case.
8. Restore the required navigation/context before the next independent case.
9. Use one final aggregate assertion per feature test function, consistent with the current suite's reporting convention.

For example, adapt this pattern to the actual method signatures:

```python
config_assists.add_log_heartbeat(
    "Starting test case F_XX_YY: Validate feature",
    driver=driver,
    status="STARTED"
)

# Execute the page-object action and determine the expected outcome.
status = "PASSED" if validation_success else "FAILED"

config_assists.add_log_test_case(
    message="Validate feature",
    test_case_id="F_XX_YY",
    status=status,
    driver=driver,
    time_taken_ms=elapsed_ms,
    comment=diagnostic_comment
)

if status == "FAILED":
    failed_cases += 1

# At the end of the feature test, after all logical cases:
assert failed_cases == 0, f"{failed_cases} test cases failed"
```

- Preserve existing test case IDs such as `F_04_05` and their meaning. Do not renumber cases or silently weaken assertions.
- Give each iteration or subcase a distinct, meaningful log message while preserving its parent test ID.
- A successful click is not sufficient to prove successful navigation. Verify the destination or expected content.
- A missing prerequisite, authentication failure or inaccessible environment must be classified honestly. Do not use skip or pass to mask a failed required validation.
- Retain a final failure signal even when individual cases are logged rather than immediately asserted.
- Do not turn expected data variability into a failure. Conversely, do not treat an empty collection as success if the requirement explicitly requires records.

## 7. Patient history table validation

The patient-history navigation check (F_04_05 in the development work discussed by the maintainer) uses the following three outcomes for tables without standard DataTable information. Check the local branch for the latest implementation before modifying it.

| Outcome | Meaning | Navigation validation |
| --- | --- | --- |
| `DATA_PRESENT` | Table/section rendered and real records exist | PASSED |
| `TABLE_RENDERED` | Table/section rendered correctly with no records | PASSED |
| `NO_TABLE_VISIBLE` | Required table/section is missing or not visible after the wait | FAILED |

- Prefer the standard `fetch_datatable_info()` result where supported; verify its missing-info sentinel instead of relying on truthiness.
- For fallback checks, validate the visible table harness separately from record existence. An empty tbody can have zero height even when its parent table has rendered.
- Reuse the shared table-status validator and the existing per-section wrappers when available.
- The relevant special sections are DME, Immunizations, Labs, Medications, Problem List, Procedures and Vitals.
- Labs can be a nested collapsible layout rather than a conventional HTML table. Procedures can contain collapsed records. Count genuine existing records when verifying data availability.
- Problem List and Procedures can reuse the same tbody ID; scope to the parent table.
- Use explicit status comparison or membership, never `if table_status:`. All three non-empty return strings are truthy.
- Verify that cases without data do not match generic grouping or empty-state rows. Unexpected WebDriver errors should not be misrepresented as an empty successfully rendered section.
- Test the populated, valid-empty, absent/hidden and loading-transient states, plus navigation failure and unmapped dropdown options.

## 8. Test packages, configuration and run lifecycle

- Use the existing marker naming scheme and register new markers in `pytest.ini`.
- Inspect the controller, package definitions (including any externally loaded package JSON), run configuration, and runner before adding or renaming a package. Keep all selection paths consistent.
- Preserve the separation between regression and data-oriented packages where already established.
- Do not hardcode environment names, URLs, customer IDs, account identifiers, credentials or dates in generic page objects. Obtain them from existing configuration or approved test parameters.
- Preserve the run-ID format, existing environment/category/marker settings, profile allocation, lane identity, and cleanup behavior.
- Ensure failure paths release resources and update run state through existing lifecycle mechanisms.
- Verify that GUI-launched, CLI/debug and packaged execution use compatible configuration and test selection.
- Never silently fall back to a different customer or environment if configuration is invalid.

## 9. Logging, SQLite and controller UI

- Use `config_assists` for structured run updates, heartbeats and test case results rather than substituting print-only logging.
- Preserve existing statuses and reporting contracts. Keep pytest outcomes, logical case outcomes and run lifecycle states distinct.
- Existing design uses `Running` and `Done` for the run table, with failed-case counts reported separately. Verify current schema and consumers before changes.
- Preserve Chrome profile status semantics and allocation/release logic. Do not change status codes or expiry rules as a side effect of UI work.
- Use parameterized SQL and existing database access methods. Do not concatenate untrusted values into SQL.
- If a migration is required, make it additive and idempotent where possible. Test upgrade from a copy of an existing database and fresh initialization; never delete user databases to fix a migration.
- Keep credentials, MFA seeds, browser sessions and customer data out of log messages and screenshots.
- Keep blocking test execution, database-heavy operations and long-running work off the Qt UI thread. Use the existing worker/signal pattern.
- Preserve responsive cancellation, error handling and control state, and ensure completion signals occur even when execution fails.
- Respect local versus bundled resource paths and the current report-export behavior.

## 10. Build and distribution

- The project's Windows application is packaged using PyInstaller. Inspect `.github/workflows/` for the exact current commands, Python version, output name, triggers and packaging mode.
- Treat the workflow and currently supported runtime as authoritative over README minimum-version examples.
- A change that introduces imports, dynamically loaded modules, assets or configuration must also consider frozen application discovery and resource resolution.
- For Selenium packaging or import failures, reproduce the import using the build interpreter and packaged runtime where possible. Do not assume a successful source run verifies the executable.
- Verify the app can launch, discover test packages, access writable local configuration/database resources, and resolve needed assets after packaging changes.
- Preserve release tag/build behavior and artifact naming unless the task explicitly changes them.
- Do not run release workflows, publish packages or replace release artifacts without authorization.

## 11. Security and test environment boundaries

This is a healthcare-focused verification framework. Even when repository source is publicly reachable, runtime data and organizational resources must be treated as restricted.

- Do not commit, upload, expose or copy real patient records, PHI, credentials, browser profile folders, MFA enrollment data, cookies, tokens, local SQLite data, downloaded extracts or unredacted screenshots/logs/reports.
- Use synthetic or approved de-identified examples in tests and documentation. Keep file-upload samples local and honor the existing ignore rules.
- Never print secrets or inspect credential stores unless necessary and explicitly authorized. Do not include secret values in diffs, prompts or diagnostics.
- Default to offline/static checks or mocks for agent development. Running a test suite against a live environment requires an explicitly approved environment, account, test scope and understanding of side effects.
- Production validation is not authorized simply because this project supports production. Require explicit authorization for the specific run; do not perform mutations or destructive actions in production unless separately approved and permitted.
- Inspect tests before running them. File upload, support tickets, deletion, export requests and other flows may modify application state or download sensitive data.
- Do not bypass MFA, SSO, VPN, access controls or organization security policies. Use the approved session and profile workflow.
- Do not automatically change customer accounts, local persisted settings or authenticated browser profiles during debugging.

## 12. Verification checklist

Start with the least invasive appropriate checks. Example commands, from the repository root:

```powershell
git status --short
git diff --check
python --version
python -m pip check
python -m py_compile path/to/changed_file.py
```

Only install dependencies if needed and approved within the working environment. Replace example paths and marker names with actual checked-out values.

After inspecting `conftest.py` and import-time behavior for safe collection:

```powershell
python -m pytest --collect-only -q tests/test_patient_dashboard_feature.py
python -m pytest --markers
```

Run a narrowly scoped live test only after the environment and side effects are approved:

```powershell
python -m pytest tests/<actual_feature_file>.py -v
python -m pytest -m <registered_package_marker> -v
```

For a shared helper, use in-memory SQLite, synthetic fixtures or mocked drivers where appropriate; cover success, empty data, failure and exceptional paths. For GUI changes test interactions and cancellation. For packaging changes validate on the target Windows runtime if available.

Before declaring a task complete:

- Review the diff for unrelated edits, lost assertions and accidental secrets or generated artifacts.
- Confirm updated call sites and test/package registration.
- Check positive, negative and boundary behavior affected by the change.
- Check error handling, reporting and cleanup, including failed-case accounting.
- Run the applicable safe checks and report exact results. If live access, dependencies, Windows packaging or external services were unavailable, clearly identify the checks not run.

## 13. Agent response expectations

- For investigation-only requests, provide findings, affected paths, evidence and proposed next steps without editing.
- For implementation requests, summarize the change, relevant files, compatibility decisions, checks performed and outstanding risks.
- When diagnosing a failure, identify the original exception and its cause; do not merely add retries or catch it.
- Raise blocking ambiguity early. If a requirement is unclear, propose a concrete interpretation rather than inventing business rules.
- Use concise technical explanations and reproducible commands. Do not use emojis or em dashes in communications.

