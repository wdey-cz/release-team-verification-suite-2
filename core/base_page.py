import traceback

from selenium.common import TimeoutException, NoSuchElementException
from selenium.common import TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
import time
from core.wait_helpers import WaitHelpers
from selenium.webdriver.common.keys import Keys



class BasePage:
    #GET_ANCHOR_TAGS_LOCATOR = (By.TAG_NAME, "a")
    GET_ANCHOR_TAGS_LOCATOR = (By.XPATH, ".//a")
    GET_STRONG_TAGS_LOCATOR = (By.TAG_NAME, "strong")
    GET_LI_TAGS_LOCATOR = (By.TAG_NAME, "li")
    GET_TD_TAGS_LOCATOR = (By.TAG_NAME, "td")
    GET_TR_TAGS_LOCATOR = (By.TAG_NAME, "tr")

    PRELOADER = (By.CLASS_NAME, "ajax_preloader")
    DRUPAL_MSG = (By.CLASS_NAME, "drupal_message_text")

    DATATABLE_INFO = (By.CLASS_NAME, "dataTables_info")




    def __init__(self, driver):
        self.driver = driver
        self.wait_helpers = WaitHelpers(driver)

    def find_element(self, locator, timeout=10, root=None):
        """
        If root is None: find on page (driver).
        If root is a WebElement: find inside that element.
        """
        if root is None:
            return WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(locator)
            )
        return root.find_element(*locator)

    def find_elements(self, locator, timeout=10, root=None):
        """
        If root is None: find on page (driver).
        If root is a WebElement: find inside that element.
        """
        if root is None:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(locator)
            )
            return self.driver.find_elements(*locator)
        return root.find_elements(*locator)

    def click_element(self, target, timeout=10, desc=None):
        """
        target can be:
          - locator tuple: (By.X, "value")
          - WebElement
        """
        try:
            element = WebDriverWait(self.driver, timeout).until(
                EC.element_to_be_clickable(target)
            )
        except Exception:
            if desc:
                print(f"[click_element] Timed out waiting clickable: {desc}")

            # Fallback: resolve element if target is a locator
            if isinstance(target, WebElement):
                element = target
            else:
                element = self.driver.find_element(*target)

        try:
            element.click()
        except Exception:
            if desc:
                print(f"[click_element] Normal click failed, JS clicking: {desc}")
            self.driver.execute_script("arguments[0].click();", element)

    def enter_text(self, locator, text, timeout=10):
        # Enter text into an input field after waiting for it to be visible
        element = WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located(locator)
        )
        print("Entering text:", text)
        element.clear()
        element.send_keys(text)

    def get_text(self, locator, timeout=10):
        # Get text from an element after waiting for it to be visible
        element = WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located(locator)
        )
        return element.text

    def check_exists_byclass(self, classname):
        try:
            self.driver.find_element(By.CLASS_NAME, classname)
        except NoSuchElementException:
            return False
        return True

    def get_element_attribute(self, locator, attribute, timeout=10):
        # Get a specific attribute value from an element
        element = WebDriverWait(self.driver, timeout).until(
            EC.presence_of_element_located(locator)
        )
        return element.get_attribute(attribute)

    def is_element_present(self, locator, timeout=10):
        # Check if an element is present within the specified timeout
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(locator)
            )
            return True
        except:
            return False

    def is_element_visible(self, locator, root=None, timeout=10):
        # Check if an element is visible within the specified timeout
        """
                if root is None:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(locator)
            )
            return self.driver.find_elements(*locator)
        return root.find_elements(*locator)
        """
        try:
            if root is None:
                WebDriverWait(self.driver, timeout).until(
                    EC.visibility_of_element_located(locator)
                )
                return True
            else:
                WebDriverWait(root, timeout).until(
                    EC.visibility_of_element_located(locator)
                )
                return True
        except:
            return False

    def is_element_interactable(self, locator, timeout=10):
        # Check if an element is clickable within the specified timeout
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.element_to_be_clickable(locator)
            )
            return True
        except:
            return False

    def hover_over_element(self, locator, timeout=10):
        element = WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located(locator)
        )
        self.driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center'});",
            element
        )
        ActionChains(self.driver).move_to_element(element).pause(0.2).perform()
        return element

    def trigger_mouseover_js(self, locator, timeout=10):
        element = WebDriverWait(self.driver, timeout).until(
            EC.visibility_of_element_located(locator)
        )
        self.driver.execute_script("""
            arguments[0].dispatchEvent(
                new MouseEvent('mouseover', {
                    bubbles: true,
                    cancelable: true,
                    view: window
                })
            );
        """, element)
        return element


    def navigate_to_url(self, url):
        # Navigate to a specified URL
        self.driver.get(url)
        self.ajax_preloader_wait("navigate_to_url")

    @staticmethod
    def sleep_code(sleep_time):
        # Pause execution for a specified number of seconds
        time.sleep(sleep_time)

    def get_current_url(self):
        # Return the current URL of the page
        return self.driver.current_url


    def get_page_report(self):
        # Generate a list of important things on the page for reporting purposes
        report = {'CURRENT_URL': self.driver.current_url, 'CURRENT_TITLE': self.driver.title}  # [Current URL, Page Title]
        return report

    def ajax_preloader_wait(
            self,
            desc="",
            appear_timeout=1,
            disappear_timeout=100,
            strict=False
    ):
        t0 = time.perf_counter()
        seen = False
        success = True

        print(f"[ajax] start {desc}", flush=True)

        # Wait for preloader appearance
        try:
            WebDriverWait(self.driver, appear_timeout).until(
                EC.visibility_of_element_located(self.PRELOADER)
            )
            seen = True

            print(
                f"[ajax] preloader appeared in "
                f"{time.perf_counter() - t0:.2f}s {desc}",
                flush=True
            )

        except TimeoutException:
            print(f"[ajax] preloader not seen {desc}", flush=True)

        # Wait for preloader disappearance
        if seen:
            try:
                WebDriverWait(self.driver, disappear_timeout).until(
                    EC.invisibility_of_element_located(self.PRELOADER)
                )

                print(
                    f"[ajax] preloader gone in "
                    f"{time.perf_counter() - t0:.2f}s {desc}",
                    flush=True
                )

            except TimeoutException:
                success = False

                print(
                    f"[ajax][WARN] Preloader disappearance timed out: {desc}",
                    flush=True
                )

                if strict:
                    raise

        # Wait for Drupal message disappearance
        try:
            WebDriverWait(self.driver, disappear_timeout).until(
                EC.invisibility_of_element_located(self.DRUPAL_MSG)
            )

            print(
                f"[ajax] drupal message gone in "
                f"{time.perf_counter() - t0:.2f}s {desc}",
                flush=True
            )

        except TimeoutException:
            success = False

            print(
                f"[ajax][WARN] Drupal message disappearance timed out: {desc}",
                flush=True
            )

            if strict:
                raise

        return success

    def scroll_to_view(self, target, timeout=10):
        if isinstance(target, WebElement):
            element = target
        else:
            element = WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located(target)
            )

        self.driver.execute_script(
            "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'});",
            element
        )
        self.sleep_code(0.2)

    def fetch_datatable_info(self):
        # Fetch the datatable info text if it exists, otherwise return None
        try:
            datatable_info_element = WebDriverWait(self.driver, 3).until(
                EC.visibility_of_element_located(self.DATATABLE_INFO)
            )
            return datatable_info_element.text.strip()
        except TimeoutException:
            return None

    def switch_tab(self, tab_index=-1):
        # Switch to a browser tab by index
        try:
            WebDriverWait(self.driver, 10).until(
                lambda d: len(d.window_handles) > tab_index
            )
            self.driver.switch_to.window(self.driver.window_handles[tab_index])
            return True
        except TimeoutException:
            print(f"Tab with index {tab_index} not found within timeout.")
            return False

    def switch_tab_and_close_current(self, tab_index=-1):
        # Close the current tab and switch to another tab by index
        current_handle = self.driver.current_window_handle
        self.driver.close()
        self.switch_tab(tab_index)
        # Wait a moment for the switch to complete
        time.sleep(0.5)
        return False



