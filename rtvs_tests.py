import time
import traceback
import os
from random import choice

from core.driver_factory import WebDriverFactory
from pages.cozeva_login_page import CozevaLoginPage
from core.config import Config
from multiprocessing import Pool
from config.rtvsdb import RTVSDB

from pages.cozeva_mfa_page import CozevaMFAPage
from pages.cozeva_patient_dashboard_page import CozevaPatientDashboardPage
from pages.cozeva_reason_for_login_page import CozevaReasonForLoginPage
from core.base_page import HeaderNavBar
from pages.cozeva_users_page import CozevaUsersPage
from pages.cozeva_payment_tool_page import CozevaPaymentToolPage
from pages.cozeva_providers_page import CozevaProvidersPage
from pages.cozeva_analytics_page import AnalyticsLandingPage,AnalyticsWorksheetPage
from pages.cozeva_registries_page import CozevaRegistriesPage
from pages.cozeva_mspl_page import CozevaMSPLPage
from selenium.webdriver.common.by import By


def print_global_search_state(header_nav, label):
    """Terminal-only snapshot of the global search results page, used to debug the result-tab clicks."""
    driver = header_nav.driver
    print(f"[GS DEBUG] ---- {label} ----")
    print("[GS DEBUG] Current URL:", driver.current_url)
    print("[GS DEBUG] On search results page (/registries/search):", "/registries/search" in driver.current_url)
    print("[GS DEBUG] Open tabs:", len(driver.window_handles))
    print("[GS DEBUG] 'No results found' shown:", bool(driver.find_elements(*header_nav.GLOBAL_SEARCH_NO_RESULTS)))
    print("[GS DEBUG] Collection headers:", len(driver.find_elements(*header_nav.GLOBAL_SEARCH_COLLECTION_HEADER)))
    for tab_name, locator in (("Practices", header_nav.GLOBAL_SEARCH_PRACTICES_TAB),
                              ("Providers", header_nav.GLOBAL_SEARCH_PROVIDERS_TAB),
                              ("Patients", header_nav.GLOBAL_SEARCH_PATIENTS_TAB)):
        tabs = driver.find_elements(*locator)
        print(f"[GS DEBUG] {tab_name} tab ({locator[1]}): present={bool(tabs)}, displayed={bool(tabs) and tabs[0].is_displayed()}")
    search_links = driver.find_elements(By.CSS_SELECTOR, "[id^='search_'][id$='_link']")
    print("[GS DEBUG] All search_*_link ids on page:", [link.get_attribute("id") for link in search_links])
    print("[GS DEBUG] Result rows:", len(driver.find_elements(*header_nav.GLOBAL_SEARCH_PATIENTS_LIST)))


