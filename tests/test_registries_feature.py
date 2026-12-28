import time
from random import choice

import pytest
import traceback
from core.helpers import Helpers
from pages.cozeva_analytics_page import AnalyticsLandingPage

from pages.cozeva_registries_page import CozevaRegistriesPage
from core.base_page import HeaderNavBar
from pages.cozeva_providers_page import CozevaProvidersPage

@pytest.mark.CozevaComboPack1
@pytest.mark.RegistriesTestPackage
class TestRegistries:

    @pytest.mark.SupportRegistries
    def test_support_registries(self, logged_in_driver, base_url, config_assists):
        """
        Feature - F_02_Registries
        Test Cases -
         F_02_01: Validate that the Analytics Deeplink button navigates to the analytics app
         F_02_02: Validate Gaps are visible on summary bar for all LoBs
         F_02_03: Validate Overall Rating are visible on summary bar for all LoBs
         F_02_04: Validate Patient count is visible on summary bar for all LoBs
         F_02_05: Validate the Overall Rating Trend chart for relevant lobs
         F_02_06: Validate Summary HCC score for relevant lobs
         F_02_07: Validate Continuous Enrollment checkbox alters num/den counts
         F_02_08: Validate chiclets / stars with exceptions (not implemented yet)
         F_02_09: Validate Quality/HCC Measure display on registries contains all elements.
         F_02_10: Validate registries filter
         F_02_11: Validate Accordion summation for all Lobs (not implemented yet)
         F_02_12: Validate number of 0/0 measures on all Lobs against a previously stored list LoB wise. (not implemented yet)
         F_02_13: Validate registry export
        """
        try:
            driver = logged_in_driver
            profile = getattr(driver, "_rtvs_profile", None)
            rc = config_assists.get_run_configuration()
            user_role = rc.user_role
            if user_role not in ["Cozeva Support","Customer Support", "Regional Support", "Limited Cozeva Support"]:
                print("User role " + user_role + " is not in scope for this test.")
                config_assists.add_log_update(message="User role " + user_role + " is not in scope for this test.", driver=driver)
                pytest.skip(f"User role {user_role} is not in scope for this test.")


            failed_cases = 0

            # Load pre_test_url for navigation after
            rc.base_landing_url = driver.current_url

            header_nav = HeaderNavBar(driver)

            print(f"Navigated to {header_nav.get_page_report()['CURRENT_TITLE']} for " + rc.test_name + " test cases")
            config_assists.add_log_update(
                message=f"Navigated to {header_nav.get_page_report()['CURRENT_TITLE']} for " + rc.test_name + " test cases",
                driver=driver)

            print("Starting Regression on F_02_Registries")
            config_assists.add_log_heartbeat("Starting Regression on F_02_Registries", driver=driver,
                                             status="STARTED")
            registries_page = CozevaRegistriesPage(driver)
            analytics_landing_page = AnalyticsLandingPage(driver)

            # ---------------- F_02_01: Validate Analytics Deeplink button ----------------
            # Click the Analytics deeplink and check that the Analytics Quality Overview page opens in a new tab.
            print("Starting test case F_02_01: Validate Analytics Deeplink button")
            config_assists.add_log_heartbeat("Starting test case F_02_01: Validate Analytics Deeplink button", driver=driver,
                                             status="STARTED")
            registries_page.click_on_deeplink()

            # Switch tab
            tab_switched = registries_page.switch_tab(1)
            if not tab_switched:
                config_assists.add_log_test_case(
                    message="Validate Analytics Deeplink button",
                    test_case_id="F_02_01",
                    status='FAILED', driver=driver,
                    comment="Clicked on Analytics deeplink but no new tab opened, deeplink seems to be broken.")
                failed_cases += 1
            else:
                print("Switched to new tab after clicking on Analytics Deeplink button")
                config_assists.add_log_update(
                    message="Switched to new tab after clicking on Analytics Deeplink button",
                    driver=driver)

                # Check analytics Quality Overview page is opened
                if analytics_landing_page.is_quality_overview_page_opened():
                    config_assists.add_log_test_case(
                        message="Validate Analytics Deeplink button",
                        test_case_id="F_02_01",
                        status='PASSED', driver=driver,
                        comment="Clicked on Analytics deeplink and the Analytics Quality Overview page opened successfully in a new tab, deeplink seems to be working fine.")
                else:
                    config_assists.add_log_test_case(
                        message="Validate Analytics Deeplink button",
                        test_case_id="F_02_01",
                        status='FAILED', driver=driver,
                        comment="Clicked on Analytics deeplink but the Analytics Quality Overview page (heading and chart) did not load in the new tab, deeplink seems to be broken.")
                    failed_cases += 1

                # Close the analytics tab and switch back to original tab
                registries_page.switch_tab_and_close_current(0)

            print("Finished test case F_02_01: Validate Analytics Deeplink button")
            config_assists.add_log_heartbeat("Finished test case F_02_01: Validate Analytics Deeplink button",
                                             driver=driver,
                                             status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)

            # ---------------- F_02_02, F_02_03, F_02_04: Validate summary bar for all LoBs ----------------
            # F_02_02: Gaps, F_02_03: Overall Rating, F_02_04: Patient count.
            # The three cases are merged into one block: switch to each LoB and check all three summary bar elements.
            print("Starting test case F_02_02,03,04: Validate Gaps, Overall Rating and Patient count visibility on summary bar for all LoBs")
            config_assists.add_log_heartbeat("Starting test case F_02_02,03,04: Validate Gaps, Overall Rating and Patient count visibility on summary bar for all LoBs",
                                             driver=driver,
                                             status="STARTED")

            my_lob_dict, default_dict = {'MY' : [], 'LOB' : []}, {'MY' : [], 'LOB' : []}
            if registries_page.is_registries_page_opened():
                my_lob_dict, default_dict = registries_page.fetch_my_and_lob()

            # now, we will loop through the Lobs.
            for lob in my_lob_dict['LOB']:
                registries_page.switch_lob(lob)
                registries_page.sleep_code(2)  # Wait for page to load after switching lob

                print("Switched to " + lob + " Lob for test case F_02_02,03,04: Validate Gaps, Overall Rating and Patient count visibility on summary bar for all LoBs")
                config_assists.add_log_update("Switched to " + lob + " Lob for test case F_02_02,03,04: Validate Gaps, Overall Rating and Patient count visibility on summary bar for all LoBs",
                                              driver=driver)

                # Here you would add the code to validate the presence of Gaps, Overall Rating and Patient count on the summary bar for the current lob.
                # This would likely involve checking for specific elements on the page and verifying their visibility and content.
                gap_count, overall_rating, patient_count = registries_page.fetch_summary_bar_info()

                # Gap count validation
                if gap_count != "None":
                    config_assists.add_log_test_case(
                        message=f"Validate Gap Count visibility on summary bar for {lob} LOB",
                        test_case_id="F_02_02",
                        status='PASSED', driver=driver,
                        comment=f"Gap Count is visible on summary bar for {lob} LOB with value: {gap_count}.")
                else:
                    config_assists.add_log_test_case(
                        message=f"Validate Gap Count visibility on summary bar for {lob} LOB",
                        test_case_id="F_02_02",
                        status='FAILED', driver=driver,
                        comment=f"Gap Count is not visible on summary bar for {lob} LOB, it seems to be broken.")
                    failed_cases += 1

                # Overall Rating validation
                if overall_rating != "None":
                    config_assists.add_log_test_case(
                        message=f"Validate Overall Rating visibility on summary bar for {lob} LOB",
                        test_case_id="F_02_03",
                        status='PASSED', driver=driver,
                        comment=f"Overall Rating is visible on summary bar for {lob} LOB with value: {overall_rating}.")
                else:
                    config_assists.add_log_test_case(
                        message=f"Validate Overall Rating visibility on summary bar for {lob} LOB",
                        test_case_id="F_02_03",
                        status='FAILED', driver=driver,
                        comment=f"Overall Rating is not visible on summary bar for {lob} LOB, it seems to be broken.")
                    failed_cases += 1

                # Patient Count validation
                if patient_count != "None":
                    config_assists.add_log_test_case(
                        message=f"Validate Patient Count visibility on summary bar for {lob} LOB",
                        test_case_id="F_02_04",
                        status='PASSED', driver=driver,
                        comment=f"Patient Count is visible on summary bar for {lob} LOB with value: {patient_count}.")
                else:
                    config_assists.add_log_test_case(
                        message=f"Validate Patient Count visibility on summary bar for {lob} LOB",
                        test_case_id="F_02_04",
                        status='FAILED', driver=driver,
                        comment=f"Patient Count is not visible on summary bar for {lob} LOB, it seems to be broken.")
                    failed_cases += 1

            # Finish test case and navigate back to base URL
            print("Finished test case F_02_02,03,04: Validate Gaps, Overall Rating and Patient count visibility on summary bar for all LoBs")
            config_assists.add_log_heartbeat("Finished test case F_02_02,03,04: Validate Gaps, Overall Rating and Patient count visibility on summary bar for all LoBs",
                                             driver=driver,
                                             status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)



            # ---------------- F_02_05: Validate the Overall Rating Trend chart for relevant lobs ----------------
            # The Overall Rating Trend chart is only present for the LoBs in registries_page.OVERALL_RATING_TREND_LOBS.
            # Fetch all LoBs, then loop through the common ones. Currently, only the Medicare LoB.
            print("Starting test case F_02_05: Validate the Overall Rating Trend chart for relevant lobs")
            config_assists.add_log_heartbeat("Starting test case F_02_05: Validate the Overall Rating Trend chart for relevant lobs", driver=driver,status="STARTED")

            my_lob_dict, default_dict = {'MY': [], 'LOB': []}, {'MY': [], 'LOB': []}
            if registries_page.is_registries_page_opened():
                my_lob_dict, default_dict = registries_page.fetch_my_and_lob()

            trend_chart_lobs = [lob for lob in my_lob_dict['LOB'] if lob in registries_page.OVERALL_RATING_TREND_LOBS]
            for lob in trend_chart_lobs:
                registries_page.switch_lob(lob)
                registries_page.sleep_code(2)  # Wait for page to load after switching lob
                print(f"Switched to {lob} Lob for test case F_02_05: Validate the Overall Rating Trend chart for relevant lobs")
                config_assists.add_log_update(f"Switched to {lob} Lob for test case F_02_05: Validate the Overall Rating Trend chart for relevant lobs", driver=driver)

                # one to check that the chart is visible and one to check if it has data in it.
                registries_page.launch_overall_rating_trend_chart()
                if registries_page.is_trend_chart_opened():
                    config_assists.add_log_test_case(
                        message=f"Validate Overall Rating Trend chart launch for {lob} LOB",
                        test_case_id="F_02_05",
                        status='PASSED', driver=driver,
                        comment=f"Overall Rating Trend chart launched successfully for {lob} LOB.")

                else:
                    config_assists.add_log_test_case(
                        message=f"Validate Overall Rating Trend chart launch for {lob} LOB",
                        test_case_id="F_02_05",
                        status='FAILED', driver=driver,
                        comment=f"Overall Rating Trend chart did not launch for {lob} LOB, it seems to be broken.")
                    failed_cases += 1


                chart_overall_rating, chart_nodes = registries_page.fetch_overall_rating_trend_chart_data()
                registries_rating = registries_page.fetch_summary_bar_info()[1]  # Fetching overall rating from summary bar for comparison

                if chart_overall_rating == registries_rating and chart_nodes > 0:
                    config_assists.add_log_test_case(
                        message=f"Validate Overall Rating Trend chart data for {lob} LOB",
                        test_case_id="F_02_05",
                        status='PASSED', driver=driver,
                        comment=f"Overall Rating Trend chart data seems to be correct for {lob} LOB with Overall Rating: {chart_overall_rating} and Nodes count: {chart_nodes}.")
                else:
                    config_assists.add_log_test_case(
                        message=f"Validate Overall Rating Trend chart data for {lob} LOB",
                        test_case_id="F_02_05",
                        status='FAILED', driver=driver,
                        comment=f"Overall Rating Trend chart data seems to be incorrect for {lob} LOB. Chart Overall Rating: {chart_overall_rating}, Summary Bar Overall Rating: {registries_rating} and Nodes count: {chart_nodes}.")
                    failed_cases += 1

            if not trend_chart_lobs:
                print("No Overall Rating Trend chart Lob is present, skipping test case F_02_05: Validate the Overall Rating Trend chart for relevant lobs")
                config_assists.add_log_update("No Overall Rating Trend chart Lob is present, skipping test case F_02_05: Validate the Overall Rating Trend chart for relevant lobs", driver=driver,)

            print("Finished test case F_02_05: Validate the Overall Rating Trend chart for relevant lobs")
            config_assists.add_log_heartbeat("Finished test case F_02_05: Validate the Overall Rating Trend chart for relevant lobs", driver=driver,status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)

            # ---------------- F_02_06: Validate Summary HCC score for relevant lobs ----------------
            # Like the Overall Rating Trend chart, the Summary HCC score is only present for some LoBs.
            # Fetch all LoBs, then loop through the ones common with registries_page.HCC_LOBS.
            print("Starting test case F_02_06: Validate Summary HCC score for relevant lobs")
            config_assists.add_log_heartbeat("Starting test case F_02_06: Validate Summary HCC score for relevant lobs", driver=driver,
                                             status="STARTED")
            my_lob_dict, default_dict, hcc_lobs = {'MY': [], 'LOB': []}, {'MY': [], 'LOB': []}, []
            if registries_page.is_registries_page_opened():
                my_lob_dict, default_dict = registries_page.fetch_my_and_lob()
                hcc_lobs = registries_page.HCC_LOBS

            # make a list of the LoBs common to hcc_lobs and my_lob_dict['LOB']
            common_hcc_lobs = list(set(hcc_lobs) & set(my_lob_dict['LOB']))
            for lob in common_hcc_lobs:
                registries_page.switch_lob(lob)
                registries_page.sleep_code(2)  # Wait for page to load after switching lob
                print("Switched to " + lob + " Lob for test case F_02_06: Validate Summary HCC score for relevant lobs")
                config_assists.add_log_update("Switched to " + lob + " Lob for test case F_02_06: Validate Summary HCC score for relevant lobs", driver=driver)

                hcc_measures_present = registries_page.has_hcc_measures()
                message = f"Validate Summary HCC score visibility on summary bar for {lob} LOB"

                if hcc_measures_present is None:
                    status = 'FAILED'
                    comment = f"Could not read the registry measures for {lob} LOB, so HCC measure presence could not be confirmed."
                elif hcc_measures_present is not True:
                    status = 'PASSED'
                    comment = f"No HCC measures on the registry for {lob} LOB, so the Summary HCC score is not expected."
                else:
                    hcc_score = registries_page.fetch_hcc_score()
                    if hcc_score != "None":
                        status = 'PASSED'
                        comment = f"Summary HCC score is visible on summary bar for {lob} LOB with value: {hcc_score}."
                    else:
                        status = 'FAILED'
                        comment = f"HCC measures exist on the registry for {lob} LOB, but the Summary HCC score is not visible on the summary bar."

                config_assists.add_log_test_case(
                    message=message,
                    test_case_id="F_02_06",
                    status=status, driver=driver,
                    comment=comment)
                if status == 'FAILED':
                    failed_cases += 1

            print("Finished test case F_02_06: Validate Summary HCC score for relevant lobs")
            config_assists.add_log_heartbeat("Finished test case F_02_06: Validate Summary HCC score for relevant lobs", driver=driver,
                                             status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)

            # ---------------- F_02_07: Validate Continuous Enrollment checkbox alters num/den counts ----------------
            # Check on the default LoB. Fetch the num/den counts with the checkbox unchecked, then check it and fetch again.
            # The counts should change after checking the checkbox.
            print("Starting test case F_02_07: Validate Continuous Enrollment checkbox alters num/den counts")
            config_assists.add_log_heartbeat("Starting test case F_02_07: Validate Continuous Enrollment checkbox alters num/den counts", driver=driver,
                                             status="STARTED")
            default_lob = ""
            if registries_page.is_registries_page_opened():
                my_lob_dict, default_dict = registries_page.fetch_my_and_lob()
                default_lob = default_dict['LOB']

            if not default_lob:
                print("No default Lob found, skipping test case F_02_07: Validate Continuous Enrollment checkbox alters num/den counts")
                config_assists.add_log_update("No default Lob found, skipping test case F_02_07: Validate Continuous Enrollment checkbox alters num/den counts", driver=driver,)
            else:
                registries_page.switch_lob(default_lob)
                registries_page.sleep_code(2)  # Wait for page to load after switching lob
                print("Switched to default Lob: " + default_lob + " for test case F_02_07: Validate Continuous Enrollment checkbox alters num/den counts")
                config_assists.add_log_update("Switched to default Lob: " + default_lob + " for test case F_02_07: Validate Continuous Enrollment checkbox alters num/den counts", driver=driver)

                # The checkbox is checked by default, so read the unchecked scores first, then the checked ones.
                unchecked_ok = registries_page.toggle_continuous_enrollment_checkbox(False)
                old_scores = registries_page.fetch_num_den_from_registry()
                checked_ok = registries_page.toggle_continuous_enrollment_checkbox(True)
                new_scores = registries_page.fetch_num_den_from_registry()

                # Now we will compare the old and new scores and count how many measures have changed in numerator and denominator.
                changed_scores = {}
                if isinstance(old_scores, dict) and isinstance(new_scores, dict):
                    for measure_name in old_scores.keys() & new_scores.keys():
                        measure_data = new_scores[measure_name]
                        old_measure_data = old_scores[measure_name]
                        if measure_data['NUMERATOR'] != old_measure_data['NUMERATOR'] or measure_data[
                            'DENOMINATOR'] != old_measure_data['DENOMINATOR']:
                            changed_scores[measure_name] = {
                                'OLD_NUMERATOR': old_measure_data['NUMERATOR'],
                                'NEW_NUMERATOR': measure_data['NUMERATOR'],
                                'OLD_DENOMINATOR': old_measure_data['DENOMINATOR'],
                                'NEW_DENOMINATOR': measure_data['DENOMINATOR']
                            }
                print(
                    f"Total measures with changed scores after toggling continuous enrollment: {len(changed_scores)}")


                if len(changed_scores) > 0:
                    config_assists.add_log_test_case(
                        message=f"Validate Continuous Enrollment checkbox alters num/den counts for {default_lob} LOB",
                        test_case_id="F_02_07",
                        status='PASSED', driver=driver,
                        comment=f"Continuous Enrollment checkbox alters num/den counts for {default_lob} LOB, total measures with changed scores: {len(changed_scores)}.")
                else:
                    if not (unchecked_ok and checked_ok):
                        comment = f"Could not toggle the Continuous Enrollment checkbox for {default_lob} LOB (uncheck ok: {unchecked_ok}, check ok: {checked_ok})."
                    elif registries_page.NO_MEASURES_AVAILABLE in (old_scores, new_scores):
                        comment = f"Cannot compare scores for {default_lob} LOB: the registry reported no measures."
                    elif not old_scores or not new_scores:
                        comment = f"Cannot compare scores for {default_lob} LOB: no registry scores could be read."
                    else:
                        comment = f"Continuous Enrollment checkbox does not alter num/den counts for {default_lob} LOB, it seems to be broken."
                    config_assists.add_log_test_case(
                        message=f"Validate Continuous Enrollment checkbox alters num/den counts for {default_lob} LOB",
                        test_case_id="F_02_07",
                        status='FAILED', driver=driver,
                        comment=comment)
                    failed_cases += 1

            print("Finished test case F_02_07: Validate Continuous Enrollment checkbox alters num/den counts")
            config_assists.add_log_heartbeat("Finished test case F_02_07: Validate Continuous Enrollment checkbox alters num/den counts", driver=driver,
                                             status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)

            # ---------------- F_02_08: Validate chiclets / stars with exceptions ----------------
            # TODO: Validate chiclets/stars on the registries. Not implemented yet.
            print("Test case F_02_08: Validate chiclets / stars with exceptions is not implemented yet, skipping.")
            config_assists.add_log_update("Test case F_02_08: Validate chiclets / stars with exceptions is not implemented yet, skipping.", driver=driver)

            # ---------------- F_02_09: Validate Quality/HCC Measure display on registries contains all elements ----------------
            # Pick a random metric, then check its values are visible on the UI.
            print("Starting test case F_02_09: Validate Quality/HCC Measure display on registries contains all elements")
            config_assists.add_log_heartbeat("Starting test case F_02_09: Validate Quality/HCC Measure display on registries contains all elements", driver=driver,
                                             status="STARTED")
            scores = registries_page.fetch_num_den_from_registry()
            if isinstance(scores, str) or not scores:
                reason = scores if isinstance(scores, str) else "no registry scores could be read"
                config_assists.add_log_test_case(
                    message="Validate Quality/HCC Measure display on registries contains all elements",
                    test_case_id="F_02_09",
                    status='FAILED', driver=driver,
                    comment=f"Cannot validate Quality/HCC measure display: {reason}.")
                failed_cases += 1
            else:
                random_measure = choice(list(scores.keys()))
                random_metric_id = scores[random_measure]['METRIC_ID']
                print(f"Randomly selected measure: {random_measure} with metric ID: {random_metric_id}")
                config_assists.add_log_update("Randomly selected measure: " + random_measure + " with metric ID: " + random_metric_id + " for test case F_02_09: Validate Quality/HCC Measure display on registries contains all elements", driver=driver,)


                details = registries_page.fetch_measure_details(random_metric_id)
                # Example Format {'MEASURE_NAME': 'Medication Review', 'NUMERATOR': '2,625', 'DENOMINATOR': '5,090'}

                if details and details['NUMERATOR'] != "None" and details['DENOMINATOR'] != "None":
                    config_assists.add_log_test_case(
                        message=f"Validate Quality/HCC Measure display on registries contains all elements for {random_measure}",
                        test_case_id="F_02_09",
                        status='PASSED', driver=driver,
                        comment=f"Quality/HCC Measure details are displayed correctly for {random_measure} with Numerator: {details['NUMERATOR']} and Denominator: {details['DENOMINATOR']}.")
                else:
                    config_assists.add_log_test_case(
                        message=f"Validate Quality/HCC Measure display on registries contains all elements for {random_measure}",
                        test_case_id="F_02_09",
                        status='FAILED', driver=driver,
                        comment=f"Quality/HCC Measure details are not displayed correctly for {random_measure}, it seems to be broken.")
                    failed_cases += 1

            print("Finished test case F_02_09: Validate Quality/HCC Measure display on registries contains all elements")
            config_assists.add_log_heartbeat("Finished test case F_02_09: Validate Quality/HCC Measure display on registries contains all elements", driver=driver,
                                             status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)

            # ---------------- F_02_10: Validate registries filter ----------------
            # Apply a measure filter on the registries page, then check the results match the filter:
            # the filtered measure must be present with the same numerator and denominator.
            print("Starting test case F_02_10: Validate registries filter")
            config_assists.add_log_heartbeat("Starting test case F_02_10: Validate registries filter", driver=driver,
                                             status="STARTED")
            if registries_page.is_registries_page_opened():
                my_lob_dict, default_dict = registries_page.fetch_my_and_lob()
                scores = registries_page.fetch_num_den_from_registry(lob=default_dict['LOB'])
                if isinstance(scores, str) or not scores:
                    reason = scores if isinstance(scores, str) else "no registry scores could be read"
                    config_assists.add_log_test_case(
                        message="Validate registries filter",
                        test_case_id="F_02_10",
                        status='FAILED', driver=driver,
                        comment=f"Cannot validate registry filtering: {reason}.")
                    failed_cases += 1
                else:
                    random_measure = choice(list(scores.keys()))
                    print(f"Randomly selected measure: {random_measure} for filter validation")
                    config_assists.add_log_update("Randomly selected measure: " + random_measure + " for filter validation", driver=driver,)
                    abbr = scores[random_measure]['ABBR']
                    registries_page.filter_by_measure_abbr(abbr)
                    filtered_measures = registries_page.fetch_num_den_from_registry()

                    # Now we check that the randomly selected measure is present in the filtered results and that the numerator and denominator match
                    if isinstance(filtered_measures, dict) and random_measure in filtered_measures:
                        print(f"Measure {random_measure} is present in the filtered results.")
                        if (filtered_measures[random_measure]['NUMERATOR'] == scores[random_measure]['NUMERATOR'] and
                                filtered_measures[random_measure]['DENOMINATOR'] == scores[random_measure]['DENOMINATOR']):
                            print("Numerator and Denominator values match for the filtered measure.")
                            config_assists.add_log_test_case(
                                message=f"Validate registries filter for {random_measure}",
                                test_case_id="F_02_10",
                                status='PASSED', driver=driver,
                                comment=f"Registries filter seems to be working fine for {random_measure}, Numerator and Denominator values match for the filtered measure."
                            )
                        else:
                            print("Numerator and Denominator values do NOT match for the filtered measure.")
                            config_assists.add_log_test_case(
                                message=f"Validate registries filter for {random_measure}",
                                test_case_id="F_02_10",
                                status='FAILED', driver=driver,
                                comment=f"Registries filter seems to be broken for {random_measure}, Numerator and Denominator values do NOT match for the filtered measure."
                            )
                            failed_cases += 1
                    else:
                        print(f"Measure {random_measure} is NOT present in the filtered results.")
                        config_assists.add_log_test_case(
                            message=f"Validate registries filter for {random_measure}",
                            test_case_id="F_02_10",
                            status='FAILED', driver=driver,
                            comment=f"Registries filter seems to be broken for {random_measure}, measure is NOT present in the filtered results."
                        )
                        failed_cases += 1

            print("Finished test case F_02_10: Validate registries filter")
            config_assists.add_log_heartbeat("Finished test case F_02_10: Validate registries filter", driver=driver,
                                             status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)

            # ---------------- F_02_11: Validate Accordion summation for all Lobs ----------------
            # TODO: Expand all accordions on the registries page, then check that the summed numerator and
            # denominator values in the expanded accordions match the totals. Not implemented yet.
            print("Test case F_02_11: Validate Accordion summation for all Lobs is not implemented yet, skipping.")
            config_assists.add_log_update("Test case F_02_11: Validate Accordion summation for all Lobs is not implemented yet, skipping.", driver=driver)

            # ---------------- F_02_12: Validate number of 0/0 measures on all Lobs ----------------
            # TODO: Compare the number of 0/0 measures on each LoB against a previously stored list. Not implemented yet.
            print("Test case F_02_12: Validate number of 0/0 measures on all Lobs is not implemented yet, skipping.")
            config_assists.add_log_update("Test case F_02_12: Validate number of 0/0 measures on all Lobs is not implemented yet, skipping.", driver=driver)

            # ---------------- F_02_13: Validate registry export ----------------
            # Export all registries from the kebab menu, then check the downloaded file has data in it.
            print("Starting test case F_02_13: Validate registry export")
            config_assists.add_log_heartbeat("Starting test case F_02_13: Validate registry export", driver=driver,
                                             status="STARTED")
            if registries_page.is_registries_page_opened():
                print("Registries page opened successfully. Now attempting to click Export All option in kebab menu...")
                registries_page.download_export_all_registries()
                print("Clicked Export All option. Waiting for 2 seconds to observe any potential issues...")
                time.sleep(2)
            else:
                print("Registries page did not open successfully. Current URL:", driver.current_url)

            # Check if the downloaded file has any data in it
            downloaded_file = Helpers.fetch_downloaded_file(rc.lane_id)
            if downloaded_file:
                print(f"Downloaded file {downloaded_file}")
                config_assists.add_log_update(f"Downloaded file {downloaded_file}", driver=driver,
                                                 status="INFO")
                if Helpers.does_file_have_data(downloaded_file):
                    config_assists.add_log_test_case(
                        message="Validate registry export",
                        test_case_id="F_02_13",
                        status='PASSED', driver=driver,
                        comment=f"Downloaded file {downloaded_file} has data in it, registry export seems to be working fine.")
                    Helpers.delete_file(downloaded_file)
                else:
                    config_assists.add_log_test_case(
                        message="Validate registry export",
                        test_case_id="F_02_13",
                        status='FAILED', driver=driver,
                        comment=f"Downloaded file {downloaded_file} is empty, registry export seems to be broken.")
                    failed_cases += 1
                    Helpers.delete_file(downloaded_file)
                    print(f"Deleted file {downloaded_file}")
                    config_assists.add_log_update(f"Deleted file {downloaded_file}", driver=driver,
                                                     status="INFO")
            else:
                config_assists.add_log_test_case(
                    message="Validate registry export",
                    test_case_id="F_02_13",
                    status='FAILED', driver=driver,
                    comment=f"No file was downloaded after clicking Export All, registry export seems to be broken.")
                failed_cases += 1

            print("Finished test case F_02_13: Validate registry export")
            config_assists.add_log_heartbeat("Finished test case F_02_13: Validate registry export", driver=driver,
                                             status="FINISHED")
            registries_page.navigate_to_url(rc.base_landing_url)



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



        except Exception as e:
            traceback.print_exc()
            raise