class HeaderNavBar(BasePage):

    # Locators
    HEADER_BAR = (By.CLASS_NAME, "navbar-fixed")
    GLOBAL_SEARCH_BAR_INPUT = (By.ID, "globalsearch_input")
    NOTIFICATION_BELL = (By.ID, "notification_button")
    HELP_DROPDOWN = (By.XPATH, "//a[@data-target='help_menu_dropdown']")
    HELP_MENU_OPTION_ELEMENTS = (By.XPATH, "//ul[@id='help_menu_options']/li/a")

    # <span class="specific_most">AltaMed</span>
    CONTEXT_NAME_ELEMENT = (By.XPATH, "//span[@class='specific_most']")

    USER_ICON = (By.XPATH, "//a[@data-target='user_menu_dropdown']")
    USER_DROPDOWN_ELEMENT = (By.ID, "user_menu_dropdown")
    USER_DROPDOWN_OPTION_ELEMENTS = (By.XPATH, "//ul[@id='user_menu_options']/li/a")

    SWITCH_BACK_TO_CS_BUTTON = (By.XPATH, "//a[contains(@href, '/masquerade') and contains(text(), 'Switch Back')]")
    SWITCH_BACK_TO_CS_BUTTON_NEXT_SCREEN = (By.XPATH, "//a[contains(@href, '/unmasquerade') and contains(text(), 'Switch back')]")

    # Sidebar locators
    SIDEBAR_MENU_KEBAB = (By.XPATH, "//a[contains(@class, 'sidenav-trigger')]")
    SIDEBAR_SLIDEOUT_ELEMENT = (By.ID, "sidenav_slide_out")

    SIDEBAR_ENTRIES = (By.XPATH, "//li[contains(@class, 'sidebar-menu-item')]/a")

    SUPPORT_SIDEBAR_OPTIONS = ["Registries", "Reports", "Supplemental Data", "Exclusion List", "Pending List",
                               "Batches", "Providers", "All Providers", "Imported Charts", "Hospital Activity",
                               "Contact Log", "Sticket Log", "Export Dashboard", "Shared Forms", "Payment Tool"]

    PRACTICE_SIDEBAR_OPTIONS = ["Home", "Patients", "Registries", "Reports", "Supplemental Data",
                                 "Exclusion List", "Pending List",
                                "Batches", "Providers", "Appointments", "Imported Charts", "Hospital Activity",
                                "Contact Log", "Sticket Log", "Export Dashboard", "Shared Forms", "Payment Tool"]

    PROVIDER_SIDEBAR_OPTIONS = ["Home", "Patients", "Registries", "Reports", "Supplemental Data",
                                 "Exclusion List", "Pending List",
                                "Batches", "Add Patient", "Appointments", "Imported Charts", "Hospital Activity",
                                "Contact Log", "Sticket Log", "Export Dashboard", "Shared Forms", "Payment Tool"]

    # GLOBAL SEARCH SECTION
    # Global search locators
    GLOBAL_SEARCH_BAR_INPUT = (By.ID, "globalsearch_input")
    GLOBAL_SEARCH_COLLECTION_HEADER = (By.CLASS_NAME, "collection-header")
    GLOBAL_SEARCH_NO_RESULTS = (By.XPATH, "//ul[@id='search_results']/li[contains(text(),'No results found')]")

    # Global search locators for practice
    GLOBAL_SEARCH_PRACTICES_TAB = (By.ID, "search_practices_link")
    GLOBAL_SEARCH_PRACTICES_LIST = (By.XPATH, "//ul[@class = 'collection with-header']/li[contains(@class,'collection-item')]")
    GLOBAL_SEARCH_PRACTICES_CLIENT_NAME = (By.XPATH, ".//div[contains(@class,'col')]")

    # global search locators for provider
    GLOBAL_SEARCH_PROVIDERS_TAB = (By.ID, "search_providers_link")
    GLOBAL_SEARCH_PROVIDERS_LIST = (By.XPATH, "//ul[@class = 'collection with-header']/li[contains(@class,'collection-item')]")
    GLOBAL_SEARCH_PROVIDERS_CLIENT_NAME = (By.XPATH, ".//div[contains(@class,'col')]")

    # Global search locators for patient
    GLOBAL_SEARCH_PATIENTS_TAB = (By.ID, "search_patients_link")
    GLOBAL_SEARCH_PATIENTS_LIST = (By.XPATH, "//ul[@class = 'collection with-header']/li[contains(@class,'collection-item')]")
    GLOBAL_SEARCH_PATIENTS_CLIENT_NAME = (By.XPATH, ".//div[contains(@class,'cust_name_content')]")

    # AppTray locators
    APPTRAY_DROPDOWN_BUTTON = (By.XPATH, "//li[@class='app-list']//div[@class='collapsible-trigger']")
    APPTRAY_ENTRIES = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item')]//a")

    APPTRAY_ANALYTICS = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_analytics')]//a")
    APPTRAY_BRIDGE = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_cozeva_bridge')]//a")
    APPTRAY_CARE_EXCHANGE = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_initiating_gateway')]//a")
    APPTRAY_CASE_MANAGEMENT = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_case_management')]//a")
    APPTRAY_CHART_REVIEW = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_smart_chart')]//a")
    APPTRAY_CONFIG_TOOLS = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_self_help_tools')]//a")
    APPTRAY_COZEVA_CONNECT = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_czc')]//a")
    APPTRAY_HEDIS_HYBRID = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_hedis_hybrid')]//a")
    APPTRAY_QUERY_AUTOMATION = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_qa')]//a")
    APPTRAY_REGISTRIES = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_registries')]//a")
    APPTRAY_SECURE_MESSAGING = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_cozeva_messages')]//a")
    APPTRAY_SUPPORT_TOOLS = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_ut')]//a")
    APPTRAY_TIME_CAPSULE = (By.XPATH, "//div[@class='collapsible-content']//li[contains(@class,'app-list-item') and contains(@class, 'app_time_capsule')]//a")

    APPTRAY_LOCKED_URL = "javascript:void(0);"







    def __init__(self, driver):
        super().__init__(driver)

    def click_user_dropdown_option(self, option_name):
        # check if user dropdown is open, if not click to open it
        if not self.is_element_interactable(self.USER_DROPDOWN_ELEMENT, timeout=2):
            self.click_element(self.USER_ICON, timeout=10)

        # click the option in the dropdown. Basically, using the option name, compare each element in user dropdown until you find the one that matches, then click it
        option_elements = self.find_elements(self.USER_DROPDOWN_OPTION_ELEMENTS, timeout=10)
        for option_element in option_elements:
            print("Comparing option:", option_element.text.strip().lower(), "to", option_name.strip().lower())
            if option_element.text.strip().lower() == option_name.strip().lower():
                option_element.click()
                self.ajax_preloader_wait()
                return

    def switch_back(self):
        # click the switch back button in the header nav bar, then wait for the next screen's switch back button to appear to confirm navigation
        self.click_element(self.SWITCH_BACK_TO_CS_BUTTON, timeout=10)
        self.wait_helpers.wait_for_element_visible(self.SWITCH_BACK_TO_CS_BUTTON_NEXT_SCREEN, timeout=30)
        self.click_element(self.SWITCH_BACK_TO_CS_BUTTON_NEXT_SCREEN, timeout=10)
        self.ajax_preloader_wait()

    def open_sidebar(self):
        # check if the sidebar is already open by checking if the slideout element is visible, if not click the kebab menu to open it
        if not self.is_element_visible(self.SIDEBAR_SLIDEOUT_ELEMENT, timeout=5):
            self.click_element(self.SIDEBAR_MENU_KEBAB, timeout=10)
            self.wait_helpers.wait_for_element_visible(self.SIDEBAR_SLIDEOUT_ELEMENT, timeout=10)

    def fetch_sidebar_entries(self):
        # fetch the sidebar entries and return them as a list of strings
        self.open_sidebar()
        entry_elements = self.find_elements(self.SIDEBAR_ENTRIES, timeout=10)
        entries = [elem.text.strip() for elem in entry_elements]
        return entries

    def fetch_context_name(self):
        # fetch the context name from the header nav bar and return it as a string
        context_name_element = self.find_element(self.CONTEXT_NAME_ELEMENT, timeout=10)
        return context_name_element.text.strip()

    def click_sidebar_entry(self, entry_name):
        # click the sidebar entry that matches the entry name
        self.open_sidebar()
        entry_elements = self.find_elements(self.SIDEBAR_ENTRIES, timeout=10)
        for entry_element in entry_elements:
            #print("Comparing sidebar entry:", entry_element.text.strip().lower(), "to", entry_name.strip().lower())
            if entry_element.text.strip().lower() == entry_name.strip().lower():
                entry_element.click()
                self.ajax_preloader_wait()
                return

    def enter_global_search_value(self, search_string, string_type=""):
        # enter the search string into the global search bar and press enter
        self.enter_text(self.GLOBAL_SEARCH_BAR_INPUT, search_string)

    def submit_global_search(self):

        # need to wait for a collection header. Convert this into POM code
        # start_time = time.perf_counter()
        #         WebDriverWait(driver, 30).until(
        #             EC.presence_of_element_located((By.CLASS_NAME, 'collection-header')))
        #         if len(driver.find_elements(By.CLASS_NAME, 'collection-header')) != 0:
        #             print("Result got")
        #             collection_header_found = 1
        #         driver.find_element_by_id('globalsearch_input').send_keys(Keys.RETURN)
        #         sf.ajax_preloader_wait(driver)
        #         time_taken = round((time.perf_counter() - start_time), 3)

        # Wait for the collection header to appear or the no result box instead.
        try:
            # self.wait_helpers.wait_for_element_present(self.GLOBAL_SEARCH_COLLECTION_HEADER, timeout=30)

            # Wait until either results header OR no-results message appears try:
            WebDriverWait(self.driver, 30).until(
                lambda d: d.find_elements(*self.GLOBAL_SEARCH_COLLECTION_HEADER)
                          or d.find_elements(*self.GLOBAL_SEARCH_NO_RESULTS)
            )
            # press enter in the global search input
            global_search_input = self.find_element(self.GLOBAL_SEARCH_BAR_INPUT, timeout=10)
            global_search_input.send_keys(Keys.RETURN)
            return True
        except TimeoutException as e:
            print("Timeout waiting for collection header before submitting global search:", str(e))
            return False

    def click_global_search_result(self, string_type, client_name):
        # click the org matching result in the global search results for the given string type (Practice, Patient, Provider)
        # Returns True when an org matching result was clicked, False when results exist but none match the org name.
        # If no results are listed at all, the wait for the list raises as before.
        if string_type.lower() == "practice":
            self.click_element(self.GLOBAL_SEARCH_PRACTICES_TAB, timeout=10)
            self.ajax_preloader_wait("Clicking Practices tab in global search")
            practice_results = self.find_elements(self.GLOBAL_SEARCH_PRACTICES_LIST, timeout=10)

            # now we will have to find the client name and make sure its the correct one on the list, and click that one.
            for result in practice_results:
                client_name_element = self.find_elements(self.GLOBAL_SEARCH_PRACTICES_CLIENT_NAME, root=result)[6]
                if client_name_element.text.strip().lower() == client_name.strip().lower():
                    self.find_element(self.GET_ANCHOR_TAGS_LOCATOR, root=result).click()
                    self.ajax_preloader_wait("Clicking practice result with client name: " + client_name)
                    return True

        if string_type.lower() == "provider":
            # Implement provider search click logic here
            self.click_element(self.GLOBAL_SEARCH_PROVIDERS_TAB, timeout=10)
            self.ajax_preloader_wait("Clicking Provider tab in global search")
            provider_results = self.find_elements(self.GLOBAL_SEARCH_PROVIDERS_LIST, timeout=10)

            # now we will have to find the client name and make sure its the correct one on the list, and click that one.
            for result in provider_results:
                client_name_element = self.find_elements(self.GLOBAL_SEARCH_PROVIDERS_CLIENT_NAME, root=result)[6]
                if client_name_element.text.strip().lower() == client_name.strip().lower():
                    self.find_element(self.GET_ANCHOR_TAGS_LOCATOR, root=result).click()
                    self.ajax_preloader_wait("Clicking provider result with client name: " + client_name)
                    return True

        if string_type.lower() == "patient":
            self.click_element(self.GLOBAL_SEARCH_PATIENTS_TAB, timeout=10)
            self.ajax_preloader_wait("Clicking patient tab in global search")
            patient_results = self.find_elements(self.GLOBAL_SEARCH_PATIENTS_LIST, timeout=10)

            # now we will have to find the client name and make sure its the correct one on the list, and click that one.
            for result in patient_results:
                client_name_element = self.find_element(self.GLOBAL_SEARCH_PATIENTS_CLIENT_NAME, root=result)
                if client_name_element.text.strip().lower() == client_name.strip().lower():
                    self.find_element(self.GET_ANCHOR_TAGS_LOCATOR, root=result).click()
                    self.ajax_preloader_wait("Clicking patient result with client name: " + client_name)
                    return True

        return False

    def open_apptray_dropdown(self):
        '''Since the apptray is in the sidebar, we need to make sure the sidebar is open first.
        If not, click the sidebar slideout menu to open it. Then check if the apptray options are visible.
        If not, click the apptray dropdown button to open it.'''
        self.open_sidebar()

        # check if the apptray options are visible. If not, click the apptray dropdown button to open it.
        if not self.is_element_visible(self.APPTRAY_ENTRIES, timeout=5):
            self.click_element(self.APPTRAY_DROPDOWN_BUTTON, timeout=10)
            self.ajax_preloader_wait("Opening apptray dropdown")

        # make sure the apptray options are visible now. If not, raise an exception, but return true if options are visible. This is to ensure that the apptray options are visible before clicking any of them.
        if not self.is_element_visible(self.APPTRAY_ENTRIES, timeout=5):
            raise Exception("Apptray options are not visible after clicking the dropdown button.")

        # fetch the apptray options and return them as a list of strings
        apptray_option_elements = self.find_elements(self.APPTRAY_ENTRIES, timeout=10)
        apptray_options = [elem.text.strip() for elem in apptray_option_elements]

        return True, apptray_options

    def click_apptray_analytics(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_ANALYTICS, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_ANALYTICS, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Analytics option")
            return True

    def click_apptray_bridge(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_BRIDGE, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_BRIDGE, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Bridge option")
            return True

    def click_apptray_care_exchange(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_CARE_EXCHANGE, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_CARE_EXCHANGE, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Care Exchange option")
            return True

    def click_apptray_case_management(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_CASE_MANAGEMENT, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_CASE_MANAGEMENT, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Case Management option")
            return True

    def click_apptray_chart_review(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_CHART_REVIEW, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_CHART_REVIEW, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Chart Review option")
            return True

    def click_apptray_config_tools(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_CONFIG_TOOLS, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_CONFIG_TOOLS, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Config Tools option")
            return True

    def click_apptray_cozeva_connect(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_COZEVA_CONNECT, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_COZEVA_CONNECT, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Cozeva Connect option")
            return True

    def click_apptray_hedis_hybrid(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_HEDIS_HYBRID, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_HEDIS_HYBRID, timeout=10)
            self.ajax_preloader_wait("Clicking apptray HEDIS Hybrid option")
            return True

    def click_apptray_query_automation(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_QUERY_AUTOMATION, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_QUERY_AUTOMATION, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Query Automation option")
            return True

    def click_apptray_registries(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_REGISTRIES, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_REGISTRIES, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Registries option")
            return True

    def click_apptray_secure_messaging(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_SECURE_MESSAGING, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_SECURE_MESSAGING, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Secure Messaging option")
            return True

    def click_apptray_support_tools(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_SUPPORT_TOOLS, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_SUPPORT_TOOLS, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Support Tools option")
            return True

    def click_apptray_time_capsule(self):
        self.open_apptray_dropdown()
        option_url = self.get_element_attribute(self.APPTRAY_TIME_CAPSULE, "href", timeout=10)
        if option_url == self.APPTRAY_LOCKED_URL:
            return False
        else:
            self.click_element(self.APPTRAY_TIME_CAPSULE, timeout=10)
            self.ajax_preloader_wait("Clicking apptray Time Capsule option")
            return True

    def click_apptray_option_by_name(self, option_name):
        self.open_apptray_dropdown()
        option_elements = self.find_elements(self.APPTRAY_ENTRIES, timeout=10)
        for option_element in option_elements:
            if option_element.text.strip().lower() == option_name.strip().lower():
                option_element.click()
                self.ajax_preloader_wait(f"Clicking apptray option: {option_name}")
                return
        raise Exception(f"Apptray option '{option_name}' not found.")

    # create a list of all apptray click functions






















