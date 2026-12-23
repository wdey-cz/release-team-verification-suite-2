import traceback

from core.base_page import BasePage
from pages import cozeva_hcc_v28_page
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.wait import WebDriverWait
import time
from random import choice
from typing import Literal

import pytest
import traceback


class CozevaRegistriesPage(BasePage):


    REGISTRIES_BASE_URL = "/registries?"

    HCC_LOBS = ['Medicare']
    OVERALL_RATING_TREND_LOBS = ['Medicare']

    #Locators
    REGISTRIES_KEBAB = (By.XPATH, "//a[@data-target='datatable_filter_dropdown_metric_scorecard']")
    REGISTRIES_KEBAB_EXPORT_ALL = (By.XPATH, "//a[@id='qt-export-reg-all']")
    REGISTRIES_DEEPLINK = (By.ID, "reg-qwb-trigger")

    LOB_DROPDOWN_CONTAINER = (By.ID, 'reg-filters')

    REGISTRIES_LOB_DROPDOWN = (By.ID, 'qt-filter-label')
    LOB_DROPDOWN_MEASUREMENT_YEARS = (By.XPATH, "//ul[@id='filter-quarter']/li")
    DEFAULT_MEASUREMENT_YEAR = (By.XPATH, "//ul[@id='filter-quarter']/li[contains(@class, 'highlight')]")

    LOB_DROPDOWN_LOBS = (By.XPATH, "//ul[@id='filter-lob']/li")
    DEFAULT_LOB = (By.XPATH, "//ul[@id='filter-lob']/li[contains(@class, 'highlight')]")

    LOB_APPLY = (By.ID, 'reg-filter-apply')

    # Summary Bar Locators
    SUMMARY_BAR = (By.XPATH, "//div[contains(@class, 'registry_header_panel')]")
    SUMMARY_GAP_COUNT = (By.ID, 'reg-header-gapcount')
    SUMMARY_OVERALL_RATING = (By.ID, 'reg-header-overall-rating')
    SUMMARY_PATIENT_COUNT = (By.XPATH, "//div[contains(@class, 'registry_header_panel')]//div[contains(@class, 'header-card-name') and contains(text(), 'Patients')]/following-sibling::div")

    SUMMARY_OVERALL_RATING_TREND_CHART_LAUNCHER = (By.ID, 'rating_chart')
    SUMMARY_OVERALL_RATING_TREND_CHART_RATING_INSIDE = (By.CLASS_NAME, "cms_star_val")
    SUMMARY_OVERALL_RATING_TREND_CHART = (By.XPATH, "//div[@id='cmsChart']")
    SUMMARY_OVERALL_RATING_TREND_CHART_NODES = (By.TAG_NAME, "circle")
    SUMMARY_OVERALL_RATING_TREND_CHART_CLOSE = (By.XPATH, "//div[contains(@class, 'close-btn')]")

    SUMMARY_HCC_SCORE = (By.XPATH, "//div[contains(@class, 'registry_header_panel')]//div[contains(text(), 'HCC')]/following-sibling::div")

    CONTINUOUS_ENROLLMENT_CHECKBOX = (By.XPATH, "//input[@id='conti_enroll']")
    CONTINUOUS_ENROLLMENT_TOGGLE = (By.CSS_SELECTOR, ".cont_disc_toggle")

    NO_MEASURES_AVAILABLE: Literal["NO_MEASURES_AVAILABLE"] = "NO_MEASURES_AVAILABLE"
    REGISTRY_EMPTY_STATE = (By.ID, "empty-registries-container")
    REGISTRY_METRICS = (By.CSS_SELECTOR, "#registry_body li div.qt-metric[data-metricid]")
    REGISTRY_MEASURES_WITH_DOMAIN_GROUPS = (By.XPATH, "//div[@id='registry_body']//ul//li")
    MEASURE_NAME = (By.XPATH, ".//span[contains(@class, 'met-name')]")
    MEASURE_NUM_DEN = (By.XPATH, ".//span[contains(@class, 'num-den')]")
    METRIC_ID = (By.XPATH, ".//div[contains(@class, 'qt-metric')]")
    METRIC_ABBR = (By.XPATH, ".//span[contains(@class, 'met-abbr')]")
    DOMAIN_NAME = (By.XPATH, ".//span[contains(@class, 'domain-name')]")
    GROUP_NAME = (By.XPATH, ".//div[contains(@class, 'group-name-wrapper')]")

    FILTER_PANEL_SLIDEOUT = (By.XPATH, "//a[@data-target='qt-reg-nav-filters']")
    FILTER_PANEL_FULL_ELEMENT = (By.XPATH, "//ul[@id='qt-reg-nav-filters']")
    FILTER_PANEL_INPUT = (By.XPATH, "//input[@id='qt-search-met']")
    FILTER_PANEL_APPLY = (By.XPATH, "//button[@id='qt-apply-search']")

    @staticmethod
    def measure_by_metric_id(metric_id):
        return (By.XPATH, f"//div[@data-metricid='{metric_id}']")



    def __init__(self, driver):
        super().__init__(driver)

    # PURPOSE : Check if the registries page is opened by verifying the URL.
    def is_registries_page_opened(self):
        # Check the url contains the expected path
        if self.REGISTRIES_BASE_URL not in self.driver.current_url:
            print(f"Current URL does not contain expected path. Current URL: {self.driver.current_url}")
            return False
        return True

    # PURPOSE : Check if the filter icon is visible on the registries page.
    def is_filter_icon_visible(self):
        try:
            filter_icon = self.find_element(self.FILTER_PANEL_SLIDEOUT, timeout=5)
            if filter_icon and filter_icon.is_displayed():
                print("Filter icon is visible.")
                return True
            else:
                print("Filter icon element found but not visible.")
                return False
        except Exception as e:
            print("Error while checking filter icon visibility:", str(e))
            traceback.print_exc()
            return False

    # PURPOSE : Check if the registries page is fully opened by verifying both the URL and the visibility of the filter icon.
    def is_registries_page_fully_opened(self):
        if not self.is_registries_page_opened():
            print("Registries page is not opened.")
            return False
        if not self.is_filter_icon_visible():
            print("Filter icon is not visible on registries page.")
            return False
        print("Registries page is fully opened and filter icon is visible.")
        return True

    # PURPOSE : Click on the kebab menu and select the "Export All" option to download all registries.
    def download_export_all_registries(self):
        try:
            self.click_element(self.REGISTRIES_KEBAB)
            time.sleep(1)  # Wait for the dropdown to open
            self.click_element(self.REGISTRIES_KEBAB_EXPORT_ALL)
            print("Clicked Export All option.")
        except Exception as e:
            print("Error during Export All click:", str(e))
            traceback.print_exc()

    # PURPOSE : Click on the deeplink icon to open the registries deeplink.
    def click_on_deeplink(self):
        try:
            self.click_element(self.REGISTRIES_DEEPLINK)
            print("Clicked on registries deeplink.")
        except Exception as e:
            print("Error during clicking on registries deeplink:", str(e))
            traceback.print_exc()

    # PURPOSE : Open the LOB dropdown if it's not already visible.
    def open_lob_dropdown(self):
        # Check if the container is visible, if not click the dropdown to open it
        try:
            container = self.find_element(self.LOB_DROPDOWN_CONTAINER, timeout=5)
            if container and container.is_displayed():
                print("LOB dropdown container is already visible.")
                return True
            else:
                print("LOB dropdown container is not visible. Attempting to open it...")
                self.click_element(self.REGISTRIES_LOB_DROPDOWN)
                time.sleep(1)  # Wait for dropdown to open
                # Check again if the container is visible after clicking
                container = self.find_element(self.LOB_DROPDOWN_CONTAINER, timeout=5)
                if container and container.is_displayed():
                    print("LOB dropdown container is now visible after clicking.")
                    return True
                else:
                    print("Failed to make LOB dropdown container visible after clicking.")
                    return False
        except Exception as e:
            print("Error while trying to open LOB dropdown:", str(e))
            traceback.print_exc()
            return False

    # PURPOSE : Fetch the available Measurement Years (MYs) and Lines of Business (LoBs) from the dropdown, along with their default selections.
    # RETURN FORMAT : Returns a tuple containing two dictionaries:
    # 1. my_lob_dict: {'MY': [list of MYs], 'LOB': [list of LoBs]}
    # 2. my_lob_default: {'MY': default MY, 'LOB': default LOB}
    def fetch_my_and_lob(self):
        LoBs = []
        MYs= []
        try:
            self.open_lob_dropdown()  # Wait for dropdown to open

            # Fetch Measurement Years
            my_elements = self.find_elements(self.LOB_DROPDOWN_MEASUREMENT_YEARS, timeout=10)
            for elem in my_elements:
                MYs.append(elem.text.strip())

            # Fetch Default Measurement Year
            default_my_element = self.find_element(self.DEFAULT_MEASUREMENT_YEAR, timeout=10)
            default_my = default_my_element.text.strip() if default_my_element else "None"


            # Fetch LOBs
            lob_elements = self.find_elements(self.LOB_DROPDOWN_LOBS, timeout=10)
            for elem in lob_elements:
                LoBs.append(elem.text.strip())

            # Fetch Default LOB
            default_lob_element = self.find_element(self.DEFAULT_LOB, timeout=10)
            default_lob = default_lob_element.text.strip() if default_lob_element else "None"

            my_lob_dict = {'MY' : MYs, 'LOB' : LoBs}
            my_lob_default = {'MY' : default_my, 'LOB' : default_lob}


            # print("Fetched Measurement Years:", MYs)
            # print("Default Measurement Year:", default_my)
            # print("Fetched LOBs:", LoBs)
            # print("Default LOB:", default_lob)

            return my_lob_dict, my_lob_default

        except Exception as e:
            print("Error while fetching MYs and LOBs:", str(e))
            traceback.print_exc()

    # PURPOSE : Switch to a specific Line of Business (LoB) by selecting it from the dropdown and clicking "Apply".
    def switch_lob(self, lob_name):
        # Click the dropdown to open it, select the given lobname, click apply.
        try:
            self.open_lob_dropdown()  # Wait for dropdown to open

            # Fetch LOBs
            lob_elements = self.find_elements(self.LOB_DROPDOWN_LOBS, timeout=10)
            for elem in lob_elements:
                if elem.text.strip() == lob_name:
                    elem.click()
                    print(f"Selected LOB: {lob_name}")
                    break
            else:
                print(f"LOB '{lob_name}' not found in dropdown options.")
                return

            # Click Apply
            self.click_element(self.LOB_APPLY)
            print("Clicked Apply after selecting LOB.")
            self.ajax_preloader_wait("Waiting for page to reload after switching to LOB: " + lob_name)

        except Exception as e:
            print("Error while switching LOB:", str(e))
            traceback.print_exc()

    # PURPOSE : Switch to a specific Measurement Year (MY) by selecting it from the dropdown and clicking "Apply".
    def switch_my(self, year):
        # Click the dropdown to open it, select the given year, click apply.
        try:
            self.open_lob_dropdown()  # Wait for dropdown to open

            # Fetch Measurement Years
            my_elements = self.find_elements(self.LOB_DROPDOWN_MEASUREMENT_YEARS, timeout=10)
            for elem in my_elements:
                if elem.text.strip() == year:
                    elem.click()
                    print(f"Selected Measurement Year: {year}")
                    break
            else:
                print(f"Measurement Year '{year}' not found in dropdown options.")
                return

            # Click Apply
            self.click_element(self.LOB_APPLY)
            print("Clicked Apply after selecting Measurement Year.")
            self.ajax_preloader_wait("Waiting for page to reload after switching to Measurement Year: " + year)

        except Exception as e:
            print("Error while switching Measurement Year:", str(e))
            traceback.print_exc()

    # PURPOSE : Fetch the gap count, overall rating, and patient count from the summary bar on the registries page.
    # RETURN FORMAT : Returns a tuple containing (gap_count, overall_rating, patient_count)
    def fetch_summary_bar_info(self):
        # This function returns a tuple with the gap count, overall rating and patient count from the summary bar
        try:
            gap_count_element = self.find_element(self.SUMMARY_GAP_COUNT, timeout=10)
            gap_count = gap_count_element.text.strip() if gap_count_element else "None"

            overall_rating_element = self.find_element(self.SUMMARY_OVERALL_RATING, timeout=10)
            overall_rating = overall_rating_element.text.strip() if overall_rating_element else "None"

            patient_count_element = self.find_element(self.SUMMARY_PATIENT_COUNT, timeout=10)
            patient_count = patient_count_element.text.strip() if patient_count_element else "None"

            print(f"Fetched Summary Bar Info - Gap Count: {gap_count}, Overall Rating: {overall_rating}, Patient Count: {patient_count}")
            return gap_count, overall_rating, patient_count
        except Exception as e:
            print("Error while fetching summary bar info:", str(e))
            traceback.print_exc()
            return "None", "None", "None"

    # PURPOSE : Launch the Overall Rating Trend Chart by clicking on its launcher in the summary bar.
    def launch_overall_rating_trend_chart(self):
        if self.is_trend_chart_opened():
            print("Overall Rating Trend Chart is already opened.")
            return
        try:
            self.click_element(self.SUMMARY_OVERALL_RATING_TREND_CHART_LAUNCHER)
            print("Clicked on Overall Rating Trend Chart launcher.")
            # Wait for the chart to be visible
            self.wait_helpers.wait_for_element_visible(self.SUMMARY_OVERALL_RATING_TREND_CHART, timeout=5)
            print("Overall Rating Trend Chart is now visible.")
        except Exception as e:
            print("Error while launching Overall Rating Trend Chart:", str(e))
            traceback.print_exc()

    # PURPOSE : Close the Overall Rating Trend Chart if it is currently opened.
    def close_overall_rating_trend_chart(self):
        # check if open, then close
        if not self.is_trend_chart_opened():
            print("Overall Rating Trend Chart is not opened, no need to close.")
            return
        try:
            self.click_element(self.SUMMARY_OVERALL_RATING_TREND_CHART_CLOSE)
            print("Clicked on Overall Rating Trend Chart close button.")
            # Wait for the chart to be invisible
            self.wait_helpers.wait_for_element_invisible(self.SUMMARY_OVERALL_RATING_TREND_CHART, timeout=5)
            print("Overall Rating Trend Chart is now closed.")
        except Exception as e:
            print("Error while closing Overall Rating Trend Chart:", str(e))
            traceback.print_exc()

    # PURPOSE : Check if the Overall Rating Trend Chart is currently opened and visible on the page.
    def is_trend_chart_opened(self):
        try:
            chart = self.find_element(self.SUMMARY_OVERALL_RATING_TREND_CHART, timeout=2)
            if chart and chart.is_displayed():
                print("Overall Rating Trend Chart is open and visible.")
                return True
            else:
                print("Overall Rating Trend Chart element found but not visible.")
                return False
        except Exception as e:
            return False

    # PURPOSE : Fetch the overall rating and the number of nodes from the Overall Rating Trend Chart. If the chart is not opened, it will open it first, fetch the data, and then close it.
    # RETURN FORMAT : Returns a tuple containing (rating_value, node_count) or False if there was an error.
    def fetch_overall_rating_trend_chart_data(self):
        try:
            if not self.is_trend_chart_opened():
                print("Overall Rating Trend Chart is not opened. Opening...")
                self.launch_overall_rating_trend_chart()
            chart = self.find_element(self.SUMMARY_OVERALL_RATING_TREND_CHART, timeout=5)
            if not chart:
                print("Overall Rating Trend Chart element not found, cannot fetch data.")
                return False
            rating = self.find_element(self.SUMMARY_OVERALL_RATING_TREND_CHART_RATING_INSIDE)
            rating_value = rating.text.strip() if rating else "None"
            print(f"Fetched Overall Rating from Trend Chart: {rating_value}")
            nodes = self.find_elements(self.SUMMARY_OVERALL_RATING_TREND_CHART_NODES, root=chart)
            node_count = len(nodes) if nodes else 0
            print(f"Fetched Overall Rating Trend Chart data. Number of nodes found: {node_count}")
            self.close_overall_rating_trend_chart()
            return rating_value, node_count
        except Exception as e:
            print("Error while fetching Overall Rating Trend Chart data:", str(e))
            traceback.print_exc()
            self.close_overall_rating_trend_chart()
            return False

    # PURPOSE : Fetch the HCC score from the summary bar on the registries page.
    # RETURN FORMAT : Returns the HCC score as a string or "None" if not found.
    def fetch_hcc_score(self):
        try:
            hcc_score_element = self.find_element(self.SUMMARY_HCC_SCORE, timeout=10)
            hcc_score = hcc_score_element.text.strip() if hcc_score_element else "None"
            print(f"Fetched HCC Score from Summary Bar: {hcc_score}")
            return hcc_score
        except Exception as e:
            print("Error while fetching HCC Score from Summary Bar:", str(e))
            traceback.print_exc()
            return "None"

    def has_hcc_measures(
        self, lob: str | None = None
    ) -> bool | Literal["NO_MEASURES_AVAILABLE"] | None:
        """Return whether the registry lists any HCC measure, matched strictly by metric ID.

        HCC metric IDs are read from the HCC V28 page's MEASURES on every call, so this follows that list.
        Returns NO_MEASURES_AVAILABLE for an empty registry, or None if the registry could not be read.
        """
        measures = self.fetch_num_den_from_registry(lob)
        if measures == self.NO_MEASURES_AVAILABLE:
            return self.NO_MEASURES_AVAILABLE
        if not measures:
            return None

        hcc_metric_ids = {str(metric_id) for metric_id in cozeva_hcc_v28_page.MEASURES}
        hcc_measures = [name for name, details in measures.items() if details['METRIC_ID'] in hcc_metric_ids]
        print(f"HCC measures found on registry: {hcc_measures}")
        return bool(hcc_measures)

    # PURPOSE : Toggle the Continuous Enrollment checkbox on the registries page. If the checkbox is already in the desired state, it will not click it again.
    # PARAMETER : status (bool) - True to check the checkbox, False to uncheck it. Default is True (checked).
    # RETURN : True if the checkbox ends in the requested state, otherwise False.
    def toggle_continuous_enrollment_checkbox(self, status = True):
        try:
            checkbox = self.find_element(self.CONTINUOUS_ENROLLMENT_CHECKBOX, timeout=10)
            if not checkbox:
                print("Continuous Enrollment checkbox element not found.")
                return False
            if checkbox.is_selected() == status:
                print(f"Continuous Enrollment checkbox is already in the desired state: {'checked' if status else 'unchecked'}.")
                return True

            # The input is visually hidden; the visible toggle is what the user clicks.
            self.click_element(self.CONTINUOUS_ENROLLMENT_TOGGLE, timeout=10)
            self.ajax_preloader_wait("Waiting for page to reload after toggling Continuous Enrollment checkbox.")
            is_checked = self.find_element(self.CONTINUOUS_ENROLLMENT_CHECKBOX, timeout=10).is_selected()
            print(f"Continuous Enrollment checkbox is now {'checked' if is_checked else 'unchecked'}.")
            return is_checked == status
        except Exception as e:
            print("Error while toggling Continuous Enrollment checkbox:", str(e))
            traceback.print_exc()
            return False

    def fetch_num_den_from_registry(
        self, lob: str | None = None
    ) -> dict[str, dict[str, str]] | Literal["NO_MEASURES_AVAILABLE"]:
        """Return scores keyed by measure name, or NO_MEASURES_AVAILABLE for the visible empty state.

        Each score includes METRIC_ID, DOMAIN_NAME, NUMERATOR, DENOMINATOR, and ABBR.
        An empty dict means no scores could be read and the empty state was not confirmed.
        """
        measure_data: dict[str, dict[str, str]] = {}
        if lob is not None:
            self.switch_lob(lob)

        def registry_rows_or_empty(driver: WebDriver) -> list[WebElement] | Literal["NO_MEASURES_AVAILABLE", False]:
            if driver.find_elements(*self.REGISTRY_METRICS):
                return driver.find_elements(*self.REGISTRY_MEASURES_WITH_DOMAIN_GROUPS)
            if any(element.is_displayed() for element in driver.find_elements(*self.REGISTRY_EMPTY_STATE)):
                return self.NO_MEASURES_AVAILABLE
            return False

        try:
            all_li_tags = WebDriverWait(
                self.driver, 10, ignored_exceptions=(StaleElementReferenceException,)
            ).until(registry_rows_or_empty)
        except TimeoutException:
            print("Timed out waiting for registry measures or the empty-state message.")
            return measure_data
        if all_li_tags == self.NO_MEASURES_AVAILABLE:
            print(f"[{self.NO_MEASURES_AVAILABLE}] The registry shows no data.")
            return self.NO_MEASURES_AVAILABLE

        current_domain = "Noners"
        for index, li_element in enumerate(all_li_tags):
            # We need to check if the li tag is a domain or group header or a measure. If it's a header, we will store the domain name and assign it to the measures until we hit another header.

            try:
                domain_name_element = self.find_element(self.DOMAIN_NAME, root=li_element, timeout=2)
                domain = True

            except Exception as e:
                domain = False
            try:
                group_name_element = self.find_element(self.GROUP_NAME, root=li_element, timeout=2)
                group = True

            except Exception:
                group = False
            if group:
                current_domain = group_name_element.text.strip()

            if group or domain:
                continue

            try:
                measure_name_element = self.find_element(self.MEASURE_NAME, root=li_element, timeout=2)
                metric_id_element = self.find_element(self.METRIC_ID, root=li_element, timeout=2)
                num_den_element = self.find_element(self.MEASURE_NUM_DEN, root=li_element, timeout=2)
                measure_abbr_element = self.find_element(self.METRIC_ABBR, root=li_element, timeout=2)

                if measure_name_element and metric_id_element and num_den_element and measure_abbr_element:
                    measure_name = measure_name_element.text.strip()
                    metric_id = metric_id_element.get_attribute("data-metricid").strip()
                    num_den_text = num_den_element.text.strip()

                    if '/' in num_den_text:
                        numerator, denominator = num_den_text.split('/')
                        numerator = numerator.strip()
                        denominator = denominator.strip()
                    else:
                        numerator = "None"
                        denominator = "None"

                    measure_abbr_text = measure_abbr_element.text.strip().replace('·', "")

                    #print(f"Fetched data for measure '{measure_name}' - Metric ID: {metric_id}, Domain: {current_domain if 'current_domain' in locals() else 'None'}, Numerator: {numerator}, Denominator: {denominator}")

                    measure_data[measure_name] = {
                        'METRIC_ID': metric_id,
                        'DOMAIN_NAME': current_domain,
                        'NUMERATOR': numerator,
                        'DENOMINATOR': denominator,
                        'ABBR': measure_abbr_text
                    }
            except Exception as e:
                print(f"Error while processing li element at index {index}:", str(e))
                # traceback.print_exc()

        # print(f"Fetched num/den data for measures under LOB '{lob}':", measure_data)
        return measure_data

    # PURPOSE : Click on a measure based on its metric ID. If the measure is found, it will click on it; otherwise, it will print a message indicating that the measure was not found.
    # PARAMETER : metric_id (str) - The metric ID of the measure to click on.
    def click_on_measure_by_metric_id(self, metric_id):
        try:
            measure_element = self.find_element((self.measure_by_metric_id(metric_id)), timeout=10)
            if measure_element:
                self.click_element((self.measure_by_metric_id(metric_id)), timeout=10)
                print(f"Clicked on measure with Metric ID '{metric_id}'.")
            else:
                print(f"Measure with Metric ID '{metric_id}' not found.")
        except Exception as e:
            print(f"Error while clicking on measure with Metric ID '{metric_id}':", str(e))
            traceback.print_exc()

    # PURPOSE : Fetch the details of a measure based on its metric ID. It will return a dictionary containing the measure name, numerator, and denominator.
    # RETURN FORMAT : Returns a dictionary in the following format:
    # {
    #     'MEASURE_NAME': measure_name,
    #     'NUMERATOR': numerator,
    #     'DENOMINATOR': denominator
    # }
    # PARAMETER : metric_id (str) - The metric ID of the measure to fetch details for.
    def fetch_measure_details(self, metric_id):
        # This function will find the measure with the given metric id and fetch details from the element. It will return the details as a dictionary.
        details = {}
        try:
            measure_element = self.find_element((self.measure_by_metric_id(metric_id)), timeout=10)
            if measure_element:
                measure_name_element = self.find_element(self.MEASURE_NAME, root=measure_element, timeout=2)
                # domain_name_element = self.find_element(self.DOMAIN_NAME, root=measure_element, timeout=2)
                num_den_element = self.find_element(self.MEASURE_NUM_DEN, root=measure_element, timeout=2)

                measure_name = measure_name_element.text.strip() if measure_name_element else "None"
                # domain_name = domain_name_element.text.strip() if domain_name_element else "None"
                num_den_text = num_den_element.text.strip() if num_den_element else "None"

                if '/' in num_den_text:
                    numerator, denominator = num_den_text.split('/')
                    numerator = numerator.strip()
                    denominator = denominator.strip()
                else:
                    numerator = "None"
                    denominator = "None"

                details = {
                    'MEASURE_NAME': measure_name,
                    'NUMERATOR': numerator,
                    'DENOMINATOR': denominator
                }
                print(f"Fetched details for measure with Metric ID '{metric_id}':", details)

        except Exception as e:
            print(f"Error while fetching details for measure with Metric ID '{metric_id}':", str(e))
            traceback.print_exc()

        return details

    # PURPOSE : Check if the filter panel is currently opened and visible on the registries page.
    def is_filter_panel_opened(self):
        try:
            panel = self.find_element(self.FILTER_PANEL_FULL_ELEMENT, timeout=2)
            if panel and panel.is_displayed():
                print("Filter panel is open and visible.")
                return True
            else:
                print("Filter panel element found but not visible.")
                return False
        except Exception as e:
            return False

    # PURPOSE : Open the filter panel by clicking on its launcher. If the panel is already opened, it will print a message indicating that.
    def open_filter_panel(self):
        if self.is_filter_panel_opened():
            print("Filter panel is already opened.")
            return
        try:
            self.click_element(self.FILTER_PANEL_SLIDEOUT)
            print("Clicked on Filter Panel slideout launcher.")
            # Wait for the panel to be visible
            self.wait_helpers.wait_for_element_visible(self.FILTER_PANEL_FULL_ELEMENT, timeout=5)
            print("Filter panel is now visible.")
        except Exception as e:
            print("Error while opening filter panel:", str(e))
            traceback.print_exc()

    # PURPOSE : Filter the measures on the registries page by entering a measure abbreviation in the filter panel input field and clicking "Apply". It will wait for the page to reload after applying the filter.
    # PARAMETER : abbr (str) - The measure abbreviation to filter by.
    def filter_by_measure_abbr(self, abbr):
        try:
            self.open_filter_panel()
            input_field = self.find_element(self.FILTER_PANEL_INPUT, timeout=5)
            if input_field:
                input_field.clear()
                input_field.send_keys(abbr)
                print(f"Entered '{abbr}' into filter panel input field.")
                self.click_element(self.FILTER_PANEL_APPLY)
                print("Clicked Apply on filter panel.")
                self.ajax_preloader_wait("Waiting for page to reload after applying measure abbreviation filter: " + abbr)
            else:
                print("Filter panel input field not found.")
        except Exception as e:
            print("Error while filtering by measure abbreviation:", str(e))
            traceback.print_exc()

    def click_on_random_metric(self):
        """Click a random metric other than 0/0 and return its (ID, name), or None."""
        try:
            measures = self.fetch_num_den_from_registry()
            if not isinstance(measures, dict) or not measures:
                print("No measures found to click on.")
                return None

            eligible_measures = [
                measure for measure in measures.values()
                if (measure['NUMERATOR'], measure['DENOMINATOR']) != ('0', '0')
            ]
            if not eligible_measures:
                print("No eligible measures to click on: all measures have a 0/0 score.")
                return None

            metric_id = choice(eligible_measures)['METRIC_ID']
            measure_details = self.fetch_measure_details(metric_id)
            measure_name = measure_details['MEASURE_NAME'] if measure_details else "None"
            self.click_element(self.measure_by_metric_id(metric_id), timeout=10)
            print(f"Clicked on random measure with Metric ID '{metric_id}'.")
            self.ajax_preloader_wait("Waiting for page to reload after clicking on random measure with name: " + measure_name)
            return metric_id, measure_name
        except Exception as e:
            print("Error while clicking on a random metric:", str(e))
            traceback.print_exc()
            return None


















