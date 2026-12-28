/* ============================================================
   sections.js
   Test/case accordions, result filter, search, previous/next
   case navigation and jumping to a lane, test or case by id.
   ============================================================ */

RTVS.sectionState = { filter: "all", query: "" };

RTVS.setExpanded = function (head, expanded) {
    if (!head) return;
    head.setAttribute("aria-expanded", expanded ? "true" : "false");
    var body = head.nextElementSibling;
    if (body) body.hidden = !expanded;
};

RTVS.applySectionFilter = function () {
    var state = RTVS.sectionState;
    var query = state.query;
    var narrowing = state.filter !== "all" || query !== "";
    var anyVisible = false;

    RTVS.$$(".lane").forEach(function (lane) {
        var laneVisible = false;

        RTVS.$$(".test", lane).forEach(function (test) {
            var testName = (RTVS.$(".test-name", test).textContent || "").toLowerCase();
            var nameMatch = query !== "" && testName.indexOf(query) !== -1;
            var cases = RTVS.$$(".case", test);
            var visibleCases = 0;

            cases.forEach(function (c) {
                var outcomeOk = state.filter === "all" || c.dataset.outcome === state.filter;
                var textOk = query === "" || nameMatch || (c.dataset.search || "").indexOf(query) !== -1;
                c.hidden = !(outcomeOk && textOk);
                if (!c.hidden) visibleCases++;
            });

            var testOutcomeMatch = state.filter === "all" ? !cases.length : test.dataset.outcome === state.filter;
            var testVisible = visibleCases > 0 || (testOutcomeMatch && (query === "" || nameMatch));
            test.hidden = !testVisible;
            if (testVisible) laneVisible = true;
            if (narrowing && testVisible) RTVS.setExpanded(RTVS.$(".test-head", test), true);
        });

        var hasTests = RTVS.$$(".test", lane).length > 0;
        lane.hidden = narrowing ? !laneVisible : false;
        if (!lane.hidden && (laneVisible || !hasTests)) anyVisible = true;
    });

    document.getElementById("noMatches").hidden = anyVisible || !narrowing;
};

RTVS.setFilter = function (filter) {
    RTVS.sectionState.filter = filter;
    RTVS.$$(".seg").forEach(function (b) { b.classList.toggle("active", b.dataset.filter === filter); });
    RTVS.applySectionFilter();
};

RTVS.resetFilters = function () {
    RTVS.sectionState.query = "";
    document.getElementById("caseSearch").value = "";
    RTVS.setFilter("all");
};

RTVS.flash = function (el) {
    el.classList.remove("flash");
    void el.offsetWidth;
    el.classList.add("flash");
};

/* Opens Sections at a lane, test or case uid (e.g. "l1", "l1-t2", "l1-t2-c3"). */
RTVS.openTarget = function (uid) {
    var el = document.getElementById(uid);
    if (!el) return;
    if (RTVS.currentPage !== "sections") RTVS.showPage("sections", true);
    var hiddenByFilter = [el, el.closest(".test"), el.closest(".lane")].some(function (x) { return x && x.hidden; });
    if (hiddenByFilter) RTVS.resetFilters();

    var test = el.classList.contains("test") ? el : el.closest(".test");
    if (test) RTVS.setExpanded(RTVS.$(".test-head", test), true);
    if (el.classList.contains("case")) RTVS.setExpanded(RTVS.$(".case-head", el), true);

    requestAnimationFrame(function () {
        el.scrollIntoView({ behavior: "smooth", block: el.classList.contains("lane") ? "start" : "center" });
        RTVS.flash(el);
    });
};

RTVS.stepCase = function (fromCase, step) {
    var visible = RTVS.$$(".case").filter(function (c) {
        return !c.hidden && !c.closest(".test").hidden && !c.closest(".lane").hidden;
    });
    var index = visible.indexOf(fromCase);
    var next = visible[index + step];
    if (!next) {
        RTVS.toast(step > 0 ? "This is the last case" : "This is the first case");
        return;
    }
    RTVS.setExpanded(RTVS.$(".case-head", fromCase), false);
    RTVS.openTarget(next.id);
};

RTVS.initSections = function () {
    var page = document.getElementById("page-sections");

    page.addEventListener("click", function (e) {
        var head = e.target.closest(".test-head, .case-head");
        if (head) {
            RTVS.setExpanded(head, head.getAttribute("aria-expanded") !== "true");
            return;
        }
        var stepBtn = e.target.closest("[data-step]");
        if (stepBtn) {
            RTVS.stepCase(stepBtn.closest(".case"), parseInt(stepBtn.dataset.step, 10));
            return;
        }
        var seg = e.target.closest(".seg");
        if (seg) RTVS.setFilter(seg.dataset.filter);
    });

    var search = document.getElementById("caseSearch");
    var timer = null;
    search.addEventListener("input", function () {
        clearTimeout(timer);
        timer = setTimeout(function () {
            RTVS.sectionState.query = search.value.trim().toLowerCase();
            RTVS.applySectionFilter();
        }, 150);
    });

    document.getElementById("expandAll").addEventListener("click", function () {
        RTVS.$$(".test:not([hidden]) > .test-head", page).forEach(function (h) { RTVS.setExpanded(h, true); });
    });
    document.getElementById("collapseAll").addEventListener("click", function () {
        RTVS.$$(".test-head, .case-head", page).forEach(function (h) { RTVS.setExpanded(h, false); });
    });
};
