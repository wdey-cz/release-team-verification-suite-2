/* ============================================================
   graphs.js
   Overview donut and the Graphs page charts, built from
   window.REPORT with Chart.js (js/vendor/chart.umd.min.js).
   Every chart is skipped safely if Chart.js did not load.
   ============================================================ */

RTVS.charts = {};
RTVS.graphsRendered = false;
RTVS.donutRendered = false;

RTVS.hasCharts = function () {
    return typeof Chart !== "undefined";
};

RTVS.chartColors = function () {
    return {
        ok: RTVS.cssVar("--ok-dot"),
        bad: RTVS.cssVar("--bad-dot"),
        warn: RTVS.cssVar("--warn-dot"),
        info: RTVS.cssVar("--info-dot"),
        accent: RTVS.cssVar("--accent"),
        text: RTVS.cssVar("--text"),
        muted: RTVS.cssVar("--muted"),
        grid: RTVS.cssVar("--divider"),
        surface: RTVS.cssVar("--surface")
    };
};

RTVS.showChartMessage = function (canvasId, message) {
    var canvas = document.getElementById(canvasId);
    if (!canvas) return;
    var box = canvas.parentElement;
    var note = box.querySelector(".chart-fallback");
    if (!note) {
        note = document.createElement("div");
        note.className = "chart-fallback";
        box.appendChild(note);
    }
    note.textContent = message;
    canvas.hidden = true;
};

RTVS.makeChart = function (canvasId, config) {
    if (RTVS.charts[canvasId]) RTVS.charts[canvasId].destroy();
    var canvas = document.getElementById(canvasId);
    if (!canvas) return;
    RTVS.charts[canvasId] = new Chart(canvas, config);
};

RTVS.applyChartDefaults = function (c) {
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    Chart.defaults.font.size = 12.5;
    Chart.defaults.color = c.muted;
    Chart.defaults.borderColor = c.grid;
    Chart.defaults.plugins.legend.labels.usePointStyle = true;
    Chart.defaults.plugins.tooltip.padding = 10;
    Chart.defaults.plugins.tooltip.cornerRadius = 8;
};

RTVS.renderDonut = function () {
    if (!RTVS.hasCharts()) {
        RTVS.showChartMessage("chartDonut", "Charts could not be loaded.");
        return;
    }
    var c = RTVS.chartColors();
    RTVS.applyChartDefaults(c);
    var t = REPORT.totals;
    var empty = !t.total;
    RTVS.makeChart("chartDonut", {
        type: "doughnut",
        data: {
            labels: ["Passed", "Failed", "Other"],
            datasets: [{
                data: empty ? [1] : [t.pass, t.fail, t.other],
                backgroundColor: empty ? [c.grid] : [c.ok, c.bad, c.warn],
                borderColor: c.surface,
                borderWidth: 3,
                hoverOffset: 8
            }]
        },
        options: {
            maintainAspectRatio: false,
            cutout: "72%",
            animation: { animateRotate: true, duration: 1100 },
            plugins: {
                legend: { display: false },
                tooltip: { enabled: !empty }
            }
        }
    });
    RTVS.donutRendered = true;
};

