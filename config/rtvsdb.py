import calendar
import sqlite3
import json
import os
import re
import sys
import time
from pathlib import Path
from core.config import Config


def _pid_alive(pid: int) -> bool:
    """
    True if a process with this pid is running on this machine.
    Windows: OpenProcess + GetExitCodeProcess (never os.kill: signal 0 there TERMINATES the process).
    Uses the built-in _winapi module, not ctypes: _ctypes is an extension DLL that fails to load in
    lane subprocesses launched from the packaged app (cwd is the PyInstaller bundle folder).
    """
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import _winapi

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        ERROR_ACCESS_DENIED = 5
        ERROR_INVALID_PARAMETER = 87  # No process with this pid
        try:
            handle = _winapi.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        except OSError as e:
            if e.winerror == ERROR_INVALID_PARAMETER:
                return False
            if e.winerror != ERROR_ACCESS_DENIED:
                print(f"[RTVS][WARN] Could not check pid {pid} ({e}); keeping its profile claim.")
            # Access denied means it exists but belongs to someone else: treat as alive
            return True
        try:
            return _winapi.GetExitCodeProcess(handle) == _winapi.STILL_ACTIVE
        except OSError as e:
            print(f"[RTVS][WARN] Could not read exit code of pid {pid} ({e}); keeping its profile claim.")
            return True  # Can't tell: don't steal the profile
        finally:
            _winapi.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _mfa_status_for(last_mfa_time: str | None) -> int:
    """Profile status from MFA age, same thresholds as CALCULATE_MFA_STATUS: 0 valid, -1 expiring, -2 expired."""
    if not last_mfa_time:
        return -2
    try:
        last = time.mktime(time.strptime(last_mfa_time, "%Y-%m-%d %H:%M:%S"))
    except ValueError:
        return -2
    days = (time.time() - last) / (60 * 60 * 24)
    if days >= 30:
        return -2
    if days >= 28:
        return -1
    return 0

MFA_EXPIRING_DAYS = 28
MFA_EXPIRED_DAYS = 30


def env_mfa_age_days(last_mfa_time: str | None) -> float | None:
    """Days since `last_mfa_time` (stored as UTC by SQLite CURRENT_TIMESTAMP). None if missing/unreadable."""
    if not last_mfa_time:
        return None
    try:
        last = calendar.timegm(time.strptime(str(last_mfa_time)[:19], "%Y-%m-%d %H:%M:%S"))
    except ValueError:
        return None
    return max(0.0, (time.time() - last) / (60 * 60 * 24))


def env_mfa_status(last_mfa_time: str | None) -> str:
    """MFA status of a profile for one environment: 'ok', 'expiring', 'expired' or 'none' (never set up)."""
    days = env_mfa_age_days(last_mfa_time)
    if days is None:
        return "none"
    if days >= MFA_EXPIRED_DAYS:
        return "expired"
    if days >= MFA_EXPIRING_DAYS:
        return "expiring"
    return "ok"

'''
This module is collection of all DB based informaton required for the functioning of RTVS.
Functions :

'''


def find_assets_dir() -> Path:
    """
    Finds the nearest 'assets' directory by searching upward from:
      1) current working directory
      2) this file's directory
    Also supports overriding via env var RTVS_ROOT.
    """
    # Optional override
    env_root = os.getenv("RTVS_ROOT")
    if env_root:
        p = Path(env_root).expanduser().resolve() / "assets"
        if p.is_dir():
            return p

    candidates = [
        Path.cwd().resolve(),
        Path(__file__).resolve().parent,
    ]

    for start in candidates:
        for p in [start] + list(start.parents):
            assets = p / "assets"
            if assets.is_dir():
                return assets

    # Fallback: create assets next to this file's parent (safe default)
    fallback = Path(__file__).resolve().parent / "assets"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


