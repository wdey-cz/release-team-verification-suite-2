# RTVS2 Repository Context

## Audit record

- Repository: `wdey-cz/release-team-verification-suite-2`
- Audited branch and commit: `bug-fixes`, `a5e54661bc43cbb6b39e8cb23f178b60951cec82`
- Audit date: 2026-12-22
- Baseline worktree: tracked files clean; one pre-existing untracked `AGENTS.md`.
- Scope: static inspection of source, project documentation, workflow configuration, and local Git history. No application, live UI, or production workflow was executed. No customer data, database records, credentials, MFA data, browser profiles, or reports were inspected or reproduced.
- Generated package: this document, `RTVS2_TEST_CATALOG.md`, `RTVS2_TECHNICAL_DEBT.md`, `RTVS2_MANIFEST.json`, and this directory's `README.md`.

The branch policy and development expectations were read from `AGENTS.md`. At the audit baseline it was untracked; its contents were not changed. The checked-out source and workflow are treated as authoritative over stale documentation. Labels used here: **VERIFIED** means source was directly inspected; **DOCUMENTED** means stated in project documentation; **HISTORY_DERIVED** means inferred from commit/tag records; **INFERRED** means a reasonable engineering interpretation; **UNKNOWN** means evidence was insufficient.

## Purpose and system outline

RTVS2 is a Windows-oriented desktop controller and Selenium/pytest framework for release verification of Cozeva workflows. It combines a PySide6 GUI, subprocess-based pytest execution, Selenium page objects, SQLite persistence, HTML/XLSX reports, and a PyInstaller executable. The repository has feature tests and framework infrastructure, but the CI workflow builds the executable and does not run the test suite.

### Annotated repository tree

Relevant source and support files at the audited revision:

```text
rtvs2_app.py                         GUI entry point
rtvs_tests.py                        legacy/manual login and navigation script; do not run without approval
run_debug.py                         tiny debug script; currently raises KeyError when run
conftest.py                          pytest options, fixtures, login/session lifecycle, log hooks
pytest.ini                           discovery, report output, marker registration
core/
  base_page.py                       shared browser helpers and HeaderNavBar
  config.py                          environment-backed application/runtime configuration
  driver_factory.py                  Chrome/Firefox/Edge setup and Chrome profile integration
  helpers.py                         file, wait, window, scroll, and click helpers
  wait_helpers.py                    Selenium explicit-wait wrappers
  rtvs_runner.py                     job construction, lane scheduling, pytest subprocess launch
config/
  controller_gui.py                  PySide6 controller, forms, pages, worker, handlers
  config_assists.py                   setup, run config, context, profile and logging helpers
  rtvsdb.py                           SQLite schema, migrations and CRUD operations
  mfa_configuaration.py               MFA/profile configuration flow (filename spelling is source)
  report_generator.py                 database-backed HTML/XLSX report generation
  template/                           Jinja report template, static CSS/JS and template assets
assets/
  test_packages.json                  selectable package metadata
  customers1.json                     customer configuration input; values intentionally not audited
  customers2026nov.json               alternate customer configuration input; values intentionally not audited
  customers*.json                     other customer configuration inputs; values intentionally not audited
  fonts/, *.png, *.ico                GUI/report assets
pages/                                25 Python files containing 37 class declarations
tests/                                12 Python files; see exhaustive catalog
.github/workflows/build-python-app.yml Windows build and tag-release workflow
requirements.txt                     unpinned runtime dependencies
requirements-dev.txt                 development/build dependency
README.md, WHYRTVS2.md                project overview and rationale; some claims are stale/aspirational
future scope                          proposal about selecting an external Python interpreter
patches/decouple_first_time_setup.patch
                                    patch artifact, not active runtime code
.misc/                                local/customer-related data and miscellaneous material;
                                    contents excluded from audit to avoid exposing restricted data
reports/, screenshots/, __pycache__/  generated/local outputs, not authoritative source
```

The listing excludes internal `.git` data, virtual environments, caches, screenshots, and generated reports. File inventories and counts are also represented in the JSON manifest. The sample/customer inputs and `.misc` data are deliberately described without copying their contents.

## Architecture

### Component architecture

```mermaid
flowchart TD
    Entry[rtvs2_app.py] --> GUI[ControllerWindow / PySide6]
    GUI --> Assist[ConfigAssists]
    Assist --> DB[(RTVSDB / SQLite)]
    GUI --> Worker[TestRunWorker / QThread]
    Worker --> Scheduler[build_lanes / run_lanes_parallel]
    Scheduler --> Proc[pytest subprocess per Job]
    Proc --> Fixtures[conftest.py fixtures and hooks]
    Fixtures --> Factory[WebDriverFactory]
    Factory --> Browser[Chrome / Firefox / Edge]
    Fixtures --> POM[pages/* Page Objects]
    POM --> Base[BasePage / HeaderNavBar]
    Proc --> Logs[ConfigAssists structured logs]
    Logs --> DB
    GUI --> Reports[ReportGenerator]
    Reports --> DB
    Reports --> HTML[Jinja HTML / XLSX]
```

