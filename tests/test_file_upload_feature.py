import time
import traceback

import pytest

from core.base_page import HeaderNavBar
from pages.cozeva_file_upload_feature_page import FileUploadFeaturePage


@pytest.mark.FileUploadTestPackage
class TestFileUpload:

    @pytest.mark.SupportFileUpload
    def test_support_file_upload(self, logged_in_driver, base_url, config_assists):
        """
        Feature - F_12_File_Upload (customer 5510 - Simulated Customer 1 (Deid))

        Test Case IDs - F_12_NN_S (NN = row of the File Upload checklist, S = step)
         Support Ticket:
          F_12_18_1: Open Support Activity (hardcoded link, filtered to 5510)
          F_12_18_2: Add button opens the new ticket popup
          F_12_18_3: Fill the form - Subject, Client 5510, random Module Type, random Support Type,
                     Cozeva ID "NA", Steps to recreate "NA", Assigned To "Neha Sikder" (first suggestion),
                     first Urgency
          F_12_18_4: Attach 2 random sample files from assets/ (any accepted type, different every run)
          F_12_18_5: Submit -> popup closes; the ticket is found in the list by its subject and
                     its number (#ID) is saved for the delete
          F_12_19_1: Click the ticket number in the list -> ticket opens in a new tab
          F_12_19_2: Both attachments are shown on the ticket
          F_12_19_3..4: Click each attachment (a PDF opens in a new tab, which is closed after and the
                     file is fetched; other types download) -> same size and content as the uploaded file
          Reply, on the same ticket tab:
          F_12_21_1: Click Reply -> reply section opens at the bottom
          F_12_21_2: Type "Testing purpose- CozevaQA" in Message
          F_12_21_3: Attach 2 other random sample files (not the ticket's); wait until Send is enabled
          F_12_21_4: Send -> the reply text and both attachments show on the ticket
          F_12_21_5..6: Download each reply attachment -> same size and content as the uploaded file
                     (then the ticket tab is closed)
          F_12_22_1: Support Tools -> Delete Testing Data popup opens
          F_12_22_2: Delete type "Support Activity ID" + saved ID -> Delete
          F_12_22_3: Support Activity list filtered by Ticket No no longer shows the ticket
         Existing ticket, only after the delete above succeeded:
          F_12_23_1: Open the Support Activity list of 5510
          F_12_23_2: Open tickets one by one (new tab) until one has an attachment; SKIPPED if none of
                     the first 50 has one
          F_12_23_3: Click the attachment -> opens in a new tab (PDF) or downloads (file deleted after)
         Other checklist rows: SKIPPED until their details are provided.
        """
        driver = logged_in_driver
        rc = config_assists.get_run_configuration()
        failed_cases = 0
        case_started = {}

        def time_taken(test_case_id):
            # Seconds from the case start to now (report "Time Taken" column); 0.00 if the case never started
            started = case_started.pop(test_case_id, None)
            return f"{time.perf_counter() - started:.2f}" if started is not None else "0.00"

        def heartbeat(case_id, message):
            case_started[case_id] = time.perf_counter()
            config_assists.add_log_heartbeat(f"Starting {case_id}: {message}", driver=driver, status="STARTED")

        def log(test_case_id, message, status, comment):
            nonlocal failed_cases
            elapsed = time_taken(test_case_id)
            print(f"[{test_case_id}] {status} ({elapsed}s): {comment}")
            config_assists.add_log_test_case(
                message=message,
                test_case_id=test_case_id,
                status=status,
                driver=driver,
                time_taken_ms=elapsed,
                comment=comment
            )
            if status == "FAILED":
                failed_cases += 1

        def run_case(case_id, message, check):
            """Run one check; an exception fails the case. Returns passed.

            The check returns (passed, comment); passed None logs the case as SKIPPED.
            """
            heartbeat(case_id, message)
            try:
                passed, comment = check()
            except Exception as e:
                traceback.print_exc()
                passed, comment = False, f"{type(e).__name__}: {e}"
            status = "SKIPPED" if passed is None else "PASSED" if passed else "FAILED"
            log(case_id, message, status, comment)
            return passed

        rc.base_landing_url = driver.current_url
        header_nav = HeaderNavBar(driver)
        page = FileUploadFeaturePage(driver, lane_id=rc.lane_id)

        try:
            config_assists.add_log_heartbeat("Starting Regression on F_12_File_Upload", driver=driver,
                                             status="STARTED")

            # ================= SUPPORT TICKET =================
            module = "Support Ticket"
            client_name = None
            try:
                client_name = config_assists.db.get_customer_name_from_id(int(FileUploadFeaturePage.TICKET_CLIENT_ID))
            except Exception:
                traceback.print_exc()  # the Client option is then matched on 5510 only

            # Random attachments for this run: the ticket's, then different ones for the reply
            ticket_files = page.pick_random_samples(FileUploadFeaturePage.TICKET_ATTACHMENT_COUNT)
            reply_files = page.pick_random_samples(FileUploadFeaturePage.REPLY_ATTACHMENT_COUNT, exclude=ticket_files)
            print(f"[FileUpload] Ticket attachments: {ticket_files}; reply attachments: {reply_files}")

            def check_open():
                page.open_support_activity()
                return True, "Support Activity list opened (payer 5510)."

            def check_popup():
                if page.open_new_ticket_popup():
                    return True, "New ticket popup opened."
                return False, "Subject field did not appear after clicking Add."

            def check_fill():
                picked = page.fill_ticket_form(client_name)
                return True, "; ".join(f"{field}: {value}" for field, value in picked.items())

            def check_attach():
                names = ticket_files
                shown, in_input, seconds = page.attach_ticket_files(names)
                took = f"Upload finished in {seconds:.0f}s (Submit enabled)."
                if len(shown) == len(names):
                    return True, f"{took} Attached and shown on the form: {shown}."
                if in_input == len(names):
                    return True, f"{took} {in_input} files selected in the file input ({names}); names not shown on the form."
                return False, f"{took} Attached {names}; shown on the form: {shown}; files in the input: {in_input}."

            def check_submit():
                closed, message = page.submit_ticket()
                if not closed:
                    return False, f"Ticket not submitted. {message}"
                ticket_id = page.read_ticket_id()
                if not ticket_id:
                    return False, (f"Popup closed but ticket '{page.ticket_subject}' was not found in the "
                                   f"Support Activity list. {message}").strip()
                return True, f"Ticket #{ticket_id} '{page.ticket_subject}' submitted and found in the list. {message}".strip()

            create_steps = [
                ("F_12_18_1", "Open Support Activity", check_open),
                ("F_12_18_2", "Add button opens the new ticket popup", check_popup),
                ("F_12_18_3", "Fill the ticket form", check_fill),
                ("F_12_18_4", "Attach files", check_attach),
                ("F_12_18_5", "Submit and find the ticket in the list", check_submit),
            ]

            ticket_created = False
            stopped_at = None
            for case_id, step_name, check in create_steps:
                message = f"{module} - Create ticket with attachments - {step_name}"
                if stopped_at:
                    heartbeat(case_id, message)
                    log(case_id, message, "SKIPPED", f"Not run: {stopped_at} failed.")
                    continue
                if run_case(case_id, message, check):
                    ticket_created = case_id == "F_12_18_5"
                else:
                    stopped_at = case_id

            # ---- Open the new ticket (new tab) and download + check its attachments ----
            attached = ticket_files
            found_links = {}

            def check_open_ticket():
                if page.open_ticket_in_new_tab():
                    return True, f"Ticket #{page.ticket_id} opened in a new tab ({driver.current_url})."
                return False, f"Clicking ticket #{page.ticket_id} did not open a new tab."

            def check_attachments_listed():
                found_links.update(page.ticket_attachment_links(attached))
                missing = [n for n in attached if n not in found_links]
                if missing:
                    return False, f"Attachments not shown on the ticket: {missing}; found: {list(found_links)}."
                return True, f"All attachments shown on the ticket: {attached}."

            def check_download(name):
                def check():
                    if name not in found_links:
                        return False, f"{name} is not shown on the ticket, nothing to download."
                    downloaded, how = page.download_attachment(found_links[name], name)
                    same, detail = page.same_as_sample(downloaded, name)
                    return same, f"{name} {how}; saved as '{downloaded.name}': {detail}."
                return check

            view_steps = [("F_12_19_1", "Open the ticket from its number (new tab)", check_open_ticket),
                          ("F_12_19_2", "Attachments shown on the ticket", check_attachments_listed)]
            view_steps += [(f"F_12_19_{i}", f"Download {name} and compare with the uploaded file", check_download(name))
                           for i, name in enumerate(attached, start=3)]

            stopped_at = None if ticket_created and page.ticket_id else "F_12_18 (no ticket created in this run)"
            ticket_tab_open = False
            for case_id, step_name, check in view_steps:
                message = f"{module} - Check ticket attachments - {step_name}"
                if stopped_at:
                    heartbeat(case_id, message)
                    log(case_id, message, "SKIPPED", f"Not run: {stopped_at} failed.")
                    continue
                passed = run_case(case_id, message, check)
                if case_id == "F_12_19_1":
                    ticket_tab_open = passed
                # A failed download does not stop the other downloads; a failed open/list does
                if not passed and case_id in ("F_12_19_1", "F_12_19_2"):
                    stopped_at = case_id

            # ---- Reply with random files on the same ticket tab, then check the reply's attachments ----
            reply_links = {}

            def check_reply_open():
                if page.open_reply():
                    return True, "Reply clicked; the reply section opened with the Message field."
                return False, "Reply clicked but the reply Message field did not show."

            def check_reply_text():
                shown = page.fill_reply_text()
                return True, f"Message typed: {shown}"

            def check_reply_attach():
                shown, seconds = page.attach_reply_files(reply_files)
                took = f"Upload finished in {seconds:.0f}s (Send enabled)."
                if len(shown) == len(reply_files):
                    return True, f"{took} Attached and shown in the reply: {shown}."
                return False, f"{took} Attached {reply_files}; shown in the reply: {shown}."

            def check_reply_send():
                posted, links, detail = page.send_reply(reply_files)
                reply_links.update(links)
                return posted and len(links) == len(reply_files), f"Send clicked: {detail}."

            def check_reply_download(name):
                def check():
                    if name not in reply_links:
                        return False, f"{name} is not shown in the reply, nothing to download."
                    downloaded, how = page.download_attachment(reply_links[name], name)
                    same, detail = page.same_as_sample(downloaded, name)
                    return same, f"{name} {how}; saved as '{downloaded.name}': {detail}."
                return check

            reply_steps = [
                ("F_12_21_1", "Click Reply - reply section opens", check_reply_open),
                ("F_12_21_2", f"Type '{FileUploadFeaturePage.REPLY_MESSAGE}'", check_reply_text),
                ("F_12_21_3", f"Attach {reply_files}", check_reply_attach),
                ("F_12_21_4", "Send - reply and its attachments shown on the ticket", check_reply_send),
            ]
            reply_steps += [(f"F_12_21_{i}", f"Download reply attachment {name} and compare with the uploaded file",
                             check_reply_download(name))
                            for i, name in enumerate(reply_files, start=5)]

            stopped_at = None if ticket_tab_open else "F_12_19_1 (ticket tab not open)"
            for case_id, step_name, check in reply_steps:
                message = f"{module} - Reply with attachments - {step_name}"
                if stopped_at:
                    heartbeat(case_id, message)
                    log(case_id, message, "SKIPPED", f"Not run: {stopped_at} failed.")
                    continue
                passed = run_case(case_id, message, check)
                # Downloads run on their own; a failure before them stops the reply flow
                if not passed and case_id in ("F_12_21_1", "F_12_21_2", "F_12_21_3"):
                    stopped_at = case_id
            try:
                page.close_ticket_tab()
            except Exception:
                traceback.print_exc()

            # ---- Delete the ticket created in this run (Support Tools -> Delete Testing Data) ----
            ticket_id = page.ticket_id

            def check_delete_popup():
                if page.open_delete_testing_data():
                    return True, "Support Tools opened; Delete Testing Data popup shows the delete type dropdown."
                return False, "Delete Testing Data popup did not show the delete type dropdown."

            def check_delete():
                option, message = page.delete_support_ticket(ticket_id)
                return True, f"Delete type '{option}', ID {ticket_id}, Delete clicked. {message}".strip()

            def check_deleted():
                shown, filter_applied = page.ticket_in_list(ticket_id)
                if shown:
                    return False, f"Ticket #{ticket_id} is still in the Support Activity list after the delete."
                if not filter_applied:
                    return False, (f"Ticket #{ticket_id} is not on the list page, but the ID could not be typed "
                                   f"in the Ticket No filter, so this is not proven.")
                return True, f"Ticket #{ticket_id} is no longer found in the Support Activity list (filtered by Ticket No)."

            delete_steps = [
                ("F_12_22_1", "Open Delete Testing Data", check_delete_popup),
                ("F_12_22_2", "Delete the ticket by Support Activity ID", check_delete),
                ("F_12_22_3", "Ticket no longer in the Support Activity list", check_deleted),
            ]
            stopped_at = None if ticket_created and ticket_id else "F_12_18 (no ticket created in this run)"
            for case_id, step_name, check in delete_steps:
                message = f"{module} - Delete ticket from Delete Testing Data - {step_name}"
                if stopped_at:
                    heartbeat(case_id, message)
                    log(case_id, message, "SKIPPED", f"Not run: {stopped_at} failed.")
                    continue
                if not run_case(case_id, message, check):
                    stopped_at = case_id
            try:
                page.close_extra_tabs()
            except Exception:
                traceback.print_exc()
            if ticket_created and stopped_at:
                config_assists.add_log_update(
                    f"Ticket #{ticket_id} '{page.ticket_subject}' may still exist: the delete flow stopped at {stopped_at}.",
                    driver=driver)

            # ---- Existing tickets: find one with an attachment and open it ----
            existing = {}

            def check_existing_list():
                ids = page.open_existing_tickets()
                if ids:
                    return True, f"Support Activity list opened (payer 5510): {len(ids)} tickets on the first page."
                return False, "Support Activity list (payer 5510) shows no tickets."

            def check_find_attachment():
                found_id, link, opened = page.find_existing_attachment()
                if link is None:
                    return None, f"No attachment found: {opened} existing tickets opened, none has one."
                existing.update(id=found_id, link=link)
                return True, f"Ticket #{found_id} has an attachment ({opened} tickets opened)."

            def check_open_attachment():
                passed, detail = page.open_existing_attachment(existing["link"])
                return passed, f"Ticket #{existing['id']}: {detail}."

            existing_steps = [
                ("F_12_23_1", "Open the Support Activity list", check_existing_list),
                ("F_12_23_2", "Find a ticket with an attachment", check_find_attachment),
                ("F_12_23_3", "Click the attachment - opens in a new tab or downloads", check_open_attachment),
            ]
            # stopped_at still holds the step the delete flow stopped at, if any
            not_run = f"Not run: the ticket was not deleted (stopped at {stopped_at})." if stopped_at else None
            for case_id, step_name, check in existing_steps:
                message = f"{module} - Existing ticket attachment - {step_name}"
                if not_run:
                    heartbeat(case_id, message)
                    log(case_id, message, "SKIPPED", not_run)
                elif not run_case(case_id, message, check):
                    not_run = f"Not run: {case_id} did not pass."
            try:
                page.close_extra_tabs()
            except Exception:
                traceback.print_exc()

            # ================= OTHER MODULES (details not provided yet) =================
            pending_modules = [
                (range(1, 7), "Side bar"),
                (range(7, 10), "Navigate from task ID"),
                (range(10, 15), "History from patient menu"),
                (range(15, 18), "Patient Menu"),
                (range(24, 26), "Tip Sheet"),
                (range(26, 28), "Case Management"),
                (range(28, 29), "Banner"),
                (range(29, 30), "PCR"),
                (range(30, 31), "POC"),
                (range(31, 32), "Notification"),
                (range(32, 33), "Annotation Reply"),
                (range(33, 34), "Settings"),
                (range(34, 35), "CSG"),
            ]
            for rows, module_name in pending_modules:
                for row in rows:
                    case_id, message = f"F_12_{row:02d}_1", f"{module_name} - Row {row:02d}"
                    heartbeat(case_id, message)
                    log(case_id, message, "SKIPPED", "Details not provided yet.")

            config_assists.add_log_heartbeat("Finished File Upload cases", driver=driver, status="FINISHED")
            if failed_cases == 0:
                config_assists.add_log_update("All test cases passed for " + rc.test_name, driver=driver)
            else:
                config_assists.add_log_update(f"{failed_cases} test cases failed for " + rc.test_name, driver=driver)

        finally:
            # Close leftover tabs and return to where the test started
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