class RTVSDB:

    #Class Attributes
    PROJECT_ROOT = Config.RTVS_PROJECT_ROOT
    ASSETS_DIR = Config.RTVS_ASSETS_DIR
    DEFAULT_DB_PATH = Config.RTVS_DEFAULT_DB_PATH



    def __init__(self, db_path: str | Path | None = None):

        # self.assets_dir = find_assets_dir()
        # db_path = self.assets_dir / "rtvs_database.db"
        # db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(db_path).resolve() if db_path else self.DEFAULT_DB_PATH
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.db_path), timeout=5, check_same_thread=True)
        self.cursor = self.connection.cursor()
        self.connection.execute('PRAGMA foreign_keys = ON;')
        self.connection.execute("PRAGMA journal_mode=WAL;")
        self.connection.execute("PRAGMA synchronous = NORMAL;")
        self.connection.execute("PRAGMA busy_timeout = 30000;")

        # Initialize tables
        self.create_chrome_profile_info_table()
        self.create_chrome_profile_env_mfa_table()
        self.create_customer_tables()
        self.create_run_and_log_tables()
        self.create_test_package_table()
        self.create_tester_info_table()

        # Commit any initial changes
        self.connection.commit()

    @property
    def _db_path(self) -> Path:
        return self.db_path

    def check_if_table_exists(self, table_name):
        """Check if a table exists in the database."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT name FROM sqlite_master WHERE type='table' AND name=?;
        """, (table_name,))
        return cursor.fetchone() is not None

    def create_table(self, table_name, columns, drop_extra_columns=False):
        """
        Create or synchronize a SQLite table schema.

        Args:
            table_name (str): Name of the table.
            columns (dict): Expected columns and their SQLite data types.
            drop_extra_columns (bool):
                If True, remove columns not present in the supplied schema.
                Defaults to False to prevent accidental data loss.
        """

        def quote_identifier(identifier):
            return '"' + identifier.replace('"', '""') + '"'

        table = quote_identifier(table_name)

        with self.connection:
            cursor = self.connection.cursor()

            # 1. Create table if it does not exist
            columns_with_types = ", ".join(
                f"{quote_identifier(col)} {dtype}"
                for col, dtype in columns.items()
            )

            cursor.execute(
                f"CREATE TABLE IF NOT EXISTS {table} ({columns_with_types})"
            )

            # 2. Get existing columns
            cursor.execute(f"PRAGMA table_info({table})")
            existing_columns = {
                row[1]: row[2]
                for row in cursor.fetchall()
            }

            # 3. Add missing columns
            for col, dtype in columns.items():
                if col not in existing_columns:
                    cursor.execute(
                        f"ALTER TABLE {table} "
                        f"ADD COLUMN {quote_identifier(col)} {dtype}"
                    )
                    print(f"[DB] Added column: {table_name}.{col}")

            # 4. Drop columns not defined in expected schema
            if drop_extra_columns:
                for col in existing_columns:
                    if col not in columns:
                        cursor.execute(
                            f"ALTER TABLE {table} "
                            f"DROP COLUMN {quote_identifier(col)}"
                        )
                        print(f"[DB] Dropped column: {table_name}.{col}")

    def run_query(self, query, params=()):
        """Run a custom query with optional parameters."""
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute(query, params)
            return cursor.fetchall()

    def close(self):
        """Close the database connection."""
        self.connection.close()

    # DB functions for the tester_info table (single account; credentials live in env)
    def create_tester_info_table(self):
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tester_info (
              id                   INTEGER PRIMARY KEY AUTOINCREMENT,
              email                TEXT NOT NULL,
              reason_for_login     TEXT NOT NULL,
              signature            TEXT NOT NULL,
              updated_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """)
            self._migrate_tester_info_drop_credentials(cursor)

    def _migrate_tester_info_drop_credentials(self, cursor) -> None:
        """Drop legacy username/password columns by rebuilding the table if needed."""
        cursor.execute("PRAGMA table_info(tester_info);")
        cols = {r[1] for r in cursor.fetchall()}
        if not cols:
            return
        if "username" not in cols and "password" not in cols:
            return
        cursor.execute(
            """
            SELECT email, reason_for_login, signature, updated_at
            FROM tester_info
            ORDER BY id ASC
            LIMIT 1;
            """
        )
        row = cursor.fetchone()
        cursor.execute("DROP TABLE tester_info;")
        cursor.execute("""
            CREATE TABLE tester_info (
              id                   INTEGER PRIMARY KEY AUTOINCREMENT,
              email                TEXT NOT NULL,
              reason_for_login     TEXT NOT NULL,
              signature            TEXT NOT NULL,
              updated_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """)
        if row:
            cursor.execute(
                """
                INSERT INTO tester_info (email, reason_for_login, signature, updated_at)
                VALUES (?, ?, ?, ?);
                """,
                row,
            )

    def clear_tester_info_table(self):
        """Delete all records from tester_info table."""
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("DELETE FROM tester_info;")

    def insert_tester_info(
        self,
        email: str,
        reason: str,
        signature: str,
    ):
        """Replace tester_info with a single account row (no credentials)."""
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("DELETE FROM tester_info;")
            cursor.execute("""
                INSERT INTO tester_info (email, reason_for_login, signature)
                VALUES (?, ?, ?);
            """, (email, reason, signature))

    def tester_signature_exists(self, signature: str, *, exclude_id: int | None = None) -> bool:
        cursor = self.connection.cursor()
        if exclude_id is not None:
            cursor.execute(
                """
                SELECT 1
                FROM tester_info
                WHERE lower(signature) = lower(?)
                  AND id <> ?
                LIMIT 1;
                """,
                (signature, exclude_id),
            )
        else:
            cursor.execute(
                "SELECT 1 FROM tester_info WHERE lower(signature) = lower(?) LIMIT 1;",
                (signature,),
            )
        return cursor.fetchone() is not None

    def fetch_tester_account(self) -> dict | None:
        """Fetch the single stored tester meta row (email/reason/signature)."""
        cursor = self.connection.cursor()
        cursor.execute(
            """
            SELECT id, email, signature, reason_for_login, updated_at
            FROM tester_info
            ORDER BY id ASC
            LIMIT 1;
            """
        )
        row = cursor.fetchone()
        if not row:
            return None
        cols = [d[0] for d in cursor.description]
        return dict(zip(cols, row))

    def fetch_primary_tester_account(self) -> dict | None:
        """
        Fetch tester account meta from DB plus username from CS2_RTVS_User env.
        Returns None when neither env username nor DB meta is present.
        """
        account = self.fetch_tester_account()
        username = (os.environ.get("CS2_RTVS_User") or "").strip()
        if not account and not username:
            return None
        out = dict(account) if account else {}
        if username:
            out["username"] = username
        return out

    def update_tester_info(
        self,
        *,
        email: str,
        reason_for_login: str,
        signature: str,
    ) -> bool:
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("SELECT id FROM tester_info ORDER BY id ASC LIMIT 1;")
            row = cursor.fetchone()
            if not row:
                cursor.execute(
                    """
                    INSERT INTO tester_info (email, reason_for_login, signature)
                    VALUES (?, ?, ?);
                    """,
                    (email, reason_for_login, signature),
                )
                return True
            cursor.execute(
                """
                UPDATE tester_info
                SET email = ?, reason_for_login = ?, signature = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?;
                """,
                (email, reason_for_login, signature, int(row[0])),
            )
            return cursor.rowcount > 0

    def fetch_tester_reason(self):
        """Fetch tester reason for login."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT reason_for_login
            FROM tester_info
            ORDER BY id ASC
            LIMIT 1;
            """)
        return cursor.fetchone()

    def fetch_tester_signature(self):
        """Fetch tester signature."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT signature
            FROM tester_info
            ORDER BY id ASC
            LIMIT 1;
            """)
        return cursor.fetchone()

    def fetch_tester_email(self):
        """Fetch tester email."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT email
            FROM tester_info
            ORDER BY id ASC
            LIMIT 1;
            """)
        return cursor.fetchone()

    # DB functions for the master test package table
    def create_test_package_table(self):
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS test_packages (
              id                    INTEGER PRIMARY KEY AUTOINCREMENT,
              test_package_name     TEXT NOT NULL UNIQUE,
              test_package_category TEXT NOT NULL,
              test_package_desc     TEXT NOT NULL,
              available_to          TEXT NOT NULL,
              updated_at            TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """)

    def load_test_packages_from_dict(self, json_path: str | Path | None = None):
        """Fully synchronize test_packages with assets/test_packages.json.

        The JSON is read on every call. Validation occurs before database writes.
        All replacements happen inside one transaction, so an error rolls back.
        """
        if json_path is None:
            json_file = self.ASSETS_DIR / "test_packages.json"
        else:
            path = Path(json_path).expanduser()
            json_file = path if path.is_absolute() else self.ASSETS_DIR / path

        with json_file.open("r", encoding="utf-8") as file:
            document = json.load(file)

        if not isinstance(document, dict):
            raise ValueError("Test package JSON must be an object")

        packages = document.get("test_packages")
        if not isinstance(packages, list):
            raise ValueError("'test_packages' must be a list")

        required = ("name", "category", "desc", "available_to")
        rows = []
        seen_names = set()

        for index, package in enumerate(packages):
            if not isinstance(package, dict):
                raise ValueError(f"test_packages[{index}] must be an object")

            for key in required:
                if key not in package or not isinstance(package[key], str):
                    raise ValueError(f"test_packages[{index}].{key} must be a string")

            name, category, desc, available_to = (
                package[key].strip() for key in required
            )
            if not name or not category or not available_to:
                raise ValueError(f"test_packages[{index}] has a blank required field")
            if name in seen_names:
                raise ValueError(f"Duplicate test package name: {name}")
            seen_names.add(name)
            rows.append((name, category, desc, available_to))

        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("DELETE FROM test_packages;")
            cursor.executemany(
                """
                INSERT INTO test_packages (
                    test_package_name, test_package_category,
                    test_package_desc, available_to
                ) VALUES (?, ?, ?, ?);
                """,
                rows,
            )

        return len(rows)

    def fetch_regression_test_packages(self):
        """Fetch all test packages categorized as 'REG'."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT test_package_name, test_package_desc 
            FROM test_packages 
            WHERE test_package_category = 'REG';
        """)
        return [tp[0] for tp in cursor.fetchall()]

    def fetch_data_integrity_test_packages(self):
        """Fetch all test packages categorized as 'DATA_INTEGRITY'."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT test_package_name, test_package_desc 
            FROM test_packages 
            WHERE test_package_category = 'DATA';
        """)
        return [tp[0] for tp in cursor.fetchall()]

    def fetch_test_package_description(self, name: str) -> str | None:
        """Fetch the description of a test package by name."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT test_package_desc 
            FROM test_packages 
            WHERE test_package_name = ?;
        """, (name,))
        row = cursor.fetchone()
        return row[0] if row else None

    def insert_test_package(self, name: str, category: str, desc: str, available_to: str):
        """Insert a new test package into the database.
        args:
            name: Name of the test package
            category: Category of the test package (e.g., 'REG', 'DATA')
            desc: Description of the test package
            available_to: Who the test package is available to (e.g., 'ALL', 'CS', 'RS', 'LCS', 'CU', 'OAPD', 'ALL_VIEW')
        """
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("""
                INSERT INTO test_packages (test_package_name, test_package_category, test_package_desc, available_to)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(test_package_name) DO UPDATE SET
                  test_package_category=excluded.test_package_category,
                  test_package_desc=excluded.test_package_desc,
                  available_to=excluded.available_to,
                  updated_at=CURRENT_TIMESTAMP;
            """, (name, category, desc, available_to))

    # DB Functions for Chrome Profile Info Table
    def create_chrome_profile_info_table(self):
        """Create the Chrome profile table if it doesn't exist."""
        default_timestamp = '2020-01-01 00:00:00'
        columns = {
            'id': 'INTEGER PRIMARY KEY AUTOINCREMENT',
            'profile_name': 'TEXT NOT NULL UNIQUE',
            'owner_username': "TEXT",
            'currently_running': 'TEXT',
            'is_active': 'BOOLEAN NOT NULL DEFAULT 0',
            'active_for_days': 'INTEGER NOT NULL DEFAULT 0',
            'last_mfa_time': f"TEXT NOT NULL DEFAULT '{default_timestamp}'",
        }
        self.create_table('chrome_profiles', columns)
        self._ensure_chrome_profile_owner_column()

    def create_chrome_profile_env_mfa_table(self):
        """
        Last MFA time of each Chrome profile per environment (PROD, CERT, ...): MFA is remembered per site.
        On first creation, existing chrome_profiles.last_mfa_time values are copied in as PROD,
        since every login went to www before environments were supported.
        """
        is_new = not self.check_if_table_exists("chrome_profile_env_mfa")
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chrome_profile_env_mfa (
                    profile_name TEXT NOT NULL,
                    env TEXT NOT NULL,
                    last_mfa_time TEXT NOT NULL,
                    PRIMARY KEY (profile_name, env)
                );
            """)
            if is_new:
                cursor.execute("""
                    INSERT OR IGNORE INTO chrome_profile_env_mfa (profile_name, env, last_mfa_time)
                    SELECT profile_name, 'PROD', last_mfa_time FROM chrome_profiles
                    WHERE last_mfa_time IS NOT NULL AND last_mfa_time > '2020-01-01 00:00:00';
                """)
                print(f"[DB] Created chrome_profile_env_mfa ({cursor.rowcount} PROD MFA time(s) copied)")

    def set_profile_env_mfa_time(self, profile_name, env=None, timestamp='CURRENT_TIMESTAMP'):
        """Record MFA for `profile_name` on `env` (default: the run's env). timestamp: 'CURRENT_TIMESTAMP' or 'YYYY-MM-DD HH:MM:SS' (UTC)."""
        env = Config.mfa_env(env)
        now = timestamp in (None, '', 'CURRENT_TIMESTAMP')
        value_sql = "CURRENT_TIMESTAMP" if now else "?"
        params = (profile_name, env) if now else (profile_name, env, str(timestamp))
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute(f"""
                INSERT INTO chrome_profile_env_mfa (profile_name, env, last_mfa_time)
                VALUES (?, ?, {value_sql})
                ON CONFLICT(profile_name, env) DO UPDATE SET last_mfa_time = excluded.last_mfa_time;
            """, params)
            # chrome_profiles.last_mfa_time / is_active keep describing PROD
            if env == "PROD":
                cursor.execute(f"UPDATE chrome_profiles SET last_mfa_time = {value_sql} WHERE profile_name = ?;",
                               (profile_name,) if now else (str(timestamp), profile_name))
        return env

    def get_profile_env_mfa(self, owner_username=None) -> dict[str, dict[str, str]]:
        """{profile_name: {env: last_mfa_time}} for every profile (of `owner_username`, if given)."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT e.profile_name, e.env, e.last_mfa_time
            FROM chrome_profile_env_mfa e
            JOIN chrome_profiles c ON c.profile_name = e.profile_name
            WHERE (? IS NULL OR c.owner_username = ?);
        """, (owner_username, owner_username))
        out: dict[str, dict[str, str]] = {}
        for profile_name, env, last_mfa_time in cursor.fetchall():
            out.setdefault(profile_name, {})[env] = last_mfa_time
        return out

    def _ensure_chrome_profile_owner_column(self):
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("PRAGMA table_info(chrome_profiles);")
            cols = {r[1] for r in cursor.fetchall()}
            if "owner_username" not in cols:
                cursor.execute("ALTER TABLE chrome_profiles ADD COLUMN owner_username TEXT;")
            # for old data, map unowned rows to CS2_RTVS_User if set
            owner = (os.environ.get("CS2_RTVS_User") or "").strip()
            if owner:
                cursor.execute(
                    "UPDATE chrome_profiles SET owner_username = ? WHERE owner_username IS NULL OR owner_username = '';",
                    (owner,),
                )

    def initialize_chrome_profiles(
        self,
        profile_count: int = 5,
        name_prefix: str = "ChromeTestProfile",
        owner_username: str | None = None,
    ):
        """
        Initialize chrome_profiles with default profiles (idempotent).
        Creates rows: ChromeTestProfile1...N with profile_path NULL and is_active 0.
        """
        if profile_count <= 0:
            return

        profiles = [
            (
                f"{owner_username}__{name_prefix}{i}" if owner_username else f"{name_prefix}{i}",
                owner_username,
                "Not running, MFA Expired",
                0,
            )
            for i in range(1, profile_count + 1)
        ]

        with self.connection:
            cursor = self.connection.cursor()
            cursor.executemany(
                """
                INSERT INTO chrome_profiles (profile_name, owner_username, currently_running, is_active)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(profile_name) DO NOTHING;
                """,
                profiles,
            )

    def initialize_chrome_profiles_for_tester(
        self, username: str, profile_count: int = 10, name_prefix: str = "ChromeTestProfile"
    ) -> None:
        self.create_chrome_profile_info_table()
        self.create_chrome_profile_env_mfa_table()
        self.initialize_chrome_profiles(
            profile_count=profile_count,
            name_prefix=name_prefix,
            owner_username=username,
        )
        self._migrate_legacy_chrome_profiles(username, name_prefix=name_prefix)

    @staticmethod
    def _chrome_user_data_dir(profile_name: str) -> Path | None:
        """Chrome --user-data-dir of a profile (same path as core/driver_factory.py)."""
        local = os.getenv("LOCALAPPDATA")
        return Path(local) / "Google" / "Chrome" / "User Data" / profile_name if local else None

    def _migrate_legacy_chrome_profiles(self, username: str, name_prefix: str = "ChromeTestProfile") -> None:
        """
        Fold legacy `ChromeTestProfileN` rows (created before the tester signed in, then adopted by
        _ensure_chrome_profile_owner_column) into the tester's `<username>__ChromeTestProfileN` rows.
        Moves the Chrome folder and keeps the newer MFA times, then deletes the legacy row, so no MFA redo.
        Rows in use, or whose folder can't be moved (Chrome has it open / target folder exists), are kept
        and retried on the next call.
        """
        legacy_re = re.compile(rf"^{re.escape(name_prefix)}(\d+)$")
        with self.connection:
            cursor = self.connection.cursor()
            self._release_stale_claims(cursor)
            cursor.execute(
                "SELECT profile_name, is_active FROM chrome_profiles "
                "WHERE owner_username = ? OR owner_username IS NULL OR owner_username = '';",
                (username,),
            )
            candidates = [(name, is_active) for name, is_active in cursor.fetchall() if legacy_re.match(name)]

        for legacy, is_active in candidates:
            if is_active == 1:
                print(f"[RTVS] Legacy Chrome profile {legacy} is in use; migration deferred.")
                continue
            target = f"{username}__{name_prefix}{legacy_re.match(legacy).group(1)}"

            # 1. Move the Chrome folder (cookies = remembered MFA); never overwrite an existing target folder
            src, dst = self._chrome_user_data_dir(legacy), self._chrome_user_data_dir(target)
            if src is not None and src.exists():
                if dst.exists():
                    print(f"[RTVS] Not migrating {legacy}: folder {dst} already exists. Merge or remove one by hand.")
                    continue
                try:
                    os.rename(src, dst)
                except OSError as e:
                    print(f"[RTVS] Not migrating {legacy} yet: cannot move {src} ({e}). Close Chrome and restart.")
                    continue

            # 2. Carry MFA over (newer time wins) and delete the legacy row
            with self.connection:
                cursor = self.connection.cursor()
                cursor.execute(
                    """
                    INSERT INTO chrome_profiles (profile_name, owner_username, currently_running, is_active)
                    VALUES (?, ?, 'Not running, MFA Expired', 0)
                    ON CONFLICT(profile_name) DO NOTHING;
                    """,
                    (target, username),
                )
                cursor.execute(
                    """
                    INSERT INTO chrome_profile_env_mfa (profile_name, env, last_mfa_time)
                    SELECT ?, env, last_mfa_time FROM chrome_profile_env_mfa WHERE profile_name = ?
                    ON CONFLICT(profile_name, env) DO UPDATE SET
                        last_mfa_time = MAX(last_mfa_time, excluded.last_mfa_time);
                    """,
                    (target, legacy),
                )
                cursor.execute("SELECT last_mfa_time, active_for_days FROM chrome_profiles WHERE profile_name = ?;",
                               (legacy,))
                legacy_mfa, legacy_days = cursor.fetchone()
                cursor.execute("SELECT last_mfa_time, is_active FROM chrome_profiles WHERE profile_name = ?;",
                               (target,))
                target_mfa, target_active = cursor.fetchone()
                if (legacy_mfa or "") > (target_mfa or ""):
                    cursor.execute(
                        "UPDATE chrome_profiles SET last_mfa_time = ?, active_for_days = ? WHERE profile_name = ?;",
                        (legacy_mfa, legacy_days, target),
                    )
                    if target_active != 1:
                        cursor.execute("UPDATE chrome_profiles SET is_active = ? WHERE profile_name = ?;",
                                       (_mfa_status_for(legacy_mfa), target))
                cursor.execute("DELETE FROM chrome_profile_env_mfa WHERE profile_name = ?;", (legacy,))
                cursor.execute("DELETE FROM chrome_profiles WHERE profile_name = ? AND is_active != 1;", (legacy,))
            print(f"[RTVS] Migrated Chrome profile {legacy} -> {target}")

    def display_chrome_profiles(self):
        """Display the Chrome profiles in the database."""
        cursor = self.connection.cursor()
        cursor.execute("SELECT * FROM chrome_profiles;")
        profiles = cursor.fetchall()
        for profile in profiles:
            print(profile)

    def edit_chrome_profile_table(self, change_type='UPDATE_MFA_TIME', profile_name=None, timestamp='CURRENT_TIMESTAMP',
                                  env=None):
        """Edit the Chrome profile table based on the change type.
        Args:
            change_type: Type of change to make ('UPDATE_MFA_TIME', 'SET_ACTIVE_PROFILE', 'SET_INACTIVE_PROFILE', 'CALCULATE_MFA_STATUS')
            profile_name: Name of the profile to update
            timestamp: Timestamp to set for MFA time (default is CURRENT_TIMESTAMP)
            env: Environment the MFA was done on (PROD, CERT, ...). Default: the run's env (TEST_ENV).
        usage:
            db.edit_chrome_profile_table(change_type='UPDATE_MFA_TIME', profile_name=profile_name, env='CERT')

        """
        if change_type == 'UPDATE_MFA_TIME' and profile_name:
            env = self.set_profile_env_mfa_time(profile_name, env=env, timestamp=timestamp)
            print(f"Updated {env} MFA time for profile {profile_name} to {timestamp}.")

        if change_type == 'SET_ACTIVE_PROFILE' and profile_name:
            # this will look for profile name and set its only its is active to 1.
            # print(f"Setting profile {profile_name} as active.")
            with self.connection:
                cursor = self.connection.cursor()
                cursor.execute("""
                    UPDATE chrome_profiles
                    SET is_active = 1
                    WHERE profile_name = ?;
                """, (profile_name,))

        if change_type == 'SET_INACTIVE_PROFILE' and profile_name:
            # this will look for profile name and set its only its is active to 0.
            # print(f"Setting profile {profile_name} as inactive.")
            with self.connection:
                cursor = self.connection.cursor()
                cursor.execute("""
                    UPDATE chrome_profiles
                    SET is_active = 0
                    WHERE profile_name = ?;
                """, (profile_name,))

        if change_type == 'CALCULATE_MFA_STATUS':
            # This will take the last mfa of all the profiles on a loop and do a days delta with current time.
            # If the days delta is close to 28-30, then it will set is_active to -1 for "MFA expiry at risk"
            # if the days delta is more than 30 days, then it will set is_active to -2 for "MFA expired"
            # If the days delta is below 28, set it to 0 for "MFA valid"
            # in all cases, it will also add the days delta to a new column called active_for_days, which will be used to track how long the profile has been active for.

            with self.connection:
                cursor = self.connection.cursor()
                # Free profiles still marked "In use" by runs that are no longer running
                self._release_stale_claims(cursor)
                cursor.execute("""
                    SELECT profile_name, last_mfa_time, is_active FROM chrome_profiles;
                """)
                profiles = cursor.fetchall()
                for profile in profiles:
                    profile_name, last_mfa_time, is_active = profile
                    if last_mfa_time is None:
                        continue
                    last_mfa_timestamp = time.mktime(time.strptime(last_mfa_time, "%Y-%m-%d %H:%M:%S"))
                    current_timestamp = time.time()
                    days_delta = (current_timestamp - last_mfa_timestamp) / (60 * 60 * 24)
                    if days_delta:
                        cursor.execute("""
                            UPDATE chrome_profiles
                            SET active_for_days = ?
                            WHERE profile_name = ?;
                        """, (int(days_delta), profile_name))

                    # Never overwrite a profile that is in use (is_active=1): expired profiles are
                    # claimable, so relabelling a running one would let a second run grab it.
                    if is_active == 1:
                        continue
                    if days_delta >= 28 and days_delta < 30:
                        cursor.execute("""
                            UPDATE chrome_profiles
                            SET is_active = -1
                            WHERE profile_name = ?;
                        """, (profile_name,))
                    elif days_delta >= 30:
                        cursor.execute("""
                            UPDATE chrome_profiles
                            SET is_active = -2
                            WHERE profile_name = ?;
                        """, (profile_name,))
                    elif days_delta < 28 and is_active != 1:
                        cursor.execute("""
                            UPDATE chrome_profiles
                            SET is_active = 0
                            WHERE profile_name = ?;
                        """, (profile_name,))




    def get_inactive_chrome_profiles(self):
        """Fetch and return all inactive Chrome profiles."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT c.id,c.profile_name, c.is_active FROM chrome_profiles c WHERE is_active = 0;
        """)
        return cursor.fetchall()

    _PID_RE = re.compile(r"pid=(\d+)")

    def _release_stale_claims(self, cursor) -> list[str]:
        """
        Free profiles marked in use (is_active=1) by a process that is no longer running,
        e.g. a run that was killed or crashed before its teardown released the profile.
        Rows without a pid (set active by hand in the Controller) are left alone.
        Runs on the given cursor; the caller owns the transaction. Returns released names.
        """
        cursor.execute(
            "SELECT profile_name, currently_running, last_mfa_time FROM chrome_profiles WHERE is_active = 1;"
        )
        released = []
        for profile_name, running, last_mfa_time in cursor.fetchall():
            m = self._PID_RE.search(str(running or ""))
            if not m:
                continue
            pid = int(m.group(1))
            if pid == os.getpid() or _pid_alive(pid):
                continue
            cursor.execute(
                """
                UPDATE chrome_profiles
                SET is_active = ?, currently_running = ?
                WHERE profile_name = ? AND is_active = 1;
                """,
                (_mfa_status_for(last_mfa_time), f"Released stale claim (pid {pid} gone)", profile_name),
            )
            released.append(profile_name)
            print(f"[RTVS] Released stale Chrome profile claim: {profile_name} (pid {pid} not running)")
        return released

    def release_stale_chrome_profile_claims(self) -> list[str]:
        """Public wrapper: free profiles held by runs that are no longer running."""
        with self.connection:
            return self._release_stale_claims(self.connection.cursor())

    def claim_first_inactive_chrome_profile(
        self,
        claimed_by: str,
        owner_username: str | None = None,
        exclude: tuple[str, ...] | list[str] = (),
        env: str | None = None,
    ) -> str | None:
        """
        Atomically:
          - lock for write (BEGIN IMMEDIATE)
          - release stale claims left by dead processes
          - pick 1 free profile, preferring valid MFA for `env` (default: the run's env), then expiring,
            then expired, then never set up for that env.
            Taking an expired profile means MFA is asked once and then remembered in that
            profile, instead of a temporary profile asking on every run.
          - set it active + stamp currently_running
          - return profile_name (None if every profile is in use)
        Safe under many threads/processes.
        """
        exclude = [e for e in (exclude or []) if e]
        excl_sql = ""
        if exclude:
            excl_sql = " AND c.profile_name NOT IN (" + ",".join("?" for _ in exclude) + ")"
        # MFA age for the env, in days (both sides UTC); NULL = never set up for that env
        age_sql = "(julianday('now') - julianday(e.last_mfa_time))"
        pick_sql = (
            "SELECT c.id, c.profile_name FROM chrome_profiles c"
            " LEFT JOIN chrome_profile_env_mfa e ON e.profile_name = c.profile_name AND e.env = ?"
            " WHERE c.is_active IN (0, -1, -2)"
            " AND (? IS NULL OR c.owner_username = ?)"
            + excl_sql
            + f" ORDER BY CASE WHEN e.last_mfa_time IS NULL THEN 3"
              f" WHEN {age_sql} < {MFA_EXPIRING_DAYS} THEN 0"
              f" WHEN {age_sql} < {MFA_EXPIRED_DAYS} THEN 1 ELSE 2 END, c.id ASC"
            " LIMIT 1"
        )
        pick_params = (Config.mfa_env(env), owner_username, owner_username, *exclude)

        cur = self.connection.cursor()
        try:
            # Grab the write lock early so two workers can't claim at once
            cur.execute("BEGIN IMMEDIATE;")
            self._release_stale_claims(cur)

            cur.execute(pick_sql + ";", pick_params)
            row = cur.fetchone()
            if not row:
                self.connection.commit()
                return None

            profile_id, profile_name = row
            cur.execute(
                """
                UPDATE chrome_profiles
                SET is_active = 1,
                    currently_running = ?
                WHERE id = ? AND is_active IN (0, -1, -2);
                """,
                (claimed_by, profile_id),
            )
            # With BEGIN IMMEDIATE nobody else can have taken it; guard anyway
            if cur.rowcount != 1:
                self.connection.rollback()
                return None

            self.connection.commit()
            return profile_name

        except Exception:
            self.connection.rollback()
            raise

    # DB Functions for the Customer table
    def create_customer_tables(self):
        with self.connection:
            cursor = self.connection.cursor()
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS customers (
              customer_id   INTEGER PRIMARY KEY,
              customer_name TEXT NOT NULL,
              updated_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """)

            cursor.execute("""
            CREATE TABLE IF NOT EXISTS customer_accounts (
              customer_id INTEGER NOT NULL,
              role        TEXT NOT NULL,
              username    TEXT NOT NULL,
              updated_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
              PRIMARY KEY (customer_id, role),
              FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
            );
            """)

            cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_customer_accounts_customer
            ON customer_accounts(customer_id);
            """)

    def load_customer_json_into_db(self, json_path: str | Path | None = None):
        """
        json_path:
          - None -> use Config default (recommended)
          - absolute path -> use as-is
          - relative filename -> resolve under ASSETS_DIR
        """
        if json_path is None:
            json_file = Config.get_customers_json_path()  # uses RTVS_CUSTOMERS_JSON
        else:
            p = Path(json_path)
            json_file = p if p.is_absolute() else (self.ASSETS_DIR / p)

        with open(json_file, "r", encoding="utf-8") as f:
            doc = json.load(f)

        customers = doc.get("customers", [])
        if not isinstance(customers, list):
            raise ValueError("JSON format error: 'customers' must be a list")

        with self.connection:  # one transaction
            cursor = self.connection.cursor()
            for c in customers:
                customer_id = int(c["id"])
                customer_name = str(c["name"]).strip()
                accounts = c.get("accounts", [])

                # 1) Upsert customer (portable)
                cursor.execute(
                    """
                    UPDATE customers
                    SET customer_name = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE customer_id = ?;
                    """,
                    (customer_name, customer_id)
                )

                if cursor.rowcount == 0:
                    cursor.execute(
                        """
                        INSERT INTO customers (customer_id, customer_name, updated_at)
                        VALUES (?, ?, CURRENT_TIMESTAMP);
                        """,
                        (customer_id, customer_name)
                    )

                # 2) Overwrite roles for this customer_id
                cursor.execute(
                    "DELETE FROM customer_accounts WHERE customer_id = ?;",
                    (customer_id,)
                )

                # 3) Insert accounts
                rows = []
                for a in accounts:
                    role = str(a["role"]).strip()
                    username = str(a["username"]).strip()
                    rows.append((customer_id, role, username))

                if rows:
                    cursor.executemany(
                        """
                        INSERT INTO customer_accounts (customer_id, role, username, updated_at)
                        VALUES (?, ?, ?, CURRENT_TIMESTAMP);
                        """,
                        rows
                    )

    def get_role_dict_for_customer_id(self, customer_id):
        """Get all roles for a given customer ID."""
        query = ("""
                SELECT c.customer_id, c.customer_name, a.role, a.username
                FROM customers c
                JOIN customer_accounts a ON a.customer_id = c.customer_id
                WHERE c.customer_id = ?;
            """, (customer_id,))  # example customer_id = 1
        cursor = self.connection.cursor()
        cursor.execute(*query)
        rows = cursor.fetchall()
        role_dict = {}
        for customer_id, customer_name, role, username in rows:
            temp_dict = {role: username}
            role_dict.update(temp_dict)
        # check that {'Cozeva Support': '999999'} is in role_dict, if not, add it, then return it.

        if 'Cozeva Support' not in role_dict:
            role_dict['Cozeva Support'] = '999999'
        return role_dict



    def get_customer_name_from_id(self, customer_id):
        """Get customer name for a given customer ID."""
        query = ("""
                SELECT customer_name
                FROM customers
                WHERE customer_id = ?;
            """, (customer_id,))  # example customer_id = 1
        cursor = self.connection.cursor()

        cursor.execute(*query)
        row = cursor.fetchone()
        if row:
            return row[0]
        return None

    def get_customer_id_from_name(self, customer_name):
        """Get customer ID for a given customer name."""
        query = ("""
                SELECT customer_id
                FROM customers
                WHERE customer_name = ?;
            """, (customer_name,))  # example customer_name = "Acme Corp"
        cursor = self.connection.cursor()

        cursor.execute(*query)
        row = cursor.fetchone()
        if row:
            return row[0]
        return None

    def get_comma_separated_customer_ids(self):
        """Get all customer IDs as a comma-separated string."""
        query = "SELECT customer_id FROM customers;"
        cursor = self.connection.cursor()

        cursor.execute(query)
        rows = cursor.fetchall()
        customer_ids = [str(row[0]) for row in rows]
        return ",".join(customer_ids)

    def get_customer_names_list(self):
        """Get all customer names as a list."""
        query = "SELECT customer_name FROM customers;"
        cursor = self.connection.cursor()

        cursor.execute(query)
        rows = cursor.fetchall()
        customer_names = [row[0] for row in rows]
        return customer_names

    def get_total_customers_count(self):
        """Get the total number of customers in the database."""
        query = "SELECT COUNT(*) FROM customers;"
        cursor = self.connection.cursor()

        cursor.execute(query)
        row = cursor.fetchone()
        if row:
            return row[0]
        return 0

    def update_username_for_role(self, customer_id, role, new_username):
        """Update the username for a specific role of a customer."""
        with self.connection:
            cursor = self.connection.cursor()

            cursor.execute("""
                UPDATE customer_accounts
                SET username = ?, updated_at = CURRENT_TIMESTAMP
                WHERE customer_id = ? AND role = ?;
            """, (new_username, customer_id, role))

    # DB Functions for the Test Runs and Test Logs Tables
    def create_run_and_log_tables(self):
        """Create or synchronize the test_runs and test_logs tables."""

        test_runs_columns = {
            'id': 'INTEGER PRIMARY KEY AUTOINCREMENT',
            'run_id': 'TEXT NOT NULL UNIQUE',
            'prefix': "TEXT NOT NULL DEFAULT 'RTVS'",
            'category': 'TEXT NOT NULL',
            'env': 'TEXT NOT NULL',
            'test_package': 'TEXT NOT NULL',
            'test_package_desc': 'TEXT',
            'browsers': 'TEXT NOT NULL',
            'clients': 'TEXT',
            'user_roles': 'TEXT',
            'threads': 'INTEGER NOT NULL DEFAULT 1',
            'multiprocessing': 'INTEGER NOT NULL DEFAULT 0',
            'started_at': 'TEXT NOT NULL',
            'ended_at': 'TEXT',
            'status': "TEXT NOT NULL DEFAULT 'RUNNING'",
            'failed_cases': 'INTEGER NOT NULL DEFAULT 0',
            'last_heartbeat_at': 'TEXT',
            'last_update_at': 'TEXT',
            'last_update_message': 'TEXT',
            'unique_id': 'TEXT NOT NULL',
            'other_info_json': 'TEXT',
            'total_tests': 'INTEGER NOT NULL DEFAULT 0',
            'completed_tests': 'INTEGER NOT NULL DEFAULT 0',
        }

        self.create_table('test_runs', test_runs_columns)

        test_logs_columns = {
            'id': 'INTEGER PRIMARY KEY AUTOINCREMENT',
            'run_id': 'TEXT NOT NULL REFERENCES test_runs(run_id) ON DELETE CASCADE',
            'test_case_id': 'TEXT',
            'type': 'TEXT NOT NULL',
            'browser': 'TEXT',
            'test_package': 'TEXT',
            'test_name': 'TEXT',
            'client_id': 'INTEGER',
            'user_role': 'TEXT',
            'user_name': 'TEXT',
            'pid': 'INTEGER',
            'worker': 'TEXT',
            'status': 'TEXT',
            'message': 'TEXT',
            'timestamp': 'TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP',
            'time_taken_ms': 'INTEGER',
            'comment': 'TEXT',
            'current_url': 'TEXT',
        }

        self.create_table('test_logs', test_logs_columns)

        # Create indexes after both table schemas are synchronized.
        with self.connection:
            cursor = self.connection.cursor()

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_runs_run_id
                ON test_runs(run_id);
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_runs_status
                ON test_runs(status);
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_logs_run_id
                ON test_logs(run_id);
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_logs_run_id_ts
                ON test_logs(run_id, timestamp);
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_test_logs_run_id_test
                ON test_logs(run_id, test_name);
            """)

    def insert_test_run(self, rc) -> None: # controller will call this function
        other = json.dumps(rc.other_info or {}, ensure_ascii=False)

        with self.connection:
            cursor = self.connection.cursor()

            cursor.execute(
                """
                INSERT INTO test_runs (
                  run_id, prefix, category, env, test_package, test_package_desc,
                  browsers, clients, user_roles, threads, multiprocessing,
                  started_at, status, failed_cases, unique_id, other_info_json,
                  last_heartbeat_at, last_update_at, last_update_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'RUNNING', 0, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'Run created')
                ON CONFLICT(run_id) DO UPDATE SET
                  category=excluded.category,
                  env=excluded.env,
                  test_package=excluded.test_package,
                  test_package_desc=excluded.test_package_desc,
                  browsers=excluded.browsers,
                  clients=excluded.clients,
                  user_roles=excluded.user_roles,
                  threads=excluded.threads,
                  multiprocessing=excluded.multiprocessing,
                  last_update_at=CURRENT_TIMESTAMP,
                  last_update_message='Run updated by controller'
                """,
                (
                    rc.run_id,
                    rc.prefix,
                    rc.category,
                    rc.env,
                    rc.test_package,
                    rc.test_package_desc,
                    rc.browsers,
                    rc.clients,
                    rc.user_roles,
                    rc.threads,
                    1 if rc.multiprocessing else 0,
                    rc.timestamp or rc.started_at,
                    rc.unique_id,
                    other,
                ),
            )

    def get_test_run_row(self, run_id: str) -> dict | None:
        cursor = self.connection.cursor()

        cursor.execute("SELECT * FROM test_runs WHERE run_id = ?;", (run_id,))
        row = cursor.fetchone()
        if not row:
            return None
        cols = [d[0] for d in cursor.description]
        return dict(zip(cols, row))

    def insert_test_log(
            self,
            run_id: str,
            type_: str,
            status: str,
            message: str,
            *,
            test_case_id: str | None = None,
            browser: str | None = None,
            test_package: str | None = None,
            test_name: str | None = None,
            client_id: int | None = None,
            user_role: str | None = None,
            user_name: str | None = None,
            pid: int | None = None,
            worker: str | None = None,
            current_url: str | None = None,
            time_taken_ms: int | None = None,
            comment: str | None = None
    ):
        with self.connection:
            cursor = self.connection.cursor()

            cursor.execute(
                """
                INSERT INTO test_logs (
                  run_id, test_case_id, type, browser, test_package, test_name,
                  client_id, user_role, user_name, pid, worker,
                  status, message, current_url, time_taken_ms, comment
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    run_id, test_case_id, type_, browser, test_package, test_name,
                    client_id, user_role, user_name, pid, worker,
                    status, message, current_url, time_taken_ms, comment
                ),
            )
            cursor.execute(
                """
                UPDATE test_runs
                SET last_update_at = CURRENT_TIMESTAMP,
                    last_heartbeat_at = CURRENT_TIMESTAMP,
                    last_update_message = ?
                WHERE run_id = ?;
                """,
                (message[:250], run_id),
            )

    def mark_test_failure(self, run_id: str, message: str = "Test failed"):
        with self.connection:
            cursor = self.connection.cursor()

            cursor.execute(
                """
                UPDATE test_runs
                SET failed_cases = failed_cases + 1,
                    last_update_at = CURRENT_TIMESTAMP,
                    last_update_message = ?
                WHERE run_id = ?;
                """,
                (message[:250], run_id),
            )

    def finish_run(self, run_id: str, final_status: str = "DONE"):
        with self.connection:
            cursor = self.connection.cursor()

            cursor.execute(
                """
                UPDATE test_runs
                SET ended_at = CURRENT_TIMESTAMP,
                    status = ?,
                    last_update_at = CURRENT_TIMESTAMP,
                    last_update_message = 'Run finished'
                WHERE run_id = ?;
                """,
                (final_status, run_id),
            )

    def get_customer_worksheets(self, customer_id):
        """Get worksheet count for a given customer."""
        query = """
            SELECT Worksheets 
            FROM customer_analytics_info 
            WHERE CustomerID = ?;
        """

        cursor = self.connection.cursor()
        cursor.execute(query, (customer_id,))
        row = cursor.fetchone()

        if row:
            return row[0]
        return None

    def ensure_customer_analytics_entry(self, customer_id, worksheets=0):
        """Insert customer into analytics table if not present."""

        check_query = """
            SELECT 1 
            FROM customer_analytics_info 
            WHERE CustomerID = ?;
        """

        insert_query = """
            INSERT INTO customer_analytics_info (CustomerID, Worksheets)
            VALUES (?, ?);
        """

        cursor = self.connection.cursor()

        # Step 1: Check existence
        cursor.execute(check_query, (customer_id,))
        exists = cursor.fetchone()

        if exists:
            return "EXISTS"

        # Step 2: Insert
        cursor.execute(insert_query, (customer_id, worksheets))
        self.connection.commit()

        return "INSERTED"





# Example usage
if __name__ == "__main__":
    db = RTVSDB()

   #  query ="""
   # ALTER TABLE test_logs ADD COLUMN test_case_id TEXT;
   #
   #  """
   #  db.run_query(query)
    print(db.get_role_dict_for_customer_id("4450"))

    print(sqlite3.sqlite_version)
    db.close()