### Main module responsibilities and dependencies

| Component | Responsibility and connections | Evidence |
|---|---|---|
| `rtvs2_app.py` | Imports `config.controller_gui.main` and calls it when run as a script. | `rtvs2_app.py:1-4` |
| `config/controller_gui.py` | Creates the desktop controller, run configuration form, result/profile/customer pages, setup/account dialogs, and worker thread. Uses `ConfigAssists`, `RTVSDB`, the runner, and report generator. | `config/controller_gui.py:567-675, 697-1300, 1500-1634, 2806-2923` |
| `config/config_assists.py` | Shared configuration and lifecycle helper for setup, tester metadata, package/customer loading, run IDs, profile operations, logging and pytest context. | `config/config_assists.py:57-168, 236-336, 369-487` |
| `core/rtvs_runner.py` | Creates `Job`s, combines parallel/serial dimensions into lanes, launches pytest subprocesses, records lane output and return codes. | `core/rtvs_runner.py:21-25, 54-256` |
| `conftest.py` | Connects pytest options to session driver/login/profile lifecycle and per-test logging/context. Never assume collection is side-effect-free without reviewing it. | `conftest.py:39-63, 151-218, 231-268` |
| `core/driver_factory.py` | Builds browser options and drivers; Chrome may claim a persisted profile, downloads are split by lane, and a profile is released through `ConfigAssists`. | `core/driver_factory.py:15-77, 80-177` |
| `pages/` and `core/base_page.py` | Keep DOM selection and browser interaction in page objects and shared helpers. Full page inventory is in the test catalog and manifest. | `core/base_page.py:16-330`; `pages/` |
| `config/rtvsdb.py` | SQLite connection, initialization, table definitions, upgrade logic, and run/profile/customer/package persistence. | `config/rtvsdb.py:46-77, 159-345, 349-498, 733-1005, 1007-1141` |
| `config/report_generator.py` | Reads run/log data, summarizes results, renders HTML from a Jinja template and creates workbooks. | `config/report_generator.py:11-39, 200-660` |

### Startup and execution sequence

```mermaid
sequenceDiagram
    participant User
    participant App as rtvs2_app.py
    participant GUI as ControllerWindow
    participant DB as ConfigAssists/RTVSDB
    participant Worker as TestRunWorker
    participant Runner as core.rtvs_runner
    participant Pytest as pytest child process
    participant Fixture as conftest.py
    participant Browser as WebDriver/Page Objects
    User->>App: launch
    App->>GUI: main()
    GUI->>DB: setup/read status and load selections
    User->>GUI: select package, environment, client, role, browser
    GUI->>DB: create run ID, insert RUNNING row and controller log
    GUI->>Worker: start QThread with run configuration
    Worker->>Runner: construct jobs and lanes
    Runner->>Pytest: launch one child per job
    Pytest->>Fixture: parse RTVS options and create session context
    Fixture->>Browser: allocate profile and create WebDriver
    Browser->>Pytest: execute marked tests and page object actions
    Pytest->>DB: record heartbeats, cases, failures and lifecycle logs
    Pytest-->>Runner: exit code and captured output
    Runner-->>Worker: lane/job exit codes
    Worker->>DB: finish run with final status
    Worker-->>GUI: run_finished or run_failed signal
    GUI->>DB: refresh results/logs and offer report export
```

`RunTestForm.get_config()` returns selected values; `_launch_run_from_config()` creates a `RunConfiguration`, generates the run identifier, inserts the run and initial controller log, then starts the worker. `TestRunWorker` launches external pytest processes rather than performing the UI test directly in the Qt thread. See `config/controller_gui.py:567-675, 1233-1300, 2806-2909`.

### Test packages, scheduling and communication

The GUI package choices are sourced from package metadata, while pytest selects tests using registered markers. The runner constructs `Job(client_id, user_role, browser, user_name)`, groups combinations into lanes, and runs jobs serially inside a lane; parallel lanes are bounded by `max_parallel_lanes` (default 10). Child commands receive run/client/role/name/lane options and a marker, and logs go to `rtvs_run_logs/<run_id>/lane_<n>.log`. Source: `core/rtvs_runner.py:21-25, 54-256`, `config/controller_gui.py:567-675`.

