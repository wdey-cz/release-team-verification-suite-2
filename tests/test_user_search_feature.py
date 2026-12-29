import os
import random
import re
import time
import traceback

import pytest

from core.base_page import HeaderNavBar
from pages.cozeva_user_search_page import UserSearchFeaturePage, normalize

# False: skipped cases are only printed to the console, not written to the result. True: they are logged as SKIPPED.
LOG_SKIPPED = False

# USER_SEARCH_SECTIONS picks the sections to run, comma separated. Unset or empty: all of them.
# connect_account, log_in and add_delegate need the user made by user_creation, so they turn it on.
SECTIONS = ("user_list", "batch_share", "analytics", "support_ticket", "case_management", "delete_testing_data",
            "pcr", "bridge", "user_creation", "connect_account", "log_in", "add_delegate", "pending")
# Sections that search a user picked from the User List (or need its customer): the users are collected first
NEEDS_USERS = ("user_list", "batch_share", "analytics", "support_ticket", "case_management", "delete_testing_data",
               "pcr", "user_creation", "add_delegate")
# USER_SEARCH_CUSTOMER=5510 or 5520 picks the customer; unset: one of the two at random
# Roles tried, in order, for a user that belongs to only one customer (the customer separation check in F_US_01).
# Customer Support users can belong to several customers, so they are not used for it.
ISOLATION_ROLES = ("Provider", "Office Admin")


