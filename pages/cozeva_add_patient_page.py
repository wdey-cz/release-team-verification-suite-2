from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By

from core.base_page import BasePage


class CozevaAddPatientPage(BasePage):
    ADD_PATIENT_FORM = (By.ID, "add-patient-to-cozeva-parent")

    def is_add_patient_form_visible(self) -> bool:
        """Wait for the Add Patient form and return False if it does not become visible."""
        try:
            self.wait_helpers.wait_for_element_visible(self.ADD_PATIENT_FORM)
        except TimeoutException:
            return False
        return True