```mermaid
flowchart LR
    JSON[assets/test_packages.json] --> Form[RunTestForm]
    Markers[pytest.ini and conftest.py markers] --> Select[pytest -m selection]
    Form --> Config[RunConfiguration]
    Config --> Jobs[Job combinations]
    Jobs --> Lanes[serial jobs grouped into parallel lanes]
    Lanes --> Child[pytest subprocesses]
    Child --> Fixtures[pytest fixtures]
```

The test package inventory and discrepancies are in `RTVS2_TEST_CATALOG.md`. In particular, package JSON entries and pytest marker registrations are not a single synchronized registry.

## GUI, worker and account/profile controls

`ControllerWindow` builds five navigable areas (`config/controller_gui.py:1500-1634`):

| GUI page | Purpose |
|---|---|
| Home | Setup/readiness, activity log, assets access, tester account and database/customer/profile readiness. |
| Run a test | Package/type/environment/client/role/browser selection and advanced/HCC inputs; `RunTestForm.get_config()`. |
| Results | Run list, selected run's log/test rows, HTML and Excel export. |
| Chrome profiles | Profile status, activation, refresh, MFA configuration and MFA timestamp operations. |
| Customer accounts | Select customer and roles/users, then save selected/all account rows. |

The tester-account setup dialog collects username/password/email/reason/signature, validates required inputs, and returns five values; credentials are held through environment handling while tester metadata is persisted. The customer JSON reload uses a file chooser. `QMessageBox` handles user-facing validation/errors; `_safe_call` logs and presents critical failures. Theme state uses `QSettings("Cozeva", "RTVS Controller")`. Detailed handlers are referenced in `config/controller_gui.py:1339-1500, 1745-1752, 1796-2395, 2402-2718`.

`TestRunWorker` is a `QThread` with `run_finished(str, str)` and `run_failed(str, str)` signals. It composes child environment variables, verifies external Python/pytest, runs the lanes, updates the run status and emits a terminal signal. UI refresh/worker cleanup are connected in `_launch_run_from_config`; failure is reported with status `ERR`. Source: `config/controller_gui.py:567-675, 2806-2909`.

Potential maintainability concern: report export handlers construct their own output directories rather than consistently using configured `REPORTS_DIR`; inspect before changing. See `config/controller_gui.py:2628-2718` and `core/config.py:99-101`.

## Browser and authentication lifecycle

`WebDriverFactory.get_driver(browser_name="chrome", headless=False, use_chrome_profile=False, download_directory=None, lane_id=None, selected_chrome_profile=None, **kwargs)` supports Chrome, Firefox and Edge. Chrome adds common options, optional headless mode, custom arguments/preferences, lane-specific download directories and optional profile arguments. Firefox profile support is only a placeholder; Edge/Firefox return a `(driver, profile_name-or-None)` tuple, while Edge's current implementation returns a driver only. `release_driver_from_profile()` marks a Chrome profile inactive. Source: `core/driver_factory.py:15-77, 80-177`.

For Chrome profile use without an explicit profile, `ConfigAssists.fetch_first_inactive_profile()` claims a profile and the driver uses the corresponding local Chrome user-data path. The Selenium fixture handles login and any configured MFA/customer/reason flow; teardown switches back where required and releases the session/profile. `CONFIGURE_MFA` similarly launches a profile-backed driver and releases it in cleanup. Source: `conftest.py:39-63, 151-218`, `config/mfa_configuaration.py:12-90`, `config/rtvsdb.py:552-731`.

Profile state is numeric: `1` active/claimed, `0` inactive/valid, `-1` MFA age 28 to less than 30 days, and `-2` MFA age at least 30 days. Values and thresholds come from `config/rtvsdb.py:552-641`; do not reinterpret or change them without checking all consumers. Authentication relies on configured/environment credentials and may require interactive MFA. No credentials or MFA secrets are included in this package.

## Shared browser API: BasePage

`BasePage(driver)` stores the driver and creates `WaitHelpers(driver)` (`core/base_page.py:16-34`). It is inherited by `HeaderNavBar`, which owns shared header/sidebar/global-search/app-tray interactions (`core/base_page.py:331-420`).

