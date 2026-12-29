import os
import time
import traceback

import pytest

from core.base_page import HeaderNavBar
from pages.cozeva_file_upload_feature_page import FileUploadFeaturePage

# False: skipped cases are only printed to the console, not written to the result. True: they are logged as SKIPPED.
LOG_SKIPPED = False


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
          F_12_21_4: Send -> the reply text and an attachment (any name) show on the ticket
          F_12_21_5: Click the attachment -> opens in a new tab (PDF) or downloads (file deleted after)
                     (then the ticket tab is closed)
          F_12_22_1: Support Tools -> Delete Testing Data popup opens
          F_12_22_2: Delete type "Support Activity ID" + saved ID -> Delete
          F_12_22_3: Support Activity list filtered by Ticket No no longer shows the ticket
         Existing ticket, only after the delete above succeeded:
          F_12_23_1: Open the Support Activity list of 5510
          F_12_23_2: Open tickets one by one (new tab) until one has an attachment; SKIPPED if none of
                     the first 50 has one
          F_12_23_3: Click the attachment -> opens in a new tab (PDF) or downloads (file deleted after)
         Case Management:
          F_12_26_1: Open the Case Management list (hardcoded link, customer 5510)
          F_12_26_2: Click the first patient -> patient dashboard opens in a new tab
          F_12_26_3: Case Management -> Tasks tab shows the patient's tasks
          F_12_26_4: Click the first task whose Status is Open; SKIPPED if none is open
          F_12_26_5: Edit -> Yes -> the open lock icon shows
          F_12_26_6: More (3 dots) -> Add Attachment window opens
          F_12_26_7: Attach a random PDF/image sample, under a unique name
          F_12_26_8: Save -> a paper clip shows on the task
          F_12_27_1: Click the paper clip -> an attachment is listed (ours if its file id is found)
          F_12_27_2: Click the file name -> Attachment Preview window opens
          F_12_27_3: The preview of the file is visible
          F_12_27_4: Delete the attachment (Add Attachment window, trash icon, Save) -> only that file
                     is gone: earlier attachments remain, or the paper clip disappears if there were none. Runs whenever Save was clicked, even if a step in between failed
         Risk / Quality POC (row 30, patient 383FBHW, the same path on every environment):
          F_12_30_1: Open the patient dashboard (CareOps tab)
          F_12_30_2: The HCC Conditions section is present; SKIPPED (with the Risk POC steps) if not
          F_12_30_3: Click the first HCC edit icon -> 2 options show
          F_12_30_4: Choose the second, Confirm/Disconfirm -> the Risk POC page loads with its Attach
                     Document section (file input #edit-file-upload)
          F_12_30_5: Upload a random PDF/image under a unique name in Attach Document -> its name or the
                     preview section shows
          F_12_30_6: The preview of the uploaded file shows
          F_12_30_7: Click an add_box icon
          F_12_30_8: Quality -> the page loads (runs when the Risk POC passed or was skipped)
          F_12_30_9..11: cloud_upload -> Attach Document window; upload a PDF/image -> the preview section
                     opens; its preview shows
          F_12_30_12: Click a random add_circle (Add row)
          F_12_30_13: Delete, reason "CozevaQA", Okay -> the Quality POC task is deleted, the Risk POC
                      page shows (runs whenever the Quality POC task was opened)
          F_12_30_14: Delete on the Risk POC page, reason "CozevaQA", Okay -> the Risk POC task is deleted
                      (runs whenever Confirm/Disconfirm was clicked)
         Settings - profile picture:
          F_12_33_1: Open Settings - Profile; SKIPPED (with the rest) if the user already has their own
                     picture, so it is not lost
          F_12_33_2: Choose a random sample image (jpg / jpeg / png / gif) in Upload picture
          F_12_33_3: Save -> the page reloads with the picture
          F_12_33_4..5: The picture shows in the profile (img.profile_img) and the header (img.navbar_userimg)
          F_12_33_6: Tick Delete picture and Save (runs whenever the picture was saved)
          F_12_33_7..8: The profile shows def_user.png again and the header the account_circle icon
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
            if status == "SKIPPED" and not LOG_SKIPPED:
                return  # printed only, kept out of the result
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

        def skip(case_id, message, comment):
            # A case that is not run; it is in the result only when LOG_SKIPPED is True
            if LOG_SKIPPED:
                heartbeat(case_id, message)
            log(case_id, message, "SKIPPED", comment)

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

        # FILE_UPLOAD_SECTIONS picks the sections to run, comma separated: support, case_management, poc,
        # settings, pending. Unset or empty: all of them.
        wanted = {s.strip().lower() for s in os.getenv("FILE_UPLOAD_SECTIONS", "").split(",") if s.strip()}
        unknown = wanted - {"support", "case_management", "poc", "settings", "pending"}
        if unknown:
            raise ValueError(f"Unknown FILE_UPLOAD_SECTIONS: {sorted(unknown)}")

        def section_on(name):
            return not wanted or name in wanted

        rc.base_landing_url = driver.current_url
        header_nav = HeaderNavBar(driver)
        page = FileUploadFeaturePage(driver, lane_id=rc.lane_id)

        try:
            config_assists.add_log_heartbeat("Starting Regression on F_12_File_Upload", driver=driver,
                                             status="STARTED")

            # ================= SUPPORT TICKET =================
            if section_on("support"):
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
                        skip(case_id, message, f"Not run: {stopped_at} failed.")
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
                        skip(case_id, message, f"Not run: {stopped_at} failed.")
                        continue
                    passed = run_case(case_id, message, check)
                    if case_id == "F_12_19_1":
                        ticket_tab_open = passed
                    # A failed download does not stop the other downloads; a failed open/list does
                    if not passed and case_id in ("F_12_19_1", "F_12_19_2"):
                        stopped_at = case_id

                # ---- Reply with random files on the same ticket tab, then check the reply's attachments ----
                reply = {"link": None}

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
                    posted, reply["link"], detail = page.send_reply()
                    return posted and reply["link"] is not None, f"Send clicked: {detail}."

                def check_reply_download():
                    passed, detail = page.open_existing_attachment(reply["link"])
                    return passed, f"{detail}."

                reply_steps = [
                    ("F_12_21_1", "Click Reply - reply section opens", check_reply_open),
                    ("F_12_21_2", f"Type '{FileUploadFeaturePage.REPLY_MESSAGE}'", check_reply_text),
                    ("F_12_21_3", f"Attach {reply_files}", check_reply_attach),
                    ("F_12_21_4", "Send - reply and an attachment shown on the ticket", check_reply_send),
                    ("F_12_21_5", "Open or download an available attachment", check_reply_download),
                ]

                stopped_at = None if ticket_tab_open else "F_12_19_1 (ticket tab not open)"
                for case_id, step_name, check in reply_steps:
                    message = f"{module} - Reply with attachments - {step_name}"
                    if stopped_at:
                        skip(case_id, message, f"Not run: {stopped_at} failed.")
                        continue
                    passed = run_case(case_id, message, check)
                    if not passed:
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
                        skip(case_id, message, f"Not run: {stopped_at} failed.")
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
                        skip(case_id, message, not_run)
                    elif not run_case(case_id, message, check):
                        not_run = f"Not run: {case_id} did not pass."
                try:
                    page.close_extra_tabs()
                except Exception:
                    traceback.print_exc()

            # ================= CASE MANAGEMENT =================
            if section_on("case_management"):
                def check_cm_list():
                    page.open_case_list()
                    return True, "Case Management list opened (customer 5510)."

                def check_cm_patient():
                    return True, f"First patient's dashboard opened in a new tab ({page.open_first_patient()})."

                def check_cm_tasks():
                    count = page.open_patient_tasks()
                    return True, f"Case Management - Tasks tab opened: {count} tasks listed."

                def check_cm_open_task():
                    task_id = page.open_first_open_task()
                    if task_id is None:
                        return None, "The first patient has no task with Status Open in the list."
                    return True, f"Task #{task_id} (Status Open) opened."

                def check_cm_edit():
                    if page.unlock_task():
                        return True, "Edit and Yes clicked; the open lock icon shows."
                    return True, "The task was already unlocked (open lock icon)."

                def check_cm_add_attachment():
                    page.open_add_attachment()
                    return True, "Add Attachment window opened."

                def check_cm_attach():
                    name = page.prepare_upload_file()
                    shown = page.attach_file()
                    return True, (f"{page.sample_name} attached as {name}; "
                                  f"name {'shown' if shown else 'not shown'} in the window.")

                def check_cm_save():
                    page.save_attachment()
                    return True, f"Saved; the paper clip shows on task #{page.task_id}."

                def check_cm_popover():
                    name = page.open_attachment_popover()
                    return True, f"Paper clip clicked; {name} is listed."

                def check_cm_preview_opens():
                    page.open_attachment_preview()
                    return True, f"Attachment Preview window opened (clicked by: {page.preview_opened_by})."

                def check_cm_preview():
                    problem = page.preview_problem()
                    if problem and not page.preview_expected():
                        return None, f"{page.viewed_name} is not a PDF or image, so it may have no preview ({problem})."
                    if problem:
                        return False, f"Preview of {page.viewed_name} is not visible: {problem}."
                    return True, f"Preview of {page.viewed_name} is visible."

                def check_cm_delete():
                    deleted, detail = page.delete_attachment()
                    return deleted, f"Task #{page.task_id}: {detail}."

                upload_group, view_group = "Upload attachment to a task", "View task attachment"
                cm_steps = [
                    ("F_12_26_1", upload_group, "Open the Case Management list", check_cm_list),
                    ("F_12_26_2", upload_group, "Open the first patient (new tab)", check_cm_patient),
                    ("F_12_26_3", upload_group, "Open the patient's Case Management tasks", check_cm_tasks),
                    ("F_12_26_4", upload_group, "Open a task with Status Open", check_cm_open_task),
                    ("F_12_26_5", upload_group, "Edit the task - open lock icon shows", check_cm_edit),
                    ("F_12_26_6", upload_group, "Add Attachment window opens", check_cm_add_attachment),
                    ("F_12_26_7", upload_group, "Attach a PDF or image", check_cm_attach),
                    ("F_12_26_8", upload_group, "Save - paper clip shows on the task", check_cm_save),
                    ("F_12_27_1", view_group, "Paper clip lists an attachment", check_cm_popover),
                    ("F_12_27_2", view_group, "File name opens the Attachment Preview window", check_cm_preview_opens),
                    ("F_12_27_3", view_group, "Preview is visible", check_cm_preview),
                    ("F_12_27_4", view_group, "Delete the attachment", check_cm_delete),
                ]
                # A failed preview does not stop the steps after it
                cm_independent = ("F_12_27_3", "F_12_27_4")
                not_run = None
                for case_id, group, step_name, check in cm_steps:
                    message = f"Case Management - {group} - {step_name}"
                    # Once Save was clicked the file may be on the task: always try to delete it
                    must_clean_up = case_id == "F_12_27_4" and page.save_clicked
                    if not_run and not must_clean_up:
                        skip(case_id, message, not_run)
                    elif not run_case(case_id, message, check):
                        if must_clean_up:
                            config_assists.add_log_update(f"Attachment {page.upload_name} may still be on "
                                                          f"task #{page.task_id}: the delete failed.", driver=driver)
                        if case_id not in cm_independent:
                            not_run = f"Not run: {case_id} did not pass."
                try:
                    page.remove_upload_copy()
                    page.close_extra_tabs()
                except Exception:
                    traceback.print_exc()

            # ================= RISK AND QUALITY POC =================
            if section_on("poc"):
                def check_poc_dashboard():
                    return True, f"Patient dashboard opened ({page.open_poc_dashboard()})."

                def check_hcc_section():
                    if page.has_hcc_section():
                        return True, "HCC Conditions section is present."
                    return None, "No HCC Conditions section on the dashboard; Risk POC skipped."

                def check_hcc_edit():
                    count = page.open_hcc_edit_options()
                    return True, f"First HCC edit icon clicked ({count} edit icons on the page); its options show."

                def check_confirm_disconfirm():
                    page.choose_confirm_disconfirm()
                    return True, "Confirm/Disconfirm chosen; the Risk POC page loaded with its Attach Document section."

                def check_attach_window():
                    page.open_attach_window()
                    return True, "cloud_upload clicked; the Attach Document window opened."

                def upload_check(kind):
                    def check():
                        name, progress, pane, listed = page.upload_poc_file(kind)
                        sample = page.poc_uploads[kind]["sample"]
                        loading = "upload progress shown" if progress else "no progress seen (it may have been too quick)"
                        named = "its name shows" if listed else "its name does not show (the site converts uploads to PDF)"
                        opened = "the preview section opened" if pane else "no preview section (close button) seen"
                        # Quality: the preview section must open. Risk: the name or the preview section must show.
                        if not pane and (kind == "quality" or not listed):
                            return False, f"{sample} uploaded as {name}, but {opened}; {named} ({loading})."
                        return True, f"{sample} uploaded as {name}; {loading}; {opened}; {named}."
                    return check

                def preview_check(kind):
                    def check():
                        problem, detail = page.poc_preview_problem(kind)
                        name = page.poc_uploads.get(kind, {}).get("name", "the file")
                        if problem:
                            return False, f"Preview of {name}: {problem}."
                        return True, f"Preview of {name} shows ({detail})."
                    return check

                def check_add_box():
                    count, after = page.click_add_box()
                    return True, f"add_box clicked ({count} on the page); icon now: {after or 'gone'}."

                def check_quality_open():
                    if page.open_quality(timeout=60 if page.poc_opened else 15):
                        return True, "Quality clicked; the Quality POC page loaded (cloud_upload icon shows)."
                    if not page.poc_opened:
                        return None, "The POC page was not opened (Risk POC skipped) and the dashboard has no Quality button."
                    return False, "No Quality button on the POC page."

                def check_add_row():
                    count, metric = page.click_add_row()
                    return True, f"A random add_circle clicked (metric {metric}; {count} on the page)."

                def check_quality_delete():
                    where = page.delete_quality_task()
                    return True, (f"Delete, reason '{page.DELETE_REASON_TEXT}', Okay: Quality POC task deleted; "
                                  f"now on {where}.")

                def check_risk_delete():
                    where = page.delete_risk_task()
                    return True, (f"Delete, reason '{page.DELETE_REASON_TEXT}', Okay: Risk POC task deleted; "
                                  f"now on {where}.")

                risk, quality, cleanup = "Risk POC", "Quality POC", "Delete"
                poc_steps = [
                    ("F_12_30_1", risk, "Open the patient dashboard", check_poc_dashboard),
                    ("F_12_30_2", risk, "HCC Conditions section is present", check_hcc_section),
                    ("F_12_30_3", risk, "Click the first HCC edit icon", check_hcc_edit),
                    ("F_12_30_4", risk, "Choose Confirm/Disconfirm - the POC page loads", check_confirm_disconfirm),
                    ("F_12_30_5", risk, "Upload a PDF or image in Attach Document", upload_check("risk")),
                    ("F_12_30_6", risk, "Preview of the uploaded file shows", preview_check("risk")),
                    ("F_12_30_7", risk, "Click an add_box icon", check_add_box),
                    ("F_12_30_8", quality, "Open Quality - the page loads", check_quality_open),
                    ("F_12_30_9", quality, "cloud_upload - Attach Document window opens", check_attach_window),
                    ("F_12_30_10", quality, "Upload a PDF or image", upload_check("quality")),
                    ("F_12_30_11", quality, "Preview of the uploaded file shows", preview_check("quality")),
                    ("F_12_30_12", quality, "Click a random add_circle", check_add_row),
                    ("F_12_30_13", cleanup, "Delete the Quality POC task - Risk POC page shows", check_quality_delete),
                    ("F_12_30_14", cleanup, "Delete the Risk POC task", check_risk_delete),
                ]
                # Each part stops at its first failure; a failed preview does not stop the steps after it.
                # Without HCC Conditions only the Risk POC is skipped; Quality runs when the dashboard opened
                # and the Risk POC passed or was skipped. Each task the test opened is always deleted.
                poc_independent = ("F_12_30_6", "F_12_30_11")
                task_opened = {"F_12_30_13": lambda: page.quality_opened, "F_12_30_14": lambda: page.poc_opened}
                not_run = None
                for case_id, part, step_name, check in poc_steps:
                    message = f"POC - {part} - {step_name}"
                    if case_id == "F_12_30_8" and not_run and not_run.startswith("Skipped"):
                        not_run = None  # the Risk POC was skipped (no HCC Conditions): go on with Quality
                    if case_id in task_opened:
                        if not task_opened[case_id]():
                            skip(case_id, message, "Not run: the test did not open this task.")
                        elif not run_case(case_id, message, check):
                            config_assists.add_log_update(f"{step_name}: failed, the task may still be on patient "
                                                          f"383FBHW.", driver=driver)
                        continue
                    if not_run:
                        skip(case_id, message, not_run)
                        continue
                    passed = run_case(case_id, message, check)
                    if passed is None and case_id == "F_12_30_2":
                        not_run = "Skipped: no HCC Conditions section on the dashboard."
                    elif passed is None:
                        not_run = f"Not run: {case_id} was skipped."
                    elif not passed and case_id not in poc_independent:
                        not_run = ("Not run: the patient dashboard did not open." if case_id == "F_12_30_1"
                                   else f"Not run: {case_id} did not pass.")
                try:
                    page.remove_poc_copies()
                    page.close_extra_tabs()
                except Exception:
                    traceback.print_exc()

            # ================= SETTINGS - PROFILE PICTURE =================
            if section_on("settings"):
                def check_settings_open():
                    src = page.open_settings_profile()
                    if not page.has_default_picture(src):
                        return None, (f"The user already has their own profile picture ({src}); not changed, "
                                      f"so it is not lost.")
                    return True, f"Settings - Profile opened; the default picture shows ({src})."

                def check_settings_choose():
                    name, count = page.choose_picture()
                    if count < 1:
                        return False, f"{name} chosen but the picture field holds no file."
                    return True, f"{name} chosen in the picture field."

                def check_settings_save():
                    message = page.save_picture()
                    return True, f"Saved; the page reloaded with {page.picture_name} as the profile picture. {message}".strip()

                def picture_check(where, uploaded):
                    def check():
                        finder = page.profile_picture_problem if where == "profile" else page.header_picture_problem
                        problem = finder(uploaded)
                        shown = page.picture_name if uploaded else "the default picture"
                        if problem:
                            return False, f"{where.capitalize()}: {problem}."
                        return True, f"{where.capitalize()} shows {shown}."
                    return check

                def check_settings_delete():
                    message = page.delete_picture()
                    return True, f"Delete picture ticked and saved; the page reloaded. {message}".strip()

                settings_steps = [
                    ("F_12_33_1", "Open Settings - Profile (default picture)", check_settings_open),
                    ("F_12_33_2", "Choose a sample image in Upload picture", check_settings_choose),
                    ("F_12_33_3", "Save - the page reloads with the picture", check_settings_save),
                    ("F_12_33_4", "Profile shows the uploaded picture", picture_check("profile", True)),
                    ("F_12_33_5", "Header shows the uploaded picture", picture_check("header", True)),
                    ("F_12_33_6", "Tick Delete picture and Save", check_settings_delete),
                    ("F_12_33_7", "Profile shows the default picture", picture_check("profile", False)),
                    ("F_12_33_8", "Header shows the account_circle icon", picture_check("header", False)),
                ]
                # The picture checks don't stop the flow; once Save was clicked the picture is always deleted
                settings_independent = ("F_12_33_4", "F_12_33_5", "F_12_33_7", "F_12_33_8")
                not_run = None
                for case_id, step_name, check in settings_steps:
                    message = f"Settings - Upload profile picture - {step_name}"
                    must_clean_up = case_id == "F_12_33_6" and page.picture_saved
                    if not_run and not must_clean_up:
                        skip(case_id, message, not_run)
                        continue
                    passed = run_case(case_id, message, check)
                    if passed is None:
                        not_run = "Not run: the user already has their own profile picture."
                    elif not passed:
                        if must_clean_up:
                            config_assists.add_log_update(
                                f"Profile picture {page.picture_name} may still be set: the delete failed.", driver=driver)
                        if case_id not in settings_independent:
                            not_run = f"Not run: {case_id} did not pass."

            # ================= OTHER MODULES (details not provided yet) =================
            if section_on("pending"):
                pending_modules = [
                    (range(1, 7), "Side bar"),
                    (range(7, 10), "Navigate from task ID"),
                    (range(10, 15), "History from patient menu"),
                    (range(15, 18), "Patient Menu"),
                    (range(24, 26), "Tip Sheet"),
                    (range(28, 29), "Banner"),
                    (range(29, 30), "PCR"),
                    (range(31, 32), "Notification"),
                    (range(32, 33), "Annotation Reply"),
                    (range(34, 35), "CSG"),
                ]
                for rows, module_name in pending_modules:
                    for row in rows:
                        case_id, message = f"F_12_{row:02d}_1", f"{module_name} - Row {row:02d}"
                        skip(case_id, message, "Details not provided yet.")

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
