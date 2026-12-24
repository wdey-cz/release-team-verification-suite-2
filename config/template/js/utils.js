/* ============================================================
   utils.js
   Small shared helpers on window.RTVS. Loaded first.
   ============================================================ */

var RTVS = window.RTVS = window.RTVS || {};

RTVS.$ = function (selector, root) {
    return (root || document).querySelector(selector);
};

RTVS.$$ = function (selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
};

RTVS.cssVar = function (name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
};

RTVS.storageGet = function (key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
};

RTVS.storageSet = function (key, value) {
    try { localStorage.setItem(key, value); } catch (e) { /* storage can be blocked for file:// pages */ }
};

RTVS.toast = function (message) {
    var toast = document.getElementById("toast");
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(RTVS._toastTimer);
    RTVS._toastTimer = setTimeout(function () { toast.classList.remove("show"); }, 1800);
};

/* Animates every [data-count] inside root from 0 to its value, once per element. */
RTVS.countUp = function (root) {
    RTVS.$$("[data-count]", root).forEach(function (el) {
        if (el.dataset.counted) return;
        el.dataset.counted = "1";
        var target = parseInt(el.dataset.count, 10) || 0;
        var duration = 900;
        var start = null;
        function step(ts) {
            if (start === null) start = ts;
            var progress = Math.min((ts - start) / duration, 1);
            var eased = 1 - Math.pow(1 - progress, 3);
            el.textContent = Math.round(target * eased).toLocaleString();
            if (progress < 1) requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
    });
};

RTVS.copyText = function (text) {
    function fallback() {
        var area = document.createElement("textarea");
        area.value = text;
        document.body.appendChild(area);
        area.select();
        try { document.execCommand("copy"); RTVS.toast("Copied"); } catch (e) { RTVS.toast("Copy failed"); }
        document.body.removeChild(area);
    }
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(function () { RTVS.toast("Copied"); }, fallback);
    } else {
        fallback();
    }
};

RTVS.formatDuration = function (seconds) {
    if (seconds === null || seconds === undefined) return "N/A";
    var h = Math.floor(seconds / 3600);
    var m = Math.floor((seconds % 3600) / 60);
    var s = Math.round(seconds % 60);
    if (h) return h + "h " + m + "m " + s + "s";
    if (m) return m + "m " + s + "s";
    return s + "s";
};

/* Saves a chart canvas as PNG on the current theme's surface colour. */
RTVS.exportChart = function (canvasId) {
    var source = document.getElementById(canvasId);
    if (!source || !source.width) {
        RTVS.toast("Chart is not available");
        return;
    }
    var out = document.createElement("canvas");
    out.width = source.width;
    out.height = source.height;
    var ctx = out.getContext("2d");
    ctx.fillStyle = RTVS.cssVar("--surface") || "#ffffff";
    ctx.fillRect(0, 0, out.width, out.height);
    ctx.drawImage(source, 0, 0);
    var link = document.createElement("a");
    link.download = (window.REPORT && REPORT.runId ? REPORT.runId + "_" : "") + canvasId + ".png";
    link.href = out.toDataURL("image/png");
    link.click();
};
