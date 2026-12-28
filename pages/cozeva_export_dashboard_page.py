import base64
import csv
import json
import os
import re
import time
import traceback
from datetime import datetime
from pathlib import Path

from selenium.common import TimeoutException
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.wait import WebDriverWait

from core.base_page import BasePage, HeaderNavBar
from core.config import Config
from pages.cozeva_login_page import CozevaLoginPage
from pages.cozeva_mfa_page import CozevaMFAPage
from pages.cozeva_reason_for_login_page import CozevaReasonForLoginPage
from pages.cozeva_users_page import CozevaUsersPage


class SidebarOptionMissing(Exception):
    """Raised when a sidebar option needed by the export flow is not available."""


class CozevaExportDashboardPage(BasePage):

    # Locators
    SUPP_DATA_LIST_TAB = (By.XPATH, "//a[contains(@class,'nav_link') and contains(@href,'list_type=1')]")
    HCC_LIST_TAB = (By.XPATH, "//a[contains(@class,'nav_link') and contains(@href,'list_type=2')]")
    AWV_LIST_TAB = (By.XPATH, "//a[contains(@class,'nav_link') and contains(@href,'list_type=3')]")
    DATA_COUNT_SECTION = (By.ID, "chart_chase_info")
    # Chart list table container (holds the headers and rows)
    CHART_LIST_TABLE = (By.ID, "chart_chase_content")
    # DataTables "Processing..." indicator shown while the chart list reloads
    CHART_LIST_PROCESSING = (By.ID, "chart_chase_processing")
    # Date line inside Submitter / Review cells ("11/04/2026 ·")
    CELL_DATE_LINE = (By.CSS_SELECTOR, ".td-row2.mts")
    # Task id link in a chart list row (text and data-ajaxdata.task_id hold the Task#)
    ROW_TASK_LINK = (By.XPATH, ".//span[contains(@class,'task_link_redirect')]")
    # Chart list page: date-range tags at the top (1st = Created From, 2nd = Created To)
    DATE_RANGE_TAGS = (By.XPATH, "//*[contains(@class,'dt_tag_value')]")
    # Fallback if the Created From box is not focused after clicking its tag
    CREATED_FROM_INPUT = (By.XPATH, "//input[contains(@class,'datepicker') and not(@type='hidden')]")
    FILTER_APPLY_BUTTON = (By.XPATH, "//a[contains(@class,'datatable_apply') and contains(@class,'green-text')]")
    # Chart list download icon (opens the menu with "Export all to CSV")
    CHART_LIST_BULK_FILTER = (By.XPATH, "//*[contains(@data-target,'datatable_bulk_filter_0')]")

    # "LOG OUT" button on the logout confirmation page (the login button shares id edit-submit, so match the value)
    LOGOUT_CONFIRM_BUTTON = (By.XPATH, "//button[@id='edit-submit' and @value='Log out']")

    # Export Dashboard table
    DASHBOARD_HEADERS = (By.XPATH, "//table//thead//th")
    DASHBOARD_ROWS = (By.XPATH, "//table//tbody/tr")
    ROW_STATUS_INFO = (By.XPATH, ".//*[@class='status-info']")
    ROW_DOWNLOAD_LINK = (By.XPATH, ".//a[contains(@href,'unified_file_download')]")
    DASHBOARD_JOB_CREATED_HEADER = (By.XPATH, "//th[contains(@class,'job_created_on_')]")

    CONTACT_LOG_TAB = (By.XPATH, "//a[@id='contact_log_tab']")
    STICKET_LOG_TAB = (By.XPATH, "//a[@id='sticket_log_tab']")
    HOSPITAL_ACTIVITY_TAB = (By.XPATH, "//a[@id='hospital_activity_tab']")
    EXPORT_DASHBOARD_LINK = (By.XPATH, "//a[@id='data_validate']")
    CONTACT_BULK_FILTER = (By.XPATH, "//*[@data-target='datatable_bulk_filter_0_contact_log']")
    STICKET_BULK_FILTER = (By.XPATH, "//*[@data-target='datatable_bulk_filter_0_sticket_log']")
    EXPORT_CSV_BUTTON = (By.XPATH, "//a[contains(text(),'Export all to CSV')]")
    EXPORT_CONFIRM_YES = (By.XPATH, "//a[normalize-space(text())='YES']")
    CONTACT_LOG_TABLE = (By.ID, "contact_log")
    STICKET_LOG_TABLE = (By.ID, "sticket_log")
    HOSPITAL_ACTIVITY_LOG_TABLE = (By.ID, "hospital_activity_log_content")
    TABLE_HEADERS = (By.XPATH, ".//th")
    TABLE_ROWS = (By.XPATH, ".//tbody/tr")
    READMISSION_TAG = (By.XPATH, "//*[@class='readmission-tab']")
    APPONTMENT_TAG = (By.XPATH, "//*[@class='appointment-tab']")
    HOSPITAL_ACTIVITY_BULK_FILTER = (By.XPATH, "//*[contains(@data-target,'datatable_bulk_filter_0_hospital_activity')]")
    # Same tags as above, but searched inside a single table row
    ROW_READMISSION_TAG = (By.XPATH, ".//*[@class='readmission-tab']")
    ROW_APPOINTMENT_TAG = (By.XPATH, ".//*[@class='appointment-tab']")
    HOVER_TOOLTIP = (By.CSS_SELECTOR, ".material-tooltip, .tooltip, [role='tooltip']")

    # Matches mm/dd/yyyy or mm/dd/yy [hh:mm[:ss] [AM/PM]] and yyyy-mm-dd [hh:mm[:ss]]
    DATETIME_PATTERN = re.compile(
        r"\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})(?!\d)(?:\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp][Mm])?)?"
        r"|\d{4}-\d{2}-\d{2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp][Mm])?)?"
    )
    DATETIME_FORMATS = (
        "%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %I:%M %p", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y",
        "%m/%d/%y %I:%M:%S %p", "%m/%d/%y %I:%M %p", "%m/%d/%y %H:%M:%S", "%m/%d/%y %H:%M", "%m/%d/%y",
        "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %I:%M:%S %p", "%Y-%m-%d",
    )

    # Export statuses
    SUCCESS_STATUS = "Success"
    # Exports with one of these statuses will never become ready, so they are not retried
    FAILED_STATUSES = ("unsuccessful", "deleted", "expired")

    # Batch flow settings
    # Site (www / cert ...) comes from the environment chosen for the run: Config.get_base_url(rc.env)
    EXPORT_WAIT_SECONDS = 40 * 60          # fixed wait between logout and re-login
    # Exports not ready after the re-login: wait this long, reopen the dashboard and look again, this many times
    EXPORT_RETRY_WAIT_SECONDS = 10 * 60
    EXPORT_RETRY_ATTEMPTS = 3
    CHART_LIST_MIN_RECORDS = 2500           # chart list must have at least this many rows to test the cron export
    CHART_LIST_FALLBACK_FROM_DATE = "01/01/2024"
    # Dashboard "Job created on" must be within this many seconds of the time we clicked the export
    JOB_TIME_TOLERANCE_SECONDS = 5

    # Chart list validation: rows are matched on Task#, then these CSV columns are compared
    CHART_LIST_TASK_HEADER = "Task #"
    # CSV column -> UI column
    CHART_LIST_COLUMN_MAP = {
        "Service Date": "Service Date",
        "Submitter Date": "Submitter",
        "Review 1 Date": "Review 1",
        "Review 2 Date": "Review 2",
        "Review 3 Date": "Review 3",
        "Created On": "Created On",
        # No Measurement Year column in the UI: the export's year must equal the year of Created On
        "Measurement Year": "Created On",
    }
    CHART_LIST_HEADERS = [CHART_LIST_TASK_HEADER] + list(CHART_LIST_COLUMN_MAP)
    # UI cells where only the date line (".td-row2.mts") is compared
    CHART_LIST_DATE_LINE_COLUMNS = ("Submitter Date", "Review 1 Date", "Review 2 Date", "Review 3 Date")
    # Sub-headings inside a combined header cell, e.g. AWV: <div class="col s3 chart_chase_col_date">Service Date</div>
    CHART_LIST_SUB_HEADERS = (By.XPATH, ".//div[contains(@class,'chart_chase_col_')]")
    # Review columns: blank in the export + "New" (no date) in the UI is expected
    CHART_LIST_REVIEW_COLUMNS = ("Review 1 Date", "Review 2 Date", "Review 3 Date")

    # One entry per export. Order = trigger order.
    #   tab         : sidebar tab that opens the page/table the export is triggered from (and validated against)
    #   kebab       : menu that holds "Export all to CSV"
    #   confirm     : click YES after "Export all to CSV"
    #   chart_list  : apply the 2500-record / date-range rule before exporting
    #   type        : "Type" column on the Export Dashboard
    #   name_prefix : start of "Export Name" when several exports share a Type
    #   compare     : comparison method name (None = no CSV-vs-UI rules yet)
    #   headers     : CSV columns pulled for the comparison
    EXPORTS = {
        "contact": {
            "label": "Contact Log", "tab": CONTACT_LOG_TAB, "kebab": CONTACT_BULK_FILTER,
            "confirm": True, "chart_list": False, "type": "Contact Log", "name_prefix": None,
            "compare": "_compare_contact",
            "headers": [
                "Member CozevaID", "Measure Details", "Encounter Datetime", "Route",
                "Encounter Details", "Encounter Note", "With Whom", "Submitter",
                "PCP", "Practice", "Health Plan", "Campaign", "Data Source",
            ],
        },
        "sticket": {
            "label": "Sticket Log", "tab": STICKET_LOG_TAB, "kebab": STICKET_BULK_FILTER,
            "confirm": True, "chart_list": False, "type": "Sticket Log", "name_prefix": None,
            "compare": "_compare_sticket",
            "headers": [
                "Created", "Last Updated", "Created by", "Last Updated by",
                "PCP", "Latest Note", "Health Plan",
            ],
        },
        "hospital": {
            "label": "Hospital Activity", "tab": HOSPITAL_ACTIVITY_TAB, "kebab": HOSPITAL_ACTIVITY_BULK_FILTER,
            "confirm": True, "chart_list": False, "type": "Hospital Activity", "name_prefix": None,
            "compare": "_compare_hospital",
            "headers": [
                "Admit Date", "Discharge Date", "Upload Date & Time",
                "Previous Discharge Date", "Appointment Date",
            ],
        },
        "supplemental": {
            "label": "Supplemental Data", "tab": SUPP_DATA_LIST_TAB, "kebab": CHART_LIST_BULK_FILTER,
            "confirm": False, "chart_list": True, "type": "Chart List", "name_prefix": "Supplemental Data",
            "compare": "_compare_chart_list", "headers": CHART_LIST_HEADERS,
        },
        "hcc": {
            "label": "HCC Chart List", "tab": HCC_LIST_TAB, "kebab": CHART_LIST_BULK_FILTER,
            "confirm": False, "chart_list": True, "type": "Chart List", "name_prefix": "HCC Chart List",
            "compare": "_compare_chart_list", "headers": CHART_LIST_HEADERS,
        },
        "awv": {
            "label": "AWV Chart List", "tab": AWV_LIST_TAB, "kebab": CHART_LIST_BULK_FILTER,
            "confirm": False, "chart_list": True, "type": "Chart List", "name_prefix": "AWV Chart List",
            "compare": "_compare_chart_list", "headers": CHART_LIST_HEADERS,
        },
    }

    # ---------------------------------------------------------
    # EXPORTS OPENED FROM A HARDCODED LINK (kept separate from the sidebar exports above)
    # ---------------------------------------------------------
    # Each link carries its own customer (custId in the "session" parameter), so these exports are
    # matched on the Export Dashboard against that customer, not the run's customer.
    # Chart list links: Created From 01/01/2024; the "to" date in dt_filter is moved to today at runtime.
    # Links are stored as paths: the site (www / cert ...) is added in link_url() from the run's environment.
    PATIENT_LIST_URL = (
        "/patients_panel?session=YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTI3NTAmZG9jdG9yc1BlcnNvbklkPTYyMTQ4MDk2JmRvY3Rvcl91aWQ9NjIxMjM2OTUmcGF5ZXJJZD0yNzUwJnBVaWQ9MTUxNDE5JmhvbWU9WVhCd1gybGtQWEpsWjJsemRISnBaWE1tWTNWemRFbGtQVEkzTlRBbWIzSm5TV1E5TWpjMU1DWndWV2xrUFRFMU1UUXhPU1oyWjNCSlpEMHlOelV3Sm5ad1NXUTlNamMxTUEmdmdwSWQ9Mjc1MCZ2cElkPTI3NTAmZmlsdGVyX29yZ19pZD0yNzUw"
        "&dt_filter=eyJhbGxfcGF0aWVudHMiOiJKbTl1WDJOdmVtVjJZVDFCYkd3bVoyVnVaR1Z5UFVGc2JDWnpkR0YwZFhNOU1TWmpZWEpsYjNCelBVRnNiQ1p2Y0dWdWMyVmhjbU5vWDJ0bGVYTTlaWGxLYldGWGVEQmFXRXBQV1ZjeGJFbHFiMmxqUjBZd1lWZFdkV1JJVFdsbVVUMDkifQ=="
    )
    _CHART_LIST_DT_FILTER = "eyJjaGFydF9jaGFzZSI6IkptTm9ZWEowWDJOb1lYTmxYM1Z3Ykc5aFpHVmtYMlp5YjIwOU1ERXZNREV2TWpBeU5DWmphR0Z5ZEY5amFHRnpaVjkxY0d4dllXUmxaRjkwYnoweE1TOHhPUzh5TURJMiJ9"
    SUPP_DATA_LIST_URL = ("/smart_chart?session=YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTE1MDAmb3JnSWQ9MTUwMCZwVWlkPTE1MTQxOSZ2Z3BJZD0xNTAwJnZwSWQ9MTUwMA"
                          "&list_type=1&dt_filter=" + _CHART_LIST_DT_FILTER)
    HCC_LIST_URL = ("/smart_chart?session=YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTc1MDAmb3JnSWQ9NzUwMCZwVWlkPTE1MTQxOSZ2Z3BJZD03NTAwJnZwSWQ9NzUwMA"
                    "&list_type=2&dt_filter=" + _CHART_LIST_DT_FILTER)
    AWV_LIST_URL = ("/smart_chart?session=YXBwX2lkPXJlZ2lzdHJpZXMmY3VzdElkPTE5NTAmb3JnSWQ9MTk1MCZwVWlkPTE1MTQxOSZ2Z3BJZD0xOTUwJnZwSWQ9MTk1MA"
                    "&list_type=3&dt_filter=" + _CHART_LIST_DT_FILTER)

    # Audit Log / Annotation exports are cron exports: the chart list needs at least this many records
    AUDIT_ANNOTATION_MIN_RECORDS = 10000

    # Extra keys (besides the ones of EXPORTS):
    #   url         : page the export is triggered from (and validated against)
    #   menu_text   : option in the download menu to click (matched by text inside that menu)
    #   confirm     : "optional" = click YES only if the confirmation shows up
    #   cron        : export runs in a cron slot (dashboard job time at/after the request time)
    #   min_records : skip the export when the page has fewer records than this
    #   compare     : "_check_has_data" = no UI table, only check the CSV has data rows
    LINK_EXPORTS = {
        "patient_list": {
            "label": "Patient List", "url": PATIENT_LIST_URL, "kebab": CHART_LIST_BULK_FILTER,
            "menu_text": "Export all to CSV", "confirm": "optional", "chart_list": False, "cron": False,
            "retry_on_reload": True,  # first export attempt can fail: reload the page and retry once
            "min_records": None, "type": "Patients List", "name_prefix": "Total Patient List for",
            "compare": "_compare_patient_list", "headers": ["DOB", "Product", "Care Gap"],
        },
        # "er_visit": Had ER Visit -> Type "Patients List", name_prefix "Total ER Visit Patient List for" (link pending)
    }
    for _list_key, _list_label, _list_url in (("supplemental", "Supplemental Data", SUPP_DATA_LIST_URL),
                                              ("hcc", "HCC Chart List", HCC_LIST_URL),
                                              ("awv", "AWV Chart List", AWV_LIST_URL)):
        for _kind, _type in (("audit", "Audit Log"), ("annotation", "Annotation")):
            LINK_EXPORTS[f"{_kind}_{_list_key}"] = {
                "label": f"{_type} - {_list_label}", "url": _list_url, "kebab": CHART_LIST_BULK_FILTER,
                "menu_text": _type, "confirm": "optional", "chart_list": False, "cron": True,
                "min_records": AUDIT_ANNOTATION_MIN_RECORDS, "type": _type,
                "name_prefix": f"{_type} Export {_list_label}",
                "compare": "_check_has_data", "headers": None,
            }
    del _list_key, _list_label, _list_url, _kind, _type

    # Sidebar exports first, then the link exports (trigger / download / validation order)
    ALL_EXPORTS = {**EXPORTS, **LINK_EXPORTS}

    # Patients list: UI column position (1-based) of each compared CSV column; rows compared in order
    PATIENT_LIST_UI_COLUMNS = {"DOB": 2, "Product": 6, "Care Gap": 8}

    # Hospital Activity CSV columns shown directly as UI columns with the same name
    HOSPITAL_DIRECT_COLUMNS = ("Admit Date", "Discharge Date", "Upload Date & Time")

    # CSV header -> normalized Contact Log UI header
    CONTACT_HEADER_MAP = {
        "Measure Details": "measure details",
        "Encounter Datetime": "encounter date",
        "Route": "route",
        "Encounter Details": "encounter details",
        "Encounter Note": "encounter note",
        "With Whom": "with whom",
        "Submitter": "submitter",
        "PCP": "pcp",
        "Practice": "practice",
        "Health Plan": "health plan",
        "Campaign": "campaign",
        "Data Source": "data source",
    }

    def __init__(self, driver, lane_id=None):
        super().__init__(driver)
        # Same lane-specific folder the driver downloads into (see WebDriverFactory / Helpers.fetch_downloaded_file)
        self.download_dir = Config.RTVS_DOWNLOADS_DIR / (lane_id or "")
        self.original_window = None
        self.header_nav = HeaderNavBar(driver)
        # Chart list key -> Created From date used when exporting (only when the default range was changed)
        self.chart_list_from_date = {}
        # Export key -> time the export was requested in this run (matched to "Job created on")
        self.trigger_times = {}
        self.last_downloaded_name = ""
        # Dashboard rows already matched to an export (so two Chart List exports never share a row)
        self.claimed_rows = set()

    # ---------------------------------------------------------
    # HELPERS
    # ---------------------------------------------------------
    @staticmethod
    def normalize_ui_value(value: str) -> str:
        # UI cells can contain multiple lines; the last non-empty line holds the value
        if not value:
            return ""
        parts = [p.strip() for p in value.split("\n") if p.strip()]
        return parts[-1] if parts else value.strip()

    @staticmethod
    def _normalize_loose(value) -> str:
        if value is None:
            return ""
        value = str(value).strip().lower()
        value = re.sub(r"\s+", " ", value)
        return re.sub(r"[\"'`.,;:()\[\]{}<>/\\\-]", "", value)

    @staticmethod
    def _strip_sent_by(value) -> str:
        # Keep only the text before "- Sent by" (Sticket Log Latest Note),
        # and collapse repeated spaces since the UI renders them as one
        if not value:
            return ""
        note = re.split(r"-\s*Sent by", str(value), maxsplit=1, flags=re.IGNORECASE)[0]
        return re.sub(r"\s+", " ", note).strip()

    @classmethod
    def _parse_datetime(cls, value):
        # Returns (datetime, has_time) or (None, False) if the value is not a known date format
        value = re.sub(r"\s+", " ", str(value or "")).strip().upper()
        for fmt in cls.DATETIME_FORMATS:
            try:
                return datetime.strptime(value, fmt), "%H" in fmt or "%I" in fmt
            except ValueError:
                continue
        return None, False

    @classmethod
    def _extract_datetimes(cls, text):
        # All date/date-times found in the text, in order, without duplicates
        found = []
        for raw in cls.DATETIME_PATTERN.findall(str(text or "")):
            parsed = cls._parse_datetime(raw)
            if parsed[0] is not None and parsed not in found:
                found.append(parsed)
        return found

    @staticmethod
    def _same_datetime(a, b):
        # Compare to the precision both sides have: date only if either side has no time
        (dt_a, time_a), (dt_b, time_b) = a, b
        if time_a and time_b:
            return dt_a == dt_b
        return dt_a.date() == dt_b.date()

    @classmethod
    def _datetime_sets_match(cls, csv_dts, ui_dts):
        # Every distinct CSV date-time has a match in the UI and vice versa
        return (
            all(any(cls._same_datetime(c, u) for u in ui_dts) for c in csv_dts)
            and all(any(cls._same_datetime(u, c) for c in csv_dts) for u in ui_dts)
        )

    def _read_hover_text(self, element):
        # Hover the tag and return the text of its tooltip (attribute-based or rendered popup)
        self.scroll_to_view(element)
        try:
            ActionChains(self.driver).move_to_element(element).pause(0.5).perform()
        except Exception:
            self.driver.execute_script(
                "arguments[0].dispatchEvent(new MouseEvent('mouseover', {bubbles: true, cancelable: true, view: window}));",
                element,
            )

        for attr in ("data-tooltip", "data-original-title", "title", "data-tooltip-content"):
            value = element.get_attribute(attr)
            if value and value.strip():
                # Tooltip HTML uses <br> between lines
                value = re.sub(r"<br\s*/?>", "\n", value, flags=re.IGNORECASE)
                return re.sub(r"<[^>]+>", "", value).strip()

        try:
            WebDriverWait(self.driver, 5).until(
                lambda d: any(t.is_displayed() and t.text.strip() for t in d.find_elements(*self.HOVER_TOOLTIP))
            )
            tooltips = [t for t in self.driver.find_elements(*self.HOVER_TOOLTIP) if t.is_displayed() and t.text.strip()]
            return tooltips[-1].text.strip()
        except TimeoutException:
            return ""

    def _cell_own_text(self, cell):
        # Cell text without the readmission/appointment tags and any tooltip rendered inside it
        return (self.driver.execute_script("""
            const clone = arguments[0].cloneNode(true);
            clone.querySelectorAll(
                ".readmission-tab, .appointment-tab, .material-tooltip, .tooltip, [role='tooltip']"
            ).forEach(el => el.remove());
            return clone.textContent;
        """, cell) or "").strip()

    @staticmethod
    def _is_blank_value(value):
        # "-" is how both the UI and the export show an empty date
        return str(value or "").strip() in ("", "-")

    def _row_tag_hover_text(self, row, locator):
        # Hover text of a tag inside the row, or "" if the row has no such tag
        tags = self.find_elements(locator, root=row)
        return self._read_hover_text(tags[0]) if tags else ""

    def _js_click(self, locator, timeout=20):
        element = self.find_element(locator, timeout=timeout)
        self.scroll_to_view(element)
        self.driver.execute_script("arguments[0].click();", element)

    @staticmethod
    def _norm(value) -> str:
        return re.sub(r"\s+", " ", str(value or "")).strip().lower()

    def _first_visible(self, locator, timeout=20):
        # Several pages render the same locator more than once (hidden tabs); use the visible one
        WebDriverWait(self.driver, timeout).until(
            lambda d: any(e.is_displayed() for e in d.find_elements(*locator))
        )
        return next(e for e in self.driver.find_elements(*locator) if e.is_displayed())

    # ---------------------------------------------------------
    # TRIGGER EXPORTS
    # ---------------------------------------------------------
    # PURPOSE : Open the page of the export from the sidebar and wait for it to load.
    def _require_sidebar_option(self, locator, label):
        # Open the sidebar and make sure the option exists before clicking it
        self.header_nav.open_sidebar()
        if not self.is_element_present(locator, timeout=5):
            raise SidebarOptionMissing(f"'{label}' is not available in the sidebar")

    def open_export_page(self, key):
        cfg = self.ALL_EXPORTS[key]
        if cfg.get("url"):
            # Hardcoded-link export
            self.navigate_to_url(self.link_url(key))
            self.ajax_preloader_wait(f"Opening {cfg['label']}")
            return
        self._require_sidebar_option(cfg["tab"], cfg["label"])
        self.click_element(cfg["tab"], desc=f"{cfg['label']} tab")
        self.ajax_preloader_wait(f"Opening {cfg['label']}")

    # ---------------------------------------------------------
    # HARDCODED LINKS
    # ---------------------------------------------------------
    @staticmethod
    def _b64decode(value):
        return base64.b64decode(value + "=" * (-len(value) % 4)).decode("utf-8")

    @staticmethod
    def _b64encode_like(text, original):
        # Base64 encode; drop the "=" padding when the original value had none
        encoded = base64.b64encode(text.encode("utf-8")).decode("ascii")
        return encoded if original.endswith("=") else encoded.rstrip("=")

    # PURPOSE : Link of a hardcoded-link export, with the chart list "uploaded to" date moved to today.
    def link_url(self, key):
        url = Config.get_base_url() + self.ALL_EXPORTS[key]["url"]
        match = re.search(r"([?&]dt_filter=)([^&]+)", url)
        if not match:
            return url
        try:
            outer = match.group(2)
            data = json.loads(self._b64decode(outer))
            changed = False
            for name, inner in data.items():
                params = self._b64decode(inner)
                updated = re.sub(r"(chart_chase_uploaded_to=)\d{2}/\d{2}/\d{4}",
                                 lambda m: m.group(1) + datetime.now().strftime("%m/%d/%Y"), params)
                if updated != params:
                    data[name] = self._b64encode_like(updated, inner)
                    changed = True
            if not changed:
                return url
            new_outer = self._b64encode_like(json.dumps(data, separators=(",", ":")), outer)
            return url[:match.start(2)] + new_outer + url[match.end(2):]
        except Exception:
            traceback.print_exc()
            return url

    @classmethod
    def link_customer_id(cls, key):
        # custId inside the "session" parameter of a hardcoded link (None for sidebar exports)
        url = cls.ALL_EXPORTS[key].get("url")
        match = re.search(r"[?&]session=([^&]+)", url or "")
        if not match:
            return None
        found = re.search(r"(?:^|&)custId=(\d+)", cls._b64decode(match.group(1)))
        return found.group(1) if found else None

    def _click_menu_option(self, kebab, option_text, label):
        # Click an option of the download menu that the kebab opened, matched by its text
        menu_id = kebab.get_attribute("data-target")
        menu = self.driver.find_element(By.ID, menu_id) if menu_id else self.driver
        options = [a for a in menu.find_elements(By.XPATH, ".//a") if a.is_displayed()]
        wanted = self._norm(option_text)
        for option in options:
            if wanted in self._norm(option.get_attribute("textContent")):
                self.click_element(option, desc=f"{label}: {option_text}")
                return
        found = [self._clean_spaces(o.get_attribute("textContent")) for o in options]
        raise RuntimeError(f"'{option_text}' not found in the {label} download menu (options: {found})")

    # PURPOSE : Trigger "Export all to CSV" for one export.
    # Returns (True, message) when queued, (False, message) when the export was skipped on purpose
    # (chart list with fewer than CHART_LIST_MIN_RECORDS rows). Raises on UI errors.
    def trigger_export(self, key):
        cfg = self.ALL_EXPORTS[key]
        self.open_export_page(key)
        if not cfg.get("retry_on_reload"):
            return self._request_export(key)

        # Patient List: if the first attempt fails, reload the page and try once more
        try:
            return self._request_export(key)
        except Exception as first_error:
            traceback.print_exc()
            print(f"[ExportDashboard] {cfg['label']}: export failed ({first_error}); reloading the page and retrying")
            self.driver.refresh()
            self.ajax_preloader_wait(f"Reloading {cfg['label']}")
            queued, message = self._request_export(key)
            return queued, f"{message} (First attempt failed: {first_error}; succeeded after reloading the page.)"

    def _request_export(self, key):
        # Export steps on the already opened page: record-count check, download menu, option, YES
        cfg = self.ALL_EXPORTS[key]
        menu_text = cfg.get("menu_text", "Export all to CSV")
        message = f"{cfg['label']} '{menu_text}' triggered."
        if cfg["chart_list"]:
            ready, count_message = self._prepare_chart_list(key)
            if not ready:
                return False, count_message
            message = f"{message} {count_message}"
        elif cfg.get("min_records"):
            # Cron export (Audit Log / Annotation): needs enough records on the page
            count, _ = self.get_chart_list_total()
            if count < cfg["min_records"]:
                return False, (f"Only {count} records present (less than {cfg['min_records']}), "
                               f"so the {cfg['label']} cron export can't be checked.")
            message = f"{message} {count} records."

        kebab = self._first_visible(cfg["kebab"])
        self.click_element(kebab, desc=f"{cfg['label']} export menu")
        if cfg.get("menu_text"):
            self._click_menu_option(kebab, menu_text, cfg["label"])
        else:
            self.click_element(self._first_visible(self.EXPORT_CSV_BUTTON), desc="Export all to CSV")
        if cfg["confirm"] == "optional":
            if self.is_element_present(self.EXPORT_CONFIRM_YES, timeout=5):
                self.click_element(self.EXPORT_CONFIRM_YES, desc="Export confirm YES")
        elif cfg["confirm"]:
            self.click_element(self.EXPORT_CONFIRM_YES, desc="Export confirm YES")
        # The dashboard row gets this time as "Job created on"
        self.trigger_times[key] = datetime.now().replace(microsecond=0)
        self.ajax_preloader_wait(f"{cfg['label']} export requested")
        return True, f"{message} Requested at {self.trigger_times[key].strftime('%m/%d/%Y %H:%M:%S')}."

    def _chart_count_text(self):
        try:
            infos = [e for e in self.driver.find_elements(*self.DATA_COUNT_SECTION) if e.is_displayed()]
            return infos[0].text.strip() if infos else ""
        except Exception:
            return ""

    # PURPOSE : Wait until the chart list table has finished loading and the count text is stable.
    # previous_text: count text before an action (Apply); waits for it to change first.
    def _wait_for_chart_count(self, previous_text=None, timeout=90):
        start = time.time()
        if previous_text is not None:
            # The table reloads after Apply: wait until the count text changes (or give up after 30 s)
            while time.time() - start < 30 and self._chart_count_text() == previous_text:
                time.sleep(1)

        stable_text, stable_since = None, None
        while time.time() - start < timeout:
            processing = [e for e in self.driver.find_elements(*self.CHART_LIST_PROCESSING) if e.is_displayed()]
            text = self._chart_count_text()
            if not processing and "entries" in text.lower():
                if text == stable_text:
                    if time.time() - stable_since >= 2:
                        return text
                else:
                    stable_text, stable_since = text, time.time()
            else:
                stable_text, stable_since = None, None
            time.sleep(0.5)
        raise TimeoutException(f"Chart list count did not load within {timeout}s (last text: '{self._chart_count_text()}')")

    @staticmethod
    def _parse_total(text):
        # "Showing 1 to 20 of 3,456 entries" -> 3456
        match = re.search(r"of\s+([\d,]+)\s+entries", text, flags=re.IGNORECASE)
        if match:
            return int(match.group(1).replace(",", ""))
        numbers = [int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", text)]
        return max(numbers) if numbers else 0

    # PURPOSE : Total entry count of the chart list, read once the table has finished loading.
    def get_chart_list_total(self, previous_text=None):
        text = self._wait_for_chart_count(previous_text)
        total = self._parse_total(text)
        print(f"[ExportDashboard] Chart list count text: '{text}' -> {total}")
        return total, text

    # PURPOSE : Change the Created From date of the chart list and apply.
    def set_created_from_date(self, date_text):
        tags = [t for t in self.find_elements(self.DATE_RANGE_TAGS, timeout=20) if t.is_displayed()]
        if not tags:
            raise RuntimeError("Created From date tag (dt_tag_value) not found")
        self.click_element(tags[0], desc="Created From date tag")
        self.sleep_code(1)

        # Clicking the tag opens the filter panel with the Created From picker focused
        field = self.driver.switch_to.active_element
        if field.tag_name.lower() != "input":
            field = self._first_visible(self.CREATED_FROM_INPUT, timeout=10)

        field.send_keys(Keys.CONTROL, "a")
        field.send_keys(Keys.BACKSPACE)
        field.send_keys(date_text)
        if (field.get_attribute("value") or "").strip() != date_text:
            # Some pickers ignore typed keys; set the value directly and notify the page
            self.driver.execute_script(
                "arguments[0].value = arguments[1];"
                "arguments[0].dispatchEvent(new Event('input', {bubbles: true}));"
                "arguments[0].dispatchEvent(new Event('change', {bubbles: true}));",
                field, date_text,
            )

        self.click_element(self._first_visible(self.FILTER_APPLY_BUTTON), desc="Filter Apply")
        self.ajax_preloader_wait(f"Applying Created From {date_text}")

    # PURPOSE : Make sure the chart list has enough rows for a cron export.
    # Default date range first; if too few rows, widen Created From to CHART_LIST_FALLBACK_FROM_DATE.
    def _prepare_chart_list(self, key):
        label = self.ALL_EXPORTS[key]["label"]
        minimum = self.CHART_LIST_MIN_RECORDS
        count, count_text = self.get_chart_list_total()
        print(f"[ExportDashboard] {label}: {count} records in the default date range")
        if count >= minimum:
            return True, f"{count} records in the default date range."

        self.set_created_from_date(self.CHART_LIST_FALLBACK_FROM_DATE)
        # Validation must show the same date range the export was taken with
        self.chart_list_from_date[key] = self.CHART_LIST_FALLBACK_FROM_DATE
        # Re-read only after the table reloaded with the new date range
        new_count, _ = self.get_chart_list_total(previous_text=count_text)
        print(f"[ExportDashboard] {label}: {new_count} records from {self.CHART_LIST_FALLBACK_FROM_DATE}")
        if new_count >= minimum:
            return True, (f"Default date range had {count} records; changed Created From to "
                          f"{self.CHART_LIST_FALLBACK_FROM_DATE}, now {new_count} records.")

        return False, (f"Only {new_count} records present for Created From {self.CHART_LIST_FALLBACK_FROM_DATE} "
                       f"(less than {minimum}), so the {label} cron export can't be checked.")

    # ---------------------------------------------------------
    # LOGOUT / RE-LOGIN
    # ---------------------------------------------------------
    @staticmethod
    def _is_masquerading(rc):
        return bool(rc.user_role) and rc.user_role != "Cozeva Support"

    # PURPOSE : Close extra tabs, leave masquerade if needed and log out.
    def logout(self, rc):
        while len(self.driver.window_handles) > 1:
            self.driver.switch_to.window(self.driver.window_handles[-1])
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])
        self.original_window = None

        if self._is_masquerading(rc):
            try:
                self.header_nav.switch_back()
            except Exception:
                traceback.print_exc()
        self.driver.get(Config.get_base_url(rc.env) + CozevaLoginPage.LOGOUT_BASE_URL)

        # The logout URL shows a "This action cannot be undone." confirmation page
        if self.is_element_present(self.LOGOUT_CONFIRM_BUTTON, timeout=10):
            self.click_element(self.LOGOUT_CONFIRM_BUTTON, desc="Confirm LOG OUT")
            self.sleep_code(3)

        # After logout the site may land anywhere; open the login page directly
        CozevaLoginPage(self.driver).go_to_login_page(Config.get_base_url(rc.env))
        if not self.is_element_present(CozevaLoginPage.USER_NAME_ELEMENT, timeout=30):
            raise RuntimeError(f"Logout did not complete: login page not shown (URL: {self.driver.current_url})")

    # PURPOSE : Log in again with the same steps as the logged_in_driver fixture (conftest.py).
    def relogin(self, rc, config_assists):
        username = os.environ.get("CS2_RTVS_User")
        password = os.environ.get("CS2_RTVS_Password")
        if not username or not password:
            raise RuntimeError("CS2_RTVS_User / CS2_RTVS_Password environment variables are not set.")

        login_page = CozevaLoginPage(self.driver)
        login_page.go_to_login_page(Config.get_base_url(rc.env))
        login_page.enter_credentials_and_login(username, password)
        login_page.sleep_code(5)

        mfa_page = CozevaMFAPage(self.driver)
        if mfa_page.is_mfa_page_opened():
            mfa_page.wait_for_user_mfa_and_navigation(timeout=180)
            config_assists.update_profile_mfa_time(rc.browser_profile, env=rc.env)

        reason_page = CozevaReasonForLoginPage(self.driver)
        if reason_page.is_reason_page_opened():
            reason_page.enter_reason_select_customer_and_submit(client_id=rc.client_id)
            reason_page.ajax_preloader_wait()

        if self._is_masquerading(rc):
            db = config_assists.db
            self.header_nav.click_user_dropdown_option("Users")
            users_page = CozevaUsersPage(self.driver)
            users_page.filter_search_field(rc.user_name)
            users_page.masquerade_as_user(rc.user_name, signature=db.fetch_tester_signature(),
                                          reason=db.fetch_tester_reason())
            if users_page.is_eula_page_opened():
                users_page.skip_eula()

        rc.base_landing_url = self.driver.current_url
        return True

    # ---------------------------------------------------------
    # EXPORT DASHBOARD
    # ---------------------------------------------------------
    # PURPOSE : Open the Export Dashboard from the sidebar; it opens in a new tab, switch to it.
    def open_export_dashboard(self):
        self.original_window = self.driver.current_window_handle
        existing_windows = list(self.driver.window_handles)

        self._require_sidebar_option(self.EXPORT_DASHBOARD_LINK, "Export Dashboard")
        self._js_click(self.EXPORT_DASHBOARD_LINK)

        try:
            WebDriverWait(self.driver, 20).until(
                lambda d: len(d.window_handles) > len(existing_windows)
            )
        except TimeoutException:
            print("[ExportDashboard] Export Dashboard did not open in a new tab")
            return False

        new_window = [w for w in self.driver.window_handles if w not in existing_windows][0]
        self.driver.switch_to.window(new_window)
        self.ajax_preloader_wait("Opening Export Dashboard")
        return True

    # PURPOSE : Close the Export Dashboard tab and go back to the original tab.
    def close_export_dashboard(self):
        if self.original_window and self.driver.current_window_handle != self.original_window:
            self.driver.close()
            self.driver.switch_to.window(self.original_window)

    # PURPOSE : Close every tab except the original one (also error tabs opened by a failed download).
    def close_dashboard_tabs(self):
        handles = self.driver.window_handles
        keep = self.original_window if self.original_window in handles else handles[0]
        for handle in handles:
            if handle != keep:
                self.driver.switch_to.window(handle)
                self.driver.close()
        self.driver.switch_to.window(keep)

    # PURPOSE : Open the Export Dashboard again from the landing page, logging in first if the session
    # ended. Tries twice; True when the dashboard is open.
    def reopen_export_dashboard(self, rc, config_assists):
        for _ in range(2):
            try:
                self.close_dashboard_tabs()
                self.navigate_to_url(rc.base_landing_url)
                if self.is_element_present(CozevaLoginPage.USER_NAME_ELEMENT, timeout=3):
                    print("[ExportDashboard] Session ended; logging in again")
                    self.relogin(rc, config_assists)
                if self.open_export_dashboard():
                    return True
            except Exception:
                traceback.print_exc()
        return False

    # ---------------------------------------------------------
    # EXPORT DASHBOARD UI CHECKS
    # ---------------------------------------------------------
    DASHBOARD_TITLE = (By.XPATH, "//div[normalize-space(text())='Export Dashboard']")
    DASHBOARD_FAQ_ICON = (By.XPATH, "//i[contains(@class,'faq_data')]")
    DASHBOARD_POPOVER = (By.CSS_SELECTOR, ".popover")
    ACTIVE_EXPORTS_COUNT = (By.ID, "active_exports")
    EXPORTS_COMPLETED_COUNT = (By.ID, "export_completed")
    DASHBOARD_TABLE_HEADERS = (By.XPATH, "//th[contains(@class,'export-dashboard-row')]")
    DASHBOARD_FILTER_ICON = (By.XPATH, "//i[contains(@class,'material-icons') and normalize-space(text())='filter_list']")
    TYPE_FILTER_SELECT = (By.XPATH, "//select[@name='export_type']")
    TYPE_FILTER_INPUT = (By.XPATH, "//select[@name='export_type']/preceding-sibling::input[contains(@class,'select-dropdown')]")
    DASHBOARD_TABLE_JS = "jQuery('#export_dashboard').DataTable()"

    EXPECTED_DASHBOARD_HEADERS = ["Job created on", "Export Name", "Type", "Customer Name", "Status"]
    EXPECTED_TYPE_OPTIONS = ["All", "Annotation", "Audit Log", "Chart List", "Contact Log",
                             "Hospital Activity", "Patients List", "Sticket Log"]
    EXPECTED_FAQ_TEXTS = [
        "Export Dashboard is only available for:",
        "Contact log exports", "Sticket log exports", "Chart List exports", "Audit Log exports",
        "Annotation exports", "Hospital Activity exports", "Patients List exports",
        "Statuses",
        "Queued", "Export process has not started yet, these exports can be deleted.",
        "In progress", "Export job is running.",
        "Success", "Export completed. File is ready for download.",
        "Unsuccessful", "Export failed due to some unexpected error.",
        "Deleted", "Export was manually deleted.",
        "Expired", "Export task has expired.",
    ]

    def check_dashboard_title(self):
        # (ok, message): "Export Dashboard" title shown at the top of the page
        titles = [t for t in self.driver.find_elements(*self.DASHBOARD_TITLE) if t.is_displayed()]
        return bool(titles), ("'Export Dashboard' title is shown at the top of the page." if titles
                              else "'Export Dashboard' title is not shown at the top of the page.")

    def _read_counter(self, locator):
        elements = [e for e in self.driver.find_elements(*locator) if e.is_displayed()]
        text = self._clean_spaces(elements[0].get_attribute("textContent")) if elements else None
        return int(text.replace(",", "")) if text and re.fullmatch(r"[\d,]+", text) else None, text

    def read_dashboard_counters(self):
        # (active, completed, message); a value is None when the counter is missing / not a number
        active, active_text = self._read_counter(self.ACTIVE_EXPORTS_COUNT)
        completed, completed_text = self._read_counter(self.EXPORTS_COMPLETED_COUNT)
        return active, completed, f"Active Exports: '{active_text}', Exports Completed: '{completed_text}'"

    def check_faq_popover(self):
        # (missing texts, popover text): hover the 'i' icon beside the title and read the FAQ popover
        icon = self._first_visible(self.DASHBOARD_FAQ_ICON, timeout=20)
        self.scroll_to_view(icon)

        def popover_text():
            shown = [p for p in self.driver.find_elements(*self.DASHBOARD_POPOVER) if p.is_displayed()]
            return shown[-1].get_attribute("innerText") if shown else ""

        ActionChains(self.driver).move_to_element(icon).pause(1).perform()
        try:
            WebDriverWait(self.driver, 5).until(lambda d: popover_text().strip())
        except TimeoutException:
            # Some popovers open on click instead of hover
            self.driver.execute_script("arguments[0].click();", icon)
            try:
                WebDriverWait(self.driver, 5).until(lambda d: popover_text().strip())
            except TimeoutException:
                return list(self.EXPECTED_FAQ_TEXTS), ""

        text = popover_text()
        shown = self._norm(text)
        missing = [t for t in self.EXPECTED_FAQ_TEXTS if self._norm(t) not in shown]

        # Close the popover so it does not cover the filter icon
        try:
            ActionChains(self.driver).move_to_element(self._first_visible(self.DASHBOARD_TITLE, timeout=5)).perform()
            if popover_text().strip():
                self.driver.execute_script("arguments[0].click();", icon)
        except Exception:
            traceback.print_exc()
        return missing, self._clean_spaces(text)

    def get_dashboard_headers(self):
        # Visible column headers of the Export Dashboard table (empty delete column left out)
        headers = [self._clean_spaces(h.get_attribute("textContent"))
                   for h in self.driver.find_elements(*self.DASHBOARD_TABLE_HEADERS) if h.is_displayed()]
        return [h for h in headers if h]

    def _dashboard_draw(self, action_js, timeout=60):
        # Run a DataTables action and wait until the table has redrawn
        self.driver.execute_script(
            f"window.__rtvsDrawn = false; var t = {self.DASHBOARD_TABLE_JS};"
            "t.one('draw.dt', function () { window.__rtvsDrawn = true; });" + action_js)
        WebDriverWait(self.driver, timeout).until(lambda d: d.execute_script("return window.__rtvsDrawn === true;"))
        self.sleep_code(0.5)

    def _current_page_statuses(self):
        # Status cell text of every data row on the current dashboard page
        return self.driver.execute_script(
            "return Array.from(document.querySelectorAll('#export_dashboard tbody tr'))"
            ".filter(r => r.querySelectorAll('td').length > 1)"
            ".map(r => { var s = r.querySelector('.status-info'); return (s || r).innerText; });")

    @staticmethod
    def _parse_status(text):
        # Same parsing as get_row_status: "<icon>\nSuccess\n100%" -> ("Success", 100)
        percent_match = re.search(r"(\d+)\s*%", text or "")
        lines = [l.strip() for l in (text or "").split("\n") if l.strip() and "%" not in l]
        return (lines[-1] if lines else ""), (int(percent_match.group(1)) if percent_match else 0)

    DASHBOARD_INFO = (By.ID, "export_dashboard_info")
    # DataTables "Next" pager button of the dashboard table
    DASHBOARD_NEXT_PAGE = (By.XPATH, "//*[@id='export_dashboard_next' or "
                                     "(contains(@class,'paginate_button') and contains(@class,'next'))]")
    NO_ACTIVE_WAIT_SECONDS = 10 * 60   # max wait for running exports to finish before counting
    MAX_DASHBOARD_PAGES = 1000         # safety stop for the page loop

    def _page_info(self):
        return self.driver.execute_script(
            f"try {{ return {self.DASHBOARD_TABLE_JS}.page.info(); }} catch (e) {{ return null; }}") or {}

    def _first_row_signature(self):
        return self.driver.execute_script(
            "var r = document.querySelector('#export_dashboard tbody tr'); return r ? r.innerText : '';")

    def _next_page_button(self):
        # Visible, enabled "Next" pager button, or None on the last page
        for button in self.driver.find_elements(*self.DASHBOARD_NEXT_PAGE):
            if not button.is_displayed():
                continue
            classes = (button.get_attribute("class") or "") + " " + \
                (self.driver.execute_script("return arguments[0].parentElement.className;", button) or "")
            if "disabled" not in classes and button.get_attribute("aria-disabled") != "true":
                return button
        return None

    def _go_to_next_page(self):
        # Move to the next page. False when there is no next page (last page reached)
        before_sig = self._first_row_signature()
        before_page = self._page_info().get("page")
        button = self._next_page_button()
        if button is not None:
            self.driver.execute_script(
                f"window.__rtvsDrawn = false; {self.DASHBOARD_TABLE_JS}.one('draw.dt', function () {{ window.__rtvsDrawn = true; }});")
            self.driver.execute_script("arguments[0].click();", button)
        else:
            info = self._page_info()
            if not info or info.get("page", 0) >= info.get("pages", 1) - 1:
                return False
            self._dashboard_draw("t.page('next').draw('page');")
        try:
            WebDriverWait(self.driver, 60).until(lambda d: d.execute_script("return window.__rtvsDrawn === true;"))
        except TimeoutException:
            pass
        self.sleep_code(0.5)
        # Moved only if the page number or the rows changed
        return self._page_info().get("page") != before_page or self._first_row_signature() != before_sig

    # PURPOSE : Wait (reloading the dashboard) until no export is running. Returns (active count, waited seconds).
    def wait_for_no_active_exports(self, timeout=None):
        timeout = self.NO_ACTIVE_WAIT_SECONDS if timeout is None else timeout
        start = time.time()
        while True:
            active, _, _ = self.read_dashboard_counters()
            if active == 0 or time.time() - start >= timeout:
                return active, int(time.time() - start)
            print(f"[ExportDashboard] {active} exports still running; reloading the dashboard in 30 s")
            time.sleep(30)
            self.driver.refresh()
            self.ajax_preloader_wait("Reloading Export Dashboard")

    # PURPOSE : Go through ALL pages of the Export Dashboard (Next until the last page) and count rows.
    # Returns (success rows, total rows, {status: count}, pages visited, table info text).
    def count_dashboard_exports(self):
        if not self._page_info():
            raise RuntimeError("Export Dashboard table (#export_dashboard) is not available")
        if self._page_info().get("page", 0) != 0:
            self._dashboard_draw("t.page(0).draw('page');")

        success = total = pages = 0
        by_status = {}
        while pages < self.MAX_DASHBOARD_PAGES:
            pages += 1
            for text in self._current_page_statuses():
                status, _ = self._parse_status(text)
                total += 1
                by_status[status or "(blank)"] = by_status.get(status or "(blank)", 0) + 1
                if status == self.SUCCESS_STATUS:
                    success += 1
            print(f"[ExportDashboard] Counted page {pages}: {total} rows so far")
            if not self._go_to_next_page():
                break

        infos = [e for e in self.driver.find_elements(*self.DASHBOARD_INFO) if e.is_displayed()]
        info_text = self._clean_spaces(infos[0].text) if infos else ""
        if pages > 1:
            self._dashboard_draw("t.page(0).draw('page');")  # back to the first page
        return success, total, by_status, pages, info_text

    def open_dashboard_filter(self):
        # Click the filter icon; True when the filter panel (Type dropdown) is shown
        icon = self._first_visible(self.DASHBOARD_FILTER_ICON, timeout=20)
        self.click_element(icon, desc="Export Dashboard filter icon")
        try:
            self._first_visible(self.TYPE_FILTER_INPUT, timeout=10)
            return True
        except TimeoutException:
            return False

    def get_type_filter_options(self):
        select = self.find_element(self.TYPE_FILTER_SELECT, timeout=10)
        return [self._clean_spaces(o.get_attribute("textContent"))
                for o in select.find_elements(By.TAG_NAME, "option")]

    def apply_type_filter(self, type_name):
        # Pick the type in the Type dropdown and click Apply; waits for the table to reload
        self.click_element(self._first_visible(self.TYPE_FILTER_INPUT), desc="Type dropdown")
        options = self._first_visible(self.TYPE_FILTER_INPUT).get_attribute("data-target")
        choices = [li for li in self.driver.find_elements(By.XPATH, f"//ul[@id='{options}']/li") if li.is_displayed()]
        choice = next((li for li in choices if self._norm(li.get_attribute("textContent")) == self._norm(type_name)), None)
        if choice is not None:
            self.click_element(choice, desc=f"Type option {type_name}")
        else:
            # Dropdown list did not open: set the underlying <select> directly
            self.driver.execute_script(
                "var s = arguments[0]; for (var o of s.options) { if (o.text.trim() === arguments[1]) { s.value = o.value; } }"
                "s.dispatchEvent(new Event('change', {bubbles: true}));",
                self.find_element(self.TYPE_FILTER_SELECT), type_name)

        apply_button = self._first_visible(self.FILTER_APPLY_BUTTON)
        # Wait for the table redraw that Apply triggers
        self.driver.execute_script(
            f"window.__rtvsDrawn = false; {self.DASHBOARD_TABLE_JS}.one('draw.dt', function () {{ window.__rtvsDrawn = true; }});")
        self.click_element(apply_button, desc="Filter Apply")
        WebDriverWait(self.driver, 60).until(lambda d: d.execute_script("return window.__rtvsDrawn === true;"))
        self.ajax_preloader_wait(f"Filtering Export Dashboard by {type_name}")

    def get_visible_row_types(self):
        # Type column of every data row currently shown
        type_idx = self._dashboard_column_indices()["type"]
        if type_idx == -1:
            raise RuntimeError("'Type' column not found on the Export Dashboard")
        types = []
        for row in self.driver.find_elements(By.XPATH, "//table[@id='export_dashboard']/tbody/tr"):
            cells = self.find_elements(self.GET_TD_TAGS_LOCATOR, root=row)
            if len(cells) > type_idx and row.is_displayed():
                types.append(self._clean_spaces(cells[type_idx].get_attribute("textContent")))
        return types

    def _dashboard_column_indices(self):
        headers = [self._norm(h.text) for h in self.find_elements(self.DASHBOARD_HEADERS, timeout=30)]
        return {
            name: headers.index(name) if name in headers else -1
            for name in ("job created on", "export name", "type", "customer name", "status")
        }

    @classmethod
    def _is_cron(cls, key):
        cfg = cls.ALL_EXPORTS[key]
        return cfg.get("cron", cfg["chart_list"])

    def _search_export_row(self, key, customer, requested_at):
        # Returns (row, job_time_text) of the row closest to requested_at, or (None, "")
        cfg = self.ALL_EXPORTS[key]
        cols = self._dashboard_column_indices()
        if cols["type"] == -1 or cols["job created on"] == -1:
            raise RuntimeError("'Type' / 'Job created on' column not found on the Export Dashboard")

        best, best_diff, best_time = None, None, ""
        print(f"[ExportDashboard] Looking for {cfg['label']} requested at {requested_at}")
        for row in self.find_elements(self.DASHBOARD_ROWS, timeout=30):
            cells = self.find_elements(self.GET_TD_TAGS_LOCATOR, root=row)

            def cell(name):
                idx = cols[name]
                return self._norm(cells[idx].text) if 0 <= idx < len(cells) else ""

            if cell("type") != self._norm(cfg["type"]):
                continue
            # Exports sharing a Type (Chart List, Audit Log, Annotation, Patients List) are told apart by
            # the Export Name prefix; logs have no prefix
            if cfg["name_prefix"] and not cell("export name").startswith(self._norm(cfg["name_prefix"])):
                continue
            if customer and cols["customer name"] != -1 and cell("customer name") != self._norm(customer):
                continue
            if row.id in self.claimed_rows:
                continue  # already matched to another export of the same Type

            # "Job created on" cell: "01/20/2026 17:34:01" + username on the next line
            job_times = self._extract_datetimes(cell("job created on"))
            if not job_times or not job_times[0][1]:
                continue
            job_time = job_times[0][0]
            offset = (job_time - requested_at).total_seconds()
            print(f"[ExportDashboard]   candidate: '{cell('export name')}' job created {job_time} ({offset:+.0f}s)")

            if self._is_cron(key):
                # Cron exports run on the next cron slot: first job created at/after the request time
                if offset < -self.JOB_TIME_TOLERANCE_SECONDS:
                    continue
                diff = offset
            else:
                # Logs: job created at the request time
                diff = abs(offset)
                if diff > self.JOB_TIME_TOLERANCE_SECONDS:
                    continue
            if best_diff is None or diff < best_diff:
                best, best_diff = row, diff
                best_time = f"{job_time.strftime('%m/%d/%Y %H:%M:%S')} (Export Name: '{cell('export name')}')"
        return best, best_time

    # PURPOSE : Export Dashboard row of the export requested in THIS run: same Type, Export Name prefix,
    # Customer Name, and "Job created on" within JOB_TIME_TOLERANCE_SECONDS of the request time.
    # Returns (row WebElement or None, message).
    def find_export_row(self, key, customer=None):
        requested_at = self.trigger_times.get(key)
        if requested_at is None:
            return None, "Request time not recorded for this export."
        requested_text = requested_at.strftime("%m/%d/%Y %H:%M:%S")

        row, job_time = self._search_export_row(key, customer, requested_at)
        if row is None:
            # The table is sorted by "Job created on"; flip the sort in case this run's rows are not loaded yet
            headers = [h for h in self.driver.find_elements(*self.DASHBOARD_JOB_CREATED_HEADER) if h.is_displayed()]
            if headers:
                self.click_element(headers[0], desc="Sort by Job created on")
                self.ajax_preloader_wait("Re-sorting Export Dashboard")
                self.sleep_code(1)
                row, job_time = self._search_export_row(key, customer, requested_at)

        if row is None:
            when = ("in a cron run after" if self._is_cron(key) else "at")
            return None, (f"The {self.ALL_EXPORTS[key]['label']} export requested at {requested_text} "
                          f"has not appeared on the Export Dashboard yet (looked for a job created {when} "
                          f"that time).")
        self.claimed_rows.add(row.id)
        return row, f"Requested at {requested_text}, job created on {job_time}."

    # PURPOSE : Status of a dashboard row, read once (no refresh). Returns (status, percent).
    def get_row_status(self, row):
        infos = self.find_elements(self.ROW_STATUS_INFO, root=row)
        text = infos[0].text if infos else row.text
        percent_match = re.search(r"(\d+)\s*%", text)
        percent = int(percent_match.group(1)) if percent_match else 0
        # Status cell lines look like: <icon name> / Success / 100%
        lines = [l.strip() for l in text.split("\n") if l.strip() and "%" not in l]
        return (lines[-1] if lines else ""), percent

    def is_row_successful(self, row):
        status, percent = self.get_row_status(row)
        return status == self.SUCCESS_STATUS and percent >= 100, status, percent

    def is_failed_status(self, status):
        return self._norm(status) in self.FAILED_STATUSES

    # ---------------------------------------------------------
    # DOWNLOAD
    # ---------------------------------------------------------
    # PURPOSE : Empty the lane download folder once, before the batch of downloads.
    def clear_download_dir(self):
        self.download_dir.mkdir(parents=True, exist_ok=True)
        for old_file in self.download_dir.glob("*.csv"):
            try:
                old_file.unlink()
            except Exception:
                pass

    # PURPOSE : Click the download icon of a dashboard row and save the file as <key>.csv.
    def download_row_csv(self, row, key, timeout=300, start_timeout=30):
        before = set(self.download_dir.iterdir()) if self.download_dir.exists() else set()
        links = self.find_elements(self.ROW_DOWNLOAD_LINK, root=row)
        if not links:
            print(f"[ExportDashboard] No download link in the {key} row")
            return None
        self.scroll_to_view(links[0])
        self.click_element(links[0], desc=f"{key} download link")

        if not self._download_started(before, start_timeout):
            # The first click sometimes does not start the download; click again with JavaScript
            print(f"[ExportDashboard] {key}: download did not start within {start_timeout}s, clicking again")
            self.driver.execute_script("arguments[0].click();", links[0])
            if not self._download_started(before, start_timeout):
                print(f"[ExportDashboard] {key}: download did not start after a second click")
                return None

        downloaded = self._wait_for_new_csv({p for p in before if p.suffix == ".csv"}, timeout)
        if not downloaded:
            return None
        print(f"[ExportDashboard] {key}: downloaded '{downloaded.name}' "
              f"(link: {links[0].get_attribute('href')})")
        self.last_downloaded_name = downloaded.name
        target = self.download_dir / f"{key}.csv"
        if target.exists():
            target.unlink()
        return downloaded.rename(target)

    def _download_started(self, before, timeout):
        # True once any new file (finished .csv or in-progress .crdownload/.tmp) shows up
        end = time.time() + timeout
        while time.time() < end:
            if self.download_dir.exists() and any(p not in before for p in self.download_dir.iterdir()):
                return True
            time.sleep(1)
        return False

    def _wait_for_new_csv(self, before, timeout=300):
        start = time.time()
        while time.time() - start < timeout:
            new_files = [f for f in self.download_dir.glob("*.csv") if f not in before]
            if new_files:
                newest = max(new_files, key=lambda p: p.stat().st_ctime)
                if not newest.with_suffix(newest.suffix + ".crdownload").exists():
                    size1 = newest.stat().st_size
                    time.sleep(1)
                    if size1 == newest.stat().st_size:
                        return newest
            time.sleep(1)

        print(f"[ExportDashboard] CSV download timed out after {timeout}s in {self.download_dir}")
        return None

    # ---------------------------------------------------------
    # VALIDATION
    # ---------------------------------------------------------
    @classmethod
    def has_validation_rules(cls, key):
        return bool(cls.ALL_EXPORTS[key]["compare"])

    # PURPOSE : Open the page the export came from and compare the first rows of the CSV with its table.
    # Returns (result_matrix, evidence_file_path).
    def validate_export_file(self, key, file_path, sample_size=10):
        cfg = self.ALL_EXPORTS[key]
        if not cfg["compare"]:
            raise ValueError(f"No validation rules configured for '{cfg['label']}'")

        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"CSV file not found: {file_path}")

        if cfg["compare"] == "_check_has_data":
            # Audit Log / Annotation: no UI table to compare with, the file only has to contain data
            evidence_rows = []
            result = self._check_has_data(file_path, evidence_rows)
            return result, self._write_evidence_file(evidence_rows, f"{key}_validation_evidence.csv")

        # Chart lists match rows on Task#, so they need the whole file, not just the first rows
        header_names, rows_sample = self._read_csv_sample(
            file_path, cfg["headers"], None if cfg["chart_list"] else sample_size
        )

        self.open_export_page(key)
        if key in self.chart_list_from_date:
            self.set_created_from_date(self.chart_list_from_date[key])

        evidence_rows = []
        result = getattr(self, cfg["compare"])(header_names, rows_sample, evidence_rows)

        evidence_file = self._write_evidence_file(evidence_rows, f"{key}_validation_evidence.csv")
        return result, evidence_file

    @staticmethod
    def _read_csv_sample(file_path, include_headers, sample_size):
        with file_path.open("r", encoding="utf-8", newline="") as f:
            sample = f.read(4096)
            f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample)
            except Exception:
                dialect = csv.excel

            reader = csv.reader(f, dialect)
            headers = next(reader)
            # Match header names ignoring case, spaces and symbols ("Task #" == "Task#")
            key = lambda h: re.sub(r"[^0-9a-z]", "", (h or "").lower())
            raw_keys = [key(h) for h in headers]

            selected_indices = [
                raw_keys.index(key(h))
                for h in include_headers
                if key(h) in raw_keys
            ]
            header_names = [headers[i] for i in selected_indices]

            rows_sample = []
            for row in reader:
                rows_sample.append([row[i] if i < len(row) else "" for i in selected_indices])
                if sample_size and len(rows_sample) >= sample_size:
                    break

        return header_names, rows_sample

    def _write_evidence_file(self, evidence_rows, filename):
        reports_dir = Config.get_reports_dir()
        reports_dir.mkdir(parents=True, exist_ok=True)
        evidence_file = reports_dir / filename

        def write(path):
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=["Column", "CSV Value", "UI Value", "Match"])
                writer.writeheader()
                writer.writerows(evidence_rows)

        try:
            write(evidence_file)
        except PermissionError:
            # File is locked (e.g. the previous evidence file is still open in Excel): save under a new name
            evidence_file = evidence_file.with_name(f"{evidence_file.stem}_{datetime.now():%Y%m%d_%H%M%S}.csv")
            write(evidence_file)

        print(f"[ExportDashboard] Evidence written to {evidence_file}")
        return evidence_file

    def _compare_contact(self, headers, rows, evidence_rows):
        table = self.find_element(self.CONTACT_LOG_TABLE, timeout=30)
        ui_header_norms = [
            self._normalize_loose(h.text) for h in self.find_elements(self.TABLE_HEADERS, root=table)
        ]

        mapping = []
        for h in headers:
            ui_col = self.CONTACT_HEADER_MAP.get(h)
            mapping.append(ui_header_norms.index(ui_col) if ui_col in ui_header_norms else -1)

        ui_rows = self.find_elements(self.TABLE_ROWS, root=table)
        result_matrix = []

        for i, csv_row in enumerate(rows):
            if i >= len(ui_rows):
                break
            ui_cells = self.find_elements(self.GET_TD_TAGS_LOCATOR, root=ui_rows[i])
            result_row = []

            for j, csv_val in enumerate(csv_row):
                idx = mapping[j]
                if idx == -1:
                    result_row.append({"column": headers[j], "csv_value": csv_val, "ui_value": "N/A", "match": True})
                    continue

                ui_val = self.normalize_ui_value(ui_cells[idx].text.strip()) if idx < len(ui_cells) else ""
                csv_clean = self._normalize_loose(csv_val)
                ui_clean = self._normalize_loose(ui_val)
                is_match = csv_clean in ui_clean or ui_clean in csv_clean

                evidence_rows.append({"Column": headers[j], "CSV Value": csv_val, "UI Value": ui_val, "Match": is_match})
                result_row.append({"column": headers[j], "csv_value": csv_val, "ui_value": ui_val, "match": is_match})

            result_matrix.append(result_row)

        return result_matrix

    def _compare_sticket(self, headers, rows, evidence_rows):
        table = self.find_element(self.STICKET_LOG_TABLE, timeout=30)
        ui_headers = [h.text.strip().lower() for h in self.find_elements(self.TABLE_HEADERS, root=table)]

        mapping = [ui_headers.index(h.lower()) if h.lower() in ui_headers else -1 for h in headers]

        ui_rows = self.find_elements(self.TABLE_ROWS, root=table)
        result_matrix = []

        for i, csv_row in enumerate(rows):
            if i >= len(ui_rows):
                break
            ui_cells = self.find_elements(self.GET_TD_TAGS_LOCATOR, root=ui_rows[i])
            result_row = []

            for j, csv_val in enumerate(csv_row):
                idx = mapping[j]
                if idx == -1:
                    evidence_rows.append({"Column": headers[j], "CSV Value": csv_val, "UI Value": "HEADER NOT MAPPED", "Match": False})
                    result_row.append({"column": headers[j], "csv_value": csv_val, "ui_value": "N/A", "match": True})
                    continue

                ui_val = self.normalize_ui_value(ui_cells[idx].text.strip()) if idx < len(ui_cells) else ""
                if headers[j].strip().lower() == "latest note":
                    # Compare only the note text, ignoring the "- Sent by <name>" suffix
                    csv_cmp = self._strip_sent_by(csv_val)
                    ui_cmp = self._strip_sent_by(ui_val)
                else:
                    csv_cmp, ui_cmp = csv_val, ui_val
                # Collapse repeated/non-breaking spaces, which the UI renders as a single space
                is_match = (
                    re.sub(r"\s+", " ", csv_cmp).strip().lower()
                    == re.sub(r"\s+", " ", ui_cmp).strip().lower()
                )

                evidence_rows.append({"Column": headers[j], "CSV Value": csv_val, "UI Value": ui_val, "Match": is_match})
                result_row.append({"column": headers[j], "csv_value": csv_val, "ui_value": ui_val, "match": is_match})

            result_matrix.append(result_row)

        return result_matrix

    def _compare_hospital(self, headers, rows, evidence_rows):
        # Admit Date / Discharge Date / Upload Date & Time  -> UI columns with the same name
        # Previous Discharge Date                           -> hover text of the readmission tag (single value)
        # Appointment Date ("a | b" in CSV)                 -> hover text of the appointment tag
        #                                                      (entries separated by a blank line; order may differ)
        table = self.find_element(self.HOSPITAL_ACTIVITY_LOG_TABLE, timeout=30)
        ui_headers = [
            re.sub(r"\s+", " ", h.text).strip().lower()
            for h in self.find_elements(self.TABLE_HEADERS, root=table)
        ]

        ui_rows = self.find_elements(self.TABLE_ROWS, root=table)
        result_matrix = []

        for i, csv_row in enumerate(rows):
            if i >= len(ui_rows):
                break
            ui_row = ui_rows[i]
            ui_cells = self.find_elements(self.GET_TD_TAGS_LOCATOR, root=ui_row)
            result_row = []

            for j, csv_val in enumerate(csv_row):
                column = headers[j]
                csv_dts = self._extract_datetimes(csv_val)

                if column in self.HOSPITAL_DIRECT_COLUMNS:
                    idx = ui_headers.index(column.lower()) if column.lower() in ui_headers else -1
                    if idx == -1:
                        evidence_rows.append({"Column": column, "CSV Value": csv_val, "UI Value": "HEADER NOT MAPPED", "Match": False})
                        result_row.append({"column": column, "csv_value": csv_val, "ui_value": "HEADER NOT MAPPED", "match": False})
                        continue
                    ui_val = self._cell_own_text(ui_cells[idx]) if idx < len(ui_cells) else ""
                    ui_val = re.sub(r"\s*\n\s*", "\n", ui_val)
                    ui_dts = self._extract_datetimes(ui_val)
                    if self._is_blank_value(csv_val) and self._is_blank_value(ui_val):
                        is_match = True
                    elif csv_dts or ui_dts:
                        # Cell may hold extra lines; compare the first date-time on each side
                        is_match = bool(csv_dts and ui_dts) and self._same_datetime(csv_dts[0], ui_dts[0])
                    else:
                        is_match = self._normalize_loose(csv_val) == self._normalize_loose(self.normalize_ui_value(ui_val))

                elif column == "Previous Discharge Date":
                    # Single value: date-time shown when hovering the readmission tag
                    ui_val = self._row_tag_hover_text(ui_row, self.ROW_READMISSION_TAG)
                    ui_dts = self._extract_datetimes(ui_val)
                    if csv_dts or ui_dts:
                        is_match = bool(csv_dts and ui_dts) and self._same_datetime(csv_dts[0], ui_dts[0])
                    else:
                        # No previous discharge in the export and no readmission tag in the UI
                        is_match = True

                elif column == "Appointment Date":
                    # Tooltip lists records separated by a blank line; export joins them with "|".
                    # Order can differ, so compare the distinct date-times as sets (provider names ignored).
                    ui_val = self._row_tag_hover_text(ui_row, self.ROW_APPOINTMENT_TAG)
                    ui_dts = self._extract_datetimes(ui_val)
                    is_match = self._datetime_sets_match(csv_dts, ui_dts)

                else:
                    ui_val = "N/A"
                    is_match = True

                evidence_rows.append({"Column": column, "CSV Value": csv_val, "UI Value": ui_val, "Match": is_match})
                result_row.append({"column": column, "csv_value": csv_val, "ui_value": ui_val, "match": is_match})

            result_matrix.append(result_row)

        return result_matrix

    # ---------------------------------------------------------
    # AUDIT LOG / ANNOTATION VALIDATION
    # ---------------------------------------------------------
    # PURPOSE : The export must have a header row AND at least one data row (not empty, not header only).
    def _check_has_data(self, file_path, evidence_rows):
        with Path(file_path).open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            data_rows = sum(1 for row in reader if any(str(v).strip() for v in row))

        if not header or not any(h.strip() for h in header):
            csv_value, ok = "Empty file (no header row)", False
        else:
            csv_value, ok = f"{len(header)} columns, {data_rows} data rows", data_rows > 0
        expected = "Header row + at least 1 data row"
        evidence_rows.append({"Column": "File contents", "CSV Value": csv_value, "UI Value": expected, "Match": ok})
        return [[{"column": "File contents", "csv_value": csv_value, "ui_value": expected, "match": ok}]]

    # ---------------------------------------------------------
    # PATIENT LIST VALIDATION
    # ---------------------------------------------------------
    PATIENT_LIST_TABLE = (By.XPATH, "//table[.//tbody/tr/td]")

    @staticmethod
    def _split_values(value):
        # "Medicare, Commercial" / "Medicare\nCommercial" / "A | B" -> {"medicare", "commercial"}
        return {v.strip().lower() for v in re.split(r"[\n,|;]+", str(value or "")) if v.strip()}

    def _match_patient_list_value(self, column, csv_val, ui_val):
        csv_clean, ui_clean = self._clean_spaces(csv_val), self._clean_spaces(ui_val)
        if self._is_blank_value(csv_clean) or self._is_blank_value(ui_clean):
            return self._is_blank_value(csv_clean) and self._is_blank_value(ui_clean)
        if self._norm(column) == "dob":
            csv_dts, ui_dts = self._extract_datetimes(csv_clean), self._extract_datetimes(ui_clean)
            return bool(csv_dts and ui_dts) and csv_dts[0][0].date() == ui_dts[0][0].date()
        if re.fullmatch(r"\d+", csv_clean) and re.fullmatch(r"\d+", ui_clean):
            return int(csv_clean) == int(ui_clean)
        # Multi-value cells: same values regardless of order / separator (split before line breaks are collapsed)
        return ({self._clean_spaces(v) for v in self._split_values(csv_val)}
                == {self._clean_spaces(v) for v in self._split_values(ui_val)})

    # PURPOSE : Compare DOB, Product and Care Gap of the first CSV rows with the same rows of the UI table
    # (UI columns by position, see PATIENT_LIST_UI_COLUMNS; rows compared in order).
    def _compare_patient_list(self, headers, rows, evidence_rows, sample_size=10):
        table = self._first_visible(self.PATIENT_LIST_TABLE, timeout=60)
        ui_rows = [r for r in self.find_elements(self.TABLE_ROWS, root=table)
                   if len(self.find_elements(self.GET_TD_TAGS_LOCATOR, root=r)) > 1][:sample_size]
        positions = {self._alnum_key(k): v for k, v in self.PATIENT_LIST_UI_COLUMNS.items()}
        result_matrix = []

        for i, csv_row in enumerate(rows[:len(ui_rows)]):
            ui_cells = self.find_elements(self.GET_TD_TAGS_LOCATOR, root=ui_rows[i])
            result_row = []
            for j, column in enumerate(headers):
                label = f"{column} (row {i + 1})"
                pos = positions.get(self._alnum_key(column))
                if not pos or pos > len(ui_cells):
                    ui_val, is_match = "COLUMN NOT FOUND", False
                else:
                    ui_val = (ui_cells[pos - 1].get_attribute("innerText") or "").strip()
                    is_match = self._match_patient_list_value(column, csv_row[j], ui_val)
                evidence_rows.append({"Column": label, "CSV Value": csv_row[j], "UI Value": ui_val, "Match": is_match})
                result_row.append({"column": label, "csv_value": csv_row[j], "ui_value": ui_val, "match": is_match})
            result_matrix.append(result_row)

        if not ui_rows:
            evidence_rows.append({"Column": "UI rows", "CSV Value": len(rows), "UI Value": "NO ROWS", "Match": False})
            result_matrix.append([{"column": "UI rows", "csv_value": len(rows), "ui_value": "NO ROWS", "match": False}])
        return result_matrix

    # ---------------------------------------------------------
    # CHART LIST VALIDATION
    # ---------------------------------------------------------
    @staticmethod
    def _alnum_key(value):
        # "Task #" / "Task#" / "task" -> "task"; "Review 1" -> "review1"
        return re.sub(r"[^0-9a-z]", "", str(value or "").lower())

    @staticmethod
    def _clean_spaces(value):
        # Collapse repeated / non-breaking spaces and line breaks, drop the "·" separator
        return re.sub(r"\s+", " ", str(value or "").replace("·", " ")).strip()

    def _row_task_id(self, row):
        # Task# of a chart list row: data-ajaxdata.task_id of the task link, else the link text
        links = self.find_elements(self.ROW_TASK_LINK, root=row)
        if not links:
            return ""
        try:
            task_id = json.loads(links[0].get_attribute("data-ajaxdata") or "{}").get("task_id")
            if task_id:
                return str(task_id)
        except (ValueError, AttributeError):
            pass
        return self._clean_spaces(links[0].get_attribute("textContent"))

    def _chart_list_ui_value(self, csv_column, cell):
        if csv_column in self.CHART_LIST_DATE_LINE_COLUMNS:
            # Submitter / Review cells: status, comment, "<date> ·", name -> only the date line
            date_lines = self.find_elements(self.CELL_DATE_LINE, root=cell)
            if date_lines:
                return self._clean_spaces(date_lines[0].get_attribute("textContent"))
        return self._clean_spaces(cell.get_attribute("innerText") or cell.text)

    def _sub_column_value(self, cell, sub_cls):
        # Value of a sub-column inside a combined cell: the element with the same class as its
        # sub-heading (e.g. "chart_chase_col_date"); otherwise the first date in the cell
        parts = [self._clean_spaces(e.get_attribute("textContent"))
                 for e in self.find_elements((By.CSS_SELECTOR, f".{sub_cls}"), root=cell)]
        parts = [p for p in parts if p]
        if parts:
            return " | ".join(parts)
        dts = self._extract_datetimes(cell.get_attribute("textContent"))
        return f"{dts[0][0]:%m/%d/%Y}" if dts else ""

    def _match_chart_list_value(self, csv_column, csv_val, ui_val):
        csv_clean = self._clean_spaces(csv_val)
        ui_clean = self._clean_spaces(ui_val)

        if self._norm(csv_column) == "measurement year":
            # Export must hold the year only (YYYY), equal to the year of the UI "Created On" date
            ui_dts = self._extract_datetimes(ui_clean)
            return bool(re.fullmatch(r"\d{4}", csv_clean)) and bool(ui_dts) and int(csv_clean) == ui_dts[0][0].year

        ui_blank = ui_clean.upper() in ("", "-", "N/A", "NA")
        if csv_clean in ("", "-"):
            if ui_blank:
                # e.g. Review 2 is N/A in the UI and blank in the export
                return True
            # Review not started yet: "New" in the UI with no date, blank in the export
            is_review = self._norm(csv_column) in {self._norm(c) for c in self.CHART_LIST_REVIEW_COLUMNS}
            return (is_review and not self._extract_datetimes(ui_clean)
                    and bool(re.search(r"\bnew\b", ui_clean, re.IGNORECASE)))
        if ui_blank:
            return False

        csv_dts = self._extract_datetimes(csv_clean)
        ui_dts = self._extract_datetimes(ui_clean)
        if csv_dts and ui_dts:
            # Date only, or date + time when both sides have the time
            if self._norm(csv_column) == "service date":
                # A combined AWV cell can list several service lines: any of them may match
                return any(self._same_datetime(csv_dts[0], u) for u in ui_dts)
            return self._same_datetime(csv_dts[0], ui_dts[0])
        return self._norm(csv_clean) == self._norm(ui_clean)

    # PURPOSE : For the first rows of the chart list table, find the CSV row with the same Task#
    # and compare Service Date, Submitter date, Review 1/2/3 date, Created On and Measurement Year.
    def _compare_chart_list(self, headers, rows, evidence_rows, sample_size=10):
        task_key = self._alnum_key(self.CHART_LIST_TASK_HEADER)
        csv_task_idx = next((i for i, h in enumerate(headers) if self._alnum_key(h) == task_key), -1)
        if csv_task_idx == -1:
            raise ValueError(f"'{self.CHART_LIST_TASK_HEADER}' column not found in the export")
        csv_by_task = {self._alnum_key(r[csv_task_idx]): r for r in rows}

        table = self._first_visible(self.CHART_LIST_TABLE, timeout=30)
        # textContent, not .text: .text is empty for header cells scrolled out of view
        header_cells = self.find_elements(self.TABLE_HEADERS, root=table)
        ui_headers = [self._alnum_key(h.get_attribute("textContent")) for h in header_cells]
        # Sub-headings of combined columns: name -> (column index, sub-heading class)
        # e.g. AWV "Service Date" -> (2, "chart_chase_col_date")
        sub_headers = {}
        for idx, th in enumerate(header_cells):
            for sub in self.find_elements(self.CHART_LIST_SUB_HEADERS, root=th):
                cls = next((c for c in (sub.get_attribute("class") or "").split() if c.startswith("chart_chase_col_")), None)
                name = self._alnum_key(sub.get_attribute("textContent"))
                if cls and name and name not in ui_headers:
                    sub_headers.setdefault(name, (idx, cls))

        column_map = {self._norm(k): v for k, v in self.CHART_LIST_COLUMN_MAP.items()}
        result_matrix = []

        for ui_row in self.find_elements(self.TABLE_ROWS, root=table)[:sample_size]:
            task = self._row_task_id(ui_row)
            if not task:
                continue  # "No data" / placeholder row
            ui_cells = self.find_elements(self.GET_TD_TAGS_LOCATOR, root=ui_row)
            csv_row = csv_by_task.get(self._alnum_key(task))
            result_row = []

            if csv_row is None:
                evidence_rows.append({"Column": f"Task# {task}", "CSV Value": "NOT IN EXPORT", "UI Value": task, "Match": False})
                result_row.append({"column": "Task#", "csv_value": "NOT IN EXPORT", "ui_value": task, "match": False})
                result_matrix.append(result_row)
                continue

            for j, csv_column in enumerate(headers):
                if j == csv_task_idx:
                    continue
                label = f"{csv_column} (Task# {task})"
                csv_val = csv_row[j]
                ui_column = column_map.get(self._norm(csv_column))
                ui_key = self._alnum_key(ui_column) if ui_column else ""
                sub_cls = None
                if ui_key in ui_headers:
                    ui_idx = ui_headers.index(ui_key)
                elif ui_key in sub_headers:
                    ui_idx, sub_cls = sub_headers[ui_key]
                else:
                    ui_idx = -1

                if ui_idx == -1 or ui_idx >= len(ui_cells):
                    ui_val, is_match = "HEADER NOT MAPPED", False
                else:
                    canonical = next((k for k in self.CHART_LIST_COLUMN_MAP if self._norm(k) == self._norm(csv_column)), csv_column)
                    if sub_cls:
                        ui_val = self._sub_column_value(ui_cells[ui_idx], sub_cls)
                    else:
                        ui_val = self._chart_list_ui_value(canonical, ui_cells[ui_idx])
                    is_match = self._match_chart_list_value(csv_column, csv_val, ui_val)
                    if ui_column != canonical:
                        # e.g. Measurement Year is checked against Created On
                        ui_val = f"{ui_column}: {ui_val}"

                evidence_rows.append({"Column": label, "CSV Value": csv_val, "UI Value": ui_val, "Match": is_match})
                result_row.append({"column": label, "csv_value": csv_val, "ui_value": ui_val, "match": is_match})

            result_matrix.append(result_row)

        return result_matrix
