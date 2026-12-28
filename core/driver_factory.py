"""
WebDriver manager for creating and configuring WebDriver instances.
"""
import os
from config.config_assists import ConfigAssists as ConfigAssists

from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.edge.options import Options as EdgeOptions
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.firefox import GeckoDriverManager
from webdriver_manager.microsoft import EdgeChromiumDriverManager


class WebDriverFactory:
    """Factory class for creating WebDriver instances."""
    
    @staticmethod
    def get_driver(browser_name="chrome", headless=False, use_chrome_profile=False, download_directory=None, lane_id=None, selected_chrome_profile=None, run_id=None, **kwargs):
        """
        Create and return a WebDriver instance.
        
        Args:
            browser_name: Name of the browser (chrome, firefox, edge)
            headless: Run browser in headless mode
            use_chrome_profile: Use existing Chrome profile (only for Chrome)
            download_directory : Custom download directory for the browser
            lane_id: Identifier for the lane (used for download directory)
            selected_chrome_profile: Specific Chrome profile to use (if any)
            run_id: Run that claims the profile (shown in the profile's "currently running")
            **kwargs: Additional arguments for browser options
            
        Returns:
            WebDriver instance
            
        Raises:
            ValueError: If browser_name is not supported

        Example Call:
            driver = WebDriverFactory.get_driver(browser_name="chrome", headless=True, arguments=["--incognito"])
        """
        browser_name = browser_name.lower()
        print("Get Driver called with lane ID: ", lane_id)
        
        if browser_name == "chrome":
            return WebDriverFactory._get_chrome_driver(headless, use_chrome_profile, download_directory, lane_id, selected_chrome_profile, run_id=run_id, **kwargs)
        elif browser_name == "firefox":
            return WebDriverFactory._get_firefox_driver(headless, **kwargs)
        elif browser_name == "edge":
            return WebDriverFactory._get_edge_driver(headless, **kwargs)
        else:
            raise ValueError(f"Unsupported browser: {browser_name}")

    @staticmethod
    def release_driver_from_profile(browser_name="chrome", profile_name=None):
        """
        Release the browser profile after use.

        Args:
            browser_name: Name of the browser (chrome, firefox, edge)
            profile_name: Name of the profile to release

        Example Call:
            WebDriverFactory.release_driver_from_profile(browser_name="chrome", profile_name="Profile 1")
        """
        browser_name = browser_name.lower()

        if browser_name == "chrome" and profile_name:
            ConfigAssists().set_profile_inactive(profile_name, browser_name)
            print(f"Released Chrome profile: {profile_name}")
        else:
            print(f"No action taken for browser: {browser_name} with profile: {profile_name}")

    # Chrome start-up errors that mean the profile folder is held by another Chrome
    _PROFILE_IN_USE_MARKERS = ("user data directory is already in use", "user-data-dir", "chrome instance exited")
    _MAX_PROFILE_TRIES = 3

    @staticmethod
    def _get_chrome_driver(headless=False, use_chrome_profile=False, download_directory=None, lane_id=None, selected_chrome_profile=None, run_id=None, **kwargs):
        """
        Create Chrome WebDriver instance with a claimed profile.

        - A claimed profile is always released if Chrome fails to start.
        - If the profile folder is in use by another Chrome, the next free profile is tried.
        - If no profile can be claimed, warns loudly: a temporary profile means MFA every run.

        Returns:
            (Chrome WebDriver instance, profile_name or None)
        """
        tried: list[str] = []
        for _ in range(WebDriverFactory._MAX_PROFILE_TRIES):
            profile_name = None
            if use_chrome_profile and selected_chrome_profile:
                profile_name = selected_chrome_profile
            elif use_chrome_profile:
                profile_name = ConfigAssists().fetch_first_inactive_profile(
                    browser_name="chrome", run_id=run_id, exclude=tried
                )
                if not profile_name:
                    owner = (os.environ.get("CS2_RTVS_User") or "").strip() or "this tester"
                    print(
                        f"[RTVS][WARN] No Chrome profile available for {owner}; using a temporary profile, "
                        "so MFA will be required and not remembered. "
                        "Set up profiles in Controller -> Chrome Profiles."
                    )
            try:
                driver = WebDriverFactory._start_chrome(
                    headless, profile_name, download_directory, lane_id, **kwargs
                )
                return driver, profile_name
            except Exception as e:
                if profile_name and not selected_chrome_profile:
                    # Never leave a claim behind when Chrome didn't start
                    WebDriverFactory.release_driver_from_profile(browser_name="chrome", profile_name=profile_name)
                in_use = any(m in str(e).lower() for m in WebDriverFactory._PROFILE_IN_USE_MARKERS)
                if profile_name and in_use and not selected_chrome_profile:
                    print(f"[RTVS][WARN] Chrome profile {profile_name} is in use by another Chrome; trying the next one.")
                    tried.append(profile_name)
                    continue
                raise
        raise RuntimeError(
            f"Could not start Chrome: profiles {tried} are all in use by other Chrome windows. "
            "Close leftover test Chrome windows and retry."
        )

    @staticmethod
    def _start_chrome(headless, profile_name, download_directory, lane_id, **kwargs):
        """Build Chrome options for the given profile (None = temporary profile) and start Chrome."""
        options = ChromeOptions()
        print("Chromedriver creation started with lane ID: ", lane_id)

        if headless:
            options.add_argument("--headless")

        # Common Chrome arguments
        # options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")

        # Disable Notification, alerts and "restore previous session" popups that can interfere with tests
        options.add_argument("--disable-notifications")
        # options.add_argument("--disable-popup-blocking")
        # options.add_argument("--disable-session-crashed-bubble")
        options.add_argument("--start-maximized")
        # options.add_argument("--disable-infobars")
        # options.add_argument("--disable-alerts")



        # make the launch light
        # options.add_argument("--no-first-run")
        # options.add_argument("--no-default-browser-check")
        # options.add_argument("--disable-extensions")
        # options.add_argument("--disable-background-networking")
        # options.add_argument("--disable-features=Translate,BackForwardCache")


        # Chrome profile folder (claimed by the caller); None = temporary profile
        if profile_name:
            user_data_dir = os.path.join(os.getenv("LOCALAPPDATA"), "Google", "Chrome", "User Data", profile_name)
            print(f"Using Chrome profile: {profile_name} located at {user_data_dir}")
            options.add_argument(f"--user-data-dir={user_data_dir}")







        # Add custom arguments if provided
        if "arguments" in kwargs:
            for arg in kwargs["arguments"]:
                options.add_argument(arg)

        # Add experimental options if provided
        if "experimental_options" in kwargs:
            for key, value in kwargs["experimental_options"].items():
                options.add_experimental_option(key, value)


        # Default download directory
        if download_directory:
            download_directory = download_directory / (lane_id or "")
            print("DownloadDirectory: ", download_directory)
            print("lane_id: ", lane_id)
            download_directory.mkdir(parents=True, exist_ok=True)
            prefs = {
                "download.default_directory": str(download_directory),
                "download.prompt_for_download": False,
                "download.directory_upgrade": True,
                "safebrowsing.enabled": True
            }
            options.add_experimental_option("prefs", prefs)


        service = ChromeService(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        try:
            driver.maximize_window()
        except Exception as e:
            print(f"[RTVS][WARN] Could not maximize Chrome window: {e}")

        return driver

    @staticmethod
    def _get_firefox_driver(headless=False, use_firefox_profile=False, **kwargs):
        """
        Create Firefox WebDriver instance.
        
        Args:
            headless: Run browser in headless mode
            **kwargs: Additional Firefox options
            
        Returns:
            Firefox WebDriver instance
        """
        options = FirefoxOptions()
        
        if headless:
            options.add_argument("--headless")

        profile_name = None
        if use_firefox_profile:
            print("Firefox profile usage is not implemented in this example.")
            # Implement Firefox profile handling if needed
            profile_name = "TestFirefoxProfile"

        
        # Add custom arguments if provided
        if "arguments" in kwargs:
            for arg in kwargs["arguments"]:
                options.add_argument(arg)
        
        service = FirefoxService(GeckoDriverManager().install())
        driver = webdriver.Firefox(service=service, options=options)
        driver.maximize_window()
        
        return driver, profile_name or None
    
    @staticmethod
    def _get_edge_driver(headless=False, **kwargs):
        """
        Create Edge WebDriver instance.
        
        Args:
            headless: Run browser in headless mode
            **kwargs: Additional Edge options
            
        Returns:
            Edge WebDriver instance
        """
        options = EdgeOptions()
        
        if headless:
            options.add_argument("--headless")
        
        # Common Edge arguments
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        
        # Add custom arguments if provided
        if "arguments" in kwargs:
            for arg in kwargs["arguments"]:
                options.add_argument(arg)
        
        service = EdgeService(EdgeChromiumDriverManager().install())
        driver = webdriver.Edge(service=service, options=options)
        driver.maximize_window()
        
        return driver