| Method | Behavior / contract visible from implementation |
|---|---|
| `find_element(locator, timeout=10, root=None)` | Waits for DOM presence on the driver; for a root `WebElement`, immediately calls `root.find_element`. |
| `find_elements(locator, timeout=10, root=None)` | On driver, waits for first element presence then returns all matches; on root, immediately returns matches. |
| `click_element(target, timeout=10, desc=None)` | Waits for clickability; broad exception fallback resolves the element and attempts normal click, then broad fallback executes JavaScript click. No explicit return value. |
| `enter_text`, `get_text`, `get_element_attribute` | Wait for visibility/presence as implemented, then clear/send keys, return text, or return attribute. `enter_text` prints the supplied text; do not pass secrets. |
| `check_exists_byclass`, `is_element_present`, `is_element_visible`, `is_element_interactable` | Boolean checks. Several catch broad exceptions and convert failures to `False`. |
| `hover_over_element`, `trigger_mouseover_js` | Wait visible, scroll/dispatch interaction, return the element. |
| `navigate_to_url(url)` | `driver.get(url)` then calls the non-strict AJAX preloader wait. |
| `sleep_code(seconds)`, `get_current_url()`, `get_page_report()` | Sleep; return current URL; return dictionary with current URL/title. |
| `ajax_preloader_wait(desc="", appear_timeout=1, disappear_timeout=240, strict=False)` | Only waits for preloader disappearance if it appeared during the brief appearance window; also waits for Drupal message invisibility. Returns Boolean success; strict mode rethrows disappearance timeouts. |
| `scroll_to_view(target, timeout=10)` | Resolves element presence if needed, scrolls and sleeps briefly; no explicit return. |
| `fetch_datatable_info()` | Returns visible `.dataTables_info` text or `None` after timeout. |
| `switch_tab(tab_index=-1)` | Waits for window count and switches; returns `True` on success; on timeout prints and implicitly returns `None`. |
| `switch_tab_and_close_current(tab_index=-1)` | Closes current tab and calls `switch_tab`; currently returns `False` unconditionally. |

Evidence: `core/base_page.py:32-329`. `WaitHelpers` provides visible/invisible/clickable/present/staleness wrappers (`core/wait_helpers.py:4-39`). `Helpers` provides screenshot, sleep, synthetic unique names, scrolling, window switching, click fallback, download lookup and file operations (`core/helpers.py:12-176`).

`HeaderNavBar` provides context/sidebar methods, global search and result selection, app tray opening, named app-tray dispatch and per-app click methods (`core/base_page.py:331-706`). Individual app click methods return `False` for a locked URL and `True` after click; generic named-option selection returns implicitly. Several selector operations use positional result access, so DOM shape changes can raise.

The local `AGENTS.md` describes patient-history statuses `DATA_PRESENT`, `TABLE_RENDERED`, and `NO_TABLE_VISIBLE`. The dashboard page class exposes `check_table_status()` plus per-section wrappers (`pages/cozeva_patient_dashboard_page.py:524-594`), but this audit did not independently verify every returned literal/branch. Treat the three-value contract as **DOCUMENTED**, and confirm current implementation before changing or consuming it.

## Configuration reference

Configuration values declared in `core/config.py` are read at class initialization unless a getter specifically checks the live environment. Defaults below are code defaults, not a recommendation to use a live environment.

