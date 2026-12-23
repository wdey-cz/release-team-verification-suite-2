# Feature Test File Structure

This is the required layout for feature test files in `tests/` (`tests/test_*_feature.py`). Read it before writing or editing a feature test. The reference implementation is `tests/test_registries_feature.py`.

When this document and an older test file disagree, follow this document for new or edited code. Do not restructure an unrelated test file just to match it unless asked.

## 1. File layout

```python
import time
from random import choice

import pytest
import traceback
from core.helpers import Helpers
from pages.cozeva_registries_page import CozevaRegistriesPage
from core.base_page import HeaderNavBar


@pytest.mark.<ComboPackMarker>
@pytest.mark.<FeatureTestPackageMarker>
class Test<Feature>:

    @pytest.mark.<RoleOrScopeMarker>
    def test_<scope>_<feature>(self, logged_in_driver, base_url, config_assists):
        """
        Feature - F_XX_<FeatureName>
        Test Cases -
         F_XX_01: Validate ...
         F_XX_02: Validate ... (not implemented yet)
        """
        try:
            # 2. Setup
            # 3. One block per test case
            # 4. End of test
        except Exception as e:
            traceback.print_exc()
            raise
```

- One pytest function holds many logical test cases (`F_XX_YY`). Do not split logical cases into separate pytest functions, and do not add helper functions to the test file.
- Register every marker in `pytest.ini`.
- The docstring lists every case ID in order. Mark unimplemented cases with `(not implemented yet)`.
- Keep the `try` / `except Exception` / `traceback.print_exc()` / `raise` wrapper. `pytest.skip` and `pytest.fail` are not caught by it, so they work as normal.

## 2. Setup

In this order:

1. `driver = logged_in_driver` and `rc = config_assists.get_run_configuration()`.
2. Role scope check. If `rc.user_role` is out of scope, print and log an update, then `pytest.skip(...)`.
3. `failed_cases = 0`.
4. `rc.base_landing_url = driver.current_url`. Every case returns to this URL.
5. Initialize every page object into a named local variable, for example `registries_page = CozevaRegistriesPage(driver)`. Never call a method on an inline constructor such as `CozevaRegistriesPage(driver).method()`.
6. Print and log the "Starting Regression on F_XX_<FeatureName>" heartbeat with `status="STARTED"`.

## 3. Test case block

Every case uses the same shape:

```python
            # ---------------- F_XX_YY: <case title> ----------------
            # <One or two lines of intent, as # comments. Never use bare '''...''' or """...""" strings.>
            print("Starting test case F_XX_YY: <case title>")
            config_assists.add_log_heartbeat("Starting test case F_XX_YY: <case title>", driver=driver,
                                             status="STARTED")

            <body: page-object calls, checks, add_log_test_case calls>

            print("Finished test case F_XX_YY: <case title>")
            config_assists.add_log_heartbeat("Finished test case F_XX_YY: <case title>", driver=driver,
                                             status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)
```

- The header comment line, the "Starting" heartbeat, the "Finished" heartbeat and the reset navigation are at the top level of the case. They are never inside an `if`, `else` or loop. The case must always log Finished and reset, whatever path the body takes.
- Merged cases (for example F_02_02, F_02_03 and F_02_04) share one block. Name all of them in the header and heartbeats, and log each one with its own `test_case_id`.
- Keep nesting shallow. Prefer setting a value, then one `if not value: <skip update> else: <body>`, over nested `if` blocks.

## 4. Logging rules

### Test case results

Write the full `config_assists.add_log_test_case(...)` call in every branch, with the status written literally. Do not compact pass and fail into a shared `status` variable with a single call.

```python
            if <check passed>:
                config_assists.add_log_test_case(
                    message=f"Validate <thing> for {lob} LOB",
                    test_case_id="F_XX_YY",
                    status='PASSED', driver=driver,
                    comment=f"<what was observed>.")
            else:
                config_assists.add_log_test_case(
                    message=f"Validate <thing> for {lob} LOB",
                    test_case_id="F_XX_YY",
                    status='FAILED', driver=driver,
                    comment=f"<what was observed and why it failed>.")
                failed_cases += 1
```

