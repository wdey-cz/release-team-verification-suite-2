import shutil
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
import re


class ReportGenerator:

    def __init__(self, db, log_fn, template_dir):
        self.db = db
        self.log = log_fn
        self.template_dir = Path(template_dir)
        self.env = Environment(loader=FileSystemLoader(template_dir), autoescape=True)

    def _split_csv(self, s):
        return [x.strip() for x in (s or "").split(",") if x.strip()]

    def _fetch_run_metadata(self, run_id):
        cursor = self.db.connection.cursor()

        cursor.execute("""
            SELECT browsers, clients, user_roles
            FROM test_runs
            WHERE run_id = ?;
        """, (run_id,))

        row = cursor.fetchone()
        if not row:
            raise ValueError(f"No data found for run_id={run_id}")

        return (
            self._split_csv(row[0]),
            self._split_csv(row[1]),
            self._split_csv(row[2])
        )

    def _fetch_run_summary(self, run_id):
        """
        Pulls run-level metadata needed for the Overview page header:
          - test_package / test_package_desc
          - started_at / ended_at  (+ computed time_taken)
          - customer name(s), joined from customers table via clients CSV

        started_at and ended_at are read directly from test_runs. If ended_at
        is missing, or the started_at/ended_at pair produces a negative delta
        (indicating ended_at wasn't written correctly, e.g. the run crashed
        before completion), last_heartbeat_at is used as a fallback end-time
        source — it reflects the last moment the test run was confirmed alive.

        Returns a dict consumed directly by the template.
        """
        cursor = self.db.connection.cursor()

        cursor.execute("""
            SELECT run_id, test_package, test_package_desc,
                   clients, started_at, ended_at, last_heartbeat_at,
                   env, category, status, failed_cases, user_roles, browsers
            FROM test_runs
            WHERE run_id = ?;
        """, (run_id,))

        row = cursor.fetchone()
        if not row:
            raise ValueError(f"No run summary found for run_id={run_id}")

        (
            db_run_id, test_package, test_package_desc,
            clients_csv, started_at, ended_at, last_heartbeat_at,
            env, category, run_status, failed_cases, roles_csv, browsers_csv
        ) = row

        client_ids = self._split_csv(clients_csv)

        # --------------------------------------------------------
        # Join customers table to resolve names for each client id
        # --------------------------------------------------------
        customers = []

        if client_ids:
            placeholders = ",".join(["?"] * len(client_ids))
            cursor.execute(f"""
                SELECT customer_id, customer_name
                FROM customers
                WHERE customer_id IN ({placeholders})
            """, client_ids)

            name_by_id = {
                str(cid): cname
                for cid, cname in cursor.fetchall()
            }

            for cid in client_ids:
                customers.append({
                    "id": cid,
                    "name": name_by_id.get(str(cid), f"Unknown ({cid})")
                })

        # --------------------------------------------------------
        # Time taken calculation — tries ended_at first, falls back
        # to last_heartbeat_at if ended_at is missing or produces an
        # inconsistent (negative) delta against started_at.
        # --------------------------------------------------------
        time_taken, effective_end = self._compute_time_taken(
            started_at, ended_at, last_heartbeat_at
        )

        return {
            "run_id": db_run_id,
            "test_package": test_package or "N/A",
            "test_package_desc": test_package_desc or "",
            "customers": customers,
            "started_at": started_at or "N/A",
            "ended_at": effective_end or "N/A",
            "time_taken": time_taken,
            "started_display": self._display_timestamp(started_at),
            "ended_display": self._display_timestamp(effective_end),
            "env": env or "N/A",
            "category": category or "N/A",
            "status": run_status or "N/A",
            "failed_cases": failed_cases,
            "roles": self._split_csv(roles_csv),
            "browsers": self._split_csv(browsers_csv),
        }

    def _display_timestamp(self, value):
        parsed = self._parse_timestamp(value)
        return parsed.strftime("%d %b %Y, %H:%M:%S") if parsed else (value or "N/A")

    def _parse_timestamp(self, value):
        """
        Parses a timestamp string against known formats used across
        test_runs (started_at/ended_at/last_heartbeat_at). Returns a
        datetime, or None if value is missing/unparseable.
        """
        from datetime import datetime

        if not value:
            return None

        fmts = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y%m%d_%H%M%S",          # compact format, e.g. "20260619_090327"
        ]

        for fmt in fmts:
            try:
                return datetime.strptime(value, fmt)
            except (ValueError, TypeError):
                continue

        return None

    def _compute_time_taken(self, started_at, ended_at, last_heartbeat_at):
        """
        Computes HH:MM:SS for the Date & Time card, trying ended_at first
        and falling back to last_heartbeat_at when ended_at is missing or
        produces an inconsistent (negative) delta against started_at —
        which happens when a run crashed or was killed before ended_at
        was ever written, but heartbeats were still being recorded.

        Returns (time_taken_str, effective_end_value) where effective_end_value
        is whichever raw string (ended_at or last_heartbeat_at) was actually
        used, so the caller can display the timestamp that matches the
        duration shown.

        Both candidates are tried in order; if neither produces a valid,
        non-negative delta against started_at, returns ("N/A", ended_at)
        — preferring to display whatever ended_at raw value exists (even
        if unusable for the calculation) rather than silently swapping it
        for last_heartbeat_at when neither could be used to compute anything.
        """
        start_dt = self._parse_timestamp(started_at)

        if start_dt is None:
            return "N/A", ended_at

        # Try ended_at first
        end_dt = self._parse_timestamp(ended_at)
        if end_dt is not None:
            delta_seconds = int((end_dt - start_dt).total_seconds())
            if delta_seconds >= 0:
                return self._seconds_to_hms(delta_seconds), ended_at
            else:
                self.log(
                    f"[WARN] started_at ({started_at}) is after ended_at ({ended_at}) "
                    f"— falling back to last_heartbeat_at."
                )

        # Fall back to last_heartbeat_at
        heartbeat_dt = self._parse_timestamp(last_heartbeat_at)
        if heartbeat_dt is not None:
            delta_seconds = int((heartbeat_dt - start_dt).total_seconds())
            if delta_seconds >= 0:
                return self._seconds_to_hms(delta_seconds), last_heartbeat_at
            else:
                self.log(
                    f"[WARN] started_at ({started_at}) is also after "
                    f"last_heartbeat_at ({last_heartbeat_at}) — showing N/A."
                )

        return "N/A", ended_at

    def _seconds_to_hms(self, total_seconds):
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02}"

    def _fetch_logs(self, run_id, client, role, browser, only_types=None):
        cursor = self.db.connection.cursor()

        query = """
            SELECT timestamp, type, test_case_id, test_name,
                   message, status, time_taken_ms, comment, current_url
            FROM test_logs
            WHERE run_id = ?
              AND client_id = ?
              AND user_role = ?
              AND browser = ?
        """

        params = [run_id, client, role, browser]

        if only_types:
            query += " AND type IN ({})".format(",".join(["?"] * len(only_types)))
            params.extend(only_types)

        query += " ORDER BY id ASC"

        cursor.execute(query, params)
        return cursor.fetchall()

    # -------------------------
    # HTML REPORT
    # -------------------------
    TREND_RUN_LIMIT = 10
    # pytest result of a test function, from the log row that closes it (see conftest.auto_log_test_lifecycle)
    CLOSING_LOG_RESULTS = {"end": "Completed", "error": "Failed", "force_skip": "Skipped"}

    @staticmethod
    def _case_outcome(status):
        """Group a status into 'pass', 'fail' or 'other' (Unexecuted, Info, Skipped and similar)."""
        status = (status or "").upper()
        if "PASS" in status:
            return "pass"
        if "FAIL" in status or "ERROR" in status:
            return "fail"
        return "other"

    @staticmethod
    def _seconds_or_none(value):
        """Tests store time_taken_ms in seconds (e.g. '13.27'). Returns a float, or None for 'x', '' or 0."""
        try:
            seconds = float(value)
        except (TypeError, ValueError):
            return None
        return seconds if seconds > 0 else None

    @staticmethod
    def _html_log_entry(row):
        ts, typ, tci, test_name, msg, status, time_taken, comment, url = row
        return {
            "timestamp": ts,
            "type": typ,
            "test_case_id": tci,
            "message": msg,
            "status": status,
            "comment": comment,
            "url": url,
        }

    @staticmethod
    def _mentions_case_id(message, test_case_id):
        if not message or not test_case_id or test_case_id == "N/A":
            return False
        return re.search(rf"(?<![\w]){re.escape(test_case_id)}(?![\w])", message) is not None

    def _close_html_test(self, test, closing_type, ended_at):
        """Fill in the result, counts, outcome and duration of a test function block."""
        test["result"] = self.CLOSING_LOG_RESULTS.get(closing_type, "Incomplete")
        test["ended_at"] = ended_at

        counts = {"pass": 0, "fail": 0, "other": 0}
        for case in test["cases"]:
            counts[case["outcome"]] += 1
        test["counts"] = counts

        if test["result"] == "Failed" or counts["fail"]:
            test["outcome"] = "fail"
        elif test["result"] in ("Skipped", "Incomplete"):
            test["outcome"] = "other"
        else:
            test["outcome"] = "pass"

        start_dt = self._parse_timestamp(test["started_at"])
        end_dt = self._parse_timestamp(ended_at)
        if start_dt and end_dt and end_dt >= start_dt:
            test["duration_s"] = int((end_dt - start_dt).total_seconds())
            test["duration"] = self._seconds_to_hms(test["duration_s"])
        else:
            test["duration_s"] = None
            test["duration"] = None

    def _build_html_lane(self, logs, lane_id):
        """
        Turns one lane's logs (client + role + browser, ordered by id) into test functions and their cases.

        A test function starts at a 'start' log and is closed by 'end', 'error' (pytest failure) or
        'force_skip'. Every 'test_case' log is its own case. Heartbeats and updates go to the next case,
        except ones that name the previous case's ID (e.g. "finished test case F_02_01"), which stay with
        that case. Every log of the test is also kept in order in the test's timeline. Logs outside any
        test become the lane's execution notes.
        """
        tests = []
        notes = []
        test = None
        pending = []

        for row in logs:
            ts, typ, tci, test_name, msg, status, time_taken, comment, url = row
            entry = self._html_log_entry(row)

            if typ == "start":
                if test is not None:
                    self._close_html_test(test, None, test["timeline"][-1]["timestamp"])
                    tests.append(test)
                test_uid = f"{lane_id}-t{len(tests) + 1}"
                test = {
                    "uid": test_uid,
                    "name": test_name or "NO_TEST_NAME",
                    "started_at": ts,
                    "cases": [],
                    "timeline": [entry],
                }
                pending = []
                continue

            if test is None:
                notes.append(entry)
                continue

            test["timeline"].append(entry)

            if typ == "test_case":
                seconds = self._seconds_or_none(time_taken)
                test["cases"].append({
                    "uid": f"{test['uid']}-c{len(test['cases']) + 1}",
                    "test_case_id": tci or "N/A",
                    "message": msg,
                    "status": status or "N/A",
                    "outcome": self._case_outcome(status),
                    "time_s": seconds,
                    "time": f"{seconds:.2f} s" if seconds is not None else None,
                    "comment": comment,
                    "url": url,
                    "timestamp": ts,
                    "logs": pending,
                })
                pending = []
            elif typ in self.CLOSING_LOG_RESULTS:
                self._close_html_test(test, typ, ts)
                tests.append(test)
                test = None
                pending = []
            else:
                last_case = test["cases"][-1] if test["cases"] else None
                if last_case and self._mentions_case_id(msg, last_case["test_case_id"]):
                    last_case["logs"].append(entry)
                else:
                    pending.append(entry)

        if test is not None:
            self._close_html_test(test, None, test["timeline"][-1]["timestamp"])
            tests.append(test)

        return tests, notes

    def _fetch_run_user_names(self, run_id):
        cursor = self.db.connection.cursor()
        cursor.execute("""
            SELECT DISTINCT user_name
            FROM test_logs
            WHERE run_id = ? AND user_name IS NOT NULL AND TRIM(user_name) != ''
        """, (run_id,))
        return [r[0] for r in cursor.fetchall()]

    def _fetch_trend(self, run_id, test_package):
        """Case pass/fail/other counts for the last TREND_RUN_LIMIT runs of the same package, oldest first."""
        cursor = self.db.connection.cursor()
        cursor.execute("""
            SELECT run_id, started_at
            FROM test_runs
            WHERE test_package = ?
            ORDER BY id DESC
            LIMIT ?
        """, (test_package, self.TREND_RUN_LIMIT))
        runs = list(reversed(cursor.fetchall()))
        if not runs:
            return []

        placeholders = ",".join(["?"] * len(runs))
        cursor.execute(f"""
            SELECT run_id, status, COUNT(*)
            FROM test_logs
            WHERE type = 'test_case' AND run_id IN ({placeholders})
            GROUP BY run_id, status
        """, [r[0] for r in runs])

        counts = {r[0]: {"pass": 0, "fail": 0, "other": 0} for r in runs}
        for rid, status, count in cursor.fetchall():
            counts[rid][self._case_outcome(status)] += count

        trend = []
        for rid, started_at in runs:
            started_dt = self._parse_timestamp(started_at)
            trend.append({
                "run_id": rid,
                "label": started_dt.strftime("%d %b %H:%M") if started_dt else (started_at or rid),
                "current": rid == run_id,
                **counts[rid],
            })
        return trend

    def _copy_report_assets(self, output_dir, icon_path, font_path):
        """Copy css/js/assets next to the HTML. Returns the icon and font file names, or None if missing."""
        for folder in ("css", "js", "assets"):
            src = self.template_dir / folder
            if src.is_dir():
                shutil.copytree(src, output_dir / folder, dirs_exist_ok=True)

        icon_name = None
        if icon_path:
            icon_path = Path(icon_path)
            if icon_path.is_file():
                icons_dir = output_dir / "assets" / "icons"
                icons_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy(icon_path, icons_dir / icon_path.name)
                icon_name = icon_path.name
            else:
                self.log(f"[WARN] Report logo not found: {icon_path}")

        font_name = None
        if font_path:
            font_path = Path(font_path)
            if font_path.is_file():
                fonts_dir = output_dir / "assets" / "fonts"
                fonts_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy(font_path, fonts_dir / font_path.name)
                font_name = font_path.name

        return icon_name, font_name

    def generate_html(self, run_id, output_dir, icon_path=None, theme="light", operator=None, font_path=None):
        """
        Render Report_<run_id>.html with its css/js/assets.

        theme: "light" or "dark", the theme the report opens in (the reader can switch it).
        operator: tester name to show when the run's logs have no user_name.
        font_path: font file for the report; defaults to the app's bundled Inter font.
        """
        browsers, clients, roles = self._fetch_run_metadata(run_id)
        run_summary = self._fetch_run_summary(run_id)
        customer_names = {c["id"]: c["name"] for c in run_summary["customers"]}

        lanes = []
        totals = {"pass": 0, "fail": 0, "other": 0}
        test_totals = {"pass": 0, "fail": 0, "other": 0}

        for client in clients:
            for role in roles:
                for browser in browsers:
                    lane_id = f"l{len(lanes) + 1}"
                    tests, notes = self._build_html_lane(self._fetch_logs(run_id, client, role, browser), lane_id)
                    counts = {"pass": 0, "fail": 0, "other": 0}
                    for test in tests:
                        test_totals[test["outcome"]] += 1
                        for key in counts:
                            counts[key] += test["counts"][key]
                    for key in totals:
                        totals[key] += counts[key]
                    lanes.append({
                        "uid": lane_id,
                        "client_id": client,
                        "customer_name": customer_names.get(client, f"Unknown ({client})"),
                        "role": role,
                        "browser": browser,
                        "tests": tests,
                        "notes": notes,
                        "counts": counts,
                    })

        multi_lane = len(lanes) > 1
        chart_tests = []
        for lane in lanes:
            for test in lane["tests"]:
                label = f"{test['name']} ({lane['customer_name']})" if multi_lane else test["name"]
                chart_tests.append({
                    "uid": test["uid"],
                    "label": label,
                    "pass": test["counts"]["pass"],
                    "fail": test["counts"]["fail"],
                    "other": test["counts"]["other"],
                    "duration_s": test["duration_s"],
                })

        if theme not in ("light", "dark"):
            theme = "light"
        user_names = self._fetch_run_user_names(run_id)
        operator = ", ".join(user_names) or (operator or "").strip() or "Unknown tester"
        # Same initials rule as ui_avatar() in controller_gui.py
        name_parts = [x for x in re.split(r"[^A-Za-z0-9]+", user_names[0] if user_names else operator) if x]
        operator_initials = "".join(x[0] for x in name_parts[:2]).upper() or "?"

        if font_path is None:
            from core.config import Config
            font_path = Config.RTVS_ASSETS_DIR / "fonts" / "Inter.ttf"

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        icon_name, font_name = self._copy_report_assets(output_dir, icon_path, font_path)

        total = sum(totals.values())
        report_data = {
            "runId": run_id,
            "theme": theme,
            "operator": operator,
            "totals": {"total": total, **totals},
            "testTotals": {"total": sum(test_totals.values()), **test_totals},
            "lanes": [
                {"uid": lane["uid"], "label": f"{lane['customer_name']} | {lane['role']} | {lane['browser']}",
                 **lane["counts"]}
                for lane in lanes
            ],
            "tests": chart_tests,
            "trend": self._fetch_trend(run_id, run_summary["test_package"]),
        }

        template = self.env.get_template("report_template_combinedco.html")
        html = template.render(
            run_id=run_id,
            run_summary=run_summary,
            lanes=lanes,
            multi_lane=multi_lane,
            totals=totals,
            total=total,
            test_totals=test_totals,
            operator=operator,
            operator_initials=operator_initials,
            theme=theme,
            icon_name=icon_name,
            font_name=font_name,
            report_data=report_data,
        )

        output_path = output_dir / f"Report_{run_id}.html"
        output_path.write_text(html, encoding="utf-8")

        self.log(f"[OK] HTML report generated at {output_path}")
        return output_path

    # -------------------------
    # XLSX REPORT
    # -------------------------
    def _sanitize_sheet_name(self, name):
        name = (name or "").strip() or "NO_TEST_NAME"
        name = re.sub(r"[:\\/?*\[\]]", "_", name)
        return name[:31]

    def _unique_sheet_title(self, wb, base):
        base = self._sanitize_sheet_name(base)
        if base not in wb.sheetnames:
            return base

        i = 2
        while True:
            suffix = f"_{i}"
            trimmed = base[:31 - len(suffix)]
            candidate = f"{trimmed}{suffix}"
            if candidate not in wb.sheetnames:
                return candidate
            i += 1

    PASSED_ROW_FILL = PatternFill(start_color="4CAF50", end_color="4CAF50", fill_type="solid")
    FAILED_ROW_FILL = PatternFill(start_color="FF1744", end_color="FF1744", fill_type="solid")
    SUMMARY_SHEET_TITLE = "SUMMARY"

    def _xlsx_row_fill(self, typ, status):
        """Return the fill for a test_case row based on its status, or None for other rows."""
        if typ != "test_case":
            return None
        status = (status or "").upper()
        if "PASS" in status:
            return self.PASSED_ROW_FILL
        if "FAIL" in status:
            return self.FAILED_ROW_FILL
        return None

    def _fill_last_row(self, ws, fill, column_count):
        for c in range(1, column_count + 1):
            ws.cell(row=ws.max_row, column=c).fill = fill

    def _write_summary_sheet(self, wb, failed_by_test, column_count, header_font):
        """
        Insert the SUMMARY sheet at the front: each test name with failures,
        followed by copies of its failed test case rows.
        """
        ws = wb.create_sheet(self.SUMMARY_SHEET_TITLE, 0)

        if not failed_by_test:
            ws.append(["No failed test cases"])
            ws.cell(row=1, column=1).font = header_font
        else:
            for test_name, failed_rows in failed_by_test.items():
                ws.append([test_name])
                ws.cell(row=ws.max_row, column=1).font = header_font
                for failed_row in failed_rows:
                    ws.append(failed_row)
                    self._fill_last_row(ws, self.FAILED_ROW_FILL, column_count)

        wb.active = 0

    def generate_xlsx(self, run_id, output_dir):
        browsers, clients, roles = self._fetch_run_metadata(run_id)

        header = ["Timestamp", "Type", "Test Case ID", "Test Name",
                  "Message", "Status", "Time Taken", "Comments", "Current URL"]

        header_font = Font(bold=True)

        for client in clients:
            for role in roles:
                for browser in browsers:

                    logs = self._fetch_logs(
                        run_id, client, role, browser,
                        only_types=["test_case", "heartbeat", "update"]
                    )

                    xlsx_file = output_dir / f"report_{client}_{role}_{browser}.xlsx"

                    wb = Workbook()
                    wb.remove(wb.active)

                    sheets = {}
                    failed_by_test = {}

                    if not logs:
                        ws = wb.create_sheet("NO_DATA")
                        for c, h in enumerate(header, 1):
                            cell = ws.cell(row=1, column=c, value=h)
                            cell.font = header_font
                    else:
                        for row in logs:
                            ts, typ, tci, test_name, msg, status, timetaken, comment, url = row

                            tab_key = "HEARTBEAT" if typ == "heartbeat" or typ == "update" else (test_name or "NO_TEST_NAME")

                            if tab_key not in sheets:
                                title = self._unique_sheet_title(wb, tab_key)
                                ws = wb.create_sheet(title)
                                sheets[tab_key] = ws

                                for c, h in enumerate(header, 1):
                                    cell = ws.cell(row=1, column=c, value=h)
                                    cell.font = header_font

                            row_values = [ts, typ, tci, test_name, msg, status, timetaken, comment, url]
                            sheets[tab_key].append(row_values)

                            row_fill = self._xlsx_row_fill(typ, status)
                            if row_fill is not None:
                                self._fill_last_row(sheets[tab_key], row_fill, len(header))
                            if row_fill is self.FAILED_ROW_FILL:
                                failed_by_test.setdefault(test_name or "NO_TEST_NAME", []).append(row_values)

                    self._write_summary_sheet(wb, failed_by_test, len(header), header_font)
                    wb.save(xlsx_file)

        self.log(f"[OK] XLSX reports generated at {output_dir}")
        return output_dir