@pytest.mark.UserSearchTestPackage
class TestUserSearch:

    @pytest.mark.SupportUserSearch
    def test_support_user_search(self, logged_in_driver, base_url, config_assists):
        """
        Feature - User Search (ported from the standalone User Search tool)
        Customer: Simulated Customer 1 (Deid) [5510] or Simulated Customer 2 (Deid) [5520], picked at random
        (USER_SEARCH_CUSTOMER overrides). If it has no Customer Support user, the other one is used.
        "The CS user" below is the Customer Support user picked from the User List; a suggestion matches it
        when it contains its username or its first + last name (their parts in any order).
        "No such user": a random username that does not exist (zzq_nouser_xxxxxx, new each run); searching it
        must show nothing, or only a 'No match found' line. Any real entry fails (the search ignored the text).

        Test Case IDs - F_US_NN_S (NN = area, in the tool's order; S = step)
         F_US_01 User List: read the role names from the User List's Role filter; for each role open the
                 customer's list filtered by it and pick one random username (no Role filter: roles from the
                 Role column of the first pages); search each one -> its row shows the same username, role and
                 customer; then (last two steps) no such user -> no rows; a Provider / Office Admin user that
                 belongs only to the other Simulated Customer -> listed under that customer, not under this one
         F_US_02 Batch Share: create a batch of 5 patients (first measure of the customer's registries, unique
                 name); open its Share window; search the CS user -> suggested; no such user -> nothing;
                 delete the batch (always, once Create was clicked) -> no longer in the batch list (F_US_02_5)
         F_US_03 Secure Messaging: SKIPPED (pending in the tool)
         F_US_04 Analytics: the chart of the CS user's customer; Share -> user dropdown; search the CS user ->
                 listed; no such user -> nothing
         F_US_05 Support Ticket: new ticket popup; Assigned To "Aritra" -> first suggestion is
                 "Aritra Mukherjee | Cozeva Support | amukherjee.cs"; no such user -> nothing
         F_US_06 Case Management: open task 20763623, Edit; Assignee "Test User" -> suggested; no such user ->
                 nothing
         F_US_07 Delete Testing Data: open it, tick Masqueraded; search the CS user -> suggested; no such user
                 -> nothing (nothing is deleted)
         F_US_08 PCR Support Tool: always Simulated Customer 1 [5510] (PCR's list has no 5520): pick a 5510
                 Customer Support user (the CS user when the run is on 5510); Add form; choose 5510;
                 Managers: that user -> suggested; no such user -> nothing
         F_US_09 Bridge: Linked Accounts; filter 5 random account A names, then 5 account B names -> each is
                 the result; an account name that does not exist -> no result
         F_US_10 User Creation: create Office_Admin_Testing_Purpose_CozevaQA for the customer (a leftover from
                 an earlier run is deleted first); it is found in the User List; at the very end, after all
                 other cases, it is deleted (always, once Create Account was clicked) (F_US_10_4); then it is
                 searched again -> not found (all customers and the run's customer, link search and the
                 filter's search) (F_US_10_5)
         F_US_11 Connect Account: user menu -> Connect/Switch -> Add Account with the new user -> the
                 Verification Code window opens (closed without a code, so nothing is connected)
         F_US_12 Log In: log in as the new user -> its first page shows; log back in with the run's account
                 (always, once logged out); the new user is still found in the User List
         F_US_13 Add Delegate: find the provider (PCP) user picked from the User List (PCP42586_CozevaQA if
                 no role looks like a provider); masquerade; My Settings -> My Team; Add Delegate opens its
                 form; Invite Existing Delegate: First Name 'test', Last Name 'user' -> the created user
                 (Office_Admin_Testing_Purpose_CozevaQA) is in Select Existing Delegate (nothing is selected;
                 skipped if the user was not created); no such user (First Name) -> No match found;
                 switch back (always, once masqueraded) (F_US_13_7)
         F_US_14 Provider Creation: SKIPPED (pending in the tool)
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
                passed, comment = False, f"{type(e).__name__}: {getattr(e, 'msg', None) or e}"
            status = "SKIPPED" if passed is None else "PASSED" if passed else "FAILED"
            log(case_id, message, status, comment)
            return passed

        def run_flow(module, steps, blocked=None, independent=()):
            """Run the steps in order. After a step fails or is skipped the rest are not run, except that a
            failed step listed in `independent` does not stop the others. Returns {case_id: passed}."""
            results = {}
            not_run = f"Not run: {blocked}." if blocked else None
            for case_id, step_name, check in steps:
                message = f"{module} - {step_name}"
                if not_run:
                    skip(case_id, message, not_run)
                    results[case_id] = None
                    continue
                passed = run_case(case_id, message, check)
                results[case_id] = passed
                if passed is None:
                    not_run = f"Not run: {case_id} was skipped."
                elif not passed and case_id not in independent:
                    not_run = f"Not run: {case_id} did not pass."
            return results

        def tidy():
            try:
                page.close_extra_tabs()
            except Exception:
                traceback.print_exc()

        wanted = {s.strip().lower() for s in os.getenv("USER_SEARCH_SECTIONS", "").split(",") if s.strip()}
        unknown = wanted - set(SECTIONS)
        if unknown:
            raise ValueError(f"Unknown USER_SEARCH_SECTIONS: {sorted(unknown)}")
        if wanted & {"connect_account", "log_in", "add_delegate"}:
            wanted.add("user_creation")

        def section_on(name):
            return not wanted or name in wanted

        rc.base_landing_url = driver.current_url
        header_nav = HeaderNavBar(driver)
        page = UserSearchFeaturePage(driver)

        # ---- Customer: 5510 or 5520 at random (USER_SEARCH_CUSTOMER overrides), the other one as fallback ----
        customers = list(UserSearchFeaturePage.CUSTOMERS)
        chosen_env = os.getenv("USER_SEARCH_CUSTOMER", "").strip()
        first_choice = int(chosen_env) if chosen_env else random.choice(customers)
        customer_order = [first_choice] + [c for c in customers if c != first_choice]
        picked = {}       # role -> record {username, first_name, last_name, customer, role}
        users = {}        # "cs" / "provider" -> record

        def describe(record):
            return f"{record['username']} ({record['role']}, {record['customer']})"

        def expect_listed(expected, found, where):
            """Pass when `expected` is one of `found` (case and spaces ignored)."""
            if any(normalize(f) == normalize(expected) for f in found):
                position = [normalize(f) for f in found].index(normalize(expected)) + 1
                return True, f"'{expected}' found in {where} (result {position} of {len(found)})."
            return False, f"'{expected}' not found in {where}; shown: {found[:5]}."

        def words(text):
            # "3500.customersupport_1" -> {"3500", "customersupport_1"}; "customersupport_1, 3500" -> the same
            return {w for w in re.split(r"[^\w]+", normalize(text)) if w}

        def expect_suggested(record, found, where):
            """Pass when a suggestion contains the user's username or first + last name. The parts can come in
            any order: sections show e.g. '3500.customersupport_1' as 'customersupport_1, 3500', or last + first."""
            keys = [normalize(record["username"])]
            full_name = normalize(f"{record['first_name']} {record['last_name']}")
            if full_name:
                keys.append(full_name)
            word_sets = [s for s in (words(record["username"]),
                                     words(f"{record['first_name']} {record['last_name']}")) if s]

            def matches(suggestion):
                text = normalize(suggestion)
                return any(k in text for k in keys) or any(s <= words(suggestion) for s in word_sets)

            hits = [f for f in found if matches(f)]
            if hits:
                position = found.index(hits[0]) + 1
                return True, f"{record['username']} suggested in {where}: '{hits[0]}' (result {position} of {len(found)})."
            return False, f"{record['username']} not in {where}; shown: {found[:5]}."

        # A username that does not exist (new each run): every search for it must come back empty
        no_such_user = "zzq_nouser_" + "".join(random.choices("abcdefghijkmnpqrstuvwxyz23456789", k=6))
        placeholder = re.compile(r"\bno (matching )?(match|matches|result|results|record|records|data|user|users|"
                                 r"entries)\b|nothing found|not found")

        def expect_no_match(found, where, text=no_such_user):
            """Pass when the search shows nothing, or only a 'No match found' style line. Any real entry fails:
            a search that ignores the text (and lists everyone) is caught here."""
            real = [f for f in found if f and not placeholder.search(normalize(f))]
            if real:
                return False, f"'{text}' does not exist, but {where} shows {len(real)}: {real[:5]}."
            shown = f"shows '{found[0]}'" if found else "shows nothing"
            return True, f"'{text}' (does not exist): no match in {where} ({shown})."

        session_lost = None  # set if the run's account could not log back in: nothing more can run

        try:
            config_assists.add_log_heartbeat("Starting Regression on User Search", driver=driver, status="STARTED")

            # ================= F_US_01 USER LIST =================
            # The users are collected for every section that needs one, even when user_list itself is off
            collected = False
            if any(section_on(s) for s in NEEDS_USERS):
                def check_collect():
                    notes = []
                    for cust in customer_order:
                        name = UserSearchFeaturePage.CUSTOMERS[cust]
                        by_role, page_roles, empty = page.collect_users_by_role(cust)
                        source = (f"Role filter lists {len(page_roles)} roles" if page_roles
                                  else "no Role filter on the page, roles read from the Role column")
                        if not by_role:
                            notes.append(f"{name} [{cust}]: no user found for any role ({source}).")
                            continue
                        cs = page.user_with_role(by_role, page.CS_ROLE)
                        if not cs and cust != customer_order[-1]:
                            notes.append(f"{name} [{cust}]: no {page.CS_ROLE} user ({source}).")
                            continue
                        page.set_customer(cust)
                        picked.update(by_role)
                        if cs:
                            users["cs"] = cs
                        provider = page.provider_user(by_role)
                        if provider:
                            users["provider"] = provider
                        lines = "; ".join(f"{role} -> {r['username']}" for role, r in by_role.items())
                        note = (" ".join(notes) + " ") if notes else ""
                        no_user = f" Roles with no user: {empty}." if empty else ""
                        return True, (f"{note}Customer {name} [{cust}]: {source}; picked {len(by_role)}: "
                                      f"{lines}.{no_user}")
                    return False, " ".join(notes)

                collected = run_case("F_US_01_1", "User List - Read the roles and pick one user per role",
                                     check_collect)
                print(f"[UserSearch] Customer {page.customer_id}, picked: "
                      f"{ {role: r['username'] for role, r in picked.items()} }, users: "
                      f"{ {k: r['username'] for k, r in users.items()} }")
                tidy()

            no_customer = None if collected else "the User List users could not be collected (F_US_01_1)"
            cs_user = users.get("cs")
            cs_name = cs_user["username"] if cs_user else None
            no_cs = no_customer or (None if cs_user else
                                    f"no {UserSearchFeaturePage.CS_ROLE} user in the User List of 5510 / 5520")

            if section_on("user_list") and collected:
                def search_picked(record):
                    def check():
                        found = page.search_user(record["username"], page.customer_id)
                        rows = [r for r in found if normalize(r["username"]) == normalize(record["username"])]
                        if not rows:
                            return False, (f"'{record['username']}' not found in the User List; "
                                           f"shown: {[r['username'] for r in found[:5]]}.")
                        row = rows[0]
                        wrong = [f"{col}: '{row[col]}' (expected '{record[col]}')" for col in ("role", "customer")
                                 if normalize(row[col]) != normalize(record[col])]
                        if wrong:
                            return False, f"'{record['username']}' found, but " + "; ".join(wrong) + "."
                        return True, (f"'{record['username']}' found (result {found.index(row) + 1} of {len(found)}) "
                                      f"with role '{row['role']}' and customer '{row['customer']}'.")
                    return check

                def check_no_such_user():
                    found = [r["username"] for r in page.search_user(no_such_user, page.customer_id) if r["username"]]
                    return expect_no_match(found, f"the User List of {page.customer_name}")

                def check_other_customer():
                    """A user of only the other Simulated Customer is listed under that customer, and not under
                    the run's customer (the User List's customer filter keeps customers apart)."""
                    other = next(c for c in UserSearchFeaturePage.CUSTOMERS if c != page.customer_id)
                    other_name = UserSearchFeaturePage.CUSTOMERS[other]
                    record = None
                    for role in ISOLATION_ROLES:
                        record = page.pick_role_user(other, role, exclude_cust=page.customer_id)
                        if record:
                            break
                    if not record:
                        return None, (f"No {' / '.join(ISOLATION_ROLES)} user that belongs only to {other_name} "
                                      f"(not also to {page.customer_name}).")
                    name = record["username"]

                    def exact(cust):
                        return [r for r in page.search_user(name, cust) if normalize(r["username"]) == normalize(name)]

                    if not exact(other):
                        return False, f"{name} ({record['role']}) is not found under its own customer {other_name}."
                    leaked = exact(page.customer_id)
                    if leaked:
                        return False, (f"{name} ({record['role']}, {record['customer']}) belongs to {other_name} only, "
                                       f"but is listed under {page.customer_name}: customer "
                                       f"'{leaked[0]['customer']}'.")
                    return True, (f"{name} ({record['role']}, {other_name}) is listed under {other_name} and not "
                                  f"under {page.customer_name}.")

                steps = [(f"F_US_01_{i}", f"Search {record['username']} ({role})", search_picked(record))
                         for i, (role, record) in enumerate(picked.items(), start=2)]
                n = len(steps) + 2
                steps += [
                    (f"F_US_01_{n}", "Search a username that does not exist", check_no_such_user),
                    (f"F_US_01_{n + 1}", "A user of the other Simulated Customer is not listed under this customer",
                     check_other_customer),
                ]
                run_flow("User List", steps, independent=tuple(c for c, _, _ in steps))
                tidy()

            # ================= F_US_02 BATCH SHARE =================
            if section_on("batch_share"):
                def check_create_batch():
                    name, alert = page.create_batch()
                    note = f" Alert: {alert}." if alert else ""
                    return True, f"Batch '{name}' created with {page.BATCH_PATIENT_COUNT} patients.{note}"

                def check_open_share():
                    page.open_batch_share()
                    return True, f"Share window of '{page.batch_name}' opened from the batch list."

                run_flow("Batch Share", [
                    ("F_US_02_1", f"Create a batch ({page.customer_name})", check_create_batch),
                    ("F_US_02_2", "Open the batch's Share window", check_open_share),
                    ("F_US_02_3", f"Search {cs_name} in Share with",
                     lambda: expect_suggested(cs_user, page.search_batch_share(cs_name), "the Share with suggestions")),
                    ("F_US_02_4", "Search a username that does not exist in Share with",
                     lambda: expect_no_match(page.search_batch_share(no_such_user, allow_none=True),
                                             "the Share with suggestions")),
                ], blocked=no_cs, independent=("F_US_02_2", "F_US_02_3"))
                tidy()

                message = "Batch Share - Delete the batch"
                if page.batch_created:
                    if not run_case("F_US_02_5", message,
                                    lambda: (page.delete_batch(), f"Batch '{page.batch_name}' deleted; no longer listed.")):
                        config_assists.add_log_update(f"Batch '{page.batch_name}' may still exist: the delete failed.",
                                                      driver=driver)
                else:
                    skip("F_US_02_5", message, "Not run: no batch was created.")
                tidy()

            # ================= F_US_03 SECURE MESSAGING (pending) =================
            if section_on("pending"):
                skip("F_US_03_1", "Secure Messaging - Search a user", "Pending in the User Search tool.")

            # ================= F_US_04 ANALYTICS =================
            if section_on("analytics"):
                def check_analytics_open():
                    # The chart of the customer the CS user was picked from (5510 or 5520)
                    page.open_analytics_share()
                    return True, (f"Analytics chart of {page.customer_name} [{page.customer_id}] opened; Share window "
                                  f"opened; user dropdown shows its search field.")

                run_flow("Analytics", [
                    ("F_US_04_1", f"Open the {page.customer_name} chart, Share and the user dropdown",
                     check_analytics_open),
                    ("F_US_04_2", f"Search {cs_name}",
                     lambda: expect_suggested(cs_user, page.search_analytics_user(cs_name),
                                              "the Analytics user dropdown")),
                    ("F_US_04_3", "Search a username that does not exist",
                     lambda: expect_no_match(page.search_analytics_user(no_such_user, allow_none=True),
                                             "the Analytics user dropdown")),
                ], blocked=no_cs, independent=("F_US_04_2",))
                tidy()

            # ================= F_US_05 SUPPORT TICKET =================
            if section_on("support_ticket"):
                def check_ticket_open():
                    page.open_new_ticket()
                    return True, "New ticket popup opened with the Assigned To field."

                def check_ticket_search():
                    found = page.search_ticket_assignee()
                    expected = UserSearchFeaturePage.TICKET_ASSIGNEE_EXPECTED
                    if normalize(found[0]) == normalize(expected):
                        return True, f"First suggestion for '{page.TICKET_ASSIGNEE_TEXT}': '{found[0]}'."
                    return False, f"First suggestion is '{found[0]}', expected '{expected}'."

                run_flow("Support Ticket", [
                    ("F_US_05_1", "Open the new ticket popup", check_ticket_open),
                    ("F_US_05_2", f"Search '{UserSearchFeaturePage.TICKET_ASSIGNEE_TEXT}' in Assigned To",
                     check_ticket_search),
                    ("F_US_05_3", "Search a username that does not exist in Assigned To",
                     lambda: expect_no_match(page.search_ticket_assignee(no_such_user, allow_none=True),
                                             "the Assigned To suggestions")),
                ], independent=("F_US_05_2",))
                tidy()

            # ================= F_US_06 CASE MANAGEMENT =================
            if section_on("case_management"):
                def check_cm_open():
                    return True, f"Task opened; '{page.open_task_edit()}' clicked; Assignee field shows."

                run_flow("Case Management", [
                    ("F_US_06_1", "Open the task and Edit", check_cm_open),
                    ("F_US_06_2", f"Search '{page.CM_ASSIGNEE_NAME}' in Assignee",
                     lambda: expect_suggested({"username": page.CM_ASSIGNEE_NAME, "first_name": "", "last_name": ""},
                                              page.search_cm_assignee(page.CM_ASSIGNEE_NAME),
                                              "the Assignee suggestions")),
                    ("F_US_06_3", "Search a username that does not exist in Assignee",
                     lambda: expect_no_match(page.search_cm_assignee(no_such_user, allow_none=True),
                                             "the Assignee suggestions")),
                ], independent=("F_US_06_2",))
                tidy()

            # ================= F_US_07 DELETE TESTING DATA =================
            if section_on("delete_testing_data"):
                def check_dtd_open():
                    page.open_delete_testing_data()
                    return True, "Delete Testing Data opened; Masqueraded ticked; user name field shows."

                run_flow("Delete Testing Data", [
                    ("F_US_07_1", "Open Delete Testing Data", check_dtd_open),
                    ("F_US_07_2", f"Search {cs_name}",
                     lambda: expect_suggested(cs_user, page.search_delete_testing_data_user(cs_name),
                                              "the Delete Testing Data suggestions")),
                    ("F_US_07_3", "Search a username that does not exist",
                     lambda: expect_no_match(page.search_delete_testing_data_user(no_such_user, allow_none=True),
                                             "the Delete Testing Data suggestions")),
                ], blocked=no_cs, independent=("F_US_07_2",))
                tidy()

            # ================= F_US_08 PCR SUPPORT TOOL =================
            if section_on("pcr"):
                # PCR's Customer list has 5510 only (no 5520): always 5510, with a 5510 Customer Support user
                pcr_cust = UserSearchFeaturePage.PCR_CUSTOMER_ID
                pcr_cust_name = UserSearchFeaturePage.CUSTOMERS[pcr_cust]
                pcr = {}

                def check_pcr_user():
                    if cs_user and page.customer_id == pcr_cust:
                        pcr["user"], source = cs_user, "the CS user picked from the User List"
                    else:
                        pcr["user"], source = page.pick_role_user(pcr_cust, UserSearchFeaturePage.CS_ROLE), \
                            f"the {pcr_cust_name} User List"
                    if not pcr["user"]:
                        return False, f"No {UserSearchFeaturePage.CS_ROLE} user in the User List of {pcr_cust_name}."
                    return True, f"{pcr['user']['username']} ({pcr['user']['role']}), from {source}."

                def check_pcr_open():
                    page.open_pcr_add()
                    return True, "PCR tool opened; Add form shows the Customer dropdown."

                def check_pcr_customer():
                    return True, f"Customer '{page.select_pcr_customer(pcr_cust)}' selected."

                run_flow("PCR Support Tool", [
                    ("F_US_08_1", f"Pick a {UserSearchFeaturePage.CS_ROLE} user of {pcr_cust_name}", check_pcr_user),
                    ("F_US_08_2", "Open the PCR Add form", check_pcr_open),
                    ("F_US_08_3", f"Choose customer '{pcr_cust_name}'", check_pcr_customer),
                    ("F_US_08_4", f"Search the {pcr_cust_name} {UserSearchFeaturePage.CS_ROLE} user in Managers",
                     lambda: expect_suggested(pcr["user"], page.search_pcr_manager(pcr["user"]["username"]),
                                              "the Managers suggestions")),
                    ("F_US_08_5", "Search a username that does not exist in Managers",
                     lambda: expect_no_match(page.search_pcr_manager(no_such_user, allow_none=True),
                                             "the Managers suggestions")),
                ], independent=("F_US_08_4",))
                tidy()

            # ================= F_US_09 BRIDGE =================
            if section_on("bridge"):
                picked = {}

                def check_bridge_open():
                    picked["A"] = page.bridge_names("A")
                    if not picked["A"]:
                        return False, "Linked Accounts shows no account A names."
                    return True, f"Linked Accounts opened; account A names picked: {picked['A']}."

                def bridge_check(side):
                    def check():
                        names = picked.get(side) or page.bridge_names(side)
                        if not names:
                            return False, f"Linked Accounts shows no account {side} names."
                        misses = []
                        for name in names:
                            found = page.search_bridge(side, name)
                            if not any(normalize(f) == normalize(name) for f in found):
                                misses.append(f"{name} -> {found[:3]}")
                        if misses:
                            return False, f"{len(misses)} of {len(names)} account {side} searches failed: {misses}."
                        return True, f"All {len(names)} account {side} names found by the filter: {names}."
                    return check

                run_flow("Bridge", [
                    ("F_US_09_1", "Open Linked Accounts", check_bridge_open),
                    ("F_US_09_2", f"Filter {UserSearchFeaturePage.BRIDGE_SAMPLE} account A names", bridge_check("A")),
                    ("F_US_09_3", f"Filter {UserSearchFeaturePage.BRIDGE_SAMPLE} account B names", bridge_check("B")),
                    ("F_US_09_4", "Filter an account name that does not exist",
                     lambda: expect_no_match(page.search_bridge("A", no_such_user),
                                             "Linked Accounts (account A filter)")),
                ], independent=("F_US_09_2", "F_US_09_3"))
                tidy()

            # ================= F_US_10..12 USER CREATION, CONNECT ACCOUNT, LOG IN =================
            test_user_missing = "User Creation did not run"  # cleared once the test user is created
            if section_on("user_creation"):
                new_user = UserSearchFeaturePage.NEW_USERNAME
                try:
                    if page.delete_leftover_user():
                        config_assists.add_log_update(f"{new_user} was left by an earlier run and has been deleted.",
                                                      driver=driver)
                except Exception:
                    traceback.print_exc()  # the create step reports it if the username is still taken

                def check_fill():
                    chosen = page.fill_new_user_form()
                    return True, "Form filled: " + "; ".join(f"{k}: {v}" for k, v in chosen.items())

                def check_create():
                    toast = page.create_user()
                    return True, f"Create Account clicked; {new_user} created. Toast: {toast or 'none (page moved on)'}"

                created = run_flow("User Creation", [
                    ("F_US_10_1", "Fill the new user form", check_fill),
                    ("F_US_10_2", "Create the account", check_create),
                    ("F_US_10_3", f"Find {new_user} in the User List",
                     lambda: expect_listed(new_user, page.find_user(new_user), "the User List")),
                ]).get("F_US_10_2")
                no_user = None if created else "the test user was not created"
                test_user_missing = no_user
                tidy()

                if section_on("connect_account"):
                    def check_add_account_open():
                        page.open_add_account()
                        return True, "User menu -> Connect/Switch -> Add Account opened."

                    def check_add_account():
                        page.add_account()
                        return True, f"{new_user} entered, both boxes ticked, Add: the Verification Code window opened."

                    run_flow("Connect Account", [
                        ("F_US_11_1", "Open Add Account", check_add_account_open),
                        ("F_US_11_2", f"Add {new_user} - Verification Code window opens", check_add_account),
                    ], blocked=no_user)
                    tidy()

                if section_on("log_in"):
                    def check_login_new_user():
                        return True, f"Logged out, then logged in as {new_user}: its first page shows ({page.login_as_created_user()})."

                    def check_login_admin():
                        landing, mfa_done = page.login_as_admin(rc.client_id)
                        if mfa_done:
                            config_assists.update_profile_mfa_time(rc.browser_profile, env=rc.env)
                        return True, f"Logged back in with the run's account ({landing})."

                    if no_user:
                        skip("F_US_12_1", f"Log In - Log in as {new_user}", f"Not run: {no_user}.")
                    else:
                        run_case("F_US_12_1", f"Log In - Log in as {new_user}", check_login_new_user)
                    if page.logged_out:
                        if not run_case("F_US_12_2", "Log In - Log back in with the run's account", check_login_admin):
                            session_lost = "the run's account could not log back in after F_US_12"
                    else:
                        skip("F_US_12_2", "Log In - Log back in with the run's account", "Not run: not logged out.")
                    run_flow("Log In", [
                        ("F_US_12_3", f"{new_user} still found in the User List",
                         lambda: expect_listed(new_user, page.find_user(new_user), "the User List")),
                    ], blocked=no_user or session_lost)
                    tidy()
                # The created user is deleted at the very end (F_US_10_4), after all the other cases

            # ================= F_US_13 ADD DELEGATE =================
            if section_on("add_delegate"):
                pcp = users["provider"]["username"] if users.get("provider") else UserSearchFeaturePage.PCP_USERNAME

                def check_find_pcp():
                    return expect_listed(pcp, page.find_user(pcp), "the User List")

                def check_masquerade():
                    page.masquerade(pcp, reason=config_assists.db.fetch_tester_reason(),
                                    signature=config_assists.db.fetch_tester_signature())
                    return True, f"Masquerading as {pcp}."

                def check_my_team():
                    page.open_my_team()
                    return True, "My Settings -> My Team opened; Add Delegate shows."

                def check_add_delegate():
                    page.open_add_delegate()
                    return True, "Add Delegate clicked; its form opened."

                delegate_search = (f"{UserSearchFeaturePage.DELEGATE_SEARCH_FIRST} "
                                   f"{UserSearchFeaturePage.DELEGATE_SEARCH_LAST}")
                test_user = UserSearchFeaturePage.NEW_USERNAME

                def check_existing_delegate():
                    listed = page.search_existing_delegate()
                    if not listed:
                        return False, f"'{delegate_search}': No match found; {test_user} is not listed."
                    hit = next((d for d in listed if normalize(test_user) in normalize(d)), None)
                    if hit:
                        return True, (f"'{delegate_search}': {test_user} is in Select Existing Delegate ('{hit}', "
                                      f"{listed.index(hit) + 1} of {len(listed)}). Nothing selected.")
                    return False, f"'{delegate_search}': {test_user} is not listed; shown: {listed[:5]}."

                steps = [
                    ("F_US_13_1", f"Find {pcp} in the User List", check_find_pcp),
                    ("F_US_13_2", f"Masquerade as {pcp}", check_masquerade),
                    ("F_US_13_3", "Open My Settings - My Team", check_my_team),
                    ("F_US_13_4", "Add Delegate opens", check_add_delegate),
                ]
                if not test_user_missing:
                    steps.append(("F_US_13_5", f"Invite Existing Delegate - '{delegate_search}' lists {test_user}",
                                  check_existing_delegate))
                steps.append(("F_US_13_6", "Invite Existing Delegate - a name that does not exist: No match found",
                              lambda: expect_no_match(page.search_existing_delegate(no_such_user, "nouser"),
                                                      "Select Existing Delegate", f"{no_such_user} nouser")))
                run_flow("Add Delegate", steps, blocked=session_lost, independent=("F_US_13_5",))
                if test_user_missing:
                    skip("F_US_13_5", f"Add Delegate - Invite Existing Delegate - '{delegate_search}' lists {test_user}",
                         f"Not run: {test_user_missing}.")
                if page.masqueraded:
                    if not run_case("F_US_13_7", "Add Delegate - Switch back",
                                    lambda: (page.switch_back() or True, "Switched back to Cozeva Support.")):
                        session_lost = f"still masquerading as {pcp}"
                else:
                    skip("F_US_13_7", "Add Delegate - Switch back", "Not run: not masquerading.")
                tidy()

            # ================= F_US_14 PROVIDER CREATION (pending) =================
            if section_on("pending"):
                skip("F_US_14_1", "Provider Creation - Search a provider", "Pending in the User Search tool.")

            # ================= F_US_10_4 DELETE THE CREATED USER (last) =================
            if section_on("user_creation"):
                new_user = UserSearchFeaturePage.NEW_USERNAME
                message = f"User Creation - Delete {new_user}"
                deleted = False
                if page.create_clicked and not session_lost:
                    deleted = run_case("F_US_10_4", message,
                                       lambda: (True, f"{new_user} deleted ('{page.delete_created_user()}'); "
                                                      f"no longer found in the User List."))
                    if not deleted:
                        config_assists.add_log_update(f"{new_user} may still exist: the delete failed.", driver=driver)
                else:
                    skip("F_US_10_4", message, f"Not run: {session_lost or 'no user was created'}.")

                def check_deleted_gone():
                    hits = page.user_list_hits(new_user)
                    found = {where: names for where, names in hits.items() if names}
                    if found:
                        return False, f"{new_user} was deleted but is still listed: {found}."
                    return True, f"{new_user} is not found after the delete ({'; '.join(hits)})."

                message = f"User Creation - Deleted {new_user} cannot be found in the User List"
                if deleted:
                    run_case("F_US_10_5", message, check_deleted_gone)
                else:
                    skip("F_US_10_5", message, "Not run: the user was not deleted (F_US_10_4).")
                tidy()

            config_assists.add_log_heartbeat("Finished User Search cases", driver=driver, status="FINISHED")
            if session_lost:
                config_assists.add_log_update(f"Session problem: {session_lost}.", driver=driver)
            if failed_cases == 0:
                config_assists.add_log_update("All test cases passed for " + rc.test_name, driver=driver)
            else:
                config_assists.add_log_update(f"{failed_cases} test cases failed for " + rc.test_name, driver=driver)

        finally:
            # Leave the session as the next test expects it: logged in, not masquerading, on the start page
            try:
                page.close_extra_tabs()
                if page.masqueraded:
                    page.switch_back()
                if page.logged_out:
                    page.login_as_admin(rc.client_id)
                if page.create_clicked:
                    # The run stopped before F_US_10_4: do not leave the test user behind
                    try:
                        page.delete_created_user()
                        print(f"[cleanup] {UserSearchFeaturePage.NEW_USERNAME} deleted")
                    except Exception:
                        traceback.print_exc()
                header_nav.navigate_to_url(rc.base_landing_url)
                header_nav.ajax_preloader_wait("Return to start")
            except Exception:
                traceback.print_exc()

        assert failed_cases < 1, f"{failed_cases} test cases have failed in this test: {rc.test_name}."
