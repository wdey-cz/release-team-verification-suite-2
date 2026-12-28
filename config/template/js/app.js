/* ============================================================
   app.js
   Starts every module, then opens the page named in the URL hash.
   Loaded last.
   ============================================================ */

(function () {
    RTVS.initNavigation();
    RTVS.initGraphs();
    RTVS.initSections();
    RTVS.initProfile();
    RTVS.initSnake();

    RTVS.showPage(location.hash.replace("#", "") || "overview");
})();