def global_search_debug(driver, db, client_id):
    """Replica of tests/test_global_search_feature.py with terminal output instead of config_assists logging."""
    failed_cases = 0
    search_strings = {'Practice': None, 'Provider': None, 'Patient': None}
    double_masked_count = 0
    base_landing_url = driver.current_url
    print("[GS] Starting global search debug run. Base landing URL:", base_landing_url)

    registries_page = CozevaRegistriesPage(driver)
    mspl_page = CozevaMSPLPage(driver)
    header_nav = HeaderNavBar(driver)
    client_name = db.get_customer_name_from_id(client_id)
    print("[GS] Client ID:", client_id, "Client name:", client_name)

    # ---------------- Collect search strings from a random measure's MSPL ----------------
    try:
        measures = registries_page.fetch_num_den_from_registry()
        if isinstance(measures, str) or not measures:
            print("[GS] Cannot collect global search data:", measures if isinstance(measures, str) else "no registry scores could be read")
            return
        random_measure = choice(list(measures.keys()))
        print("[GS] Clicking on random measure:", random_measure, "with Metric ID:", measures[random_measure]['METRIC_ID'])
        registries_page.click_on_measure_by_metric_id(measures[random_measure]['METRIC_ID'])
        registries_page.ajax_preloader_wait("Loading mspl for measure: " + random_measure)

        if mspl_page.is_mspl_page_opened():
            print("[GS] MSPL page loaded, type:", mspl_page.fetch_mspl_type())
            practice_names = mspl_page.fetch_practice_names()
            provider_names = mspl_page.fetch_provider_names()
            patient_names = mspl_page.fetch_patient_names()
            print("[GS] Collected counts - practices:", len(practice_names or []), "providers:", len(provider_names or []), "patients:", len(patient_names or []))
            search_strings['Practice'] = choice(practice_names) if practice_names else None
            search_strings['Provider'] = choice(provider_names) if provider_names else None
            search_strings['Patient'] = choice(patient_names) if patient_names else None
            print("[GS] Practice search string:", search_strings['Practice'])
            print("[GS] Provider search string:", search_strings['Provider'])
            if search_strings['Patient']:
                # Patient names are PHI, so only print their shape.
                print("[GS] Patient search string: [PHI], length:", len(search_strings['Patient']),
                      "has comma:", "," in search_strings['Patient'], "has newline:", "\n" in search_strings['Patient'])
            else:
                print("[GS] Patient search string: None")
            double_masked_count = len([name for name in (patient_names or []) if mspl_page.DOUBLE_MASKED_NAME_PATTERN.fullmatch(name.strip())])
            print("[GS] Double masked patient names:", double_masked_count, "of", len(patient_names or []))
        else:
            print("[GS] Failed to load MSPL page for measure:", random_measure)
        registries_page.navigate_to_url(base_landing_url)
        registries_page.ajax_preloader_wait("Returning to registries page after collecting search strings")
    except Exception as e:
        print("[GS] Error during MSPL data collection:", e)
        traceback.print_exc()
        return

    # ---------------- F_03_01 to F_03_06: search, check header, click result ----------------
    for string_type, header_id, nav_id in (("Practice", "F_03_01", "F_03_02"),
                                           ("Provider", "F_03_03", "F_03_04"),
                                           ("Patient", "F_03_05", "F_03_06")):
        search_value = search_strings[string_type]
        shown_value = "[PHI]" if string_type == "Patient" else search_value
        if not search_value:
            print(f"[GS] No {string_type} search string collected, skipping {header_id} and {nav_id}.")
            continue
        if string_type == "Patient" and double_masked_count:
            print(f"[GS] {header_id} and {nav_id} Unexecuted: Unable to global search double masked names")
            continue

        print(f"[GS] Starting test case {header_id}: Validate collection header for {string_type} search ({shown_value})")
        try:
            header_nav.enter_global_search_value(search_value, string_type)
            start_time = time.perf_counter()
            collection_header_visible = header_nav.submit_global_search()
            print(f"[GS] submit_global_search returned {collection_header_visible} in {time.perf_counter() - start_time:.2f}s")
            header_nav.ajax_preloader_wait("Global search for " + string_type)
            print_global_search_state(header_nav, f"after {string_type} search submit")
            print(f"[GS] {header_id}:", "PASSED" if collection_header_visible else "FAILED")
            if not collection_header_visible:
                failed_cases += 1
        except Exception as e:
            print(f"[GS] {header_id}: FAILED with error:", e)
            traceback.print_exc()
            failed_cases += 1

        print(f"[GS] Starting test case {nav_id}: {string_type} page loading after global search")
        tab_switched = False
        try:
            if not header_nav.click_global_search_result(string_type, client_name):
                print(f"[GS] {nav_id} Unexecuted: Global search yielded results, but none of the results matched with the current org name")
                header_nav.navigate_to_url(base_landing_url)
                header_nav.ajax_preloader_wait(f"Returning to registries page after {string_type} search test case")
                continue
            start_time = time.perf_counter()
            tab_switched = header_nav.switch_tab(1)
            print(f"[GS] Switched to new tab: {tab_switched}")
            header_nav.ajax_preloader_wait("Global search result for " + string_type)
            if string_type == "Patient":
                pat_dash = CozevaPatientDashboardPage(driver)
                loaded = pat_dash.is_patient_dashboard_opened()
            else:
                loaded = registries_page.is_registries_page_opened()
            print(f"[GS] {nav_id}:", "PASSED" if loaded else "FAILED", f"({time.perf_counter() - start_time:.2f}s), URL: {driver.current_url}")
            if not loaded:
                failed_cases += 1
        except Exception as e:
            print(f"[GS] {nav_id}: FAILED with error:", str(e).splitlines()[0])
            print_global_search_state(header_nav, f"{nav_id} failure")
            traceback.print_exc()
            failed_cases += 1
        finally:
            if tab_switched:
                header_nav.switch_tab_and_close_current(0)
                print("[GS] Closed result tab and switched back to the original tab")

        header_nav.navigate_to_url(base_landing_url)
        header_nav.ajax_preloader_wait(f"Returning to registries page after {string_type} search test case")
        print(f"[GS] Finished {header_id} and {nav_id}, back on the registries page")

    print("[GS] Global search debug run finished.", "All test cases passed." if failed_cases == 0 else f"{failed_cases} test cases failed.")


