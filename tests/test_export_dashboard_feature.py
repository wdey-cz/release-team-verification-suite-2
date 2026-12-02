import random
import time
import traceback

import pytest

from core.base_page import HeaderNavBar
from pages.cozeva_export_dashboard_page import CozevaExportDashboardPage, SidebarOptionMissing


@pytest.mark.ExportDashboardTestPackage
class TestExportDashboard:

    @pytest.mark.SupportExportDashboard
    def test_support_export_dashboard(self, logged_in_driver, base_url, config_assists):
        """
        Feature - F_11_Export_Dashboard
        Flow: request every export -> log out -> wait -> log in -> download each export from the
        Export Dashboard -> compare each CSV with its UI table -> log out.

        Test Case IDs -
         Session steps (run once):
          F_11_00_1: Log out, wait for the exports and log back in
          F_11_00_2: Open the Export Dashboard
          F_11_00_3: Log out at the end
         Per export (NN = export number, in ALL_EXPORTS order):
          Sidebar exports:
          01 Contact Log, 02 Sticket Log, 03 Hospital Activity,
          04 Supplemental Data, 05 HCC Chart List, 06 AWV Chart List
          Hardcoded-link exports:
          07 Patient List,
          08 Audit Log - Supplemental Data, 09 Annotation - Supplemental Data,
          10 Audit Log - HCC Chart List,    11 Annotation - HCC Chart List,
          12 Audit Log - AWV Chart List,    13 Annotation - AWV Chart List
          F_11_NN_1: Request export (download menu option)
                     (chart lists: needs >= 2500 records, Created From widened to 01/01/2024 if needed;
                      Audit Log / Annotation: needs >= 10000 records; otherwise SKIPPED)
          F_11_NN_2: Export from this run is ready on the Export Dashboard
                     (matched on Type + Export Name prefix + Customer + "Job created on":
                      request time +/- 5 s, or the next cron run for cron exports; status Success)
          F_11_NN_3: Export CSV downloaded
          F_11_NN_4: Export CSV data matches the UI table
                     (Audit Log / Annotation: "CSV has data" - no UI comparison, the CSV must
                      contain a header and at least one data row)
         Export Dashboard page (run at the end, before the final log out):
          F_11_20_1: "Export Dashboard" title shown
          F_11_20_2: Active Exports / Exports Completed counters shown
          F_11_20_3: After no export is running (dashboard reloaded up to 10 min), the Exports Completed
                     counter equals the number of Success rows on all pages (Next until the last page)
          F_11_20_4: FAQ text on hovering the 'i' icon (export types + statuses)
          F_11_20_5: Table headers: Job created on, Export Name, Type, Customer Name, Status
          F_11_20_6: Filter icon opens the filter panel
          F_11_20_7: Type filter options: All, Annotation, Audit Log, Chart List, Contact Log,
                     Hospital Activity, Patients List, Sticket Log
          F_11_20_8: Random type applied -> every visible row has that type
        """
        driver = logged_in_driver
        rc = config_assists.get_run_configuration()
        failed_cases = 0

        STEP_NAMES = {
            1: "Request export",
            2: "Ready on Export Dashboard",
            3: "Download CSV",
            4: "CSV data matches UI",
        }

        # Test case ID -> perf_counter() when the case started (set in heartbeat())
        case_started = {}

        def time_taken(test_case_id):
            # Seconds from the case start to now (report "Time Taken" column); 0.00 if the case never started
            started = case_started.pop(test_case_id, None)
            return f"{time.perf_counter() - started:.2f}" if started is not None else "0.00"

        def log_case(test_case_id, message, passed, comment):
            nonlocal failed_cases
            elapsed = time_taken(test_case_id)
            print(f"[{test_case_id}] {'PASSED' if passed else 'FAILED'} ({elapsed}s): {comment}")
            config_assists.add_log_test_case(
                message=message,
                test_case_id=test_case_id,
                status='PASSED' if passed else 'FAILED',
                driver=driver,
                time_taken_ms=elapsed,
                comment=comment
            )
            if not passed:
                failed_cases += 1

        def log_skip(test_case_id, message, comment):
            # Not a failure: the case could not be checked (e.g. not enough data)
            elapsed = time_taken(test_case_id)
            print(f"[{test_case_id}] SKIPPED ({elapsed}s): {comment}")
            config_assists.add_log_test_case(
                message=message,
                test_case_id=test_case_id,
                status='SKIPPED',
                driver=driver,
                time_taken_ms=elapsed,
                comment=comment
            )

        def log_sidebar_missing(test_case_id, message, error):
            # Missing sidebar option: shown as a warning and counted as a failed case
            config_assists.add_log_update(message=f"WARNING: {error}", driver=driver, status="Warning")
            log_case(test_case_id, message, False, f"WARNING: {error}")

        def collect_mismatches(result):
            return [
                f"Column: {cell['column']} | CSV: {cell['csv_value']} | UI: {cell['ui_value']}"
                for row in result for cell in row if not cell["match"]
            ]

        rc.base_landing_url = driver.current_url
        header_nav = HeaderNavBar(driver)
        export_page = CozevaExportDashboardPage(driver, lane_id=rc.lane_id)
        # Sidebar exports (EXPORTS) + exports opened from a hardcoded link (LINK_EXPORTS)
        exports = CozevaExportDashboardPage.ALL_EXPORTS
        logged_out = False

        # Export key -> two-digit export number used in the test case IDs
        export_no = {key: f"{i:02d}" for i, key in enumerate(exports, start=1)}

        def export_case(key, step):
            # e.g. ("F_11_05_2", "HCC Chart List - Step 2: Ready on Export Dashboard")
            step_name = STEP_NAMES[step]
            if step == 4 and exports[key]["compare"] == "_check_has_data":
                # Audit Log / Annotation: no CSV-vs-UI comparison, only the file contents are checked
                step_name = "CSV has data"
            return (f"F_11_{export_no[key]}_{step}",
                    f"{exports[key]['label']} - Step {step}: {step_name}")

        def heartbeat(case_id, message):
            # Marks the start of a case: its Time Taken is measured from here
            case_started[case_id] = time.perf_counter()
            config_assists.add_log_heartbeat(f"Starting {case_id}: {message}", driver=driver, status="STARTED")

        try:
            selected_customer = config_assists.db.get_customer_name_from_id(rc.client_id) if rc.client_id else None
            config_assists.add_log_update(
                message=f"Starting Export Dashboard validation for customer: {selected_customer or 'N/A'}",
                driver=driver)
            config_assists.add_log_heartbeat("Starting Regression on F_11_Export_Dashboard", driver=driver,
                                             status="STARTED")

            # Customer shown on the Export Dashboard for each export: link exports carry their own customer
            def dashboard_customer(key):
                cust_id = CozevaExportDashboardPage.link_customer_id(key)
                if not cust_id:
                    return selected_customer
                try:
                    return config_assists.db.get_customer_name_from_id(cust_id)
                except Exception:
                    traceback.print_exc()
                    return None  # unknown name: match on Type / Export Name / time only

            # ================= STEP 1 (per export) : REQUEST ALL EXPORTS =================
            triggered = []

            def request_exports(export_keys):
                for key in export_keys:
                    case_id, message = export_case(key, 1)
                    heartbeat(case_id, message)
                    try:
                        queued, comment = export_page.trigger_export(key)
                        if queued:
                            triggered.append(key)
                            log_case(case_id, message, True, comment)
                        else:
                            log_skip(case_id, message, comment)
                    except SidebarOptionMissing as e:
                        log_sidebar_missing(case_id, message, e)
                    except Exception as e:
                        traceback.print_exc()
                        log_case(case_id, message, False, f"Could not request the {exports[key]['label']} export: {e}")
                    finally:
                        try:
                            export_page.navigate_to_url(rc.base_landing_url)
                        except Exception:
                            traceback.print_exc()

            # Sidebar exports
            request_exports(CozevaExportDashboardPage.EXPORTS)
            # Exports opened from a hardcoded link (Patient List, Audit Log, Annotation)
            request_exports(CozevaExportDashboardPage.LINK_EXPORTS)

            if not triggered:
                config_assists.add_log_update("No export was requested; nothing to download or validate.",
                                              driver=driver)

            # ================= F_11_00_1 : LOG OUT, WAIT, LOG BACK IN =================
            relogin_ok = False
            relogin_case = ("F_11_00_1", "Session - Log out, wait for exports, log back in")
            if triggered:
                heartbeat(*relogin_case)
                try:
                    export_page.logout(rc)
                    wait_seconds = CozevaExportDashboardPage.EXPORT_WAIT_SECONDS
                    deadline = time.time() + wait_seconds
                    while time.time() < deadline:
                        remaining = int(deadline - time.time())
                        config_assists.add_log_heartbeat(
                            f"Waiting for exports to finish: {remaining // 60} min {remaining % 60} s left",
                            driver=None, status="Info")
                        time.sleep(min(300, max(0, deadline - time.time())))

                    relogin_ok = export_page.relogin(rc, config_assists)
                    log_case(*relogin_case, relogin_ok,
                             f"Logged out, waited {wait_seconds // 60} min and logged back in.")
                except Exception as e:
                    traceback.print_exc()
                    log_case(*relogin_case, False, f"Log out / log back in failed: {e}")

            # ================= F_11_00_2 : OPEN EXPORT DASHBOARD =================
            dashboard_ok = False
            dashboard_case = ("F_11_00_2", "Session - Open Export Dashboard")
            if relogin_ok:
                heartbeat(*dashboard_case)
                try:
                    dashboard_ok = export_page.open_export_dashboard()
                    log_case(*dashboard_case, dashboard_ok,
                             "Export Dashboard opened in a new tab." if dashboard_ok
                             else "Export Dashboard did not open in a new tab.")
                except SidebarOptionMissing as e:
                    log_sidebar_missing(*dashboard_case, e)
                except Exception as e:
                    traceback.print_exc()
                    log_case(*dashboard_case, False, f"Could not open the Export Dashboard: {e}")
            elif triggered:
                log_case(*dashboard_case, False, "Not run: logging back in failed.")

            # ================= STEPS 2 + 3 (per export) : READY ON DASHBOARD, DOWNLOAD =================
            downloaded = {}
            if dashboard_ok:
                export_page.clear_download_dir()
            for key in triggered:
                ready_id, ready_msg = export_case(key, 2)
                download_id, download_msg = export_case(key, 3)

                if not dashboard_ok:
                    log_case(ready_id, ready_msg, False, "Not run: the Export Dashboard did not open.")
                    log_case(download_id, download_msg, False, "Not run: the Export Dashboard did not open.")
                    continue

                heartbeat(ready_id, ready_msg)
                row = None
                try:
                    row, match_info = export_page.find_export_row(key, dashboard_customer(key))
                    if row is None:
                        log_case(ready_id, ready_msg, False, match_info)
                    else:
                        ok, status, percent = export_page.is_row_successful(row)
                        log_case(ready_id, ready_msg, ok, f"Status: {status} ({percent}%). {match_info}")
                        if not ok:
                            row = None
                except Exception as e:
                    traceback.print_exc()
                    row = None
                    log_case(ready_id, ready_msg, False, f"Could not read the Export Dashboard: {e}")

                heartbeat(download_id, download_msg)
                if row is None:
                    log_case(download_id, download_msg, False,
                             "Not run: the export from this run is not ready on the Export Dashboard.")
                    continue
                try:
                    file_path = export_page.download_row_csv(row, key)
                    log_case(download_id, download_msg, file_path is not None,
                             f"Downloaded '{export_page.last_downloaded_name}' as {file_path}" if file_path
                             else "Clicked download, but no CSV arrived in the download folder.")
                    if file_path:
                        downloaded[key] = file_path
                except Exception as e:
                    traceback.print_exc()
                    log_case(download_id, download_msg, False, f"Download failed: {e}")

            if dashboard_ok:
                export_page.close_export_dashboard()

            # ================= STEP 4 (per export) : CSV DATA MATCHES UI =================
            for key in triggered:
                label = exports[key]["label"]
                case_id, message = export_case(key, 4)
                heartbeat(case_id, message)
                if key not in downloaded:
                    log_case(case_id, message, False, "Not run: no CSV was downloaded for this export.")
                    continue
                if not CozevaExportDashboardPage.has_validation_rules(key):
                    log_skip(case_id, message, f"No CSV-vs-UI rules configured yet for {label}.")
                    continue
                try:
                    result, evidence_file = export_page.validate_export_file(key, downloaded[key])
                    mismatches = collect_mismatches(result)
                    if exports[key]["compare"] == "_check_has_data":
                        file_info = result[0][0]["csv_value"]
                        log_case(case_id, message, not mismatches,
                                 f"CSV has data: {file_info}." if not mismatches
                                 else f"CSV has no data rows: {file_info}.")
                    else:
                        log_case(case_id, message, not mismatches,
                                 f"CSV matches the {label} table. Evidence: {evidence_file}" if not mismatches
                                 else f"{len(mismatches)} mismatches (evidence: {evidence_file}):\n" + "\n".join(mismatches))
                except SidebarOptionMissing as e:
                    log_sidebar_missing(case_id, message, e)
                except Exception as e:
                    traceback.print_exc()
                    log_case(case_id, message, False, f"Validation failed: {e}")
                finally:
                    try:
                        export_page.navigate_to_url(rc.base_landing_url)
                    except Exception:
                        traceback.print_exc()

            # ================= F_11_20_* : EXPORT DASHBOARD PAGE (UI) =================
            ui_cases = {
                1: "Export Dashboard UI - Title shown",
                2: "Export Dashboard UI - Active / Completed counters shown",
                3: "Export Dashboard UI - Exports Completed counter matches the Success rows",
                4: "Export Dashboard UI - FAQ text on the 'i' icon",
                5: "Export Dashboard UI - Table headers",
                6: "Export Dashboard UI - Filter panel opens",
                7: "Export Dashboard UI - Type filter options",
                8: "Export Dashboard UI - Type filter shows only the selected type",
            }

            def ui_case(n):
                return f"F_11_20_{n}", ui_cases[n]

            def run_ui_case(n, check):
                # check() returns (passed, comment); exceptions fail the case. Returns passed.
                case_id, message = ui_case(n)
                heartbeat(case_id, message)
                try:
                    passed, comment = check()
                except Exception as e:
                    traceback.print_exc()
                    passed, comment = False, f"Check failed: {e}"
                log_case(case_id, message, passed, comment)
                return passed

            # Still logged in: either we logged back in, or nothing was exported (no logout happened)
            ui_dashboard_ok = False
            if relogin_ok or not triggered:
                heartbeat("F_11_20_0", "Export Dashboard UI - open dashboard")
                try:
                    ui_dashboard_ok = export_page.open_export_dashboard()
                except Exception:
                    traceback.print_exc()

            if not ui_dashboard_ok:
                for n in ui_cases:
                    log_case(*ui_case(n), False, "Not run: the Export Dashboard could not be opened.")
            else:
                try:
                    # 1. Title
                    run_ui_case(1, export_page.check_dashboard_title)

                    # 2. Counters present
                    counters = {}

                    def check_counters_shown():
                        active, completed, text = export_page.read_dashboard_counters()
                        counters.update(active=active, completed=completed)
                        ok = active is not None and completed is not None
                        return ok, (f"Counters shown - {text}." if ok else f"Counter missing or not a number - {text}.")
                    counters_shown = run_ui_case(2, check_counters_shown)

                    # 3. Exports Completed counter = number of Success rows on ALL pages,
                    #    counted once no export is running any more
                    def check_counters_accurate():
                        still_active, waited = export_page.wait_for_no_active_exports()
                        _, completed_before, _ = export_page.read_dashboard_counters()
                        success, total, by_status, pages, info_text = export_page.count_dashboard_exports()
                        _, completed_after, _ = export_page.read_dashboard_counters()
                        ok = success in (completed_before, completed_after)
                        breakdown = ", ".join(f"{s}: {c}" for s, c in sorted(by_status.items()))
                        wait_note = (f"No exports running (waited {waited}s)." if still_active == 0 else
                                     f"{still_active} exports were still running after waiting {waited}s.")
                        return ok, (f"{wait_note} Exports Completed counter: {completed_before}"
                                    + (f" (after counting: {completed_after})" if completed_after != completed_before else "")
                                    + f"; Success rows counted: {success} "
                                    f"({'match' if ok else 'DO NOT match'}). Went through {pages} pages, "
                                    f"{total} rows (by status - {breakdown}). Table info: '{info_text}'.")
                    if counters_shown:
                        run_ui_case(3, check_counters_accurate)
                    else:
                        log_case(*ui_case(3), False, "Not run: the counters are not shown.")

                    # 4. FAQ popover
                    def check_faq():
                        missing, text = export_page.check_faq_popover()
                        if not text:
                            return False, "No FAQ text appeared when hovering (or clicking) the 'i' icon."
                        return not missing, ("FAQ text shows all export types and statuses." if not missing
                                             else f"FAQ text is missing: {missing}. Shown: '{text}'")
                    run_ui_case(4, check_faq)

                    # 5. Table headers
                    def check_headers():
                        headers = export_page.get_dashboard_headers()
                        expected = CozevaExportDashboardPage.EXPECTED_DASHBOARD_HEADERS
                        missing = [h for h in expected if h.lower() not in [x.lower() for x in headers]]
                        return not missing, (f"All headers present: {expected}." if not missing
                                             else f"Missing headers: {missing}. Found: {headers}")
                    run_ui_case(5, check_headers)

                    # 6. Filter panel
                    filter_open = run_ui_case(6, lambda: (
                        (True, "Filter panel opened with the Type dropdown.")
                        if export_page.open_dashboard_filter()
                        else (False, "Clicking the filter icon did not open the filter panel.")))

                    # 7. Type options
                    type_options = []

                    def check_type_options():
                        found = export_page.get_type_filter_options()
                        type_options.extend(found)
                        expected = CozevaExportDashboardPage.EXPECTED_TYPE_OPTIONS
                        missing = [o for o in expected if o.lower() not in [f.lower() for f in found]]
                        extra = [f for f in found if f.lower() not in [o.lower() for o in expected]]
                        ok = not missing and not extra
                        return ok, (f"Type options as expected: {found}." if ok
                                    else f"Type options differ. Missing: {missing}, unexpected: {extra}. Found: {found}")
                    if filter_open:
                        run_ui_case(7, check_type_options)
                    else:
                        log_case(*ui_case(7), False, "Not run: the filter panel did not open.")

                    # 8. Apply a random type and check every visible row has that type
                    def check_type_filter():
                        choices = [o for o in type_options if o.lower() != "all"]
                        selected = random.choice(choices)
                        export_page.apply_type_filter(selected)
                        types = export_page.get_visible_row_types()
                        if not types:
                            return True, f"Filtered by '{selected}': no exports of this type on the dashboard."
                        wrong = [t for t in types if t.lower() != selected.lower()]
                        return not wrong, (f"Filtered by '{selected}': all {len(types)} visible rows are '{selected}'."
                                           if not wrong else
                                           f"Filtered by '{selected}': {len(wrong)} of {len(types)} visible rows have "
                                           f"another type: {sorted(set(wrong))}")
                    if filter_open and type_options:
                        run_ui_case(8, check_type_filter)
                    else:
                        log_case(*ui_case(8), False, "Not run: no Type filter options were found.")
                finally:
                    export_page.close_export_dashboard()

            # ================= F_11_00_3 : FINAL LOG OUT =================
            logout_case = ("F_11_00_3", "Session - Log out at the end")
            heartbeat(*logout_case)
            try:
                export_page.logout(rc)
                logged_out = True
                log_case(*logout_case, True, "Logged out at the end of the export flow.")
            except Exception as e:
                traceback.print_exc()
                log_case(*logout_case, False, f"Log out failed: {e}")

            config_assists.add_log_heartbeat("Finished Export Dashboard cases", driver=driver, status="FINISHED")

            if failed_cases == 0:
                config_assists.add_log_update("All test cases passed for " + rc.test_name, driver=driver)
            else:
                config_assists.add_log_update(f"{failed_cases} test cases failed for " + rc.test_name, driver=driver)

        finally:
            # If the flow stopped before the final logout: close leftover tabs and return to start
            if not logged_out:
                try:
                    while len(driver.window_handles) > 1:
                        driver.switch_to.window(driver.window_handles[-1])
                        driver.close()
                    driver.switch_to.window(driver.window_handles[0])
                    header_nav.navigate_to_url(rc.base_landing_url)
                    header_nav.ajax_preloader_wait("Return to start")
                except Exception:
                    traceback.print_exc()

        assert failed_cases < 1, f"{failed_cases} test cases have failed in this test: {rc.test_name}."