| Key | Type and default | Source / consumer |
|---|---|---|
| `BASE_URL` | string; `https://www.cozeva.com` | `Config.BASE_URL`, `get_base_url()`; MFA flow has a direct navigation too (`core/config.py:49,107-109`; `config/mfa_configuaration.py:34`). |
| `RTVS_DATA_DIR` | `Path`; OS-specific application data directory (`LOCALAPPDATA`, `APPDATA`, `XDG_DATA_HOME`, or home fallback) | Creates writable data root (`core/config.py:20-30,58-59`). |
| `RTVS_CUSTOMERS_JSON` | string/path; `customers1.json` | Relative path resolves inside assets; database customer importer consumes it (`core/config.py:61-70`; `config/rtvsdb.py:760-826`). |
| `RTVS_DB_PATH` | `Path`; `<RTVS_DATA_DIR>/rtvs_database.db` | Persistent SQLite location (`core/config.py:72-73`). |
| `RTVS_DOWNLOADS_DIR` | `Path`; `<RTVS_DATA_DIR>/downloads` | Created on initialization; browser/MFA downloads (`core/config.py:75-76`). |
| `BROWSER` | string; `chrome` | Browser getter and runner child environment (`core/config.py:82,112-113`; `core/rtvs_runner.py:156-157`). |
| `HEADLESS` | bool; `false` | True only if lowercased string equals `"true"`; GUI may override for a run (`core/config.py:83,119-121`; `config/controller_gui.py:607-610`). |
| `TEST_ENV` | string; `PROD` | Run environment default/getter, overridden by GUI selection (`core/config.py:86,115-117`). |
| `DEFAULT_TIMEOUT` | int; `10` | Getter in `core/config.py:89,123-125`. |
| `PAGE_LOAD_TIMEOUT` | int; `30` | Declared; active consumer not established. |
| `IMPLICIT_WAIT` | int; `0` | Declared; active consumer not established. |
| `CS2_RTVS_User`, `CS2_RTVS_Password` | optional strings; unset | Preferred credential sources; `Config.get_credentials` checks them live, then uses class values (`core/config.py:93-96,127-131`). Never record actual values. |
| `TEST_USERNAME`, `TEST_PASSWORD` | strings; empty | Credential fallback only (`core/config.py:94-95,127-131`). |
| `REASON_FOR_LOGIN` | string; source-defined default omitted | Declared; consumer not established. |
| `SCREENSHOT_ON_FAILURE` | bool; `true` | Declared; consumer not established. |
| `SCREENSHOTS_DIR` | `Path`; `<RTVS_DATA_DIR>/screenshots` | Getter exposed; `Helpers.take_screenshot()` instead writes relative `screenshots/` (`core/config.py:100,134-135`; `core/helpers.py:13-35`). |
| `REPORTS_DIR` | `Path`; `<RTVS_DATA_DIR>/reports` | Getter exposed; GUI report output may choose a separate location (`core/config.py:101,138-142`; `config/controller_gui.py:2628-2718`). |
| `LOG_LEVEL` | string; `INFO` | Declared; no active logging-framework setup established. |
| `RTVS_PYTHON` | optional executable path | External interpreter override in setup/worker (`config/config_assists.py:190-205`; `core/rtvs_runner.py:28-51`). |
| `RTVS_HCC_YEAR`, `RTVS_HCC_MEASURES`, `RTVS_HCC_PROVIDER_COUNT`, `RTVS_HCC_PATIENT_COUNT`, `RTVS_HCC_PATIENT_DASHBOARD`, `RTVS_HCC_LOB` | selected run values; no default declared in controller | HCC run form maps values and worker replaces child environment (`config/controller_gui.py:489-496,607-614,1265-1270`). |
| `PYTEST_XDIST_WORKER` | `local` fallback | Worker context for test logging (`config/config_assists.py:398`). |
| `RTVS_ROOT` | optional | Mentioned by `find_assets_dir`; active `RTVSDB` path derives from `Config` (`config/rtvsdb.py:15-25,46-53`). |
| `LOCALAPPDATA`, `APPDATA`, `XDG_DATA_HOME` | operating-system environment inputs | Platform data-root resolution (`core/config.py:20-30`). |

Run options registered by pytest include client/role/name/lane/run identifiers and HCC-specific inputs. Consult `conftest.py:231-268` and the run form before adding parameters. Account/customer values are loaded from external JSON inputs and SQLite; their contents are intentionally not reproduced. Configuration precedence is not globally uniform: `Config` reads environment at import/class definition, `get_credentials()` re-reads the preferred credential environment keys, and GUI/worker values can replace child-process environment settings.

The `future scope` note discusses selecting an external Python executable. `RTVS_PYTHON` is already consulted by setup/runner code, so treat this note as a possibly stale proposal rather than evidence of an unimplemented feature (`config/config_assists.py:190-205`; `core/rtvs_runner.py:28-51`).

## SQLite architecture

`RTVSDB(db_path=None)` resolves the configured location, ensures the parent directory, opens SQLite with foreign keys, WAL, `synchronous=NORMAL`, and 30-second busy timeout, then initializes schema (`config/rtvsdb.py:46-77`). Its generic `run_query` and `close` are at `config/rtvsdb.py:147-157`.

### Tables

| Table | Schema summary |
|---|---|
| `tester_info` | `id INTEGER PRIMARY KEY AUTOINCREMENT`; `email`, `reason_for_login`, `signature` required text; `updated_at` required text with `CURRENT_TIMESTAMP` default. Legacy credential columns trigger a rebuild/removal migration (`config/rtvsdb.py:159-207`). |
| `test_packages` | Integer autoincrement PK; unique, required package name; required category/description/availability; updated timestamp default (`config/rtvsdb.py:345-357`). |
| `chrome_profiles` | Integer autoincrement PK; unique required name; nullable owner and running claim; `is_active` boolean default 0; `active_for_days` integer default 0; MFA timestamp required with old-date default; owner-column migration (`config/rtvsdb.py:470-498`). |
| `customers` | Customer integer PK, required customer name, timestamp default (`config/rtvsdb.py:737-744`). |
| `customer_accounts` | Required customer ID, role, username, timestamp; composite PK `(customer_id, role)`; FK to customers with `ON DELETE CASCADE` (`config/rtvsdb.py:745-758`). |
| `test_runs` | Integer autoincrement PK; unique required run ID; prefix default `RTVS`; required category/environment/package/browser/start time/unique ID; optional package description, clients, roles, end time, heartbeat/update details, other-info JSON; threads default 1, multiprocessing default 0, status default `RUNNING`, failures/test counters default 0 (`config/rtvsdb.py:924-953`). |
| `test_logs` | Integer autoincrement PK; required type; timestamp default; run ID FK to `test_runs` with cascade; optional case/browser/package/test/client/role/user/process/worker/status/message/time/comment/URL fields; optional time in milliseconds (`config/rtvsdb.py:955-981`). |