RTVS.renderGraphs = function () {
    var ids = ["chartSummary", "chartTests", "chartDuration", "chartTrend"];
    if (!RTVS.hasCharts()) {
        ids.forEach(function (id) { RTVS.showChartMessage(id, "Charts could not be loaded."); });
        return;
    }
    var c = RTVS.chartColors();
    RTVS.applyChartDefaults(c);
    var t = REPORT.totals;
    var tests = REPORT.tests || [];

    RTVS.makeChart("chartSummary", {
        type: "bar",
        data: {
            labels: ["Passed", "Failed", "Other"],
            datasets: [{
                data: [t.pass, t.fail, t.other],
                backgroundColor: [c.ok, c.bad, c.warn],
                borderRadius: 8,
                maxBarThickness: 70
            }]
        },
        options: {
            maintainAspectRatio: false,
            animation: { duration: 900, easing: "easeOutQuart" },
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { grid: { display: false } } }
        }
    });

    if (!tests.length) {
        RTVS.showChartMessage("chartTests", "No tests were logged in this run.");
    } else {
        document.getElementById("chartTestsBox").style.height = Math.max(320, tests.length * 34 + 70) + "px";
        RTVS.makeChart("chartTests", {
            type: "bar",
            data: {
                labels: tests.map(function (x) { return x.label; }),
                datasets: [
                    { label: "Passed", data: tests.map(function (x) { return x.pass; }), backgroundColor: c.ok, borderRadius: 4 },
                    { label: "Failed", data: tests.map(function (x) { return x.fail; }), backgroundColor: c.bad, borderRadius: 4 },
                    { label: "Other", data: tests.map(function (x) { return x.other; }), backgroundColor: c.warn, borderRadius: 4 }
                ]
            },
            options: {
                indexAxis: "y",
                maintainAspectRatio: false,
                animation: { duration: 900, easing: "easeOutQuart" },
                scales: {
                    x: { stacked: true, beginAtZero: true, ticks: { precision: 0 } },
                    y: { stacked: true, grid: { display: false }, ticks: { color: c.text } }
                },
                onClick: function (evt, elements) {
                    if (elements.length) RTVS.openTarget(tests[elements[0].index].uid);
                }
            }
        });
    }

    var timed = tests.filter(function (x) { return x.duration_s !== null && x.duration_s !== undefined; });
    if (!timed.length) {
        RTVS.showChartMessage("chartDuration", "No test durations were recorded.");
    } else {
        document.getElementById("chartDurationBox").style.height = Math.max(320, timed.length * 30 + 60) + "px";
        RTVS.makeChart("chartDuration", {
            type: "bar",
            data: {
                labels: timed.map(function (x) { return x.label; }),
                datasets: [{
                    label: "Duration",
                    data: timed.map(function (x) { return x.duration_s; }),
                    backgroundColor: timed.map(function (x) { return x.fail ? c.bad : c.accent; }),
                    borderRadius: 6
                }]
            },
            options: {
                indexAxis: "y",
                maintainAspectRatio: false,
                animation: { duration: 900, easing: "easeOutQuart" },
                plugins: {
                    legend: { display: false },
                    tooltip: { callbacks: { label: function (ctx) { return " " + RTVS.formatDuration(ctx.parsed.x); } } }
                },
                scales: {
                    x: { beginAtZero: true, ticks: { callback: function (v) { return RTVS.formatDuration(v); } } },
                    y: { grid: { display: false }, ticks: { color: c.text } }
                },
                onClick: function (evt, elements) {
                    if (elements.length) RTVS.openTarget(timed[elements[0].index].uid);
                }
            }
        });
    }

    var trend = REPORT.trend || [];
    if (!trend.length) {
        RTVS.showChartMessage("chartTrend", "No earlier runs of this package were found.");
    } else {
        RTVS.makeChart("chartTrend", {
            type: "line",
            data: {
                labels: trend.map(function (x) { return x.current ? x.label + " (this run)" : x.label; }),
                datasets: [
                    { label: "Passed", data: trend.map(function (x) { return x.pass; }), borderColor: c.ok, backgroundColor: c.ok, tension: 0.35 },
                    { label: "Failed", data: trend.map(function (x) { return x.fail; }), borderColor: c.bad, backgroundColor: c.bad, tension: 0.35 },
                    { label: "Other", data: trend.map(function (x) { return x.other; }), borderColor: c.warn, backgroundColor: c.warn, tension: 0.35 }
                ]
            },
            options: {
                maintainAspectRatio: false,
                animation: { duration: 1100, easing: "easeOutQuart" },
                elements: {
                    point: {
                        radius: function (ctx) { return trend[ctx.dataIndex] && trend[ctx.dataIndex].current ? 6 : 3; },
                        hoverRadius: 7
                    }
                },
                interaction: { mode: "index", intersect: false },
                plugins: {
                    tooltip: { callbacks: { footer: function (items) { return items.length ? trend[items[0].dataIndex].run_id : ""; } } }
                },
                scales: { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { grid: { display: false } } }
            }
        });
    }

    RTVS.graphsRendered = true;
};

RTVS.initGraphs = function () {
    window.addEventListener("rtvs-page", function (e) {
        if (e.detail === "overview" && !RTVS.donutRendered) RTVS.renderDonut();
        if (e.detail === "graphs" && !RTVS.graphsRendered) RTVS.renderGraphs();
    });
    window.addEventListener("rtvs-theme", function () {
        if (!RTVS.hasCharts()) return;
        if (RTVS.donutRendered) RTVS.renderDonut();
        if (RTVS.graphsRendered) {
            if (RTVS.currentPage === "graphs") RTVS.renderGraphs();
            else RTVS.graphsRendered = false;
        }
    });
};
