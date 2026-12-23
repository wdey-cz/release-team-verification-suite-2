/* ============================================================
   navigation.js
   Page switching (hash based), sidebar collapse and theme toggle.
   Fires "rtvs-page" and "rtvs-theme" events for other modules.
   ============================================================ */

RTVS.PAGES = ["overview", "graphs", "sections", "profile", "snake"];
RTVS.currentPage = null;

RTVS.showPage = function (name, keepScroll) {
    if (RTVS.PAGES.indexOf(name) === -1) name = "overview";

    RTVS.$$(".page").forEach(function (page) {
        page.hidden = page.dataset.pageName !== name;
    });
    RTVS.$$(".nav-item").forEach(function (item) {
        item.classList.toggle("active", item.dataset.page === name);
    });

    if (location.hash !== "#" + name) {
        history.replaceState(null, "", "#" + name);
    }
    if (!keepScroll) window.scrollTo(0, 0);

    var page = document.getElementById("page-" + name);
    RTVS.countUp(page);
    RTVS.$$(".stack-bar", page).forEach(function (bar) {
        requestAnimationFrame(function () { bar.classList.add("grown"); });
    });

    RTVS.currentPage = name;
    window.dispatchEvent(new CustomEvent("rtvs-page", { detail: name }));
};

RTVS.setTheme = function (theme) {
    document.documentElement.setAttribute("data-theme", theme);
    RTVS.storageSet("rtvsReportTheme", theme);
    var label = RTVS.$(".theme-label");
    if (label) label.textContent = theme === "dark" ? "Light mode" : "Dark mode";
    window.dispatchEvent(new CustomEvent("rtvs-theme", { detail: theme }));
};

RTVS.initNavigation = function () {
    document.addEventListener("click", function (e) {
        var link = e.target.closest("[data-page]");
        if (link) {
            e.preventDefault();
            RTVS.showPage(link.dataset.page);
            return;
        }
        var copy = e.target.closest("[data-copy]");
        if (copy) {
            RTVS.copyText(copy.dataset.copy);
            return;
        }
        var exportBtn = e.target.closest("[data-export]");
        if (exportBtn) {
            RTVS.exportChart(exportBtn.dataset.export);
            return;
        }
        var filterCard = e.target.closest("[data-goto-filter]");
        if (filterCard) {
            RTVS.showPage("sections");
            RTVS.setFilter(filterCard.dataset.gotoFilter);
            return;
        }
        var target = e.target.closest("[data-goto]");
        if (target) {
            RTVS.openTarget(target.dataset.goto);
        }
    });

    document.addEventListener("keydown", function (e) {
        if (e.key !== "Enter") return;
        var target = e.target.closest && e.target.closest(".fail-item[data-goto]");
        if (target) RTVS.openTarget(target.dataset.goto);
    });

    window.addEventListener("hashchange", function () {
        var name = location.hash.replace("#", "");
        if (name !== RTVS.currentPage) RTVS.showPage(name);
    });

    var app = RTVS.$(".app");
    if (RTVS.storageGet("rtvsReportSidebar") === "collapsed") app.classList.add("collapsed");
    document.getElementById("sidebarToggle").addEventListener("click", function () {
        app.classList.toggle("collapsed");
        RTVS.storageSet("rtvsReportSidebar", app.classList.contains("collapsed") ? "collapsed" : "open");
    });

    document.getElementById("themeToggle").addEventListener("click", function () {
        var current = document.documentElement.getAttribute("data-theme");
        RTVS.setTheme(current === "dark" ? "light" : "dark");
    });
    var label = RTVS.$(".theme-label");
    if (label) {
        label.textContent = document.documentElement.getAttribute("data-theme") === "dark" ? "Light mode" : "Dark mode";
    }
};