Indexes: `idx_customer_accounts_customer(customer_id)`, `idx_test_runs_run_id(run_id)`, `idx_test_runs_status(status)`, `idx_test_logs_run_id(run_id)`, `idx_test_logs_run_id_ts(run_id,timestamp)`, `idx_test_logs_run_id_test(run_id,test_name)` per declared source (`config/rtvsdb.py:983-1005`).

Database lifecycle:

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_ACCOUNTS : owns
    TEST_RUNS ||--o{ TEST_LOGS : records
    CUSTOMERS {
      int customer_id PK
      text customer_name
    }
    CUSTOMER_ACCOUNTS {
      int customer_id PK, FK
      text role PK
      text username
    }
    TEST_RUNS {
      int id PK
      text run_id UK
      text status
      int failed_cases
    }
    TEST_LOGS {
      int id PK
      text run_id FK
      text type
      text status
    }
    CHROME_PROFILES {
      int id PK
      text profile_name UK
      text owner_username
      int is_active
      text last_mfa_time
    }
    TEST_PACKAGES {
      int id PK
      text test_package_name UK
      text category
      text availability
    }
    TESTER_INFO {
      int id PK
      text email
      text reason_for_login
      text signature
    }
```

`insert_test_run()` initializes/upserts a `RUNNING` row; `insert_test_log()` inserts a structured event and updates heartbeat/latest message; `mark_test_failure()` increments `failed_cases`; `finish_run()` writes terminal state/time (`config/rtvsdb.py:1007-1141`). Customer JSON import transactionally upserts customers and replaces role rows; package JSON synchronizes package rows (`config/rtvsdb.py:359-416,760-826`). Profile claiming selects and atomically claims an inactive owned profile with `BEGIN IMMEDIATE`, using SQLite `RETURNING` with a fallback (`config/rtvsdb.py:651-731`).

## Test logging and reports

`ConfigAssists._log()` requires run context, derives page URL where available, records test/browser/client/user/process/worker metadata, and delegates to SQLite (`config/config_assists.py:332-336,384-462`). Helper events include:

| Event type | Default status / behavior |
|---|---|
| `start` | `Info` |
| `test_case` | `Info`; default case ID `N/A`, timing `x` |
| `update` | `Success`; failed update path writes `Failed` and marks run failure |
| `end` | `Success` |
| `force_skip` | `Skipped` |
| `error` | `Error`; marks run failure |
| `heartbeat` | `Info` |

These are strings, not SQLite enums (`config/config_assists.py:369-487`). A logical case failure, pytest test-function failure/exit code, and final run status are separate layers. Worker completion sets `DONE` if all subprocess return codes are zero, `Done with Failures` if any are nonzero, and `ERR` on worker exception (`config/controller_gui.py:659-675`). Run table default is `RUNNING`; user interface styling recognizes those states (`config/controller_gui.py:168-173`).

`ReportGenerator` queries the run and log data, transforms/groups results, counts pass/fail categories, renders `Report_<run_id>.html` using `config/template/report_template_combinedco.html`, and creates per-client/role/browser `.xlsx` files. Missing run metadata raises `ValueError`. GUI chooses output directories and reports errors to the user (`config/report_generator.py:11-39,200-660`; `config/controller_gui.py:2628-2718`). Lane output is separate plaintext diagnostic logs under `rtvs_run_logs/`.

The report template consumes a Jinja `data` tree nested by environment, suite and test list, plus totals and `run_summary`; run summary carries run/package/time/customer-summary fields. Test rows use case ID/name, status, comment, time, URL and log data; log rows use timestamp/type/status/message. `ReportGenerator.generate_html()` passes `data`, `total`, `passed`, `failed`, `icon_path` and `run_summary`, and copies the selected icon into output-relative `assets/icons/`. Source: `config/report_generator.py:22-117,535-588`; `config/template/report_template_combinedco.html:135-169,240-402,480-527`.

The report's primary navigation is Overview, Graphs, Sections and Snake, with a profile control. It loads Chart.js from jsDelivr and these stylesheet files: `dashboard.css`, `sidebar.css`, `graphs.css`, `sections.css`, `profile.css`, `snake.css`. Its JavaScript load order is `utils.js`, `navigation.js`, `graphs.js`, `sections.js`, `profile.js`, `snake.js`, `app.js`. These scripts provide chart/table rendering and PNG export, section navigation, graph views, suite/test detail navigation, profile presentation and a Snake mini-game. Some execution-time/trend graph areas are placeholders. Source: `config/template/report_template_combinedco.html:8-57,68-169,240-402,480-527`; `config/template/js/`.

The report template README describes a `report.html` layout and external CSS/JS behavior, but the active report generator uses `report_template_combinedco.html`; treat source references above as authoritative.

`Helpers.take_screenshot()` writes under a relative working-directory `screenshots/` path rather than `Config.SCREENSHOTS_DIR`; screenshot handling must be reviewed before running tests in a real environment. The local generated report and screenshots are not included here.

## Feature inventory

Feature-level test intent, cases, page objects and conditions are exhaustively enumerated in `RTVS2_TEST_CATALOG.md`. Source-present Cozeva features include:

- Navigation/sidebar by support, practice and provider role; app tray availability.
- Registries list/filter/line-of-business and measure/trend interactions.
- Global search across practice/provider/patient categories.
- Patient dashboard demographics, measures, history sections and PCP attribution.
- Analytics landing/worksheets and HCC validation/report workbook.
- Export dashboard filters, status/download validation.
- File upload/support activity tickets/attachments/replies.
- General sidebar navigation, plus public home-page search/language tests.
- Page object implementations for multiple other Cozeva modules that are not necessarily exercised by an active suite.

Declared page classes and method signatures are listed in the page catalog in `RTVS2_TEST_CATALOG.md` and `RTVS2_MANIFEST.json`. Presence of a page class does not prove a feature is covered or functional.

## Dependencies, build and release

`requirements.txt` contains unpinned `selenium`, `webdriver-manager`, `pytest`, `pytest-html`, `PySide6`, `openpyxl`, and `jinja2`. `requirements-dev.txt` contains `pyinstaller`. CI upgrades pip/wheel/setuptools and installs both manifests plus PyInstaller.

The workflow `.github/workflows/build-python-app.yml`:

- Runs on `workflow_dispatch`, pushes to `main`/`master` and tags `v*` or `release-*`, and pull requests targeting `main`/`master`.
- Uses `windows-latest` and Python 3.14.
- Verifies Selenium imports but does not run pytest.
- Uses PyInstaller `--onefile --windowed` to build `RTVS_Master.exe`, collecting assets and code directories; uploads artifact `app-windows`.
- On matching tags, downloads the artifact and creates a GitHub Release attaching `artifacts/**/*`.

Reproducible Windows workflow commands:

```powershell
python -m pip install --upgrade pip wheel setuptools
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
python -m pip install pyinstaller
pyinstaller --noconfirm --clean --onefile --name "RTVS_Master" --windowed "rtvs2_app.py" --collect-all selenium --collect-all webdriver_manager --add-data "assets;assets" --add-data "requirements.txt;." --add-data "tests;tests" --add-data "conftest.py;." --add-data "config;config" --add-data "core;core" --add-data "pages;pages" --add-data "pytest.ini;." --icon "assets/rtvs.ico"
```

README says Python 3.8+, whereas CI only tests/builds Python 3.14; a supported minimum is not established. `WHYRTVS2.md` describes some intended capabilities and architecture that should not be treated as proof of the current implementation. The report-template README refers to `report.html`, while the report generator uses `report_template_combinedco.html`. See `RTVS2_TECHNICAL_DEBT.md` for prioritized discrepancies.

## Development history

History-derived evidence (local Git tags/commits; published GitHub releases were not independently verified):

| Date | Commit/tag | Significance |
|---|---|---|
| 2026-01-29 | `0258a6e9` | PyInstaller workflow introduced. |
| 2026-01-30 | `5be8a490`, `c2f724c`, `1671d6d` | CI moved to Python 3.14; configuration/data packaging additions. |
| 2026-01-31 | `1b04fcdf` | XLSX export/dependency change. |
| 2026-03-27 | `7f536383` | Commit replaced PyInstaller with Nuitka; current workflow later returned to PyInstaller. |
| 2026-11-13 | tag `v2.0.0` | Tag subject: First Release. |
| 2026-11-27 | `7897280b`, tag `v2.0.1` | Selenium import verification/PyInstaller config; tag subject references HCC validation/UI changes. |
| 2026-12-16 | tag `v2.1.0` | Tag subject: Full UI Restructure. |

Other local tags include `v2.0.0a` and numbered alpha revisions. Commit subjects/tags establish repository history only, not whether CI passed or a release artifact was published.

## Developer playbooks

Use the existing patterns and verify actual consumers/configuration before modifying shared contracts.

### Add a page object
1. Locate a neighboring feature page module and extend `BasePage` where appropriate.
2. Put selectors in that page module as class-level constants; scope repeated locators.
3. Use shared waits and explicit readiness conditions; avoid broad fallbacks that hide failures.
4. Add methods that expose useful page behaviors rather than duplicating raw interactions in tests.
5. Add or update a test that uses the fixture-provided driver; never create a new WebDriver in a feature test.

### Add a logical test case
1. Add it to the relevant existing feature file and preserve the ID convention.
2. Log a heartbeat before each logical case.
3. Verify the expected user-visible result, not only that a click did not raise.
4. Log case status/timing/comment using `ConfigAssists`.
5. Increment failure count exactly once and preserve the final aggregate assertion.

### Add a feature suite
1. Find the existing suite for the feature before creating a new file.
2. Reuse session fixtures and page objects; classify prerequisite, valid-empty, application and infrastructure outcomes distinctly.
3. Register markers in `pytest.ini` and synchronize all package selection routes, including `assets/test_packages.json`.
4. Review lifecycle/cleanup and possible application mutations before executing.

### Add a test package
1. Inspect package configuration, marker declarations, controller loading, runner arguments and external JSON.
2. Add the package name/category/description/availability as appropriate.
3. Register the corresponding pytest marker and preserve regression/data-package distinctions.
4. Verify package selection consistently through GUI and CLI without a live environment.

### Add configuration
1. Establish whether the value is GUI-only, child-process, environment-backed, or persisted.
2. Add type/default/validation and consumer through existing `Config`/run configuration patterns.
3. Ensure subprocess environment propagation and frozen-resource paths are correct.
4. Do not hardcode customer, account, environment or credential data.

### Add a feature-specific GUI dialog
1. Follow existing PySide6 widget and dialog patterns in `config/controller_gui.py`.
2. Keep long operations off the GUI thread; use the worker/signal convention.
3. Validate inputs and surface failures through existing log/dialog paths.
4. Verify responsive cancellation, state refresh and cleanup.

### Extend the database
1. Read schema initialization and all consumers before changing a table contract.
2. Make migration additive/idempotent; use parameterized SQL.
3. Test fresh initialization and upgrade from a copy of an existing database; never delete a user DB.
4. Preserve run/profile status meanings and foreign-key behavior.

### Troubleshoot Selenium
1. Inspect the original exception, current page and relevant DOM/locator.
2. Distinguish presence, visibility and clickability; wait on actual app readiness.
3. Reacquire stale elements after rerender; avoid arbitrary sleeps/JavaScript click fallbacks.
4. Record useful diagnostic details without PHI, credentials, cookies or unredacted screenshots.

### Troubleshoot authentication
1. Confirm approved environment, account and profile; do not bypass MFA/SSO/VPN.
2. Verify configured credential variable presence without printing its value.
3. Check login, MFA, customer-selection and reason-for-login page transitions separately.
4. Release browser profile and resources on every failure path.

### Troubleshoot PyInstaller imports
1. Use workflow's Python 3.14 Windows environment and exact command above.
2. Reproduce imports with that interpreter; inspect hidden-import/data collection needs.
3. Verify frozen asset resolution, test discovery, writable data/DB paths and report resources in the executable.
4. Do not treat source execution or Selenium import-only CI as executable validation.

### Run targeted tests / build a release
1. Inspect `conftest.py` and target suite for login, file upload, ticket, export, delete, or other application mutations.
2. Default to collection/static checks; only run live tests after the exact environment/account/scope and side effects are explicitly approved.
3. Use `python -m pytest --collect-only -q <suite>` for safe collection only after import-time and fixture behavior are understood.
4. Use the workflow's Windows build command for an executable. Do not publish, tag, or trigger a release without authorization.

## Known limitations and audit risks

The prioritized evidence-backed risk register, including confirmed defects, potential reliability/security issues, evidence, impact and recommendations, is in `RTVS2_TECHNICAL_DEBT.md`. The most actionable findings include: config/package/marker drift; no pytest CI run; duplicated chart-review class declarations; broad Selenium exception/JavaScript fallbacks; inconsistent helper return contracts; unparameterized SQL interpolation noted in the MFA profile update path; external customer configuration intentionally not audited; and `run_debug.py` failing on its fixed dictionary lookup.

No live application behavior, test results, published release artifacts, private customer JSON contents, local SQLite records, or complete runtime profile-release behavior were verified. These exclusions are intentional, not evidence that the underlying features are absent.
