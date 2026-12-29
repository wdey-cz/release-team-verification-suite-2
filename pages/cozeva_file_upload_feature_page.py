import base64
import random
import re
import shutil
import tempfile
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from selenium.common import NoAlertPresentException, StaleElementReferenceException, TimeoutException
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

    # ======================= CASE MANAGEMENT =======================
    # Case Management list of customer 5510 (dt_filter = filter_status=55, any creator / assignee)
    CASE_LIST_PATH = ("/case_management?category_id=4&form_type_id=2"
                      "&session=YXBwX2lkPWNhc2VfbWFuYWdlbWVudCZjdXN0SWQ9NTUxMCZvcmdJZD01NTEwJnBVaWQ9MTUxNDE5"
                      "JnZncElkPTU1MTAmdnBJZD01NTEw"
                      "&dt_filter=eyItMSI6IkptWnBiSFJsY2w5emRHRjBkWE05TlRVbVkzSmxZWFJsWkY5aWVUMXVkV3hzSm1GemMybG5i"
                      "bVZrWDNSdlBXNTFiR3c9In0=")
    # Only types the site can preview: the preview has to be visible
    PREVIEW_EXTENSIONS = ("pdf", "jpg", "jpeg", "png")

    # Case list -> patient dashboard -> task list
    PATIENT_LINKS = (By.CSS_SELECTOR, "a.pat_name")
    CASE_MANAGEMENT_MENU = (By.CSS_SELECTOR, "div.header_case_management")
    TASKS_TAB = (By.CSS_SELECTOR, "a.patient_specific_task_list_link")
    TASK_LINKS = (By.CSS_SELECTOR, "#patient_specific_task_list tbody a[form_id]")
    TASK_TABLE_READY = (By.CSS_SELECTOR, "#patient_specific_task_list tbody a[form_id], "
                                         "#patient_specific_task_list td.dataTables_empty")
    # Open task rows; Status is the 4th column
    OPEN_TASK_LINKS = (By.XPATH, "//*[@id='patient_specific_task_list']//tbody/tr["
                                 "translate(normalize-space(td[4]),'OPEN','open')='open']//a[@form_id]")

    # Task page
    EDIT_ICON = (By.XPATH, "//i[contains(@class,'material-icons') and contains(@class,'large') "
                           "and normalize-space()='edit']")
    UNLOCKED_ICON = (By.XPATH, "//i[contains(@class,'material-icons') and normalize-space()='lock_open']")
    EDIT_OR_UNLOCKED_ICON = (By.XPATH, f"{EDIT_ICON[1]} | {UNLOCKED_ICON[1]}")
    EDIT_CONFIRM_YES = (By.CSS_SELECTOR, "a.enc_submit_btn[data-index='confirm']")
    MORE_ICON = (By.XPATH, "//i[contains(@class,'material-icons') and normalize-space()='more_vert']")
    ADD_ATTACHMENT_LINK = (By.CSS_SELECTOR, "a.generic_more_link[data-modal-title='Add Attachment']")

    # Add Attachment window. Everything is looked up in the window that holds Save: the task page behind it
    # can have the same form (the file input's id ends with "--2").
    ATTACH_SAVE_BTN = (By.CSS_SELECTOR, "button.attach_save")
    ATTACH_WINDOW = "//button[contains(@class,'attach_save')]/ancestor::div[contains(@class,'wpc_modal')][1]"
    ATTACH_FILE_INPUT = (By.XPATH, f"{ATTACH_WINDOW}//input[@type='file' and contains(@class,'file_upload_attachment')]")
    ATTACHED_FIDS = (By.XPATH, f"{ATTACH_WINDOW}//input[contains(@class,'attached-fids')]")  # set once uploaded
    # Confirmation after the trash icon, if there is one
    DELETE_CONFIRM_YES = (By.XPATH, f"//a[contains(@class,'enc_submit_btn') and @data-index='confirm']"
                                    f" | {DELETE_SECOND_CONFIRM[1]}")

    # Attached files: paper clip -> small window with the file names -> Attachment Preview window
    PAPER_CLIPS = (By.CSS_SELECTOR, "span.attach_wpc")  # data-content holds the names of its files
    POPOVER_FILES = (By.CSS_SELECTOR, ".popover-content a.attachment_preview")
    PREVIEW_TITLE = (By.XPATH, "//div[contains(@class,'modal-title') and normalize-space()='Attachment Preview']")
    PREVIEW_AREA = (By.CSS_SELECTOR, "#modal_dialog_body_file_thumbnail_view_form .document_preview")

    # ======================= SETTINGS - PROFILE PICTURE =======================
    SETTINGS_PROFILE_PATH = ("/new_settings?show=profile&session=YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTE1MDAm"
                             "cGF5ZXJJZD0xNTAwJm9yZ0lkPTE1MDA=")
    PICTURE_EXTENSIONS = ("jpg", "jpeg", "png", "gif")
    DEFAULT_PICTURE = "def_user.png"
    PICTURE_INPUT = (By.ID, "edit-picture-upload")
    PICTURE_SAVE_BTN = (By.ID, "edit-submit-botton")
    PICTURE_DELETE_CHECKBOX = (By.ID, "edit-picture-delete")
    PICTURE_DELETE_LABEL = (By.CSS_SELECTOR, "label[for='edit-picture-delete']")
    # The picture in the profile, and in the header: an <img> once a picture is set, else the account_circle icon
    PROFILE_PICTURE = (By.CSS_SELECTOR, "img.profile_img")
    HEADER_PICTURE = (By.CSS_SELECTOR, "img.navbar_userimg")
    HEADER_DEFAULT_ICON = (By.XPATH, "//i[contains(@class,'material-icons') and normalize-space()='account_circle']")

    # ======================= RISK AND QUALITY POC =======================
    # Patient dashboard (CareOps tab) of the POC patient; the same path is opened on every environment
    POC_PATIENT_PATH = ("/patient_detail/383FBHW?patient_id=85835585&cozeva_id=383FBHW&session="
                        "YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTU1MjAmZG9jdG9yc1BlcnNvbklkPTg2MjM2NTI4JmRvY3Rvcl91aWQ9"
                        "ODYyMTQwNjkmcGF5ZXJJZD01NTIwJnBVaWQ9MTUxNDE5JnF1YXJ0ZXI9MjAyNS0xMi0zMSZob21lPVlYQndYMmxr"
                        "UFhKbFoybHpkSEpwWlhNbVkzVnpkRWxrUFRVMU1qQW1iM0puU1dROU5UVXlNQ1p3Vldsa1BURTFNVFF4T1NaMloz"
                        "QkpaRDAxTlRJd0puWndTV1E5TlRVeU1B"
                        "&tab_type=CareOps&first_load=1")
    HCC_SECTION = (By.XPATH, "//div[contains(@class,'measure_header_text')][contains(normalize-space(.),'HCC Conditions')]")
    # The black edit icons (the white one is "Add Diagnosis"); the first after the HCC Conditions header is used
    _HCC_EDIT = ("i[contains(@class,'material-icons') and contains(@class,'black-text') "
                 "and contains(@class,'tiny-small') and normalize-space()='edit']")
    HCC_EDIT_AFTER_HEADER = (By.XPATH, f"{HCC_SECTION[1]}/following::{_HCC_EDIT}")
    HCC_EDIT_ICONS = (By.XPATH, f"//{_HCC_EDIT}")
    CONFIRM_DISCONFIRM = (By.XPATH, "//a[contains(@class,'pre_process_hcc') and normalize-space()='Confirm/Disconfirm']")
    EDIT_MENU_OPTIONS = (By.XPATH, "//a[contains(@class,'pre_process_hcc') and not(contains(@class,'tooltipped'))]")
    ADD_BOX = (By.XPATH, "//i[contains(@class,'custom_confirm') and normalize-space()='add_box']")
    QUALITY_TAB = (By.XPATH, "//span[normalize-space(text())='Quality'][i[normalize-space()='play_arrow']]")
    # Risk POC: the Attach Document section is on the page (the input itself is hidden)
    RISK_FILE_INPUT = (By.CSS_SELECTOR, "input[type='file']#edit-file-upload, input[type='file'].file_upload_attachment")
    # Quality POC: cloud_upload icon -> "Attach Document" window -> "Select from your computer" (a file input)
    CLOUD_UPLOAD = (By.XPATH, "//div[contains(@class,'material-icons') and normalize-space()='cloud_upload']")
    SELECT_FROM_COMPUTER = (By.XPATH, "//*[normalize-space(text())='Select from your computer']")
    # Shown with the preview of the uploaded document (closes the preview pane)
    PREVIEW_PANE_CLOSE = (By.XPATH, "//div[contains(@class,'toggle_coding_sheet_panes') and contains(@class,'close_btn') "
                                    "and normalize-space()='close']")
    ADD_ROW = (By.XPATH, "//a[contains(@class,'add_more')][span[normalize-space()='add_circle']]")
    # Delete: the Quality POC badge, the Risk POC button; both ask for a reason
    QUALITY_DELETE = (By.CSS_SELECTOR, "span.chart_actions[data-badge-caption='Delete']")
    RISK_DELETE = (By.CSS_SELECTOR, "#delete_task")
    DELETE_REASON = (By.CSS_SELECTOR, "input#task_delete_input")
    DELETE_OKAY = (By.XPATH, "//a[@data-index='confirm' and normalize-space()='Okay']")
    DELETE_REASON_TEXT = "CozevaQA"
    # Shown while a file uploads (Drupal progress, Dropzone, the page's own loader)
    UPLOAD_PROGRESS = (By.CSS_SELECTOR, ".ajax-progress, .ajax-progress-bar, .throbber, .file-upload-progress, "
                                        ".dz-progress, .ajax_preloader")

    def __init__(self, driver, lane_id=None):
        super().__init__(driver)
        self.download_dir = Config.RTVS_DOWNLOADS_DIR / (lane_id or "")
        self.ticket_subject = None  # subject of the ticket created in this run
        self.ticket_id = None       # its number, e.g. "66117"
        self.ticket_url = None      # its details page
        self.list_tab = None        # tab with the Support Activity list
        self.ticket_tab = None      # tab the ticket details opened in
        # Case Management attachment
        self.sample_name = None  # sample file in assets/ used in this run
        self.upload_name = None  # unique name it is uploaded under
        self.task_id = None      # form id of the task, e.g. "28816409"
        self.upload_fid = None   # Cozeva's file id of it
        self._fids_before = set()  # files on the task before the upload
        self.viewed_name, self.viewed_ours = None, False  # attachment opened in the preview
        self._upload_dir = None  # temp folder with the renamed copy
        self.save_clicked = False  # the file may be on the task, so it has to be deleted
        # Settings profile picture
        self.picture_name = None  # sample image uploaded as the profile picture
        self.picture_saved = False  # Save was clicked with the picture: it has to be deleted
        # Risk / Quality POC
        self.poc_opened = False       # the Risk POC task was opened (Confirm/Disconfirm): it must be deleted
        self.quality_opened = False   # the Quality POC task was opened: it must be deleted
        self.risk_poc_url = None      # to come back to the Risk POC task for its delete
        self.poc_uploads = {}         # "risk" / "quality" -> {"sample", "name", "progress", "before"}
        self._poc_dirs = []           # temp folders with the renamed copies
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
        # The page may redraw while it loads: a loader found a moment ago can be gone (stale)
        ignored = [StaleElementReferenceException]
        try:
            WebDriverWait(self.driver, 2, ignored_exceptions=ignored).until(lambda d: self._visible(self.PRELOADER))
        except Exception:
            pass
        try:
            WebDriverWait(self.driver, timeout, ignored_exceptions=ignored).until(
                lambda d: not self._visible(self.PRELOADER))
        except TimeoutException:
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

    def _visible_attachments(self):
        """Attachment links shown on the open ticket: {file id: link}."""
        found = {}
        for a in self._visible(self.TICKET_ATTACHMENT_LINKS):
            href = a.get_attribute("href")
            fid = re.search(r"[?&]fid=(\d+)", href)
            found[fid.group(1) if fid else href] = a
        return found

    def send_reply(self, text=REPLY_MESSAGE, timeout=30):
        """Click Send, then wait for the reply text and an attachment link, whatever its name.

        Prefers a link that was not there before Send; reloads the ticket once if none shows.
        Returns (posted, attachment link or None, detail).
        """
        self.wait_for_upload_complete(locator=self.REPLY_SEND_BTN, label="Send")
        before = set(self._visible_attachments())
        send = self._enabled_submit(self.REPLY_SEND_BTN)
        self.scroll_to_view(send)
        self.click_element(send, desc="Send reply")
        self._wait_form_ajax("Send reply", timeout=180)
        posted, links, new = False, {}, []
        for reload in (False, True):
            if reload:
                self.driver.refresh()
                self._wait_form_ajax("ticket reload", timeout=120)
            end = time.time() + timeout
            while time.time() < end:
                try:
                    errors = [e.text.strip() for e in self._visible(self.FORM_ERRORS) if e.text.strip()]
                    if errors:
                        return False, None, f"Form errors: {errors}"
                    posted = self._reply_text_posted(text)
                    links = self._visible_attachments()
                except StaleElementReferenceException:
                    links = {}  # page redrawn
                new = [a for fid, a in links.items() if fid not in before]
                if posted and new:
                    break
                time.sleep(1)
            if posted and new:
                break
            if not posted and not reload and self._visible(self.REPLY_TEXT):
                break  # reply not sent yet: a reload would lose it
        link = (new or list(links.values()) or [None])[-1]
        detail = (f"reply text {'shown' if posted else 'NOT shown'}; {len(links)} attachment(s) on the ticket, "
                  f"{len(new)} new since Send")
        return posted, link, detail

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

    # ======================= CASE MANAGEMENT - HELPERS =======================
    def _wait_visible(self, locator, label, timeout=60):
        """First visible element of a locator; the page may redraw while waiting."""
        try:
            return WebDriverWait(self.driver, timeout, ignored_exceptions=[StaleElementReferenceException]).until(
                lambda d: (self._visible(locator) or [None])[0])
        except Exception as e:
            raise AssertionError(f"{label} not visible after {timeout}s") from e

    def _click_and_follow(self, element, label):
        """Click, switch to a new tab if the click opens one, and wait for the page."""
        before = set(self.driver.window_handles)
        self.scroll_to_view(element)
        self.click_element(element, desc=label)
        try:
            WebDriverWait(self.driver, 3).until(lambda d: set(d.window_handles) - before)
            self._open_in_tab(before, timeout=60)
        except Exception:
            pass  # stayed in the same tab
        self._wait_form_ajax(label, timeout=120)

    def prepare_upload_file(self):
        """Copy a random PDF/image sample under a unique name, so earlier attachments can't be mistaken for it."""
        pool = [n for n in self.available_samples() if n.rsplit(".", 1)[1].lower() in self.PREVIEW_EXTENSIONS]
        others = [n for n in self.available_samples() if n not in pool]
        self.sample_name = self.pick_random_samples(1, exclude=others)[0]
        self.upload_name = f"cm_{datetime.now():%Y%m%d%H%M%S}.{self.sample_name.rsplit('.', 1)[1].lower()}"
        self._upload_dir = Path(tempfile.mkdtemp(prefix="rtvs_cm_"))
        shutil.copyfile(self.sample_path(self.sample_name), self._upload_dir / self.upload_name)
        return self.upload_name

    def remove_upload_copy(self):
        if self._upload_dir:
            shutil.rmtree(self._upload_dir, ignore_errors=True)
            self._upload_dir = None

    # ======================= CASE MANAGEMENT - FIND AN OPEN TASK =======================
    def open_case_list(self):
        self.navigate_to_url(self.url(self.CASE_LIST_PATH))
        self._wait_visible(self.PATIENT_LINKS, "Patient in the Case Management list", timeout=120)

    def open_first_patient(self):
        """Click the first patient; the dashboard opens in a new tab. Returns the tab's URL path."""
        link = self._wait_visible(self.PATIENT_LINKS, "Patient in the Case Management list")
        before = set(self.driver.window_handles)
        self.scroll_to_view(link)
        self.click_element(link, desc="First patient")
        handle, url = self._open_in_tab(before, timeout=60)
        if handle is None:
            raise AssertionError("Clicking the first patient did not open a new tab")
        self._wait_form_ajax("patient dashboard", timeout=120)
        self._wait_visible(self.CASE_MANAGEMENT_MENU, "Case Management on the patient dashboard")
        return url.split("?")[0]

    def open_patient_tasks(self):
        """Patient dashboard: Case Management -> Tasks tab. Returns the number of tasks listed."""
        self._click_and_follow(self._wait_visible(self.CASE_MANAGEMENT_MENU, "Case Management"), "Case Management")
        self._click_and_follow(self._wait_visible(self.TASKS_TAB, "Tasks tab"), "Tasks tab")
        self._wait_visible(self.TASK_TABLE_READY, "Task list")
        return len(self._visible(self.TASK_LINKS))

    def open_first_open_task(self):
        """Click the first listed task whose Status is Open. Returns its number, or None if none is open."""
        links = self._visible(self.OPEN_TASK_LINKS)
        if not links:
            return None
        self.task_id = links[0].get_attribute("form_id")
        self._click_and_follow(links[0], f"Task #{self.task_id}")
        self._wait_visible(self.EDIT_OR_UNLOCKED_ICON, f"Edit icon of task #{self.task_id}", timeout=120)
        return self.task_id

    # ======================= CASE MANAGEMENT - ATTACH A FILE =======================
    def unlock_task(self):
        """Edit -> Yes; the edit icon turns into an open lock. False if the task was already unlocked.

        The site locks the task again by itself after a few minutes.
        """
        if self._visible(self.UNLOCKED_ICON):
            return False
        self._js_click(self._wait_visible(self.EDIT_ICON, "Edit icon"))
        yes = self._wait_visible(self.EDIT_CONFIRM_YES, "Yes in the edit confirmation", timeout=30)
        self.click_element(yes, desc="Yes")
        self._wait_form_ajax("edit task", timeout=120)
        self._wait_visible(self.UNLOCKED_ICON, "Open lock icon")
        return True

    def open_add_attachment(self):
        """More (3 dots) -> Add Attachment; waits for the window's Save button."""
        self._wait_visible(self.MORE_ICON, "More icon")
        # The page can have several 3-dot menus: use the one that shows Add Attachment
        for icon in self._visible(self.MORE_ICON):
            self.scroll_to_view(icon)
            self.click_element(icon, desc="More")
            try:
                option = self._wait_visible(self.ADD_ATTACHMENT_LINK, "Add Attachment", timeout=5)
                break
            except AssertionError:
                continue
        else:
            raise AssertionError("No 3-dot menu on the task shows Add Attachment")
        self.click_element(option, desc="Add Attachment")
        self._wait_form_ajax("Add Attachment", timeout=120)
        self._wait_visible(self.ATTACH_SAVE_BTN, "Save in the Add Attachment window")

    def attach_file(self):
        """Choose the file in the Add Attachment window and wait for its upload; True if its name shows there."""
        self._fids_before = set(self._window_attachments())
        self.upload_files(self.ATTACH_FILE_INPUT, [str(self._upload_dir / self.upload_name)],
                          timeout=self.UPLOAD_TIMEOUT)
        try:
            WebDriverWait(self.driver, 180, ignored_exceptions=[StaleElementReferenceException]).until(
                lambda d: any(e.get_attribute("value") for e in d.find_elements(*self.ATTACHED_FIDS)))
            value = " ".join(e.get_attribute("value") or "" for e in self.driver.find_elements(*self.ATTACHED_FIDS))
            fids = set(re.findall(r"\d+", value))
            self.upload_fid = fids.pop() if len(fids) == 1 else None
        except Exception as e:
            raise AssertionError(f"{self.upload_name} did not finish uploading in 180s") from e
        self.wait_for_upload_complete(locator=self.ATTACH_SAVE_BTN, label="Save")
        return bool(self._files_listed([self.upload_name], timeout=5))

    def save_attachment(self, timeout=60):
        """Click Save; the window closes and a paper clip shows on the task."""
        self.save_clicked = True
        self.click_element(self._enabled_submit(self.ATTACH_SAVE_BTN), desc="Save attachment")
        self._wait_form_ajax("Save attachment", timeout=180)
        end = time.time() + timeout
        while time.time() < end:
            try:
                errors = [e.text.strip() for e in self._visible(self.FORM_ERRORS) if e.text.strip()]
                if errors:
                    raise AssertionError(f"Form errors: {errors}")
                if not self._visible(self.ATTACH_SAVE_BTN) and self._visible(self.PAPER_CLIPS):
                    return
            except StaleElementReferenceException:
                pass  # page redrawn after the save
            time.sleep(1)
        state = "still open" if self._visible(self.ATTACH_SAVE_BTN) else "closed"
        raise AssertionError(f"No paper clip {timeout}s after Save (Add Attachment window {state})")

    # ======================= CASE MANAGEMENT - VIEW THE ATTACHMENT =======================
    @staticmethod
    def _fid_of(link):
        """File id of an attachment link, or None."""
        match = re.search(r'"fid":"?(\d+)', link.get_attribute("data-ajax-data") or "")
        return match.group(1) if match else None

    def _popover_file(self):
        """An attachment listed in the paper clip window: ours if it can be told by its file id, else the last."""
        links = self._visible(self.POPOVER_FILES)
        ours = [a for a in links if self.upload_fid and self._fid_of(a) == self.upload_fid]
        return (ours or links or [None])[-1]

    def open_attachment_popover(self):
        """Click the paper clip(s) until the small window lists an attachment. Returns its name."""
        self._wait_form_ajax("attachment saved")
        clips = self._visible(self.PAPER_CLIPS)
        # With several paper clips, start with the one that holds our file
        clips.sort(key=lambda c: not (self.upload_fid and self.upload_fid in (c.get_attribute("data-content") or "")))
        for clip in clips:
            self.scroll_to_view(clip)
            self.click_element(clip, desc="Paper clip")
            try:
                link = WebDriverWait(self.driver, 10, ignored_exceptions=[StaleElementReferenceException]).until(
                    lambda d: self._popover_file())
            except TimeoutException:
                continue
            self._open_clip = clip
            self.viewed_ours = bool(self.upload_fid) and self._fid_of(link) == self.upload_fid
            name = self.driver.execute_script(
                "return Array.from(arguments[0].childNodes).filter(n => n.nodeType === 3)"
                ".map(n => n.textContent).join('').trim();", link)
            self.viewed_name = name or "attachment"
            return self.viewed_name
        raise AssertionError(f"{len(clips)} paper clip(s) on the task, none lists an attachment when clicked")

    def open_attachment_preview(self):
        """Click the file name; the Attachment Preview window opens."""
        # A plain script click (element.click()) reaches the link but opens nothing, and so did the
        # earlier Selenium click: the site may react to the mouse press / release rather than the click.
        # Each try opens the paper clip list again (if closed) and clicks the file name another way.
        ways = [
            ("mouse click on the link, no scrolling", self._mouse_click),
            ("full mouse event sequence + jQuery click", self._dispatch_full_click),
            ("script click", self._js_click),
        ]
        tabs = set(self.driver.window_handles)
        tried, link_html = [], ""
        for attempt, (how, click) in enumerate(ways, start=1):
            if not self._visible(self.POPOVER_FILES):
                self.click_element(self._open_clip, desc="Paper clip (again)")
            try:
                link = WebDriverWait(self.driver, 10, ignored_exceptions=[StaleElementReferenceException]).until(
                    lambda d: self._popover_file())
                link_html = link_html or self._link_details(link)
                click(link)
            except TimeoutException:
                tried.append(f"try {attempt} ({how}): the paper clip list showed no attachment")
                continue
            except StaleElementReferenceException:
                tried.append(f"try {attempt} ({how}): the list was redrawn before the click")
                continue
            self._wait_form_ajax("Attachment Preview", timeout=120)
            try:
                self._wait_visible(self.PREVIEW_TITLE, "Attachment Preview window", timeout=20)
                self.preview_opened_by = how
                return
            except AssertionError:
                tried.append(f"try {attempt} ({how}): no window 20s after the click")
        raise AssertionError(f"Attachment Preview window did not open for {self.viewed_name} "
                             f"({'; '.join(tried)}). On screen: {self._preview_failure_state(tabs)}. "
                             f"Link: {link_html}")

    def _mouse_click(self, element):
        """A real mouse press and release on the element where it is now (no scrolling first)."""
        ActionChains(self.driver).move_to_element(element).pause(0.2).click().perform()

    def _dispatch_full_click(self, element):
        """Pointer and mouse events in the order a real click sends them, then jQuery's own click."""
        self.driver.execute_script("""
            const e = arguments[0], r = e.getBoundingClientRect();
            const at = {bubbles: true, cancelable: true, view: window, button: 0,
                        clientX: r.left + r.width / 2, clientY: r.top + r.height / 2};
            for (const type of ['pointerover', 'mouseover', 'pointerdown', 'mousedown', 'focus',
                                'pointerup', 'mouseup', 'click']) {
                if (type === 'focus') { e.focus(); continue; }
                const Ev = type.startsWith('pointer') ? PointerEvent : MouseEvent;
                e.dispatchEvent(new Ev(type, at));
            }
            if (window.jQuery) window.jQuery(e).trigger('click');""", element)

    def _link_details(self, link):
        """The link's HTML and the events the page listens to on it: for the failure message."""
        return self.driver.execute_script("""
            const e = arguments[0];
            let events = 'unknown';
            if (window.jQuery && jQuery._data) {
                const own = Object.keys(jQuery._data(e, 'events') || {});
                const doc = Object.entries(jQuery._data(document, 'events') || {})
                    .flatMap(([t, hs]) => hs.filter(h => h.selector && e.matches(h.selector))
                    .map(h => t + ' (' + h.selector + ')'));
                events = 'own: ' + (own.join(', ') || 'none') + '; on document: ' + (doc.join(', ') || 'none');
            }
            return e.outerHTML.slice(0, 600) + ' | events ' + events;""", link)

    def _preview_failure_state(self, tabs_before):
        """What the page shows instead of the Attachment Preview window: for the failure message."""
        state = self.driver.execute_script("""
            const shown = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
            const titles = Array.from(document.querySelectorAll('.modal-title, .modal h4, .wpc_modal h4'))
                .filter(shown).map(e => e.textContent.trim()).filter(Boolean);
            const popover = Array.from(document.querySelectorAll('.popover')).some(shown);
            return {titles, popover};""")
        new_tabs = len(set(self.driver.window_handles) - tabs_before)
        return (f"window titles {state['titles'] or 'none'}; paper clip list "
                f"{'still open' if state['popover'] else 'closed'}; new tabs {new_tabs}; "
                f"errors {self._page_errors() or 'none'}")

    def preview_problem(self, timeout=60):
        """Why the preview is not visible, or None. An image has to be loaded, not just present."""
        end = time.time() + timeout
        problem = "no preview area in the window"
        while time.time() < end:
            try:
                for area in self._visible(self.PREVIEW_AREA):
                    if re.search(r"no preview available", area.text, re.I):
                        problem = "the window shows 'No Preview Available'"
                    elif self.driver.execute_script(
                            "return Array.from(arguments[0].querySelectorAll('img,iframe,embed,object,canvas'))"
                            ".some(e => e.getClientRects().length && (e.tagName !== 'IMG' ||"
                            " (e.complete && e.naturalWidth > 0)));", area):
                        return None
                    else:
                        problem = "the preview area has no loaded image or document"
            except StaleElementReferenceException:
                pass  # window still drawing
            time.sleep(1)
        return problem

    def preview_expected(self):
        """Our file and any PDF/image must have a preview; other existing attachments may not have one."""
        return self.viewed_ours or self.viewed_name.rsplit(".", 1)[-1].lower() in self.PREVIEW_EXTENSIONS

    # ======================= CASE MANAGEMENT - DELETE THE ATTACHMENT =======================
    def _our_fid(self, files):
        """Which of the task's files ({file id: name}) is ours: by its upload id, else the only one added. Or None."""
        if self.upload_fid in files:
            return self.upload_fid
        added = [fid for fid in files if fid not in self._fids_before]
        return added[0] if len(added) == 1 else None

    def _window_attachments(self, visible_only=False):
        """Files listed in the Add Attachment window: {file id: name} (names can repeat, ids can't)."""
        links = self.driver.find_elements(By.XPATH, f"{self.ATTACH_WINDOW}//tr//a[contains(@class,'attachment_preview')]")
        files = {self._fid_of(a): (a.get_attribute("textContent") or "").strip()
                 for a in links if not visible_only or a.is_displayed()}
        files.pop(None, None)  # the hidden template row has no file
        return files

    def _reload_and_open_attachments(self):
        """Reload the task (closes any window left open), unlock it if needed and open Add Attachment."""
        self.driver.refresh()
        self._wait_form_ajax("task reload", timeout=120)
        self._wait_visible(self.EDIT_OR_UNLOCKED_ICON, "Edit icon", timeout=120)
        self.unlock_task()
        self.open_add_attachment()

    def _confirm_delete(self):
        """Accept the confirmation after the trash icon, if one shows (browser alert or popup)."""
        end = time.time() + 3
        while time.time() < end:
            try:
                self.driver.switch_to.alert.accept()
                return
            except NoAlertPresentException:
                pass
            popup = self._visible(self.DELETE_CONFIRM_YES)
            if popup:
                self._js_click(popup[0])
                return
            time.sleep(0.5)

    def delete_attachment(self):
        """Add Attachment window: trash icon of the uploaded file -> Save. Returns (passed, detail).

        Only that file may go: attachments that were on the task before have to remain.
        """
        self._reload_and_open_attachments()
        files = self._window_attachments()
        fid = self._our_fid(files)
        if fid is None:
            return False, f"nothing deleted: the uploaded file could not be told apart (files on the task: {files})"
        name = files[fid]
        others = {f: n for f, n in files.items() if f != fid}
        icon = self.driver.find_element(
            By.XPATH, f"{self.ATTACH_WINDOW}//tr[.//a[contains(@data-ajax-data,'\"{fid}\"')]]"
                      f"//span[contains(@class,'generic_delete_button')]")
        self.click_element(icon, desc="Delete attachment")
        self._confirm_delete()
        self._wait_form_ajax("delete attachment", timeout=120)
        save = self._enabled_submit(self.ATTACH_SAVE_BTN)
        if save:
            gone = [n for f, n in others.items() if f not in self._window_attachments(visible_only=True)]
            if gone:
                return False, f"deleting {name} also removed {gone} from the window; not saved"
            self.click_element(save, desc="Save after delete")
            self._wait_form_ajax("save after delete", timeout=120)
            try:
                WebDriverWait(self.driver, 60, ignored_exceptions=[StaleElementReferenceException]).until(
                    lambda d: not self._visible(self.ATTACH_SAVE_BTN))
            except Exception as e:
                raise AssertionError("Add Attachment window still open 60s after Save") from e

        # Reload, so this checks what was saved
        self._reload_and_open_attachments()
        remaining = self._window_attachments()
        if fid in remaining:
            return False, f"{name} is still on the task after the delete"
        lost = [n for f, n in others.items() if f not in remaining]
        if lost:
            return False, f"{name} deleted, but other attachments are gone too: {lost}"
        clip_shown = bool(self._visible(self.PAPER_CLIPS))
        if others and not clip_shown:
            return False, f"{name} deleted, but the paper clip is gone although {len(others)} attachment(s) remain"
        if not others and clip_shown:
            return False, f"{name} deleted, but the paper clip still shows although no attachment is left"
        if others:
            return True, f"only {name} deleted; the {len(others)} other attachment(s) remain"
        return True, f"{name} deleted; it was the only attachment and the paper clip is gone"

    # ======================= SETTINGS - PROFILE PICTURE =======================
    def _image_state(self, locator):
        """src of each visible image of a locator, with whether it loaded: [(src, loaded)]."""
        return [(img.get_attribute("src") or "",
                 bool(self.driver.execute_script("return arguments[0].complete && arguments[0].naturalWidth > 0;",
                                                 img)))
                for img in self._visible(locator)]

    def _is_uploaded_picture(self, src):
        """True if src is the uploaded sample (the site may add _0, _1 ... to a name already used)."""
        stem, ext = self.picture_name.rsplit(".", 1)
        return re.search(rf"/pictures/{re.escape(stem)}(_\d+)?\.{re.escape(ext)}(\?|$)", src, re.I) is not None

    def open_settings_profile(self):
        """Open Settings - Profile. Returns the profile picture's src."""
        self.navigate_to_url(self.url(self.SETTINGS_PROFILE_PATH))
        self._wait_visible(self.PROFILE_PICTURE, "Profile picture", timeout=120)
        return self._image_state(self.PROFILE_PICTURE)[0][0]

    def has_default_picture(self, src):
        return src.rsplit("/", 1)[-1].split("?")[0] == self.DEFAULT_PICTURE

    def choose_picture(self):
        """Choose a random sample image in the picture field. Returns (name, files in the field)."""
        others = [n for n in self.available_samples() if n.rsplit(".", 1)[1].lower() not in self.PICTURE_EXTENSIONS]
        self.picture_name = self.pick_random_samples(1, exclude=others)[0]
        self.upload_files(self.PICTURE_INPUT, [self.picture_name])
        errors = [e.text.strip() for e in self._visible(self.FORM_ERRORS) if e.text.strip()]
        if errors:
            raise AssertionError(f"Errors after choosing {self.picture_name}: {errors}")
        count = self.driver.execute_script("var e=arguments[0]; return e.files ? e.files.length : 0;",
                                           self.find_element(self.PICTURE_INPUT))
        return self.picture_name, count

    def _save_and_wait(self, done, what, timeout):
        """Click Save, then wait for the page to show done() (the page reloads). Returns the message shown."""
        self.click_element(self._wait_visible(self.PICTURE_SAVE_BTN, "Save"), desc="Save settings")
        message, end = "", time.time() + timeout
        while time.time() < end:
            try:
                msgs = [e.text.strip() for e in self._visible(self.DRUPAL_MSG) if e.text.strip()]
                message = " | ".join(msgs) or message
                errors = [e.text.strip() for e in self._visible(self.FORM_ERRORS) if e.text.strip()]
                if errors:
                    raise AssertionError(f"Errors after Save: {errors}")
                if done():
                    return message
            except StaleElementReferenceException:
                pass  # page reloading
            time.sleep(1)
        raise AssertionError(f"{what} not shown {timeout}s after Save. {message}".strip())

    def save_picture(self):
        """Save; the page reloads and the profile picture is the uploaded image. Returns the message shown."""
        self.picture_saved = True
        return self._save_and_wait(
            lambda: any(self._is_uploaded_picture(src) and ok for src, ok in self._image_state(self.PROFILE_PICTURE)),
            f"Profile picture {self.picture_name}", self.UPLOAD_TIMEOUT)

    def profile_picture_problem(self, uploaded):
        """Why the profile picture is not the uploaded image (uploaded=True) or the default one, or None."""
        shown = self._image_state(self.PROFILE_PICTURE)
        if not shown:
            return "no profile picture shown"
        src, loaded = shown[0]
        if uploaded and not self._is_uploaded_picture(src):
            return f"it shows {src}, not {self.picture_name}"
        if not uploaded and not self.has_default_picture(src):
            return f"it shows {src}, not the default {self.DEFAULT_PICTURE}"
        if not loaded:
            return f"{src} does not load"
        return None

    def header_picture_problem(self, uploaded):
        """Why the header does not show the uploaded image (uploaded=True) or the account_circle icon, or None."""
        shown = self._image_state(self.HEADER_PICTURE)
        icon = bool(self._visible(self.HEADER_DEFAULT_ICON))
        if not uploaded:
            if shown:
                return f"the header still shows a picture ({shown[0][0]})"
            return None if icon else "the header shows neither a picture nor the account_circle icon"
        if not shown:
            return "the header shows the account_circle icon, not the picture" if icon else "no picture in the header"
        src, loaded = shown[0]
        if not self._is_uploaded_picture(src):
            return f"the header shows {src}, not {self.picture_name}"
        return None if loaded else f"{src} does not load in the header"

    def delete_picture(self, timeout=180):
        """Tick Delete picture and Save; the page reloads with the default picture. Returns the message shown."""
        box = self.find_element(self.PICTURE_DELETE_CHECKBOX, timeout=30)
        if not box.is_selected():
            label = self._wait_visible(self.PICTURE_DELETE_LABEL, "Delete picture")
            self.scroll_to_view(label)
            self.click_element(label, desc="Delete picture")
        if not box.is_selected():
            self._js_click(box)
        if not box.is_selected():
            raise AssertionError("Delete picture could not be ticked")
        message = self._save_and_wait(lambda: self.profile_picture_problem(uploaded=False) is None,
                                      "Default profile picture", timeout)
        self.picture_saved = False
        return message

    # ======================= RISK AND QUALITY POC - HELPERS =======================
    def _poc_file_copy(self, kind):
        """Copy a random PDF/image sample under a unique name (e.g. poc_risk_20261212153000.pdf). Returns (sample, path)."""
        pool = [n for n in self.available_samples() if n.rsplit(".", 1)[1].lower() in self.PREVIEW_EXTENSIONS]
        if not pool:
            raise FileNotFoundError(f"No PDF or image sample (sample.pdf / .jpg / .png) in {self.UPLOAD_SAMPLES_DIR}")
        sample = random.choice(pool)
        folder = Path(tempfile.mkdtemp(prefix="rtvs_poc_"))
        self._poc_dirs.append(folder)
        path = folder / f"poc_{kind}_{datetime.now():%Y%m%d%H%M%S}.{sample.rsplit('.', 1)[1].lower()}"
        shutil.copyfile(self.sample_path(sample), path)
        return sample, path

    def remove_poc_copies(self):
        for folder in self._poc_dirs:
            shutil.rmtree(folder, ignore_errors=True)
        self._poc_dirs = []

    def _preview_signatures(self):
        """What is drawn as a document / image preview now: big visible iframes, embeds, objects, loaded images."""
        return set(self.driver.execute_script("""
            return Array.from(document.querySelectorAll('iframe, embed, object, img, canvas')).filter(e => {
                const r = e.getBoundingClientRect();
                if (r.width < 120 || r.height < 120 || getComputedStyle(e).visibility === 'hidden') return false;
                return e.tagName !== 'IMG' || (e.complete && e.naturalWidth > 0);
            }).map(e => e.tagName + '|' + (e.currentSrc || e.src || e.data || e.id || e.className));"""))

    def _page_errors(self):
        return [e.text.strip() for e in self._visible(self.FORM_ERRORS) if e.text.strip()]

    def _file_input_summary(self):
        """Every file input on the page and its class: for failure messages."""
        return self.driver.execute_script("""
            const inputs = Array.from(document.querySelectorAll("input[type='file']"));
            if (!inputs.length) return 'none';
            return inputs.map(e => `${e.name || e.id || '?'} [class='${e.className}']`).join('; ');""")

    def _path(self):
        return self.driver.current_url.split("?")[0].replace(self.site, "")

    # ======================= RISK POC =======================
    def open_poc_dashboard(self):
        """Open the POC patient's dashboard (CareOps tab). Returns the patient name or URL path shown."""
        self.navigate_to_url(self.url(self.POC_PATIENT_PATH))
        self._wait_form_ajax("patient dashboard", timeout=180)
        if "patient_detail" not in self.driver.current_url:
            raise AssertionError(f"The patient dashboard did not open (now on {self.driver.current_url})")
        return self._path()

    def has_hcc_section(self, timeout=20):
        try:
            self._wait_visible(self.HCC_SECTION, "HCC Conditions", timeout=timeout)
            return True
        except AssertionError:
            return False

    def open_hcc_edit_options(self):
        """Click the first HCC edit icon; its 2 options show. Returns how many edit icons the page has."""
        icons = self._visible(self.HCC_EDIT_AFTER_HEADER) or self._visible(self.HCC_EDIT_ICONS)
        if not icons:
            raise AssertionError("No edit icon in the HCC Conditions section")
        self.scroll_to_view(icons[0])
        self.click_element(icons[0], desc="First HCC edit icon")
        try:
            self._wait_visible(self.CONFIRM_DISCONFIRM, "Confirm/Disconfirm", timeout=10)
        except AssertionError:
            self._js_click(icons[0])  # the menu sometimes opens only on a script click
            self._wait_visible(self.CONFIRM_DISCONFIRM, "Confirm/Disconfirm option after clicking edit", timeout=15)
        return len(self._visible(self.HCC_EDIT_ICONS))

    def choose_confirm_disconfirm(self):
        """Click the second option, Confirm/Disconfirm; the Risk POC page loads with its Attach Document section.

        From the click on, the Risk POC task exists and is deleted at the end (delete_risk_task).
        """
        options = self._visible(self.CONFIRM_DISCONFIRM)
        if not options:
            menu = self._visible(self.EDIT_MENU_OPTIONS)
            if len(menu) < 2:
                raise AssertionError(f"Expected 2 options after the edit icon, found {len(menu)}")
            options = [menu[1]]
        self._click_and_follow(options[0], "Confirm/Disconfirm")
        self.poc_opened = True
        if "poc_view" in self.driver.current_url:
            self.risk_poc_url = self.driver.current_url
        self._wait_form_ajax("Risk POC page", timeout=180)
        self._risk_file_input(timeout=120)
        self.risk_poc_url = self.driver.current_url

    def _risk_file_input(self, timeout=30):
        """The Attach Document file input of the Risk POC page. It is hidden, so only its presence is waited for."""
        try:
            return WebDriverWait(self.driver, timeout, ignored_exceptions=[StaleElementReferenceException]).until(
                lambda d: (d.find_elements(*self.RISK_FILE_INPUT) or [None])[0])
        except TimeoutException as e:
            raise AssertionError(f"No Attach Document file input (#edit-file-upload) on the Risk POC page after "
                                 f"{timeout}s. File inputs on the page: {self._file_input_summary()}") from e

    # ======================= RISK AND QUALITY POC - UPLOAD =======================
    def open_attach_window(self):
        """Click the cloud_upload icon; the Attach Document window opens."""
        icon = self._wait_visible(self.CLOUD_UPLOAD, "cloud_upload icon", timeout=60)
        self.scroll_to_view(icon)
        self.click_element(icon, desc="cloud_upload")
        try:
            self._wait_visible(self.SELECT_FROM_COMPUTER, "Select from your computer", timeout=20)
        except AssertionError:
            self._js_click(icon)  # try once more with a script click
            self._wait_visible(self.SELECT_FROM_COMPUTER,
                               "'Select from your computer' in the Attach Document window", timeout=30)

    def _attach_window_input(self):
        """The file input behind "Select from your computer" in the open Attach Document window."""
        link = self._wait_visible(self.SELECT_FROM_COMPUTER, "Attach Document window", timeout=10)
        inputs = link.find_elements(By.XPATH, "./ancestor::*[.//input[@type='file']][1]//input[@type='file']")
        if not inputs:
            raise AssertionError(f"No file input in the Attach Document window. "
                                 f"File inputs on the page: {self._file_input_summary()}")
        return inputs[0]

    def upload_poc_file(self, kind):
        """Choose a renamed PDF/image copy and wait for the upload: Risk POC in the Attach Document
        section of the page, Quality POC in the Attach Document window (open_attach_window).

        Returns (name, progress_seen, pane_opened, name_listed). pane_opened: the section with the
        preview (its close button) showed. The preview itself is checked by poc_preview_problem.
        """
        file_input = self._risk_file_input() if kind == "risk" else self._attach_window_input()
        sample, path = self._poc_file_copy(kind)
        stem = path.stem  # the site converts uploads to PDF, so the extension may change
        before = self._preview_signatures()
        self.driver.execute_script(
            "var e=arguments[0]; e.removeAttribute('hidden'); e.style.display='block';"
            "e.style.visibility='visible'; e.style.opacity=1; e.style.height='auto'; e.style.width='auto';",
            file_input)
        file_input.send_keys(str(path))
        # "Loading": watch for an upload progress indicator (a small file may finish before one is seen)
        progress, end = False, time.time() + 15
        while time.time() < end:
            if self._visible(self.UPLOAD_PROGRESS):
                progress = True
                break
            if self._visible(self.PREVIEW_PANE_CLOSE):
                break
            time.sleep(0.2)
        self._wait_form_ajax(f"{kind} POC upload", timeout=self.UPLOAD_TIMEOUT)
        try:
            WebDriverWait(self.driver, 300).until(lambda d: not self._visible(self.UPLOAD_PROGRESS))
        except TimeoutException:
            raise AssertionError(f"{path.name} still uploading after 300s")
        errors = self._page_errors()
        if errors:
            raise AssertionError(f"Errors after uploading {path.name}: {errors}")
        self.poc_uploads[kind] = {"sample": sample, "name": path.name, "progress": progress, "before": before}
        try:
            self._wait_visible(self.PREVIEW_PANE_CLOSE, "preview section", timeout=180 if kind == "quality" else 30)
            pane = True
        except AssertionError:
            pane = False
        listed = bool(self._files_listed([stem], timeout=10 if pane else 60))
        return path.name, progress, pane, listed

    def poc_preview_problem(self, kind, timeout=120):
        """Why no preview of the uploaded file appeared, or None. Returns (problem, detail)."""
        upload = self.poc_uploads.get(kind)
        if not upload:
            return "nothing was uploaded", ""
        if kind == "quality" and not self._visible(self.PREVIEW_PANE_CLOSE):
            return "the preview section (with its close button) is not shown", ""
        stem = upload["name"].rsplit(".", 1)[0]
        end = time.time() + timeout
        while time.time() < end:
            try:
                new = self._preview_signatures() - upload["before"]
            except StaleElementReferenceException:
                new = set()
            if new:
                ours = [s for s in new if stem in s]
                shown = (ours or sorted(new))[0]
                tag, src = shown.split("|", 1)
                return None, f"{tag.lower()} {src.rsplit('/', 1)[-1][:80]}".strip()
            time.sleep(1)
        return f"no document or image preview showed within {timeout}s after the upload", ""

    def click_add_box(self):
        """Click an add_box (confirm) icon. Returns (icons on the page, the icon's text afterwards)."""
        icons = self._visible(self.ADD_BOX)
        if not icons:
            raise AssertionError("No add_box icon on the Risk POC page")
        icon = icons[0]
        self.scroll_to_view(icon)
        self.click_element(icon, desc="add_box")
        self._wait_form_ajax("add_box", timeout=120)
        errors = self._page_errors()
        if errors:
            raise AssertionError(f"Errors after clicking add_box: {errors}")
        try:
            after = icon.text.strip()
        except StaleElementReferenceException:
            after = "(redrawn)"
        return len(icons), after

    # ======================= QUALITY POC =======================
    def open_quality(self, timeout=60):
        """Click Quality; the page loads with its cloud_upload icon. False if there is no Quality button.

        From the click on, the Quality POC task exists and is deleted at the end (delete_quality_task).
        """
        try:
            tab = self._wait_visible(self.QUALITY_TAB, "Quality", timeout=timeout)
        except AssertionError:
            return False
        self._click_and_follow(tab, "Quality")
        self.quality_opened = True
        self._wait_form_ajax("Quality POC page", timeout=180)
        self._wait_visible(self.CLOUD_UPLOAD, "cloud_upload icon on the Quality POC page", timeout=120)
        return True

    def click_add_row(self):
        """Click a random add_circle (Add row). Returns (icons on the page, the clicked one's metric)."""
        links = self._visible(self.ADD_ROW)
        if not links:
            raise AssertionError("No add_circle (Add row) icon on the Quality POC page")
        link = random.choice(links)
        metric = link.get_attribute("data-metric") or "?"
        self.scroll_to_view(link)
        self.click_element(link, desc="add_circle")
        self._wait_form_ajax("add_circle", timeout=120)
        errors = self._page_errors()
        if errors:
            raise AssertionError(f"Errors after clicking add_circle: {errors}")
        return len(links), metric

    # ======================= DELETE THE POC TASKS =======================
    def _confirm_task_delete(self, what):
        """In "Are you sure you want to delete this task?": type the reason and click Okay."""
        box = self._wait_visible(self.DELETE_REASON, f"Reason box of the {what} delete", timeout=30)
        self._click_and_type(box, self.DELETE_REASON_TEXT)
        okay = self._wait_visible(self.DELETE_OKAY, "Okay", timeout=10)
        self.click_element(okay, desc="Okay")
        self._wait_form_ajax(f"{what} delete", timeout=180)
        errors = self._page_errors()
        if errors:
            raise AssertionError(f"Errors after deleting the {what}: {errors}")

    def delete_quality_task(self):
        """Delete -> reason CozevaQA -> Okay. Returns the page shown afterwards (the Risk POC page
        when the Quality POC was opened from it)."""
        badge = self._wait_visible(self.QUALITY_DELETE, "Delete on the Quality POC page", timeout=30)
        self.scroll_to_view(badge)
        self.click_element(badge, desc="Delete (Quality POC)")
        self._confirm_task_delete("Quality POC task")
        self.quality_opened = False
        if self.poc_opened:
            try:
                self._wait_visible(self.RISK_DELETE, "Risk POC page after the Quality delete", timeout=120)
            except AssertionError:
                raise AssertionError(f"Quality POC task deleted, but the Risk POC page did not show "
                                     f"(now on {self._path()})")
        return self._path()

    def delete_risk_task(self):
        """Delete -> reason CozevaQA -> Okay on the Risk POC page. Opens the Risk POC task again when
        another page is shown (e.g. the Quality delete failed). Returns the page shown afterwards."""
        buttons = self._visible(self.RISK_DELETE)
        if not buttons:
            if not self.risk_poc_url:
                raise AssertionError("Not on the Risk POC page, and its link is not known")
            self.navigate_to_url(self.risk_poc_url)
            self._wait_form_ajax("Risk POC page", timeout=180)
            buttons = [self._wait_visible(self.RISK_DELETE, "Delete on the Risk POC page", timeout=120)]
        before = self.driver.current_url
        self.scroll_to_view(buttons[0])
        self.click_element(buttons[0], desc="Delete (Risk POC)")
        self._confirm_task_delete("Risk POC task")
        try:
            WebDriverWait(self.driver, 60, ignored_exceptions=[StaleElementReferenceException]).until(
                lambda d: d.current_url != before or not self._visible(self.RISK_DELETE))
        except TimeoutException:
            raise AssertionError("Okay clicked, but the Risk POC page still shows its Delete button")
        self.poc_opened = False
        return self._path()