- Increment `failed_cases` exactly once per logged FAILED result, directly after the call.
- Give each loop iteration a distinct `message` (include the LoB or measure name) and keep the parent `test_case_id`.
- A `comment` variable may be built in branches to explain a failure, but the call itself still passes `status='FAILED'` literally.
- F_02_06 in `tests/test_registries_feature.py` still uses a shared `status` variable with a single call. That is existing code, not the pattern to copy.

### Heartbeats and updates

- Heartbeats mark case boundaries only: `"Starting test case F_XX_YY: <title>"` with `status="STARTED"`, and `"Finished test case F_XX_YY: <title>"` with `status="FINISHED"`. Use "Starting", never "Started".
- Everything else in a case is an update (`config_assists.add_log_update`), for example "Switched to <lob> Lob for test case ...", "Randomly selected measure ...", or skip reasons.
- Always pass `driver=driver` to heartbeats, updates and test case logs.
- Put a `print(...)` with the same message on the line directly before every `add_log_heartbeat` and `add_log_update` call. `config_assists` writes only to the database. The prints are console debug output for developers, and users do not see them.

## 5. Failures, skips and stubs

- **Missing prerequisite** (for example, registry scores cannot be read): log the case as FAILED with a comment that explains the reason, increment `failed_cases`, skip the rest of that case, and continue to the next case. Do not `raise` from inside a case, because that stops every later case from running and reporting.
- **Not applicable** (for example, the client has no LoB that supports the feature): log an update that says the case is skipped and why. Do not log PASSED or FAILED.
- **Valid absence of data**: if the requirement allows no data, it is not a failure. Log PASSED with a comment that says no data was expected. If the requirement needs data, an empty result is a FAILED result.
- **Not implemented yet**: do not log Starting and Finished heartbeats for a case that does nothing. Use a `# TODO` comment and one print and update:

```python
            # ---------------- F_XX_YY: <case title> ----------------
            # TODO: <what the case should validate>. Not implemented yet.
            print("Test case F_XX_YY: <case title> is not implemented yet, skipping.")
            config_assists.add_log_update("Test case F_XX_YY: <case title> is not implemented yet, skipping.", driver=driver)
```

## 6. Page-object boundaries

- Locators, DOM interaction and page-related constants live in `pages/`. Tests read them from the initialized page object, for example `registries_page.HCC_LOBS`, `registries_page.OVERALL_RATING_TREND_LOBS`, `registries_page.NO_MEASURES_AVAILABLE` and `mspl_page.EXPECTED_MSPL_TYPES_BY_ROLE`.
- Do not hard-code LoB names, role-to-page mappings or other page data in a test file. Add a constant to the page object instead.
- Compare sentinel return values explicitly (`is None`, `== registries_page.NO_MEASURES_AVAILABLE`, `isinstance(scores, str)`), never by truthiness alone.

## 7. End of test

After the last case:

```python
            if failed_cases == 0:
                print("All test cases passed for " + rc.test_name)
                config_assists.add_log_update("All test cases passed for " + rc.test_name, driver=driver)
            else:
                print(f"{failed_cases} test cases failed for " + rc.test_name)
                config_assists.add_log_update(f"{failed_cases} test cases failed for " + rc.test_name, driver=driver)

            # return to start
            header_nav.navigate_to_url(rc.base_landing_url)
            header_nav.ajax_preloader_wait("Return to start")
            assert failed_cases < 1, f"{failed_cases} test cases have failed in this test: {rc.test_name}."
```

There is exactly one aggregate assertion per pytest function, and it is the last statement in the `try` block.

## 8. Checklist for a new or edited case

- [ ] Case ID is listed in the docstring, with `(not implemented yet)` if it is a stub.
- [ ] Header comment line and `#` intent comments, with no bare strings.
- [ ] Starting and Finished heartbeats with `status=` and `driver=`, each preceded by a `print`.
- [ ] Finished heartbeat and reset navigation are at the top level of the case.
- [ ] Every update has `driver=` and is preceded by a `print`.
- [ ] Every result uses the full `add_log_test_case` call, and each FAILED call is followed by `failed_cases += 1`.
- [ ] Missing prerequisites log FAILED and continue, with no `raise` inside a case.
- [ ] Page objects are initialized into named variables, and page data comes from page-object constants.
- [ ] `python -m py_compile` passes and the file still collects offline:
  `$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'; python -B -m pytest --noconftest --collect-only -q -o 'addopts=' -p no:cacheprovider tests\<file>.py`