def login_splash_test():
    print("Initializing WebDriver...")
    driver, profile = WebDriverFactory.get_driver(use_chrome_profile=True, download_directory=Config.RTVS_DOWNLOADS_DIR, lane_id='1')
    db = RTVSDB()
    user_role, user_name = "CS", "wdey.cs"
    # 3300 is the client the F_03_06 patient search fails on; 1500 passes.
    client_id = "3300"
    #user_role, user_name = "Office Admin Practice Delegate", "AltaMed_Abigail"
    #user_role, user_name = "Provider", "altamed_kprice"
    try:
        login_page = CozevaLoginPage(driver)
        print("Navigating to login page...")
        login_page.go_to_login_page("https://www.cozeva.com")
        print("Performing login...")
        username = os.environ.get("CS2_RTVS_User")
        password = os.environ.get("CS2_RTVS_Password")
        if not username or not password:
            raise RuntimeError("CS2_RTVS_User / CS2_RTVS_Password environment variables are not set.")
        login_page.enter_credentials_and_login(username, password)
        print("Login Complete. Waiting for 5 seconds...")
        login_page.sleep_code(5)

        # check if we were sent to the MFA page
        mfa_page = CozevaMFAPage(driver)
        if mfa_page.is_mfa_page_opened():
            mfa_page.wait_for_user_mfa_and_navigation(timeout=180)

        reason_page = CozevaReasonForLoginPage(driver)
        if reason_page.is_reason_page_opened():
            reason_page.enter_reason_select_customer_and_submit(client_id=client_id)
            reason_page.ajax_preloader_wait()

        print("We should be logged in now. Current URL:", driver.current_url)

        # Now lets code Masqurade after login is user_role is not Cozeva Support
        header_nav = HeaderNavBar(driver)
        if user_role != "CS":
            print("Starting Masquerade process...")
            header_nav.click_user_dropdown_option("Users")
            print("Masquerade started... Reached users page")
            print("Now Switching POM to users page to continue Masquerade")
            # Here you would continue with the Masquerade process using the UsersPage POM
            print("Selected user to masquerade:", user_name)
            mfa_page.sleep_code(3)

            users_page = CozevaUsersPage(driver)
            try:
                users_page.filter_search_field(user_name)
                print("Done filtering for user. Now attempting to masquerade as user:", user_name)
                users_page.masquerade_as_user(user_name, signature="Sarvada Srivastava",
                                          reason="Testing Masquerade functionality from RTVS2")

            except Exception as e:
                traceback.print_exc()
                print("Exception occurred while searching for user:", str(e))

            if users_page.is_eula_page_opened():
                print("EULA page detected after masquerade. Attempting to skip EULA...")
                users_page.skip_eula()

        # Sidebar options. collect all sidebar options, then loop through them, get back to base registries and repeat.
        start_url = header_nav.get_page_report()["CURRENT_URL"]

        #to test analytics worksheet
        # starting_page="https://www.cozeva.com/analytics/tab/a0e20053d20c690d51708b1a2354bf7135ba3c9b?session=YXBwX2lkPWFuYWx5dGljcyZjdXN0SWQ9MTUwMCZwYXllcklkPTE1MDAmb3JnSWQ9MTUwMCZ2Z3BJZD0xNTAwJnZwSWQ9MTUwMA%3D%3D&display_type=single_chart"
        # header_nav.navigate_to_url(starting_page)
        # analytics_page=AnalyticsWorksheetPage(driver)
        # analytics_page.get_selected_service_year()
        # time.sleep(5)
        # analytics_page.apply_filter()

        # to test analytics landing page
        # url="https://www.cozeva.com/analytics?session=YXBwX2lkPWFuYWx5dGljcyZjdXN0SWQ9MTMwMCZwYXllcklkPTEzMDAmb3JnSWQ9MTMwMCZ2Z3BJZD0xMzAwJnZwSWQ9MTMwMA"
        # header_nav.navigate_to_url(url)

        # here for tests
        global_search_debug(driver, db, client_id=client_id)








    except Exception as e:
        print(f"Error : {e}")
        traceback.print_exc()
    finally:
        driver.quit()
        WebDriverFactory.release_driver_from_profile(browser_name="chrome", profile_name=profile)

if __name__ == "__main__":
    login_splash_test()

