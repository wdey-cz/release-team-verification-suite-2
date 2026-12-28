import time
import traceback
import os
from urllib.parse import urlsplit

from core.driver_factory import WebDriverFactory
from core.config import Config
from config.rtvsdb import RTVSDB
from config.config_assists import ConfigAssists

from pages.cozeva_mfa_page import CozevaMFAPage
from pages.cozeva_login_page import CozevaLoginPage
from pages.cozeva_reason_for_login_page import CozevaReasonForLoginPage


def _delete_site_cookies(driver, base_url):
    """
    Delete the cookies set by `base_url`'s host only (e.g. cert.cozeva.com).
    Cookies of other environments and shared parent-domain cookies (.cozeva.com) are kept.
    Returns how many cookies were deleted.
    """
    host = (urlsplit(base_url).hostname or "").lower()
    if not host:
        return 0
    cookies = driver.execute_cdp_cmd("Network.getAllCookies", {}).get("cookies", [])
    removed = 0
    for cookie in cookies:
        domain = str(cookie.get("domain", "")).lower()
        if domain.lstrip(".") != host:
            continue
        driver.execute_cdp_cmd("Network.deleteCookies", {
            "name": cookie.get("name", ""),
            "domain": cookie.get("domain", ""),
            "path": cookie.get("path", "/"),
        })
        removed += 1
    return removed


def CONFIGURE_MFA(profile, env=None):
    """Configure MFA for the selected Chrome profile on the site of `env` (PROD, CERT, ...)."""

    driver = None
    db = None

    try:
        print("Initializing WebDriver...")

        driver, profile = WebDriverFactory.get_driver(
            use_chrome_profile=True,
            download_directory=Config.RTVS_DOWNLOADS_DIR,
            selected_chrome_profile=profile,
            lane_id='1'
        )

        db = RTVSDB()

        login_page = CozevaLoginPage(driver)

        base_url = Config.get_base_url(env)
        print(f"Navigating to login page ({Config.mfa_env(env)}: {base_url})...")
        login_page.go_to_login_page(base_url)

        # Only this environment's cookies: the profile stays signed in on the other environments
        removed = _delete_site_cookies(driver, base_url)
        print(f"Deleted {removed} cookie(s) for {urlsplit(base_url).hostname}")
        login_page.go_to_login_page(base_url)

        login_page.sleep_code(2)

        print("Performing login...")

        username = os.environ.get("CS2_RTVS_User")
        password = os.environ.get("CS2_RTVS_Password")

        if not username or not password:
            raise RuntimeError(
                "CS2_RTVS_User / CS2_RTVS_Password "
                "environment variables are not set."
            )

        login_page.enter_credentials_and_login(username, password)

        print("Login Complete. Waiting for 5 seconds...")
        login_page.sleep_code(5)

        # Handle MFA
        mfa_page = CozevaMFAPage(driver)

        if mfa_page.is_mfa_page_opened():
            mfa_page.wait_for_user_mfa_and_navigation(timeout=180)

            db.edit_chrome_profile_table(
                change_type='UPDATE_MFA_TIME',
                profile_name=profile,
                env=env
            )

        # Handle reason for login
        reason_page = CozevaReasonForLoginPage(driver)

        if reason_page.is_reason_page_opened():
            reason_page.enter_reason_select_customer_and_submit(
                client_id="1500"
            )
            reason_page.ajax_preloader_wait()

        print(
            "We should be logged in now. Current URL:",
            driver.current_url
        )

    except Exception as e:
        print("Error during MFA configuration:", e)
        traceback.print_exc()
        raise

    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception as e:
                print(f"Error closing WebDriver: {e}")

            try:
                WebDriverFactory.release_driver_from_profile(
                    browser_name="chrome",
                    profile_name=profile
                )
            except Exception as e:
                print(f"Error releasing Chrome profile: {e}")

        if db is not None:
            db.close()
