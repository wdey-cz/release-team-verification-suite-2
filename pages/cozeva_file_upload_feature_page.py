import base64
import random
import re
import time
from datetime import datetime
from urllib.parse import urlsplit

from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.wait import WebDriverWait

from core.base_page import BasePage
from core.config import Config


class FileUploadFeaturePage(BasePage):
    """F_12 File Upload verification (customer 5510 - Simulated Customer 1 (Deid))."""

    # Sample files to upload: <project>/assets/<name>, e.g. assets/sample.pdf (added by hand, not committed)
    UPLOAD_SAMPLES_DIR = Config.RTVS_ASSETS_DIR

    # ======================= SUPPORT TICKET =======================
    # Links are stored as paths: the site (www / cert ...) is taken from the page the test is logged into.
    # Support Activity list, filtered to payer 5510 (dt_filter = payer_type_filter=5510): used to create the ticket
    SUPPORT_ACTIVITY_PATH = ("/support_activity?session=YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTE1MDAm"
                             "cGF5ZXJJZD0xNTAwJm9yZ0lkPTE1MDAmdmdwSWQ9MTUwMCZ2cElkPTE1MDA"
                             "&dt_filter=eyJzdXBwb3J0X2RhdGEiOiJKbkJoZVdWeVgzUjVjR1ZmWm1sc2RHVnlQVFUxTVRBPSJ9")
    # Support Activity list, all customers: used to read the ticket ID and to check it is deleted
    SUPPORT_LIST_PATH = ("/support_activity?session=YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTE1MDAmcGF5ZXJJZD0xNTAw"
                         "Jm9yZ0lkPTE1MDAmdmdwSWQ9MTUwMCZ2cElkPTE1MDA=")
    # Support Tools page (Delete Testing Data)
    SUPPORT_TOOLS_PATH = ("/ut?session=YXBwX2lkPXV0JmN1c3RJZD0xNTAwJnBheWVySWQ9MTUwMCZvcmdJZD0xNTAwJnZncElk"
                          "PTE1MDAmdnBJZD0xNTAw")

    TICKET_SUBJECT = "Supprt ticket for file attachment validation - CozevaQA"
    TICKET_CLIENT_ID = "5510"
    TICKET_ASSIGNEE = "Neha Sikder"
    # Attachments are picked at random each run from the sample.* files in assets/ whose extension the
    # upload accepts (the file input's accept list). Files missing from assets/ (e.g. sample.rar) are skipped.
    UPLOAD_EXTENSIONS = ("txt", "doc", "docx", "xls", "xlsx", "pdf", "ppt", "pptx", "pps", "odt", "ods", "odp",
                         "zip", "rar", "tiff", "tif", "csv", "jpg", "jpeg", "gif", "png")
    TICKET_ATTACHMENT_COUNT = 2
    REPLY_ATTACHMENT_COUNT = 2
    # Large files take a while: Submit is enabled only once the upload has finished
    UPLOAD_TIMEOUT = 15 * 60

    # Create-ticket popup. Ids end with a random suffix, so only the stable part is matched.
    ADD_TICKET_BTN = (By.CSS_SELECTOR, "a.new_support_activity_btn")
    # Text fields are matched by name / data-drupal-selector: Drupal adds a random "--xxxx" to the ids
    # when part of the form is reloaded (e.g. after Module Type / Support Type is chosen).
    TICKET_SUBJECT_INPUT = (By.CSS_SELECTOR, "textarea[name='subject'], [data-drupal-selector='edit-subject']")
    TICKET_CLIENT_DD = (By.CSS_SELECTOR, "input[id^='edit-payer-type'][id$='-materialize-dropdown-input']")
    TICKET_MODULE_DD = (By.ID, "select-support-activity-module-materialize-dropdown-input")
    TICKET_SUPPORT_TYPE_DD = (By.CSS_SELECTOR,
                              "input[id^='edit-support-type'][id$='-materialize-dropdown-input']")
    TICKET_URGENCY_DD = (By.CSS_SELECTOR, "input[id^='edit-urgency'][id$='-materialize-dropdown-input']")
    TICKET_COZEVA_ID_INPUT = (By.CSS_SELECTOR, "input[name='problem_cozeva_id'], "
                                               "[data-drupal-selector='edit-problem-cozeva-id']")
    TICKET_STEPS_INPUT = (By.CSS_SELECTOR, "textarea[name='recreate_issue_note'], "
                                           "[data-drupal-selector='recreate-issue-note']")
    TICKET_NA_TEXT = "NA"  # value for Cozeva ID and Steps to recreate the issue
    # Assigned To: Materialize autocomplete; its suggestion list is ul#ac-dropdown-edit-assignee
    TICKET_ASSIGNED_INPUT = (By.CSS_SELECTOR, "input[data-drupal-selector='edit-assignee'], "
                                              "input[id^='edit-assignee']:not([id$='-dropdown-input'])")
    ASSIGNEE_SUGGESTIONS = (By.CSS_SELECTOR, "ul[id^='ac-dropdown-edit-assignee'] > li")
    TICKET_FILE_INPUT = (By.ID, "edit-file-upload")
    TICKET_SUBMIT_BTN = (By.CSS_SELECTOR, "button.support_ticket_phi_submit[id^='edit-submit-down']")
    FORM_ERRORS = (By.CSS_SELECTOR, ".form-item--error-message, .messages--error, .messages.error, "
                                    "input.error, textarea.error")

    # Support Activity list
    TICKET_NO_LINKS = (By.CSS_SELECTOR, "a.ticket_no")  # text "#66117", href = ticket details page
    FILTER_TICKET_NO = (By.CSS_SELECTOR, "input.datatable_filter_elem[name='filterActivityId']")
    FILTER_SUBJECT = (By.CSS_SELECTOR, "input.datatable_filter_elem[name='filterSubject']")
    LIST_FILTER_ICON = (By.XPATH, "//i[contains(@class,'material-icons') and normalize-space()='filter_list']")
    LIST_FILTER_APPLY = (By.CSS_SELECTOR, "a.datatable_apply")

    # Ticket details page (opens in a new tab from the ticket number).
    # Attachment: <a href=".../unified_file_download?thread_id=..&fid=..&session=.." target="_blank">
    #               <img alt="attachment">Doc_CSV.csv</a>  - clicking starts the download
    TICKET_ATTACHMENT_LINKS = (By.CSS_SELECTOR, "a[href*='unified_file_download']")

    # Ticket details page - Reply (ids end in a random --suffix, so match on the stable part)
    REPLY_BTN = (By.CSS_SELECTOR, "button[data-drupal-selector='edit-reply-form']")
    REPLY_SECTION = (By.ID, "message-reply-div")
    REPLY_TEXT = (By.CSS_SELECTOR, "#message-reply-div textarea[name='text']")
    REPLY_FILE_INPUT = (By.CSS_SELECTOR, "#message-reply-div input[type='file'][name='files[file_upload]']")
    REPLY_SEND_BTN = (By.CSS_SELECTOR, "#message-reply-div button[data-drupal-selector='edit-send']")
    REPLY_MESSAGE = "Testing purpose- CozevaQA"
    DOWNLOAD_TIMEOUT = 5 * 60

    # Existing tickets: how many to open while looking for one with an attachment
    EXISTING_TICKET_LIMIT = 50
    LIST_NEXT_PAGE = (By.CSS_SELECTOR, ".paginate_button.next")

    # Support Tools -> Delete Testing Data
    DELETE_TESTING_DATA_ICON = (By.CSS_SELECTOR, "img.tool-icon[alt='Delete Testing Data icon']")
    DELETE_TYPE_DD = (By.ID, "delete_type-materialize-dropdown-input")
    DELETE_TYPE_OPTION = "Support Activity ID"
    DELETE_ID_INPUT = (By.ID, "delete_type_id")
    DELETE_CONFIRM_BTN = (By.XPATH, "//a[@data-index='confirm' and normalize-space()='Delete']")
    # Any second "are you sure" popup after Delete
    DELETE_SECOND_CONFIRM = (By.XPATH,
                             "//div[contains(@class,'modal') and contains(@class,'open')]"
                             "//*[self::a or self::button][normalize-space()='Yes' or normalize-space()='Confirm'"
                             " or normalize-space()='OK' or normalize-space()='Ok']")
    TOAST = (By.CSS_SELECTOR, ".toast, .drupal_message_text")

    # Dropdown options that are placeholders, never picked
    PLACEHOLDER_OPTION = re.compile(r"^\W*(select|choose|any|none|all|--)\b|^\W*$", re.I)

    def __init__(self, driver, lane_id=None):
        super().__init__(driver)
        self.download_dir = Config.RTVS_DOWNLOADS_DIR / (lane_id or "")
        self.ticket_subject = None  # subject of the ticket created in this run
        self.ticket_id = None       # its number, e.g. "66117"
        self.ticket_url = None      # its details page
        self.list_tab = None        # tab with the Support Activity list
        self.ticket_tab = None      # tab the ticket details opened in
        # Site the test is logged into, e.g. https://cert.cozeva.com
        parts = urlsplit(driver.current_url)
        self.site = f"{parts.scheme}://{parts.netloc}"

    def url(self, path):
        return self.site + path

    # ======================= GENERAL HELPERS =======================
    def sample_path(self, file_name):
        path = self.UPLOAD_SAMPLES_DIR / file_name
        if not path.is_file():
            raise FileNotFoundError(f"Sample file missing: {path}")
        return str(path)

    def available_samples(self):
        """Sample file names in assets/ that the upload accepts, e.g. ['sample.csv', 'sample.doc', ...]."""
        return sorted(p.name for p in self.UPLOAD_SAMPLES_DIR.glob("sample.*")
                      if p.is_file() and p.suffix.lstrip(".").lower() in self.UPLOAD_EXTENSIONS)

    def pick_random_samples(self, count, exclude=()):
        """Pick `count` different random sample files, leaving out `exclude` (e.g. files already attached)."""
        pool = [n for n in self.available_samples() if n not in exclude]
        if len(pool) < count:
            raise FileNotFoundError(f"Need {count} sample files in {self.UPLOAD_SAMPLES_DIR} "
                                    f"(excluding {list(exclude)}), found {pool}")
        return random.sample(pool, count)

    @staticmethod
    def unique_name(base):
        return f"{base} {datetime.now():%Y%m%d_%H%M%S}"

    def _visible(self, locator):
        return [e for e in self.driver.find_elements(*locator) if e.is_displayed()]

    def _js_click(self, element):
        self.driver.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].click();", element)

    def upload_files(self, input_locator, file_names, timeout=300):
        """Send the sample files to a file input (shown first if hidden) and wait for the upload."""
        paths = [self.sample_path(n) for n in file_names]
        file_input = self.find_element(input_locator, timeout=20)
        self.driver.execute_script(
            "var e=arguments[0]; e.removeAttribute('hidden'); e.style.display='block';"
            "e.style.visibility='visible'; e.style.opacity=1; e.style.height='auto'; e.style.width='auto';",
            file_input)
        file_input.send_keys("\n".join(paths))
        self._wait_form_ajax("file upload", timeout=timeout)

    def _files_listed(self, file_names, timeout=120):
        """File names shown on the page after the upload (empty list if none shows)."""
        def shown():
            return [n for n in file_names
                    if any(e.is_displayed() for e in self.driver.find_elements(
                        By.XPATH, f"//*[contains(normalize-space(text()), '{n}')]"))]
        end = time.time() + timeout
        found = shown()
        while len(found) < len(file_names) and time.time() < end:
            time.sleep(1)
            found = shown()
        return found

    def _pick_dropdown(self, locator, choose: "str | list" = "random", label=""):
        """Pick an option of a Materialize dropdown and return its text.

        choose: "random", "first", or a list of values/texts to match
        (the hidden <select> option value is tried first, then the visible text).
        Disabled options and placeholders ("Select...", "Any", "None") are never picked.
        """
        trigger = self._visible_field(locator, f"{label} dropdown")
        self.scroll_to_view(trigger)
        ul_id = trigger.get_attribute("data-target")
        items_xpath = f"//ul[@id='{ul_id}']/li"

        self._js_click(trigger)
        try:
            WebDriverWait(self.driver, 10).until(
                lambda d: any(li.is_displayed() for li in d.find_elements(By.XPATH, items_xpath)))
        except Exception:
            trigger.click()  # some dropdowns open only on a real click
        items = self.driver.find_elements(By.XPATH, items_xpath)

        def text_of(li):
            return (li.get_attribute("textContent") or "").strip()

        valid = [li for li in items
                 if "disabled" not in (li.get_attribute("class") or "")
                 and "optgroup" not in (li.get_attribute("class") or "")
                 and not self.PLACEHOLDER_OPTION.search(text_of(li))]
        if not valid:
            raise AssertionError(f"{label} dropdown has no option to select "
                                 f"(found: {[text_of(li) for li in items]})")

        if choose == "random":
            chosen = random.choice(valid)
        elif choose == "first":
            chosen = valid[0]
        else:
            wanted = [str(w).lower() for w in choose if w]
            chosen = None
            # 1) by the hidden <select>'s option value (Materialize keeps the same order)
            try:
                options = trigger.find_elements(By.XPATH, "./following-sibling::select//option")
                for i, opt in enumerate(options):
                    if (opt.get_attribute("value") or "").lower() in wanted and i < len(items):
                        chosen = items[i]
                        break
            except Exception:
                pass
            # 2) by the visible text
            if chosen is None:
                chosen = next((li for li in valid if any(w in text_of(li).lower() for w in wanted)), None)
            if chosen is None:
                raise AssertionError(f"{label} dropdown has no option matching {list(choose)} "
                                     f"(found: {[text_of(li) for li in valid]})")

        text = text_of(chosen)
        target = chosen.find_elements(By.TAG_NAME, "span") or [chosen]
        self._js_click(target[0])
        self._wait_form_ajax(f"{label} selected")
        return text

    # ======================= SUPPORT TICKET - CREATE =======================
    def open_support_activity(self):
        self.navigate_to_url(self.url(self.SUPPORT_ACTIVITY_PATH))
        self.find_element(self.ADD_TICKET_BTN, timeout=60)

    def open_new_ticket_popup(self):
        self.click_element(self.ADD_TICKET_BTN, desc="Add support ticket")
        self.ajax_preloader_wait("new ticket popup", appear_timeout=3)
        return self.is_element_visible(self.TICKET_SUBJECT_INPUT, timeout=30)

    def fill_ticket_form(self, client_name=None):
        """Fill the required ticket fields; returns {field: value used}."""
        picked = {}
        self.ticket_subject = self.unique_name(self.TICKET_SUBJECT)
        fields = [
            ("Subject", lambda: self._fill_text(self.TICKET_SUBJECT_INPUT, self.ticket_subject, "Subject")),
            ("Client", lambda: self._pick_dropdown(self.TICKET_CLIENT_DD, [self.TICKET_CLIENT_ID, client_name],
                                                   "Client")),
            ("Module Type", lambda: self._pick_dropdown(self.TICKET_MODULE_DD, "random", "Module Type")),
            ("Support Type", lambda: self._pick_dropdown(self.TICKET_SUPPORT_TYPE_DD, "random", "Support Type")),
            ("Cozeva ID", lambda: self._fill_text(self.TICKET_COZEVA_ID_INPUT, self.TICKET_NA_TEXT, "Cozeva ID")),
            ("Steps to recreate", lambda: self._fill_text(self.TICKET_STEPS_INPUT, self.TICKET_NA_TEXT,
                                                          "Steps to recreate the issue")),
            ("Assigned To", lambda: self._fill_assigned_to(self.TICKET_ASSIGNEE)),
            ("Urgency", lambda: self._pick_dropdown(self.TICKET_URGENCY_DD, "first", "Urgency")),
        ]
        for name, fill in fields:
            try:
                picked[name] = fill()
            except Exception as e:
                # Name the field that failed (a bare TimeoutException has no message)
                done = "; ".join(f"{k}: {v}" for k, v in picked.items()) or "none"
                detail = getattr(e, "msg", None) or str(e).split("Stacktrace")[0].strip() or "no message"
                raise AssertionError(f"Field '{name}' failed - {type(e).__name__}: {detail}. "
                                     f"Filled before it: {done}") from e
        return picked

    def _wait_form_ajax(self, desc, timeout=60):
        """Wait for the loading spinner only (not for Drupal messages, which can stay on the form)."""
        try:
            WebDriverWait(self.driver, 2).until(lambda d: self._visible(self.PRELOADER))
        except Exception:
            pass
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: not self._visible(self.PRELOADER))
        except Exception:
            raise AssertionError(f"Page still loading after {timeout}s ({desc})")

    def _click_and_type(self, field, text, per_char_delay=0.0):
        """Click into the field first (real mouse click), clear it, then type the text."""
        self.scroll_to_view(field)
        try:
            WebDriverWait(self.driver, 15).until(lambda d: field.is_displayed() and field.is_enabled())
        except Exception:
            raise AssertionError(f"field is not editable after 15s (displayed={field.is_displayed()}, "
                                 f"enabled={field.is_enabled()})")
        try:
            ActionChains(self.driver).move_to_element(field).pause(0.2).click().perform()
        except Exception:
            self._js_click(field)
        time.sleep(0.3)
        field.send_keys(Keys.CONTROL, "a")
        field.send_keys(Keys.DELETE)
        if per_char_delay:
            for ch in text:
                field.send_keys(ch)
                time.sleep(per_char_delay)
        else:
            field.send_keys(text)

    def _visible_field(self, locator, label, timeout=20):
        """The visible element for a locator (the form can hold hidden copies of a field)."""
        self._wait_form_ajax(f"before {label}")
        try:
            return WebDriverWait(self.driver, timeout).until(lambda d: (self._visible(locator) or [None])[0])
        except Exception:
            found = self.driver.find_elements(*locator)
            raise AssertionError(f"{label} field not visible after {timeout}s "
                                 f"({len(found)} matching element(s) on the page, none visible)")

    def _fill_text(self, locator, text, label):
        """Click the field, then type; falls back to setting it by JS. Fails if the value did not stick."""
        field = self._visible_field(locator, label)
        try:
            self._click_and_type(field, text)
        except Exception as e:
            print(f"[FileUpload] Typing in {label} failed ({e}); setting it by JS")
        if (field.get_attribute("value") or "").strip() != text:
            self.driver.execute_script(
                "var e=arguments[0]; e.value=arguments[1];"
                "['input','change','keyup','blur'].forEach(function(t){ e.dispatchEvent(new Event(t, {bubbles:true})); });",
                field, text)
        value = (field.get_attribute("value") or "").strip()
        if value != text:
            raise AssertionError(f"{label} field could not be filled (value is '{value}')")
        return value

    def _fill_assigned_to(self, name):
        """Type the name, then select the first suggestion; fails if no suggestion gets selected."""
        field = self._visible_field(self.TICKET_ASSIGNED_INPUT, "Assigned To")
        # Click into the field first, then type slowly so the autocomplete reacts to each key
        self._click_and_type(field, name, per_char_delay=0.1)
        try:
            suggestions = WebDriverWait(self.driver, 20).until(lambda d: self._visible(self.ASSIGNEE_SUGGESTIONS) or False)
        except Exception:
            raise AssertionError(f"no suggestion list appeared 20s after typing '{name}' "
                                 f"(field shows '{field.get_attribute('value')}')")
        # e.g. "neha sikder | Cozeva Support | nsikder.cs"
        text = " ".join((suggestions[0].get_attribute("textContent") or "").split())

        def selected():
            # The suggestion list closes once an option is taken
            return not self._visible(self.ASSIGNEE_SUGGESTIONS)

        def mouse_click():
            target = suggestions[0].find_elements(By.TAG_NAME, "div") or [suggestions[0]]
            ActionChains(self.driver).move_to_element(target[0]).pause(0.3).click().perform()

        def keyboard():
            field.send_keys(Keys.ARROW_DOWN)
            time.sleep(0.3)
            field.send_keys(Keys.ENTER)

        def js_events():
            self.driver.execute_script(
                "var li=arguments[0], t=li.querySelector('div')||li;"
                "['mouseover','mousedown','mouseup','click'].forEach(function(ev){"
                "  t.dispatchEvent(new MouseEvent(ev, {bubbles:true, cancelable:true, view:window})); });",
                suggestions[0])

        for attempt in (mouse_click, keyboard, js_events):
            try:
                if not self._visible(self.ASSIGNEE_SUGGESTIONS):
                    break
                attempt()
            except Exception:
                pass
            time.sleep(1)
            if selected():
                break
        if not selected():
            raise AssertionError(f"Assigned To: suggestions shown ({text}, ...) but none could be selected")
        return f"{text} (field shows '{field.get_attribute('value')}')"

    def _enabled_submit(self, locator=None):
        """The visible Submit (or Send) button if it is enabled, else None (it stays disabled while files upload)."""
        for btn in self._visible(locator or self.TICKET_SUBMIT_BTN):
            disabled = (not btn.is_enabled()
                        or btn.get_attribute("disabled") is not None
                        or "disabled" in (btn.get_attribute("class") or "").split()
                        or (btn.get_attribute("aria-disabled") or "").lower() == "true")
            if not disabled:
                return btn
        return None

    def wait_for_upload_complete(self, timeout=UPLOAD_TIMEOUT, locator=None, label="Submit"):
        """Wait until the upload finishes, i.e. the Submit/Send button becomes enabled. Returns seconds waited."""
        start = time.time()
        last_note = start
        while time.time() - start < timeout:
            if self._enabled_submit(locator):
                return time.time() - start
            if time.time() - last_note >= 30:
                print(f"[FileUpload] Still uploading... {time.time() - start:.0f}s ({label} not enabled yet)")
                last_note = time.time()
            time.sleep(2)
        raise AssertionError(f"{label} button still disabled {timeout}s after attaching the files "
                             f"(upload did not finish)")

    def attach_ticket_files(self, file_names):
        """Upload the files to the ticket form and wait until the upload is done.

        Returns (names shown on the form, number of files in the input, seconds the upload took).
        """
        started = time.time()
        self.upload_files(self.TICKET_FILE_INPUT, file_names, timeout=self.UPLOAD_TIMEOUT)
        # Give the upload a moment to start (Submit turns disabled), so an early check doesn't pass too soon
        try:
            WebDriverWait(self.driver, 10).until(lambda d: self._enabled_submit() is None)
        except Exception:
            pass  # never disabled: the upload was quick or already done
        self.wait_for_upload_complete(max(1, int(self.UPLOAD_TIMEOUT - (time.time() - started))))
        upload_seconds = time.time() - started
        shown = self._files_listed(file_names, timeout=10)
        try:
            in_input = self.driver.execute_script(
                "var e=document.getElementById('edit-file-upload'); return e && e.files ? e.files.length : 0;")
        except Exception:
            in_input = 0
        return shown, in_input, upload_seconds

    def submit_ticket(self, timeout=180):
        """Click Submit once it is enabled; returns (popup closed, message shown)."""
        self.wait_for_upload_complete()
        submit = self._enabled_submit()
        self.scroll_to_view(submit)
        self.click_element(submit, desc="Submit ticket")

        message, end = "", time.time() + timeout
        while time.time() < end:
            msgs = [e.text.strip() for e in self._visible(self.DRUPAL_MSG) if e.text.strip()]
            if msgs:
                message = " | ".join(msgs)
            errors = [e.text.strip() or e.get_attribute("name") for e in self._visible(self.FORM_ERRORS)]
            if errors:
                return False, f"Form errors: {errors}"
            if not self._visible(self.TICKET_SUBJECT_INPUT):
                return True, message
            time.sleep(1)
        return False, f"Popup still open after {timeout}s. {message}".strip()

    # ======================= SUPPORT TICKET - LIST (ticket ID) =======================
    def open_support_list(self):
        self.navigate_to_url(self.url(self.SUPPORT_LIST_PATH))
        self.find_element(self.ADD_TICKET_BTN, timeout=60)

    def _apply_list_filter(self, field_locator, value):
        """Type a value in a list filter field (Ticket No / Subject) and press Enter to apply it.

        Returns True if the field held the value when Enter was pressed (the filter was applied).
        """
        if not self._visible(field_locator):
            icons = self._visible(self.LIST_FILTER_ICON)
            if icons:
                self._js_click(icons[0])
            WebDriverWait(self.driver, 15).until(lambda d: self._visible(field_locator) or False)
        field = self._visible(field_locator)[0]
        field.clear()
        field.send_keys(value)
        typed = (field.get_attribute("value") or "").strip() == str(value)
        field.send_keys(Keys.ENTER)
        self._wait_form_ajax(f"filter {value}", timeout=120)
        time.sleep(1)
        return typed

    def _ticket_link_for_subject(self, subject):
        row_link = (By.XPATH, f"//tr[.//div[contains(@class,'truncate') and normalize-space(@data-tooltip)='{subject}']"
                              f" or .//td[normalize-space(.)='{subject}']]//a[contains(@class,'ticket_no')]")
        links = self.driver.find_elements(*row_link)
        return links[0] if links else None

    def _ticket_link_for_id(self, ticket_id):
        links = [a for a in self.driver.find_elements(*self.TICKET_NO_LINKS)
                 if (a.get_attribute("textContent") or "").strip().lstrip("#") == str(ticket_id)]
        return links[0] if links else None

    def read_ticket_id(self, subject=None):
        """Find the ticket by its subject in the Support Activity list and save its number and link.

        Looks on the first page, then filters the list by Subject. Returns the number ("66117") or None.
        """
        subject = subject or self.ticket_subject
        self.open_support_list()
        link = self._ticket_link_for_subject(subject)
        if link is None:
            self._apply_list_filter(self.FILTER_SUBJECT, subject)
            link = self._ticket_link_for_subject(subject)
        if link is None:
            return None
        self.ticket_id = (link.get_attribute("textContent") or "").strip().lstrip("#")
        self.ticket_url = link.get_attribute("href")
        return self.ticket_id

    def ticket_in_list(self, ticket_id):
        """Open the list, filter by Ticket No, and tell whether that ticket is shown."""
        self.open_support_list()
        applied = self._apply_list_filter(self.FILTER_TICKET_NO, str(ticket_id))
        return self._ticket_link_for_id(ticket_id) is not None, applied

    # ======================= SUPPORT TICKET - DELETE TESTING DATA =======================
    def open_delete_testing_data(self):
        """Open Support Tools and the Delete Testing Data popup; returns True if its dropdown shows."""
        self.navigate_to_url(self.url(self.SUPPORT_TOOLS_PATH))
        handles = set(self.driver.window_handles)
        self.click_element(self.DELETE_TESTING_DATA_ICON, timeout=60, desc="Delete Testing Data")
        time.sleep(1)
        new = [h for h in self.driver.window_handles if h not in handles]
        if new:  # opened in a new tab
            self.driver.switch_to.window(new[0])
        self.ajax_preloader_wait("Delete Testing Data", appear_timeout=3)
        return self.is_element_present(self.DELETE_TYPE_DD, timeout=30)

    def delete_support_ticket(self, ticket_id, timeout=300):
        """Delete Testing Data: type Support Activity ID, enter the ID, Delete. Returns (option picked, message)."""
        option = self._pick_dropdown(self.DELETE_TYPE_DD, [self.DELETE_TYPE_OPTION], "Delete type")
        self.enter_text(self.DELETE_ID_INPUT, str(ticket_id), timeout=20)
        self.click_element(self.DELETE_CONFIRM_BTN, timeout=20, desc="Delete")
        time.sleep(1)
        second = self._visible(self.DELETE_SECOND_CONFIRM)
        if second:
            self._js_click(second[0])

        # Wait for the page to finish, keeping any message shown on the way
        message, end = "", time.time() + timeout
        while time.time() < end:
            texts = [e.text.strip() for e in self._visible(self.TOAST) if e.text.strip()]
            if texts:
                message = " | ".join(texts)
            if not self._visible(self.PRELOADER):
                break
            time.sleep(1)
        self.ajax_preloader_wait("delete testing data", appear_timeout=2, disappear_timeout=timeout)
        return option, message

    # ======================= SUPPORT TICKET - DETAILS (attachments) =======================
    def open_ticket_in_new_tab(self, ticket_id=None):
        """From the list, click the ticket number; it opens the ticket in a new tab. Switches to it.

        Returns the new tab's handle, or None if no tab opened.
        """
        ticket_id = ticket_id or self.ticket_id
        self.open_support_list()
        link = self._ticket_link_for_id(ticket_id)
        if link is None:
            self._apply_list_filter(self.FILTER_TICKET_NO, str(ticket_id))
            link = self._ticket_link_for_id(ticket_id)
        if link is None:
            raise AssertionError(f"Ticket #{ticket_id} not found in the Support Activity list")
        self.list_tab = self.driver.current_window_handle
        before = set(self.driver.window_handles)
        self._js_click(link)
        try:
            WebDriverWait(self.driver, 30).until(lambda d: len(set(d.window_handles) - before) > 0)
        except Exception:
            return None
        handle = (set(self.driver.window_handles) - before).pop()
        self.driver.switch_to.window(handle)
        self.ticket_tab = handle
        self._wait_form_ajax("ticket details", timeout=120)
        return handle

    def ticket_attachment_links(self, file_names):
        """Map each attached file name to the visible link of it on the ticket page.

        A unified_file_download link matches when its text is the file name
        (also accepts a renamed duplicate such as sample_0.pdf).
        """
        WebDriverWait(self.driver, 30).until(lambda d: self._visible(self.TICKET_ATTACHMENT_LINKS) or False)
        links = self._visible(self.TICKET_ATTACHMENT_LINKS)
        found = {}
        for name in file_names:
            stem, ext = name.rsplit(".", 1)
            pattern = re.compile(rf"^{re.escape(stem)}(_\d+)?\.{re.escape(ext)}$", re.I)
            for a in links:
                if a in found.values():
                    continue
                text = " ".join((a.get_attribute("textContent") or "").split())
                if pattern.match(text):
                    found[name] = a
                    break
        return found

    def _new_download(self, before, ext, timeout):
        """Wait for a finished new file with this extension in the lane download folder."""
        end = time.time() + timeout
        while time.time() < end:
            new = [p for p in self.download_dir.glob(f"*.{ext}") if p not in before]
            busy = list(self.download_dir.glob("*.crdownload")) + list(self.download_dir.glob("*.tmp"))
            if new and not busy:
                newest = max(new, key=lambda p: p.stat().st_mtime)
                if newest.stat().st_size > 0:
                    return newest
            time.sleep(1)
        return None

    def _fetch_in_browser(self, href, save_as):
        """Fallback when clicking opens the file in a viewer instead of downloading:
        fetch it with the browser's session and save it to the download folder."""
        data = self.driver.execute_async_script(
            "var done = arguments[arguments.length-1];"
            "fetch(arguments[0], {credentials: 'include'}).then(r => {"
            "  if (!r.ok) { done('ERR ' + r.status); return; }"
            "  return r.blob().then(b => { var fr = new FileReader();"
            "    fr.onload = () => done(fr.result.split(',')[1] || ''); fr.readAsDataURL(b); });"
            "}).catch(e => done('ERR ' + e));", href)
        if not data or data.startswith("ERR"):
            raise AssertionError(f"Could not fetch {href}: {data}")
        save_as.write_bytes(base64.b64decode(data))
        return save_as

    # Files the site opens in a new browser tab instead of downloading
    OPENS_IN_TAB = {"pdf"}

    def _download_in_progress(self, before):
        return any(p not in before for p in self.download_dir.glob("*.crdownload")) or \
            any(p not in before for p in self.download_dir.glob("*.tmp"))

    def _open_in_tab(self, before_tabs, timeout=30):
        """Wait for the tab a viewer link opens and for its page to load. Returns (handle, url) or (None, None)."""
        try:
            WebDriverWait(self.driver, timeout).until(lambda d: set(d.window_handles) - before_tabs)
        except Exception:
            return None, None
        handle = (set(self.driver.window_handles) - before_tabs).pop()
        self.driver.switch_to.window(handle)
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.current_url not in ("", "about:blank")
                and d.execute_script("return document.readyState") == "complete")
        except Exception:
            pass
        return handle, self.driver.current_url

    def download_attachment(self, link, file_name):
        """Click an attachment link and get the file. Returns (path, how).

        - Most files: the click starts a download into the lane download folder.
        - PDF: the click opens the file in a new tab. The tab is checked (it opened and is not an
          error page), then the file is fetched with the browser session and saved for the compare.
        Any tab the click opens is closed and the ticket tab is selected again.
        """
        self.download_dir.mkdir(parents=True, exist_ok=True)
        ext = file_name.rsplit(".", 1)[1].lower()
        href = link.get_attribute("href")
        save_as = self.download_dir / f"ticket_{self.ticket_id}_{file_name}"
        before_files = set(self.download_dir.iterdir())
        before_tabs = set(self.driver.window_handles)
        self._js_click(link)
        try:
            if ext in self.OPENS_IN_TAB:
                handle, opened_url = self._open_in_tab(before_tabs)
                if handle is None:
                    raise AssertionError(f"{file_name}: clicking the attachment did not open a new tab")
                title = (self.driver.title or "").strip()
                if re.search(r"\b(40\d|50\d|not found|access denied|error)\b", title, re.I):
                    raise AssertionError(f"{file_name}: the new tab shows an error page ('{title}')")
                self.driver.switch_to.window(self.ticket_tab)
                return self._fetch_in_browser(href, save_as), f"opened in a new tab ({opened_url})"

            downloaded = self._new_download(before_files, ext, timeout=30)
            if downloaded is None and self._download_in_progress(before_files):
                downloaded = self._new_download(before_files, ext, timeout=self.DOWNLOAD_TIMEOUT - 30)
            if downloaded is not None:
                return downloaded, "downloaded on click"
            # No download started: get it with the browser session so the file can still be checked
            self.driver.switch_to.window(self.ticket_tab)
            return self._fetch_in_browser(href, save_as), "no download started on click; fetched from the link"
        finally:
            for handle in set(self.driver.window_handles) - before_tabs:
                self.driver.switch_to.window(handle)
                self.driver.close()
            self.driver.switch_to.window(self.ticket_tab)

    def same_as_sample(self, downloaded, file_name):
        """Compare a downloaded file with the sample that was uploaded. Returns (same, detail)."""
        original = self.UPLOAD_SAMPLES_DIR / file_name
        got, want = downloaded.stat().st_size, original.stat().st_size
        if got != want:
            return False, f"size {got} bytes, uploaded {want} bytes"
        if downloaded.read_bytes() != original.read_bytes():
            return False, "same size but the content differs from the uploaded file"
        return True, f"{got} bytes, identical to the uploaded file"

    # ======================= SUPPORT TICKET - REPLY (on the open ticket tab) =======================

    def open_reply(self):
        """Click Reply; the reply section opens at the bottom. Returns True when its Message field shows."""
        btn = self.find_element(self.REPLY_BTN, timeout=30)
        self._js_click(btn)
        self._wait_form_ajax("Reply", timeout=120)
        try:
            WebDriverWait(self.driver, 30).until(lambda d: self._visible(self.REPLY_TEXT) or False)
        except Exception:
            return False
        self.scroll_to_view(self._visible(self.REPLY_TEXT)[0])
        return True

    def fill_reply_text(self, text=REPLY_MESSAGE):
        return self._fill_text(self.REPLY_TEXT, text, "Reply message")

    def attach_reply_files(self, file_names):
        """Upload the files in the reply section and wait until Send is enabled. Returns (shown, seconds)."""
        started = time.time()
        self.upload_files(self.REPLY_FILE_INPUT, file_names, timeout=self.UPLOAD_TIMEOUT)
        try:
            WebDriverWait(self.driver, 10).until(lambda d: self._enabled_submit(self.REPLY_SEND_BTN) is None)
        except Exception:
            pass  # never disabled: the upload was quick or already done
        self.wait_for_upload_complete(max(1, int(self.UPLOAD_TIMEOUT - (time.time() - started))),
                                      locator=self.REPLY_SEND_BTN, label="Send")
        return self._files_listed(file_names, timeout=10), time.time() - started

    def _reply_text_posted(self, text):
        xpath = f"//*[not(self::textarea)][contains(normalize-space(text()), '{text}')]"
        return any(e.is_displayed() for e in self.driver.find_elements(By.XPATH, xpath))

    def send_reply(self, file_names, text=REPLY_MESSAGE, timeout=180):
        """Click Send, then wait until the reply text and its attachment links show on the ticket.

        Returns (posted, attachment links found {name: link}, detail).
        """
        self.wait_for_upload_complete(locator=self.REPLY_SEND_BTN, label="Send")
        send = self._enabled_submit(self.REPLY_SEND_BTN)
        self.scroll_to_view(send)
        self.click_element(send, desc="Send reply")
        self._wait_form_ajax("Send reply", timeout=timeout)
        end = time.time() + timeout
        links, posted = {}, False
        while time.time() < end:
            errors = [e.text.strip() for e in self._visible(self.FORM_ERRORS) if e.text.strip()]
            if errors:
                return False, {}, f"Form errors: {errors}"
            posted = self._reply_text_posted(text)
            links = self.ticket_attachment_links(file_names)
            if posted and len(links) == len(file_names):
                break
            time.sleep(2)
        missing = [n for n in file_names if n not in links]
        detail = (f"reply text {'shown' if posted else 'NOT shown'}; "
                  f"attachments shown: {list(links)}" + (f"; missing: {missing}" if missing else ""))
        return posted, links, detail

    # ======================= SUPPORT TICKET - EXISTING TICKETS (attachments) =======================
    def _listed_ticket_ids(self):
        """Ticket numbers on the current list page, top to bottom."""
        return self.driver.execute_script(
            "return Array.from(document.querySelectorAll(arguments[0]))"
            ".map(a => a.textContent.trim().replace(/^#/, '')).filter(Boolean);", self.TICKET_NO_LINKS[1])

    def open_existing_tickets(self):
        """Open the Support Activity list of customer 5510; returns the ticket numbers on its first page."""
        self.open_support_activity()
        self.list_tab = self.driver.current_window_handle
        try:
            return WebDriverWait(self.driver, 30).until(lambda d: self._listed_ticket_ids() or False)
        except Exception:
            return []

    def _next_list_page(self):
        """Go to the next page of the ticket list; False if this is the last page."""
        buttons = [b for b in self._visible(self.LIST_NEXT_PAGE)
                   if "disabled" not in (b.get_attribute("class") or "").split()]
        if not buttons:
            return False
        before = self._listed_ticket_ids()
        target = buttons[0].find_elements(By.TAG_NAME, "a") or [buttons[0]]
        self._js_click(target[0])
        self._wait_form_ajax("next page of tickets", timeout=120)
        try:
            WebDriverWait(self.driver, 60).until(lambda d: self._listed_ticket_ids() not in ([], before))
        except Exception:
            raise AssertionError("Next page clicked but the ticket list did not change after 60s")
        return True

    def _open_listed_ticket(self, ticket_id):
        """Click a ticket number on the current list page and switch to the new tab it opens."""
        link = self._ticket_link_for_id(ticket_id)
        if link is None:
            raise AssertionError(f"Ticket #{ticket_id} is no longer on the list page")
        before = set(self.driver.window_handles)
        self._js_click(link)
        handle, _ = self._open_in_tab(before, timeout=60)
        if handle is None:
            raise AssertionError(f"Clicking ticket #{ticket_id} did not open a new tab")
        self.ticket_tab = handle
        self._wait_form_ajax(f"ticket #{ticket_id}", timeout=120)

    def _first_attachment(self, timeout=5):
        """First attachment link of the open ticket, or None."""
        try:
            return WebDriverWait(self.driver, timeout).until(
                lambda d: (self._visible(self.TICKET_ATTACHMENT_LINKS) or [None])[0])
        except Exception:
            return None

    def find_existing_attachment(self, limit=EXISTING_TICKET_LIMIT):
        """Open the listed tickets one by one until one has an attachment; that ticket's tab stays open.

        Returns (ticket number, attachment link, number of tickets opened); the first two are None if none has one.
        """
        opened = []
        while True:
            for ticket_id in self._listed_ticket_ids():
                if len(opened) >= limit:
                    return None, None, len(opened)
                if ticket_id in opened:
                    continue
                opened.append(ticket_id)
                self._open_listed_ticket(ticket_id)
                link = self._first_attachment()
                if link is not None:
                    return ticket_id, link, len(opened)
                print(f"[FileUpload] Ticket #{ticket_id}: no attachment ({len(opened)} checked)")
                self.close_ticket_tab()
            if len(opened) >= limit or not self._next_list_page():
                return None, None, len(opened)

    def _file_tab_problem(self):
        """Why the current tab is not showing a file, or None. A site error page is HTML; a file usually is not."""
        if self.driver.execute_script("return document.contentType") != "text/html":
            return None
        shown = self.driver.execute_script(
            "return document.title + ' ' + (document.body ? document.body.innerText.slice(0, 300) : '')")
        if re.search(r"\b(403|404|50[0234]|not found|access denied|unexpected error)\b", shown, re.I):
            return f"the new tab shows an error page ('{' '.join(shown.split())[:120]}')"
        return None

    def open_existing_attachment(self, link, start_timeout=30):
        """Click an attachment and check it opens in a new tab or downloads. Returns (passed, detail).

        A PDF must open in a new tab; any other type may download or open in a tab.
        The downloaded file is deleted and any tab the click opened is closed.
        """
        name = " ".join((link.get_attribute("textContent") or "").split()) or "attachment"
        must_open = name.rsplit(".", 1)[-1].lower() in self.OPENS_IN_TAB
        self.download_dir.mkdir(parents=True, exist_ok=True)
        before_files = set(self.download_dir.iterdir())
        before_tabs = set(self.driver.window_handles)
        downloaded, tab_since = None, None
        self._js_click(link)
        started = time.time()
        try:
            while True:
                busy = self._download_in_progress(before_files)
                done = [p for p in self.download_dir.iterdir() if p not in before_files
                        and p.suffix.lower() not in (".crdownload", ".tmp")]
                if done and not busy:
                    downloaded = max(done, key=lambda p: p.stat().st_mtime)
                    size = downloaded.stat().st_size
                    if must_open:
                        return False, f"{name} downloaded instead of opening in a new tab"
                    return size > 0, f"{name} downloaded ({size} bytes)"

                new_tabs = set(self.driver.window_handles) - before_tabs
                if not new_tabs or busy:
                    tab_since = None
                else:
                    # A download can flash a tab open, so the tab has to stay open with a page in it
                    tab_since = tab_since or time.time()
                    if time.time() - tab_since >= 5:
                        try:
                            handle, url = self._open_in_tab(before_tabs, timeout=10)
                            if handle and url not in ("", "about:blank"):
                                problem = self._file_tab_problem()
                                if problem:
                                    return False, f"{name}: {problem}"
                                return True, f"{name} opened in a new tab"
                        except Exception as e:
                            print(f"[FileUpload] New tab not readable yet: {type(e).__name__}")
                        self.driver.switch_to.window(self.ticket_tab)

                waited = time.time() - started
                if waited > (self.DOWNLOAD_TIMEOUT if busy else start_timeout):
                    return False, f"{name}: clicked, but it neither opened in a new tab nor downloaded in {waited:.0f}s"
                time.sleep(1)
        finally:
            for handle in set(self.driver.window_handles) - before_tabs:
                self.driver.switch_to.window(handle)
                self.driver.close()
            self.driver.switch_to.window(self.ticket_tab)
            if downloaded is not None:
                try:
                    downloaded.unlink(missing_ok=True)
                except OSError as e:
                    print(f"[FileUpload] Could not delete {downloaded}: {e}")

    def close_ticket_tab(self):
        """Close the ticket tab and go back to the list tab."""
        tab = getattr(self, "ticket_tab", None)
        if tab and tab in self.driver.window_handles:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.ticket_tab = None
        back = getattr(self, "list_tab", None)
        self.driver.switch_to.window(back if back in self.driver.window_handles else self.driver.window_handles[0])

    def close_extra_tabs(self):
        while len(self.driver.window_handles) > 1:
            self.driver.switch_to.window(self.driver.window_handles[-1])
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])
