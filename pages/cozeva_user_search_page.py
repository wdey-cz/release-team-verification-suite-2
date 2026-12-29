import base64
import json
import random
import time
from datetime import datetime
from urllib.parse import quote, urlsplit

from selenium.common import NoAlertPresentException, StaleElementReferenceException, TimeoutException
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.select import Select
from selenium.webdriver.support.wait import WebDriverWait

from core.base_page import BasePage, HeaderNavBar
from core.config import Config
from pages.cozeva_login_page import CozevaLoginPage
from pages.cozeva_mfa_page import CozevaMFAPage
from pages.cozeva_reason_for_login_page import CozevaReasonForLoginPage
from pages.cozeva_users_page import CozevaUsersPage


def normalize(value):
    """Lower case with single spaces, for comparing names shown on the page."""
    return " ".join(str(value or "").split()).lower()


class UserSearchFeaturePage(BasePage):
    """User Search verification: a user search in each module that has one.

    Ported from the standalone User Search tool (User search.py / user_validation_runner.py).
    The URLs and XPaths come from its config.ini. Links are stored as paths: the site (www / cert)
    is taken from the page the test is logged into.
    """

    # Customers whose users are collected; one is picked at random each run
    CUSTOMERS = {5510: "Simulated Customer 1 (Deid)", 5520: "Simulated Customer 2 (Deid)"}
    DEFAULT_CLIENT_ID = 5510
    SUPPORT_CUST_ID = 1500       # session of the User List (Cozeva Support view)
    CS_ROLE = "Customer Support"  # role of the user searched in Batch Share, Analytics, Support Tools...
    PROVIDER_ROLE = "Provider"    # role of the user masqueraded in Add Delegate
    PROVIDER_ROLE_WORDS = ("provider", "pcp", "physician")  # used when no role is named exactly PROVIDER_ROLE
    MAX_LIST_PAGES = 5            # User List pages read when the page has no Role filter

    # ======================= USER LIST =======================
    USER_LIST_FILTER = (By.XPATH, "//a[@data-target='table_dropdown_people_list']")
    USER_LIST_FILTER_SELECTS = (By.CSS_SELECTOR, "#table_dropdown_people_list select")
    USER_LIST_SEARCH = (By.XPATH, "//input[@name='search_people']")
    FILTER_APPLY = (By.XPATH, "//a[contains(@class,'datatable_apply')]")
    USER_ROWS = (By.CSS_SELECTOR, "#people_list tbody tr")
    USER_TABLE_READY = (By.CSS_SELECTOR, "#people_list tbody tr td")
    USERNAME_CELL = (By.CSS_SELECTOR, "td.username")
    FIRST_NAME_CELL = (By.CSS_SELECTOR, "td.first_name")
    LAST_NAME_CELL = (By.CSS_SELECTOR, "td.last_name")
    CUSTOMER_CELL = (By.CSS_SELECTOR, "td.customer")
    ROLE_CELL = (By.CSS_SELECTOR, "td.role_name")
    USER_LIST_LENGTH = (By.CSS_SELECTOR, "select[name='people_list_length']")
    USER_LIST_NEXT = (By.XPATH, "//*[@id='people_list_next' and not(contains(@class,'disabled'))]"
                                " | //div[@id='people_list_paginate']//*[contains(@class,'next')"
                                " and not(contains(@class,'disabled'))]")
    ROW_CHECKBOX = (By.XPATH, ".//input[contains(@class,'selector')]/following-sibling::span")
    USER_KEBAB = CozevaUsersPage.KEBAB_MENU
    DELETE_USER = (By.XPATH, "//a[@id='delete_user']")
    MASQUERADE_USER = (By.XPATH, "//a[@id='masquerade_user']")

    # ======================= BATCH SHARE =======================
    # Registries / batch list of the run's customer (paths built by registries_path / batch_list_path)
    MEASURE = (By.XPATH, "//div[contains(@class,'metric-details-upper-wrapper')]")
    PATIENTS_TAB = (By.XPATH, "//a[normalize-space(text())='Patients']")
    PATIENT_CHECKBOXES = (By.XPATH, "//input[starts-with(@id,'select-')]/following-sibling::span")
    BATCH_PATIENT_COUNT = 5
    ADD_TO_BATCH = (By.XPATH, "//span[@data-tooltip='Add to Batch']")
    NEW_BATCH_BTN = (By.ID, "sm_cohort_batch_add_new")
    BATCH_NAME_INPUT = (By.ID, "sm_create_edit_cohort")
    BATCH_NAME_SAVE = (By.ID, "sm_inner_cohort_batch_save")
    BATCH_LABELS = (By.XPATH, "//span[contains(@class,'sm_cohort_batch_label')]")
    BATCH_CREATE = (By.ID, "sm_cohort_batch_save")
    BATCH_NAME_SUFFIX = "_CozevaQA"
    BATCH_SHARE = (By.XPATH, "//a[contains(@onclick,'openShareBatchModal')]")
    BATCH_SHARE_INPUT = (By.ID, "share-with")
    SHARE_SUGGESTIONS = (By.XPATH, "//ul[@id='ac-dropdown-share-with']/li")
    BATCH_DELETE = (By.XPATH, "//a[.//i[normalize-space(text())='delete']]")

    # ======================= ANALYTICS =======================
    # Analytics single-chart link per customer (Share only exists on an opened chart, not on the /analytics home
    # page): the link of the customer the searched user was picked from is opened. Chart ids differ per customer.
    ANALYTICS_LINKS = {
        5510: "/analytics/tab/9dd64c4bda721a3fc1d1f4a5782dea2637c0bb67?quarter=2025-12-31&payerId=5510"
              "&plan_type=IHP4P&cont_discont_flag=1&worksheet=QO&dlink=1"
              "&session=YXBwX2lkPWFuYWx5dGljcyZjdXN0SWQ9NTUxMCZvcmdJZD01NTEwJnBVaWQ9MTUxNDE5JnZncElkPTU1MTAmdnBJZD01NTEw"
              "&display_type=single_chart",
        5520: "/analytics/tab/0ea2c878628d745835e4d38f3a9eb0b07b875933?quarter=2025-12-31&payerId=5520"
              "&plan_type=CMSTR&cont_discont_flag=1&worksheet=QO&dlink=1"
              "&session=YXBwX2lkPWFuYWx5dGljcyZjdXN0SWQ9NTUyMCZvcmdJZD01NTIwJnBVaWQ9MTUxNDE5JnZncElkPTU1MjAmdnBJZD01NTIw"
              "&display_type=single_chart",
    }
    ANALYTICS_SHARE = (By.XPATH, "//i[contains(@class,'material-icons') and normalize-space(text())='share']")
    ANALYTICS_USER_DD = (By.XPATH, "//button[@title='None selected' and contains(@class,'multiselect')]")
    MULTISELECT_SEARCH = (By.XPATH, "//input[@placeholder='Search' and contains(@class,'multiselect-search')]")
    MULTISELECT_CLEAR = (By.XPATH, "//i[contains(@class,'glyphicon-remove-circle')]")
    MULTISELECT_OPTIONS = (By.XPATH, "//ul[contains(@class,'multiselect-container')]//li[contains(@class,'context1')]")

    # ======================= SUPPORT TICKET =======================
    ADD_TICKET_BTN = (By.CSS_SELECTOR, "a.new_support_activity_btn")
    TICKET_ASSIGNEE = (By.XPATH, "//input[@name='assignee']")
    TICKET_ASSIGNEE_OPTIONS = (By.XPATH, "//ul[starts-with(@id,'ac-dropdown-edit-assignee')]/li"
                                         " | //ul[contains(@class,'mat-ac-dropdown')]//li[@tabindex='0']")
    TICKET_ASSIGNEE_TEXT = "Aritra"
    TICKET_ASSIGNEE_EXPECTED = "Aritra Mukherjee | Cozeva Support | amukherjee.cs"

    # ======================= CASE MANAGEMENT =======================
    CM_TASK_PATH = ("/case_management/task_view?form_id=20763623&cozeva_id=2GM1QDR&session=YXBwX2lkPWNhc2VfbWFuYWdl"
                    "bWVudCZjdXN0SWQ9NTUxMCZwYXllcklkPTU1MTAmb3JnSWQ9NTUxMCZ2Z3BJZD01NTEwJnZwSWQ9NTUxMA==&is_core_cm=true")
    CM_KEBAB = (By.XPATH, "//i[contains(@class,'material-icons') and normalize-space(text())='more_vert']")
    CM_ACTIONS = (By.XPATH, "//ul[contains(@id,'action_list_')]//li")
    CM_ASSIGNEE = (By.XPATH, "//input[@data-drupal-selector='edit-edit-assignee-name']")
    CM_ASSIGNEE_OPTIONS = (By.XPATH, "//ul[@id='ac-dropdown-edit-edit-assignee-name']/li")
    CM_ASSIGNEE_NAME = "Test User"

    # ======================= SUPPORT TOOLS: DELETE TESTING DATA / PCR =======================
    SUPPORT_TOOLS_PATH = "/ut?session=YXBwX2lkPXV0JmN1c3RJZD0xNTAwJnBheWVySWQ9MTUwMCZvcmdJZD0xNTAw"
    DELETE_TESTING_DATA = (By.XPATH, "//div[contains(@onclick,'openModalForDeletingTestingData')]"
                                     " | //img[contains(@class,'tool-icon') and @alt='Delete Testing Data icon']")
    DTD_MASQ_INPUT = (By.XPATH, "//input[@id='masquaraded_to' and @type='checkbox']")
    DTD_MASQ_LABEL = (By.XPATH, "//input[@id='masquaraded_to' and @type='checkbox']/following-sibling::span")
    DTD_USER_INPUT = (By.ID, "logged_or_masquaraded_user_name")
    DTD_USER_OPTIONS = (By.XPATH, "//ul[@id='ac-dropdown-logged_or_masquaraded_user_name']//li")
    PCR_TOOL = (By.XPATH, "//div[contains(@class,'tool-card') and @data-name='pcr']")
    PCR_ADD = (By.XPATH, "//a[contains(@class,'pcr_table_form_btn')]")
    PCR_CUSTOMER = (By.ID, "edit-cust")
    PCR_CUSTOMER_ID = 5510  # the PCR Customer list has Simulated Customer 1 only (no 5520), so PCR always uses it
    PCR_MANAGER = (By.XPATH, "//input[@data-drupal-selector='edit-template-managers']")
    PCR_MANAGER_OPTIONS = (By.XPATH, "//ul[contains(@id,'ac-dropdown-edit-template-managers')]//li")

    # ======================= BRIDGE =======================
    BRIDGE_PATH = ("/cozeva_bridge/users-bridge?session=YXBwX2lkPWNvemV2YV9icmlkZ2UmY3VzdElkPTU1MTAmb3JnSWQ9NTUxMCZw"
                   "VWlkPTE1MTQxOSZ2Z3BJZD01NTEwJnZwSWQ9NTUxMA&table_id=users_bridge")
    BRIDGE_NAMES = {
        "A": (By.XPATH, "//td[contains(@class,'user_name')]//span[contains(@class,'wrapped_word')]"),
        "B": (By.XPATH, "//td[contains(@class,'external_accounts_b__pt')]//span[contains(@class,'wrapped_word')]"),
    }
    BRIDGE_INPUTS = {
        "A": (By.XPATH, "//input[@name='primary_username']"),
        "B": (By.XPATH, "//input[@name='secondary_username']"),
    }
    BRIDGE_FILTER = (By.XPATH, "//a[@data-target='table_dropdown_users_bridge']")
    BRIDGE_SAMPLE = 5  # random account names searched per column

    # ======================= USER CREATION / CONNECT ACCOUNT / LOG IN =======================
    CREATE_USER_PATH = "/hpe/register_new?session=YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTE1MDAmcGF5ZXJJZD0xNTAwJm9yZ0lkPTE1MDA"
    NEW_USERNAME = "Office_Admin_Testing_Purpose_CozevaQA"
    NEW_PASSWORD = "CozevaQA@123"
    NEW_FIRST_NAME, NEW_LAST_NAME = "Test", "User"
    NEW_EMAIL = "nsikder@cozeva.com"
    NEW_REDMINE = "https://redmine2.cozeva.com/issues/46022"
    NEW_ROLE_INDEX = 4          # option of the Role dropdown (the Customer dropdown gets the run's customer)
    NEW_ORG_INDEX = 1           # option of the Organization dropdown
    NEW_PRACTICE_TEXT = "Simulated Customer"
    # The form checks each field as it is left: typed too fast, it still says the fields are missing
    NU_CHAR_DELAY = 0.08   # seconds between typed characters
    NU_FIELD_PAUSE = 1.5   # seconds after each field / dropdown

    NU_NAME = (By.ID, "edit-uname")
    NU_SET_PASSWORD = (By.XPATH, "//label[normalize-space(text())='Set password']")
    NU_PASS1 = (By.NAME, "pass[pass1]")
    NU_PASS2 = (By.NAME, "pass[pass2]")
    NU_FIRST = (By.NAME, "fname")
    NU_LAST = (By.NAME, "lname")
    NU_EMAIL = (By.NAME, "email1")
    NU_EMAIL2 = (By.NAME, "re-email1")
    NU_ROLE = (By.NAME, "roles")
    NU_REDMINE = (By.NAME, "redmine")
    NU_CUSTOMER = (By.NAME, "org-1")
    NU_ORG = (By.NAME, "choices-1")
    NU_PRACTICE = (By.NAME, "practices-1")
    NU_PRACTICE_SUGGESTION = (By.XPATH, "//ul[contains(@class,'dropdown')]//div[contains(.,'Simulated Customer')]")
    # "Create new account" button only. "Add Another Customer" has the same classes and name="op", so match the
    # value / drupal selector, never the class.
    NU_CREATE = (By.XPATH, "//button[@value='Create new account' and @data-drupal-selector='edit-submit']")
    FORM_ERRORS = (By.CSS_SELECTOR, ".form-item--error-message, .messages--error, .messages.error, "
                                    "input.error, select.error")
    NU_STATUS = (By.CSS_SELECTOR, ".messages--status, .messages.status")

    USER_MENU = (By.XPATH, "//a[@data-target='user_menu_dropdown']")
    USER_MENU_DROPDOWN = (By.ID, "user_menu_dropdown")
    # The Connect/Switch Accounts link (its <li> also holds the submenu)
    CONNECT_SWITCH = (By.XPATH, "//li[@id='user_menu_ua_connect_switch']/a")
    CONNECT_SUBMENU = (By.XPATH, "//li[@id='user_menu_ua_connect_switch']/ul[contains(@class,'user_submenu')]")
    ADD_ACCOUNT = (By.XPATH, "//a[contains(@class,'ua_connect')]")
    # Options of the submenu that opens on hover: 1st the current account, 2nd Add Account
    CONNECT_SWITCH_OPTIONS = (By.XPATH, "//li[@id='user_menu_ua_connect_switch']/ul[contains(@class,'user_submenu')]"
                                        "/li[a]")
    CONNECT_USERNAME = (By.ID, "username_input")
    CONNECT_PASSWORD = (By.ID, "password_input")
    CONNECT_ACK = (By.XPATH, "//span[contains(.,'secondary account')]")
    CONNECT_AGREE = (By.XPATH, "//span[contains(.,'organization I')]")
    CONNECT_ADD = (By.XPATH, "//a[@data-index='confirm']")
    VERIFICATION_CODE = (By.XPATH, "//div[contains(@class,'modal-header-content') and contains(.,'Verification Code')]")

    LOGOUT_BUTTON = (By.XPATH, "//button[normalize-space(text())='Log out']")
    LOGIN_NAME = (By.ID, "edit-name")
    LOGIN_PASS = (By.ID, "edit-pass")
    LOGIN_SUBMIT = (By.ID, "edit-submit")
    FIRST_AUTH = (By.XPATH, "//div[contains(@class,'fieldset-wrapper')]")

    # ======================= ADD DELEGATE =======================
    PCP_USERNAME = "PCP42586_CozevaQA"
    MASQ_REASON = (By.XPATH, "//input[@name='masquerade_reason_field'] | //input[@id='edit-masquerade-reason-field']")
    MASQ_SIGNATURE = (By.XPATH, "//input[@name='drsign'] | //input[@id='edit-drsign']")
    MASQ_GO = (By.XPATH, "//button[translate(normalize-space(.),'go','GO')='GO']"
                         " | //input[(@type='submit' or @type='button') and translate(@value,'go','GO')='GO']"
                         " | //a[translate(normalize-space(.),'go','GO')='GO']"
                         " | //*[@id='edit-submit' and contains(@class,'masquerade')]")
    MY_SETTINGS = (By.XPATH, "//a[normalize-space(text())='My Settings']")
    MY_TEAM = (By.XPATH, "//div[contains(@class,'collapsible-header') and normalize-space(text())='My Team']")
    MY_DELEGATES = (By.XPATH, "//div[contains(@class,'collapsible-header') and normalize-space(text())='My Delegates']")
    ADD_DELEGATE_BTN = (By.XPATH, "//button[@name='ph-job2-0' or @id='edit-ph-job2-0']"
                                  " | (//button[@value='Add Existing/New Delegate'])[1]")
    DELEGATE_FORM = (By.XPATH, "//input[@data-drupal-selector='edit-fname1']"
                               " | //span[contains(.,'Select Existing Delegate')]")
    # Invite Existing Delegate: First / Last Name, then the "Select Existing Delegate" list or "No match found"
    DELEGATE_FNAME = (By.XPATH, "//input[@data-drupal-selector='edit-fname1']")
    DELEGATE_LNAME = (By.XPATH, "//input[@data-drupal-selector='edit-lname1']")
    DELEGATE_MATCHES = (By.XPATH, "//fieldset[@data-drupal-selector='edit-admins']"
                                  "//div[@id='edit-delegate-list']//label")
    DELEGATE_NO_MATCH = (By.XPATH, "//td[normalize-space(.)='No match found']")
    DELEGATE_SEARCH_FIRST, DELEGATE_SEARCH_LAST = "test", "user"

    def __init__(self, driver):
        super().__init__(driver)
        parts = urlsplit(driver.current_url)
        self.site = f"{parts.scheme}://{parts.netloc}"  # e.g. https://www.cozeva.com
        self.batch_name = None        # batch created in this run
        self.batch_created = False    # Create was clicked: the batch has to be deleted
        self.create_clicked = False   # Create Account was clicked: the user has to be deleted
        self.logged_out = False       # the admin session was logged out: log back in
        self.masqueraded = False      # masquerading (Go was clicked): switch back
        self.customer_id = self.DEFAULT_CLIENT_ID  # customer of the run, set by set_customer

    def url(self, path):
        return self.site + path

    def set_customer(self, customer_id):
        self.customer_id = int(customer_id)

    @property
    def customer_name(self):
        return self.CUSTOMERS.get(self.customer_id, str(self.customer_id))

    # ======================= LINKS =======================
    @staticmethod
    def _b64(text, pad=True):
        encoded = base64.b64encode(text.encode()).decode()
        return encoded if pad else encoded.rstrip("=")

    @classmethod
    def session(cls, app_id, cust_id, extra=()):
        """The session parameter of a Cozeva link: app and customer (custId, payerId, orgId and `extra` keys)."""
        query = f"app_id={app_id}&custId={cust_id}&payerId={cust_id}&orgId={cust_id}"
        query += "".join(f"&{key}={cust_id}" for key in extra)
        return quote(cls._b64(query), safe="=")

    @classmethod
    def user_list_path(cls, cust_id=0, search=None, role_id=0):
        """User List filtered by customer (0 = all), role id (0 = all) and, if given, by a search text."""
        inner = (f"&search_people={search}" if search else "") + f"&filter_custId={cust_id}&rid={role_id}"
        dt_filter = json.dumps({"people_list": cls._b64(inner)}, separators=(",", ":"))
        return (f"/users_list?session={cls.session('registries', cls.SUPPORT_CUST_ID).rstrip('=')}"
                f"&dt_filter={quote(cls._b64(dt_filter), safe='=')}")

    def registries_path(self):
        return f"/registries?session={self.session('registries', self.customer_id, ('vgpId', 'vpId'))}"

    def batch_list_path(self):
        return f"/all_batches?session={self.session('registries', self.customer_id, ('vgpId', 'vpId'))}"

    def analytics_path(self, cust_id=None):
        """The Analytics link of the customer the searched user comes from (the run's customer by default)."""
        c = int(cust_id or self.customer_id)
        if c not in self.ANALYTICS_LINKS:
            raise AssertionError(f"No Analytics link set for {self.CUSTOMERS.get(c, c)} [{c}]: "
                                 f"add it to UserSearchFeaturePage.ANALYTICS_LINKS")
        return self.ANALYTICS_LINKS[c]

    def support_ticket_path(self):
        return f"/support_activity?session={self.session('registries', self.customer_id)}"

    # ======================= GENERAL HELPERS =======================
    def _visible(self, locator):
        try:
            return [e for e in self.driver.find_elements(*locator) if e.is_displayed()]
        except StaleElementReferenceException:
            return []

    def _js_click(self, element):
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].click();", element)

    def _wait_visible(self, locator, label, timeout=60):
        try:
            return WebDriverWait(self.driver, timeout, ignored_exceptions=[StaleElementReferenceException]).until(
                lambda d: (self._visible(locator) or [None])[0])
        except TimeoutException as e:
            raise AssertionError(f"{label} not visible after {timeout}s") from e

    def _click(self, locator, label, timeout=60):
        element = self._wait_visible(locator, label, timeout)
        self.scroll_to_view(element)
        self.click_element(element, desc=label)
        return element

    def _wait_ajax(self, desc, timeout=120):
        """Wait for the loading spinner only (Drupal messages can stay on the page)."""
        ignored = [StaleElementReferenceException]
        try:
            WebDriverWait(self.driver, 2, ignored_exceptions=ignored).until(lambda d: self._visible(self.PRELOADER))
        except TimeoutException:
            pass
        try:
            WebDriverWait(self.driver, timeout, ignored_exceptions=ignored).until(
                lambda d: not self._visible(self.PRELOADER))
        except TimeoutException:
            raise AssertionError(f"Page still loading after {timeout}s ({desc})")

    def _accept_alert(self, timeout=0):
        """Accept a browser alert if one is open (waits up to timeout seconds). Returns its text or None."""
        end = time.time() + timeout
        while True:
            try:
                alert = self.driver.switch_to.alert
                text = alert.text.strip()
                alert.accept()
                return text
            except NoAlertPresentException:
                if time.time() >= end:
                    return None
                time.sleep(0.5)

    def go(self, path, ready=None, timeout=120):
        """Open a page of the site and wait for it (and for `ready` to show, if given)."""
        self._accept_alert()  # a "leave page?" prompt from the page before
        self.driver.get(self.url(path))
        self._accept_alert(timeout=1)
        self._wait_ajax(path.split("?")[0], timeout=timeout)
        if ready:
            self._wait_visible(ready, f"{path.split('?')[0]} page content", timeout=timeout)

    def _type(self, field, text, per_char_delay=0.0):
        """Click into the field, clear it, then type."""
        self.scroll_to_view(field)
        try:
            ActionChains(self.driver).move_to_element(field).pause(0.2).click().perform()
        except Exception:
            self._js_click(field)
        field.send_keys(Keys.CONTROL, "a")
        field.send_keys(Keys.DELETE)
        if per_char_delay:
            for ch in text:
                field.send_keys(ch)
                time.sleep(per_char_delay)
        else:
            field.send_keys(text)

    def _fill(self, locator, text, label):
        self._type(self._wait_visible(locator, f"{label} field", timeout=30), text)

    @staticmethod
    def _text(element):
        return " ".join((element.get_attribute("textContent") or "").split())

    NO_MATCH_WAIT = 10  # seconds to wait for suggestions when none are expected (a name that does not exist)

    def _suggestions(self, input_locator, text, options_locator, label, timeout=20, per_char_delay=0.1,
                     allow_none=False):
        """Type in an autocomplete field and return the texts of the suggestions it shows.
        allow_none: no suggestion is the expected answer, so after NO_MATCH_WAIT seconds [] is returned."""
        field = self._wait_visible(input_locator, f"{label} field", timeout=30)
        old = self._visible(options_locator)  # suggestions of an earlier search in this field
        self._type(field, text, per_char_delay=per_char_delay)
        self._wait_gone(old)
        wait = self.NO_MATCH_WAIT if allow_none else timeout
        try:
            return WebDriverWait(self.driver, wait, ignored_exceptions=[StaleElementReferenceException]).until(
                lambda d: [t for t in (self._text(e) for e in self._visible(options_locator)) if t] or False)
        except TimeoutException:
            if allow_none:
                return []
            raise AssertionError(f"No suggestion in {label} {timeout}s after typing '{text}' "
                                 f"(field shows '{field.get_attribute('value')}')")

    def _wait_gone(self, elements, timeout=5):
        """Wait (at most timeout s, without failing) until the given elements are removed or hidden, so results
        of an earlier search are not read as the answer to the new one. Ones that still match stay shown."""
        def gone(element):
            try:
                return not element.is_displayed()
            except StaleElementReferenceException:
                return True

        if not elements:
            return
        try:
            WebDriverWait(self.driver, timeout, poll_frequency=0.3).until(lambda d: all(gone(e) for e in elements))
        except TimeoutException:
            pass

    def _click_maybe_new_tab(self, locator, label, timeout=60):
        """Click; if a new tab opens, switch to it. Waits for the page either way."""
        before = set(self.driver.window_handles)
        self._click(locator, label, timeout)
        try:
            WebDriverWait(self.driver, 3).until(lambda d: set(d.window_handles) - before)
            self.driver.switch_to.window((set(self.driver.window_handles) - before).pop())
        except TimeoutException:
            pass
        self._wait_ajax(label)

    def _page_errors(self):
        return [e.text.strip() for e in self._visible(self.FORM_ERRORS) if e.text.strip()]

    def close_extra_tabs(self):
        while len(self.driver.window_handles) > 1:
            self.driver.switch_to.window(self.driver.window_handles[-1])
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    # ======================= USER LIST =======================
    def _open_user_filter(self):
        if not self._visible(self.USER_LIST_SEARCH):
            self._click(self.USER_LIST_FILTER, "User List filter")
        return self._wait_visible(self.USER_LIST_SEARCH, "User List search field", timeout=20)

    def _cell(self, row, locator):
        cells = row.find_elements(*locator)
        if not cells:
            return ""
        return " ".join(cells[0].text.split()) or self._text(cells[0])  # textContent if the column is collapsed

    def _user_rows(self):
        """Data rows of the User List on the page: [(row, record)] (the 'no data' row has a single cell).
        A record is {username, first_name, last_name, customer, role}."""
        rows = []
        for row in self.driver.find_elements(*self.USER_ROWS):
            try:
                if len(row.find_elements(By.TAG_NAME, "td")) <= 1:
                    continue
                rows.append((row, {
                    "username": self._cell(row, self.USERNAME_CELL),
                    "first_name": self._cell(row, self.FIRST_NAME_CELL),
                    "last_name": self._cell(row, self.LAST_NAME_CELL),
                    "customer": self._cell(row, self.CUSTOMER_CELL),
                    "role": self._cell(row, self.ROLE_CELL),
                }))
            except StaleElementReferenceException:
                continue
        return rows

    def _user_records(self):
        return [record for _, record in self._user_rows()]

    def _wait_user_table(self, desc):
        self._wait_ajax(desc)
        self._wait_visible(self.USER_TABLE_READY, "User List table", timeout=60)
        time.sleep(1)

    def _show_most_rows(self):
        """Set the User List's 'show N entries' to its largest option, if the page has one."""
        selects = self.driver.find_elements(*self.USER_LIST_LENGTH)
        if not selects:
            return
        values = [o.get_attribute("value") for o in Select(selects[0]).options]
        numbers = [int(v) for v in values if v and v.lstrip("-").isdigit() and int(v) > 0]
        if not numbers:
            return
        self.driver.execute_script(
            "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('change', {bubbles:true}));",
            selects[0], str(max(numbers)))
        self._wait_user_table("show more rows")

    def collect_users(self, cust_id, max_pages=MAX_LIST_PAGES):
        """Read the User List of a customer (up to max_pages pages). Returns ([records], pages read)."""
        self.go(self.user_list_path(cust_id), ready=self.USER_LIST_FILTER)
        self._wait_user_table(f"User List of {cust_id}")
        try:
            self._show_most_rows()
        except Exception:
            pass  # the default page size is read then
        records, pages = [], 0
        while True:
            pages += 1
            on_page = self._user_records()
            records.extend(on_page)
            first = on_page[0]["username"] if on_page else None
            following = self._visible(self.USER_LIST_NEXT)
            if pages >= max_pages or not first or not following:
                break
            self._js_click(following[0])
            try:
                WebDriverWait(self.driver, 30, ignored_exceptions=[StaleElementReferenceException]).until(
                    lambda d: (self._user_records() or [{}])[0].get("username") not in (None, first))
            except TimeoutException:
                break  # last page: the rows did not change
            self._wait_user_table("next page")
        return records, pages

    def _of_customer(self, record, cust_id):
        name = normalize(self.CUSTOMERS.get(cust_id, ""))
        return (not record["customer"] or (name and name in normalize(record["customer"]))
                or str(cust_id) in record["customer"])

    def role_options(self):
        """Role names of the User List's Role filter, as [(name, value)] ('All' / blank options left out).
        Empty if the filter has no Role dropdown."""
        try:
            self._open_user_filter()
        except AssertionError:
            return []
        selects = self.driver.find_elements(*self.USER_LIST_FILTER_SELECTS) or \
            self.driver.find_elements(By.TAG_NAME, "select")

        def options(select):
            return [(" ".join((o.get_attribute("textContent") or "").split()), (o.get_attribute("value") or "").strip())
                    for o in Select(select).options]

        def is_role_select(select):
            key = f"{select.get_attribute('name') or ''} {select.get_attribute('id') or ''}".lower()
            return "rid" in key or "role" in key

        chosen = next((s for s in selects if is_role_select(s)), None) or next(
            (s for s in selects if any(normalize(t) == normalize(self.CS_ROLE) for t, _ in options(s))), None)
        if chosen is None:
            return []
        return [(text, value) for text, value in options(chosen)
                if text and value and value not in ("0", "-1", "_none", "all")
                and not normalize(text).startswith(("all", "select", "-", "none"))]

    def collect_users_by_role(self, cust_id):
        """Read the role names from the User List's Role filter, then open the customer's list filtered by each
        role and pick one random user. Returns ({role: record}, [role names on the page], [roles with no user]).

        Without a Role filter on the page, the roles are read from the Role column of the first pages instead."""
        self.go(self.user_list_path(cust_id), ready=self.USER_LIST_FILTER)
        self._wait_user_table(f"User List of {cust_id}")
        roles = self.role_options()
        if not roles:
            records, _ = self.collect_users(cust_id)
            by_role, _ = self.users_by_role(records, cust_id)
            return by_role, [], []
        by_role, empty = {}, []
        for name, value in roles:
            self.go(self.user_list_path(cust_id, role_id=value), ready=self.USER_LIST_FILTER)
            self._wait_user_table(f"User List of {cust_id}, role {name}")
            records = [r for r in self._user_records() if r["username"] and self._of_customer(r, cust_id)]
            # Same role first; a role cell can also list several roles. Rows of other roles are left out,
            # in case the link's role filter was not applied.
            same = [r for r in records if normalize(r["role"]) == normalize(name)] or \
                   [r for r in records if normalize(name) in [normalize(x) for x in r["role"].split(",")]]
            if same:
                by_role[name] = random.choice(same)
            else:
                empty.append(name)
        return by_role, [name for name, _ in roles], empty

    def _mentions_customer(self, record, cust_id):
        """True if the record's Customer cell names this customer (a user can belong to several)."""
        name = normalize(self.CUSTOMERS.get(cust_id, ""))
        return bool(record["customer"]) and ((name and name in normalize(record["customer"]))
                                            or str(cust_id) in record["customer"])

    def pick_role_user(self, cust_id, role_name, exclude_cust=None):
        """One random user of a role in a customer's User List (e.g. a 5510 Customer Support user for PCR).
        Uses the Role filter when the page has one, else reads the Role column. None if there is none.
        exclude_cust: leave out users whose Customer cell also names that customer (only cust_id's own users)."""
        def keep(r):
            return (r["username"] and self._of_customer(r, cust_id)
                    and not (exclude_cust and self._mentions_customer(r, exclude_cust)))

        self.go(self.user_list_path(cust_id), ready=self.USER_LIST_FILTER)
        self._wait_user_table(f"User List of {cust_id}")
        value = next((v for t, v in self.role_options() if normalize(t) == normalize(role_name)), None)
        if value is None:
            records, _ = self.collect_users(cust_id)
            return self.user_with_role(self.users_by_role([r for r in records if keep(r)], cust_id)[0], role_name)
        self.go(self.user_list_path(cust_id, role_id=value), ready=self.USER_LIST_FILTER)
        self._wait_user_table(f"User List of {cust_id}, role {role_name}")
        records = [r for r in self._user_records() if keep(r)
                   and normalize(role_name) in [normalize(x) for x in r["role"].split(",")]]
        return random.choice(records) if records else None

    def user_list_hits(self, username):
        """Search the username in the User List three ways; returns {where: [usernames listed that equal it]}.
        Used to show a deleted user is gone everywhere."""
        hits = {}
        for where, cust in (("all customers", 0), (f"{self.customer_name} [{self.customer_id}]", self.customer_id)):
            hits[f"link search, {where}"] = [r["username"] for r in self.search_user(username, cust)
                                             if normalize(r["username"]) == normalize(username)]
        self.go(self.user_list_path(0), ready=self.USER_LIST_FILTER)
        self._wait_user_table("User List of all customers")
        self._ui_search(username)
        hits["filter search, all customers"] = [r["username"] for r in self._user_records()
                                                if normalize(r["username"]) == normalize(username)]
        return hits

    def users_by_role(self, records, cust_id):
        """One random record per role, among the records of the customer. Returns ({role: record}, rows kept)."""
        mine = [r for r in records if self._of_customer(r, cust_id)]
        groups = {}
        for record in mine:
            if record["username"] and record["role"]:
                groups.setdefault(record["role"], []).append(record)
        return {role: random.choice(users) for role, users in sorted(groups.items())}, len(mine)

    @staticmethod
    def user_with_role(by_role, role_name):
        """The record picked for a role: same name first, then a role that contains the name."""
        wanted = normalize(role_name)
        for role, record in by_role.items():
            if normalize(role) == wanted:
                return record
        return next((record for role, record in by_role.items() if wanted in normalize(role)), None)

    @classmethod
    def provider_user(cls, by_role):
        """The user picked for the Provider role, for Add Delegate; else one whose role looks like a provider
        (PCP / physician, not a delegate or admin); None if there is none."""
        for role, record in by_role.items():
            if normalize(role) == normalize(cls.PROVIDER_ROLE):
                return record
        for role, record in by_role.items():
            words = normalize(role)
            if any(w in words for w in cls.PROVIDER_ROLE_WORDS) and not any(
                    w in words for w in ("delegate", "admin", "support")):
                return record
        return None

    def _ui_search(self, text):
        """Search with the User List filter (Search field + Apply)."""
        field = self._open_user_filter()
        field.clear()
        field.send_keys(text)
        self.click_element(self._wait_visible(self.FILTER_APPLY, "Apply in the User List filter", timeout=20),
                           desc="Apply")
        self._wait_user_table(f"search {text}")

    def search_user(self, username, cust_id=0):
        """Open the User List searched for the username (customer cust_id, 0 = all). Returns the records listed."""
        self.go(self.user_list_path(cust_id, search=username), ready=self.USER_LIST_FILTER)
        self._wait_user_table(f"search {username}")
        records = self._user_records()
        if any(normalize(username) not in normalize(r["username"]) for r in records):
            # Rows that do not match: the link's search was not applied, so search with the filter instead
            self._ui_search(username)
            records = self._user_records()
        return records

    def _select_user_row(self, username):
        rows = [row for row, rec in self._user_rows() if normalize(rec["username"]) == normalize(username)]
        if len(rows) != 1:
            raise AssertionError(f"Expected 1 row for {username} in the User List, found {len(rows)}")
        box = rows[0].find_element(*self.ROW_CHECKBOX)
        self.scroll_to_view(box)
        self.click_element(box, desc=f"Select {username}")

    def _open_user_action(self, username, action_locator, label):
        """Select the user's row, open the list's kebab menu and click an action."""
        self._select_user_row(username)
        self._click(self.USER_KEBAB, "User List kebab menu", timeout=20)
        self._click(action_locator, label, timeout=20)

    # ======================= BATCH SHARE =======================
    def create_batch(self):
        """Registries -> first measure -> Patients -> select 5 -> Add to Batch -> new batch -> Create.

        Returns the batch name. From the Create click on, the batch is deleted at the end (delete_batch).
        """
        self.go(self.registries_path(), ready=self.MEASURE, timeout=180)
        self._click(self.MEASURE, "First measure")
        self._wait_ajax("measure", timeout=180)
        self._click(self.PATIENTS_TAB, "Patients")
        self._wait_ajax("patient list", timeout=180)
        try:
            WebDriverWait(self.driver, 60).until(
                lambda d: len(self._visible(self.PATIENT_CHECKBOXES)) >= self.BATCH_PATIENT_COUNT)
        except TimeoutException:
            raise AssertionError(f"Fewer than {self.BATCH_PATIENT_COUNT} patients listed "
                                 f"({len(self._visible(self.PATIENT_CHECKBOXES))} found)")
        for box in self._visible(self.PATIENT_CHECKBOXES)[:self.BATCH_PATIENT_COUNT]:
            self.scroll_to_view(box)
            self.click_element(box, desc="Select patient")
        self._click(self.ADD_TO_BATCH, "Add to Batch")
        self._click(self.NEW_BATCH_BTN, "New batch")
        name_field = self._wait_visible(self.BATCH_NAME_INPUT, "Batch name", timeout=30)
        self.scroll_to_view(name_field)
        name_field.click()
        name_field.send_keys(Keys.END, f"{self.BATCH_NAME_SUFFIX}_{datetime.now():%Y%m%d%H%M%S}")
        self.batch_name = (name_field.get_attribute("value") or "").strip()
        self._click(self.BATCH_NAME_SAVE, "Save batch name")
        self._wait_ajax("batch name saved")
        try:
            WebDriverWait(self.driver, 30).until(lambda d: self._batch_label())
        except TimeoutException:
            raise AssertionError(f"Batch '{self.batch_name}' not listed in the Add to Batch window after Save")
        label = self._batch_label()
        self.scroll_to_view(label)
        self.click_element(label, desc="Select the new batch")
        self.batch_created = True
        self._click(self.BATCH_CREATE, "Create batch")
        alert = self._accept_alert(timeout=5)
        self._wait_ajax("batch created")
        return self.batch_name, alert

    def _batch_label(self):
        wanted = normalize(self.batch_name)
        return next((e for e in self._visible(self.BATCH_LABELS) if wanted in normalize(e.text)), None)

    def _batch_row_menu(self):
        """The menu of our batch's row in the batch list, or None if the batch is not listed."""
        rows = self.driver.find_elements(By.XPATH, f"//tr[.//*[contains(normalize-space(.), '{self.batch_name}')]]")
        for row in rows:
            menus = row.find_elements(By.XPATH, ".//div[@class='no_export_ele']")
            if menus:
                return menus[0]
        return None

    def _open_batch_menu(self):
        self.go(self.batch_list_path(), timeout=180)
        try:
            menu = WebDriverWait(self.driver, 60).until(lambda d: self._batch_row_menu())
        except TimeoutException:
            raise AssertionError(f"Batch '{self.batch_name}' is not in the batch list")
        self.scroll_to_view(menu)
        self.click_element(menu, desc="Batch menu")

    def open_batch_share(self):
        self._open_batch_menu()
        self._click(self.BATCH_SHARE, "Share", timeout=20)
        self._wait_visible(self.BATCH_SHARE_INPUT, "Share with field", timeout=30)

    def search_batch_share(self, username, allow_none=False):
        return self._suggestions(self.BATCH_SHARE_INPUT, username, self.SHARE_SUGGESTIONS, "Share with", timeout=30,
                                 allow_none=allow_none)

    def delete_batch(self):
        """Delete our batch from the batch list; True once it is no longer listed."""
        self._open_batch_menu()
        self._click(self.BATCH_DELETE, "Delete batch", timeout=20)
        self._accept_alert(timeout=5)
        self._wait_ajax("batch deleted")
        self.driver.refresh()
        self._wait_ajax("batch list reload", timeout=180)
        time.sleep(2)
        if self._batch_row_menu() is not None:
            raise AssertionError(f"Batch '{self.batch_name}' is still in the batch list after Delete")
        self.batch_created = False
        return True

    # ======================= ANALYTICS =======================
    def open_analytics_share(self):
        self.go(self.analytics_path(), ready=self.ANALYTICS_SHARE, timeout=180)
        self._click(self.ANALYTICS_SHARE, "Share")
        self._wait_ajax("share window")
        self._click(self.ANALYTICS_USER_DD, "User dropdown in the Share window", timeout=30)
        self._wait_visible(self.MULTISELECT_SEARCH, "Search field of the user dropdown", timeout=20)

    def search_analytics_user(self, username, allow_none=False):
        """Type in the user dropdown's search; returns the texts of the options shown."""
        for icon in self._visible(self.MULTISELECT_CLEAR):
            self._js_click(icon)
        return self._suggestions(self.MULTISELECT_SEARCH, username, self.MULTISELECT_OPTIONS, "Analytics user search",
                                 timeout=30, per_char_delay=0, allow_none=allow_none)

    # ======================= SUPPORT TICKET =======================
    def open_new_ticket(self):
        self.go(self.support_ticket_path(), ready=self.ADD_TICKET_BTN)
        self._click(self.ADD_TICKET_BTN, "Add support ticket")
        self._wait_ajax("new ticket popup")
        self._wait_visible(self.TICKET_ASSIGNEE, "Assigned To field", timeout=60)

    def search_ticket_assignee(self, text=TICKET_ASSIGNEE_TEXT, allow_none=False):
        field = self._wait_visible(self.TICKET_ASSIGNEE, "Assigned To field")
        # Clear the default assignee with its x icon first, if it has one
        for icon in field.find_elements(By.XPATH, "./ancestor::div[1]//i[contains(@class,'ac-clear')]"):
            if icon.is_displayed():
                self._js_click(icon)
        return self._suggestions(self.TICKET_ASSIGNEE, text, self.TICKET_ASSIGNEE_OPTIONS, "Assigned To",
                                 allow_none=allow_none)

    # ======================= CASE MANAGEMENT =======================
    def open_task_edit(self):
        self.go(self.CM_TASK_PATH, ready=self.CM_KEBAB, timeout=180)
        self._click(self.CM_KEBAB, "Task menu (3 dots)")
        actions = WebDriverWait(self.driver, 20).until(lambda d: self._visible(self.CM_ACTIONS) or False)
        edit = next((a for a in actions if "edit" in normalize(a.text)), actions[0])
        label = edit.text.strip()
        self.click_element(edit, desc="Edit task")
        self._wait_ajax("edit task", timeout=180)
        self._wait_visible(self.CM_ASSIGNEE, "Assignee field", timeout=60)
        return label

    def search_cm_assignee(self, text, allow_none=False):
        return self._suggestions(self.CM_ASSIGNEE, text, self.CM_ASSIGNEE_OPTIONS, "Assignee", allow_none=allow_none)

    # ======================= DELETE TESTING DATA =======================
    def open_delete_testing_data(self):
        self.go(self.SUPPORT_TOOLS_PATH, ready=self.DELETE_TESTING_DATA)
        self._click_maybe_new_tab(self.DELETE_TESTING_DATA, "Delete Testing Data")
        self._wait_visible(self.DTD_MASQ_LABEL, "Masqueraded checkbox", timeout=30)
        box = self.driver.find_element(*self.DTD_MASQ_INPUT)
        if not box.is_selected():
            self.click_element(self._wait_visible(self.DTD_MASQ_LABEL, "Masqueraded checkbox"), desc="Masqueraded")
        self._wait_visible(self.DTD_USER_INPUT, "User name field", timeout=20)

    def search_delete_testing_data_user(self, username, allow_none=False):
        return self._suggestions(self.DTD_USER_INPUT, username, self.DTD_USER_OPTIONS, "Delete Testing Data user",
                                 allow_none=allow_none)

    # ======================= PCR SUPPORT TOOL =======================
    def open_pcr_add(self):
        self.go(self.SUPPORT_TOOLS_PATH, ready=self.PCR_TOOL)
        self._click_maybe_new_tab(self.PCR_TOOL, "PCR tool")
        self._click(self.PCR_ADD, "Add (PCR)")
        self._wait_ajax("PCR form", timeout=180)
        self.find_element(self.PCR_CUSTOMER, timeout=60)

    def select_pcr_customer(self, cust_id=PCR_CUSTOMER_ID):
        """Choose the customer in the PCR form, by id (always 5510: the list has no 5520).
        The form redraws while loading, so a stale dropdown is found again. Returns the chosen option text."""
        self._wait_ajax("PCR form", timeout=180)
        text = None
        for attempt in range(4):
            try:
                select_el = self.find_element(self.PCR_CUSTOMER, timeout=30)
                listed = {o.get_attribute("value"): o.text.strip() for o in Select(select_el).options}
                value = str(cust_id)
                if value not in listed:
                    raise AssertionError(f"{self.CUSTOMERS.get(cust_id, cust_id)} [{cust_id}] is not in the "
                                         f"PCR Customer dropdown")
                text = listed[value]
                try:
                    Select(select_el).select_by_value(value)
                except Exception:
                    # Hidden behind a Materialize dropdown: set it by script
                    self.driver.execute_script(
                        "arguments[0].value = arguments[1];"
                        " arguments[0].dispatchEvent(new Event('change', {bubbles:true}));", select_el, value)
                break
            except StaleElementReferenceException:
                if attempt == 3:
                    raise
                time.sleep(2)
        self._wait_ajax("PCR customer selected", timeout=180)
        self._wait_visible(self.PCR_MANAGER, "Managers field", timeout=60)
        return text

    def search_pcr_manager(self, username, allow_none=False):
        return self._suggestions(self.PCR_MANAGER, username, self.PCR_MANAGER_OPTIONS, "PCR Managers",
                                 allow_none=allow_none)

    # ======================= BRIDGE =======================
    def bridge_names(self, side):
        """Open Linked Accounts and pick up to BRIDGE_SAMPLE random account names of column A or B."""
        self.go(self.BRIDGE_PATH, ready=self.BRIDGE_FILTER, timeout=180)
        cells = WebDriverWait(self.driver, 60).until(lambda d: self._visible(self.BRIDGE_NAMES[side]) or False)
        names = []
        for cell in cells:
            name = cell.text.replace("vpn_key", "").strip()
            if name and name not in names:
                names.append(name)
        return random.sample(names, min(self.BRIDGE_SAMPLE, len(names)))

    def search_bridge(self, side, name):
        """Filter Linked Accounts by account name in column A or B. Returns the names that column shows."""
        if not self._visible(self.BRIDGE_INPUTS[side]):
            self._click(self.BRIDGE_FILTER, "Linked Accounts filter")
        field = self._wait_visible(self.BRIDGE_INPUTS[side], f"Account {side} filter field", timeout=20)
        other = self.BRIDGE_INPUTS["B" if side == "A" else "A"]
        for box in self._visible(other):
            box.clear()  # a value left in the other column's field would narrow the result
        field.clear()
        field.send_keys(name)
        self.click_element(self._wait_visible(self.FILTER_APPLY, "Apply", timeout=20), desc="Apply")
        self._wait_ajax(f"bridge filter {name}")
        time.sleep(1)
        return [c.text.replace("vpn_key", "").strip() for c in self._visible(self.BRIDGE_NAMES[side])]

    # ======================= USER CREATION =======================
    def delete_leftover_user(self):
        """Delete the test user if an earlier run left it (its username would be taken). True if one was deleted."""
        if not self._listed(self.NEW_USERNAME, self.find_user(self.NEW_USERNAME)):
            return False
        self.create_clicked = True
        self.delete_created_user()
        return True

    def _slow_fill(self, locator, text, label):
        """Type slowly, leave the field with Tab (so the form checks it) and wait a little."""
        field = self._wait_visible(locator, f"{label} field", timeout=30)
        self._type(field, text, per_char_delay=self.NU_CHAR_DELAY)
        field.send_keys(Keys.TAB)
        time.sleep(self.NU_FIELD_PAUSE)
        value = field.get_attribute("value") or ""
        if value != text:
            raise AssertionError(f"{label} field shows '{value}' after typing '{text}'")

    def _pause(self):
        time.sleep(self.NU_FIELD_PAUSE)

    def fill_new_user_form(self):
        """Fill the new user form, slowly. Returns {field: value chosen} for the dropdowns."""
        self.go(self.CREATE_USER_PATH, ready=self.NU_NAME, timeout=180)
        self._pause()
        self._slow_fill(self.NU_NAME, self.NEW_USERNAME, "Username")
        self._click(self.NU_SET_PASSWORD, "Set password")
        self._pause()
        self._slow_fill(self.NU_PASS1, self.NEW_PASSWORD, "Password")
        self._slow_fill(self.NU_PASS2, self.NEW_PASSWORD, "Retype password")
        self._slow_fill(self.NU_FIRST, self.NEW_FIRST_NAME, "First name")
        self._slow_fill(self.NU_LAST, self.NEW_LAST_NAME, "Last name")
        self._slow_fill(self.NU_EMAIL, self.NEW_EMAIL, "Email")
        self._slow_fill(self.NU_EMAIL2, self.NEW_EMAIL, "Confirm email")
        chosen = {}

        role = Select(self.find_element(self.NU_ROLE, timeout=20))
        if len(role.options) <= self.NEW_ROLE_INDEX:
            raise AssertionError(f"Role dropdown has only {len(role.options)} options")
        role.select_by_index(self.NEW_ROLE_INDEX)
        chosen["Role"] = role.first_selected_option.text.strip()
        self._wait_ajax("role selected")
        self._pause()

        self._slow_fill(self.NU_REDMINE, self.NEW_REDMINE, "Redmine issue")
        customer = Select(self.find_element(self.NU_CUSTOMER, timeout=20))
        customer.select_by_value(str(self.customer_id))
        chosen["Customer"] = customer.first_selected_option.text.strip()
        self._wait_ajax("customer selected")
        self._pause()

        try:
            WebDriverWait(self.driver, 30).until(
                lambda d: len(Select(d.find_element(*self.NU_ORG)).options) > self.NEW_ORG_INDEX)
        except TimeoutException:
            raise AssertionError("Organization dropdown has no option to select")
        org = Select(self.find_element(self.NU_ORG))
        org.select_by_index(self.NEW_ORG_INDEX)
        chosen["Organization"] = org.first_selected_option.text.strip()
        self._wait_ajax("organization selected")
        self._pause()

        field = self._wait_visible(self.NU_PRACTICE, "Practice field", timeout=30)
        self._type(field, self.NEW_PRACTICE_TEXT, per_char_delay=self.NU_CHAR_DELAY)
        self._pause()
        suggestion = self._wait_visible(self.NU_PRACTICE_SUGGESTION, "Practice suggestion", timeout=30)
        chosen["Practice"] = self._text(suggestion)
        self.scroll_to_view(suggestion)
        self.click_element(suggestion, desc="Practice suggestion")
        self._wait_ajax("practice selected")
        self._pause()
        # The form adds the practice as a tag (e.g. "G1|Simulated Cust..."); some forms also show a payment list.
        # Neither is required: Create new account is clicked next either way.
        return chosen

    def create_user(self, timeout=120):
        """Click Create Account and wait for the page to change. From here on the user is deleted at the end."""
        button = self._wait_visible(self.NU_CREATE, "Create new account button", timeout=30)
        before_url = self.driver.current_url
        old_toasts = set(self._toasts())  # toasts already showing (from filling the form) do not count
        self.create_clicked = True
        answer = {}

        def submitted(d):
            # Success shows a toast after the click; a new URL also counts
            new = [t for t in self._toasts() if t not in old_toasts]
            if new:
                answer["toast"] = " | ".join(new)
                return True
            return d.current_url != before_url

        # The button is a Drupal ajax button (data-once="drupal-ajax"): Drupal listens for MOUSEDOWN on it,
        # so a script .click() alone does nothing. Always click first; the others only if no toast came.
        drupal_press = (
            "var b = arguments[0];"
            " if (window.jQuery) { jQuery(b).trigger('mousedown'); }"
            " else { ['mousedown', 'mouseup'].forEach(function (t) {"
            "   b.dispatchEvent(new MouseEvent(t, {bubbles: true, cancelable: true, view: window, button: 0})); }); }")
        attempts = [
            # 1. Real mouse click (sends mousedown)
            ("click", lambda: ActionChains(self.driver).move_to_element(button).pause(0.3).click().perform()),
            # 2. Fire Drupal's mousedown on the button itself, whatever is on top
            ("drupal mousedown", lambda: self.driver.execute_script(drupal_press, button)),
            # 3. Full mouse sequence by script
            ("script mouse events", lambda: self.driver.execute_script(
                "var b = arguments[0]; ['mousedown', 'mouseup', 'click'].forEach(function (t) {"
                " b.dispatchEvent(new MouseEvent(t, {bubbles: true, cancelable: true, view: window, button: 0})); });",
                button)),
            ("form submit", lambda: self.driver.execute_script(
                "var f = arguments[0].form || arguments[0].closest('form');"
                " if (f.requestSubmit) { f.requestSubmit(arguments[0]); } else { f.submit(); }", button)),
        ]
        how = None
        for i, (name, attempt) in enumerate(attempts):
            if i and self._is_stale(button):
                break  # the page reloaded after the last attempt: do not press anything more
            try:
                attempt()
            except Exception as e:
                print(f"[create_user] {name} failed: {e}")
                continue
            try:
                WebDriverWait(self.driver, 20, poll_frequency=0.3).until(submitted)
                how = name
                break
            except TimeoutException:
                print(f"[create_user] No toast after {name}; errors on page: {self._page_errors()}")
        if how is None:
            raise AssertionError(f"No toast message after Create new account (tried: "
                                 f"{', '.join(n for n, _ in attempts)}); errors on the page: "
                                 f"{self._page_errors() or 'none'}")
        print(f"[create_user] Submitted by {how}; toast: {answer.get('toast', 'none (URL changed)')}")
        self._wait_ajax("user created")
        errors = self._page_errors()
        if errors:
            raise AssertionError(f"Form errors after Create Account: {errors}; toast: {answer.get('toast', 'none')}")
        return answer.get("toast", "")

    TOAST = (By.CSS_SELECTOR, ".toast, .drupal_message_text")

    def _toasts(self):
        try:
            return [e.text.strip() for e in self._visible(self.TOAST) if e.text.strip()]
        except StaleElementReferenceException:
            return []

    @staticmethod
    def _is_stale(element):
        try:
            element.is_enabled()
            return False
        except StaleElementReferenceException:
            return True

    def find_user(self, username):
        """Search the username in the User List of all customers. Returns the usernames listed."""
        return [record["username"] for record in self.search_user(username)]

    @staticmethod
    def _listed(username, names):
        return any(normalize(n) == normalize(username) for n in names)

    def delete_created_user(self):
        """Delete the test user from the User List; True once a new search no longer finds it."""
        names = self.find_user(self.NEW_USERNAME)
        if not self._listed(self.NEW_USERNAME, names):
            raise AssertionError(f"{self.NEW_USERNAME} is not in the User List, nothing to delete (listed: {names})")
        self._open_user_action(self.NEW_USERNAME, self.DELETE_USER, "Delete user")
        alert = self._accept_alert(timeout=10)
        if alert is None:
            raise AssertionError("No confirmation after Delete user")
        self._wait_ajax("user deleted", timeout=180)
        if self._listed(self.NEW_USERNAME, self.find_user(self.NEW_USERNAME)):
            raise AssertionError(f"{self.NEW_USERNAME} is still in the User List after the delete")
        self.create_clicked = False
        return alert

    # ======================= CONNECT ACCOUNT =======================
    def open_add_account(self):
        """User menu -> Connect/Switch -> Add Account; waits for its username field."""
        self.go(self.user_list_path(), ready=self.USER_MENU)
        self._click(self.USER_MENU, "User menu")
        switch = self._wait_visible(self.CONNECT_SWITCH, "Connect/Switch in the user menu", timeout=20)
        self._wait_menu_settled(switch)

        def submenu_options():
            options = self._visible(self.CONNECT_SWITCH_OPTIONS)
            return options if len(options) >= 2 else False

        # Hover Connect/Switch Accounts and wait for its submenu (current account, Add Account) to open
        options = False
        for attempt in range(3):
            ActionChains(self.driver).move_to_element(switch).pause(0.5).perform()
            try:
                options = WebDriverWait(self.driver, 5, poll_frequency=0.3).until(lambda d: submenu_options())
                break
            except TimeoutException:
                print(f"[open_add_account] Submenu not open after hover {attempt + 1}")
                # Move off and back, so the next hover is a fresh mouse-enter
                ActionChains(self.driver).move_to_element(
                    self.find_element(self.USER_MENU_DROPDOWN)).pause(0.3).perform()
        if not options:
            # Hover never opened it: show the submenu by script so its options can still be clicked
            print("[open_add_account] Hover did not open the submenu; showing it by script")
            self.driver.execute_script("arguments[0].style.display = 'block';",
                                       self.find_element(self.CONNECT_SUBMENU))
            try:
                options = WebDriverWait(self.driver, 5).until(lambda d: submenu_options())
            except TimeoutException:
                raise AssertionError("The Connect/Switch Accounts list did not open (fewer than 2 options visible)")

        # The second option (Add Account)
        second = options[1]
        label = self._text(second)
        link = second.find_element(By.XPATH, "./a")
        try:
            ActionChains(self.driver).move_to_element(link).pause(0.3).click().perform()
        except Exception as e:
            print(f"[open_add_account] Mouse click on '{label}' failed ({e}); clicking by script")
            self._js_click(link)
        print(f"[open_add_account] Clicked the 2nd option: {label}")
        if not self._appears(self.CONNECT_USERNAME, 10):
            # Moving to the option can cross other menu items and close the submenu: click it by script
            self._js_click(link)
        self._wait_visible(self.CONNECT_USERNAME, "Username field of Add Account", timeout=30)

    def _appears(self, locator, timeout):
        try:
            WebDriverWait(self.driver, timeout, poll_frequency=0.3).until(lambda d: self._visible(locator))
            return True
        except TimeoutException:
            return False

    def _wait_menu_settled(self, element, timeout=10):
        """The user menu opens with a grow animation: wait until the element stops moving, so a hover lands
        on it and not on the item that was under that point mid-animation."""
        last = None

        def settled(d):
            nonlocal last
            r = d.execute_script("var r = arguments[0].getBoundingClientRect();"
                                 " return [Math.round(r.left), Math.round(r.top), Math.round(r.width),"
                                 " Math.round(r.height)];", element)
            same, last = (r == last and r[2] > 0), r
            return same

        try:
            WebDriverWait(self.driver, timeout, poll_frequency=0.25).until(settled)
        except TimeoutException:
            pass
        time.sleep(0.3)

    def add_account(self):
        """Enter the test user's credentials, tick both boxes, Add; the Verification Code window must open.
        The window is then closed (no code is entered, so nothing is connected)."""
        self._fill(self.CONNECT_USERNAME, self.NEW_USERNAME, "Username")
        self._fill(self.CONNECT_PASSWORD, self.NEW_PASSWORD, "Password")
        self._click(self.CONNECT_ACK, "Secondary account acknowledgement", timeout=20)
        self._click(self.CONNECT_AGREE, "Organization agreement", timeout=20)
        self._click(self.CONNECT_ADD, "Add", timeout=20)
        self._wait_visible(self.VERIFICATION_CODE, "Verification Code window", timeout=60)
        self.driver.execute_script("""
            document.querySelectorAll('.modal').forEach(m => { m.classList.remove('open'); m.style.display = 'none'; });
            document.querySelectorAll('.modal-overlay').forEach(o => o.remove());
            document.body.style.overflow = 'auto';""")
        self.driver.refresh()
        self._wait_ajax("page reload after Add Account")

    # ======================= LOG IN =======================
    def logout(self):
        self._accept_alert()
        self.driver.get(self.url(CozevaLoginPage.LOGOUT_BASE_URL))
        self.logged_out = True
        buttons = self._visible(self.LOGOUT_BUTTON)
        if not buttons:
            try:
                buttons = [WebDriverWait(self.driver, 10).until(lambda d: (self._visible(self.LOGOUT_BUTTON) or [None])[0])]
            except TimeoutException:
                buttons = []
        if buttons:
            self.click_element(buttons[0], desc="Log out")
        self._wait_ajax("logout")

    def login_as_created_user(self):
        """Log out the admin and log in as the test user; its first page must show. Returns that page's path."""
        self.logout()
        self.driver.get(self.url(CozevaLoginPage.LOGIN_BASE_URL))
        self._fill(self.LOGIN_NAME, self.NEW_USERNAME, "Username")
        self._fill(self.LOGIN_PASS, self.NEW_PASSWORD, "Password")
        self._click(self.LOGIN_SUBMIT, "Log in")
        self._wait_ajax("login as the test user", timeout=180)
        self._wait_visible(self.FIRST_AUTH, "First page of the test user", timeout=60)
        return self.driver.current_url.split("?")[0].replace(self.site, "")

    def login_as_admin(self, client_id, mfa_timeout=180):
        """Log out and log back in with the run's account, as conftest does. Returns (landing path, mfa_done)."""
        self.logout()
        login_page = CozevaLoginPage(self.driver)
        login_page.go_to_login_page(self.site)
        username, password = Config.get_credentials()
        if not username or not password:
            raise AssertionError("CS2_RTVS_User / CS2_RTVS_Password environment variables are not set")
        login_page.enter_credentials_and_login(username, password)
        time.sleep(5)
        mfa_page, mfa_done = CozevaMFAPage(self.driver), False
        if mfa_page.is_mfa_page_opened():
            mfa_page.wait_for_user_mfa_and_navigation(timeout=mfa_timeout)
            mfa_done = True
        reason_page = CozevaReasonForLoginPage(self.driver)
        if reason_page.is_reason_page_opened():
            reason_page.enter_reason_select_customer_and_submit(client_id=client_id)
            reason_page.ajax_preloader_wait()
        if CozevaLoginPage.LOGIN_BASE_URL in self.driver.current_url:
            raise AssertionError(f"Still on the login page after logging in ({self.driver.current_url})")
        self.logged_out = False
        return self.driver.current_url.split("?")[0].replace(self.site, ""), mfa_done

    # ======================= ADD DELEGATE =======================
    def masquerade(self, username, reason, signature):
        """Masquerade as the user from the User List (it must be the only row listed)."""
        self._open_user_action(username, self.MASQUERADE_USER, "Masquerade")
        self._wait_ajax("masquerade page")
        self._fill(self.MASQ_REASON, reason, "Masquerade reason")
        self._fill(self.MASQ_SIGNATURE, signature, "Signature")
        self._click(self.MASQ_GO, "Go", timeout=20)
        self.masqueraded = True  # only once Go was clicked: there is nothing to switch back from before
        self._wait_ajax("masquerade", timeout=180)
        users_page = CozevaUsersPage(self.driver)
        if users_page.is_eula_page_opened():
            users_page.skip_eula()
        self._wait_visible(HeaderNavBar.SWITCH_BACK_TO_CS_BUTTON, "Switch Back (masquerade started)", timeout=60)

    def open_my_team(self):
        self._click(self.USER_MENU, "User menu")
        self._click(self.MY_SETTINGS, "My Settings", timeout=20)
        self._wait_ajax("My Settings", timeout=180)
        self._click(self.MY_TEAM, "My Team")
        self._wait_ajax("My Team", timeout=60)
        # The delegate rows sit in a separate "My Delegates" section that opens collapsed
        if not any(b.is_displayed() for b in self.driver.find_elements(*self.ADD_DELEGATE_BTN)):
            self._click(self.MY_DELEGATES, "My Delegates", timeout=30)
            self._wait_ajax("My Delegates", timeout=60)
        self._wait_visible(self.ADD_DELEGATE_BTN, "Add Delegate button", timeout=30)

    def open_add_delegate(self):
        self._click(self.ADD_DELEGATE_BTN, "Add Delegate")
        self._wait_ajax("Add Delegate")
        self._wait_visible(self.DELEGATE_FORM, "Add Delegate form", timeout=30)

    def search_existing_delegate(self, first=DELEGATE_SEARCH_FIRST, last=DELEGATE_SEARCH_LAST, timeout=30):
        """Type First / Last Name in Invite Existing Delegate and wait for the 'Select Existing Delegate' list or
        'No match found'. Returns the texts of the listed delegates ([] for No match found). Nothing is selected."""
        old = self._visible(self.DELEGATE_MATCHES) + self._visible(self.DELEGATE_NO_MATCH)  # an earlier search
        self._type(self._wait_visible(self.DELEGATE_FNAME, "First Name (Invite Existing Delegate)", timeout=30),
                   first, per_char_delay=self.NU_CHAR_DELAY)
        self._type(self._wait_visible(self.DELEGATE_LNAME, "Last Name (Invite Existing Delegate)", timeout=30),
                   last, per_char_delay=self.NU_CHAR_DELAY)
        self._wait_gone(old, timeout=15)
        try:
            WebDriverWait(self.driver, timeout, poll_frequency=0.5,
                          ignored_exceptions=[StaleElementReferenceException]).until(
                lambda d: self._visible(self.DELEGATE_MATCHES) or self._visible(self.DELEGATE_NO_MATCH))
        except TimeoutException:
            raise AssertionError(f"Neither the Select Existing Delegate list nor 'No match found' appeared "
                                 f"{timeout}s after typing '{first} {last}'")
        time.sleep(1)  # let the list finish filling
        return [" ".join(self._text(label).split()) for label in self._visible(self.DELEGATE_MATCHES)]

    def switch_back(self):
        HeaderNavBar(self.driver).switch_back()
        self.masqueraded = False
