/* ============================================================
   profile.js
   Achievement, activity, the run stats popup and confetti.
   ============================================================ */

RTVS.passRate = function () {
    var t = REPORT.totals;
    return t.total ? Math.round((t.pass / t.total) * 100) : 0;
};

RTVS.loadProfile = function () {
    var t = REPORT.totals;
    var rate = RTVS.passRate();
    var grade, title, note;

    if (!t.total) {
        grade = "-"; title = "Warming up"; note = "No cases were logged in this run.";
    } else if (rate >= 95) {
        grade = "A+"; title = "Automation Overlord"; note = "Almost everything passed. Ship it.";
    } else if (rate >= 80) {
        grade = "A"; title = "RTVS Power User"; note = "A strong run with a few things to look at.";
    } else if (rate >= 50) {
        grade = "B"; title = "Rising Tester"; note = "Some failures worth a closer look.";
    } else {
        grade = "C"; title = "Bug Hunter"; note = "Lots of failures found. That is what the suite is for.";
    }

    var box = document.getElementById("achievementBox");
    box.innerHTML = "";
    var badge = document.createElement("div");
    badge.className = "badge";
    badge.textContent = grade;
    var text = document.createElement("div");
    var titleEl = document.createElement("div");
    titleEl.className = "achievement-title";
    titleEl.textContent = title;
    var noteEl = document.createElement("div");
    noteEl.className = "muted";
    noteEl.textContent = note;
    text.appendChild(titleEl);
    text.appendChild(noteEl);
    box.appendChild(badge);
    box.appendChild(text);

    var tests = REPORT.tests || [];
    var longest = null;
    tests.forEach(function (x) {
        if (x.duration_s !== null && x.duration_s !== undefined && (!longest || x.duration_s > longest.duration_s)) longest = x;
    });
    var activity = "This run logged " + t.total + " case(s) across " + REPORT.testTotals.total +
        " test function(s) in " + REPORT.lanes.length + " lane(s).";
    if (longest) activity += " Longest test: " + longest.label + " (" + RTVS.formatDuration(longest.duration_s) + ").";
    document.getElementById("activityBox").textContent = activity;
};

RTVS.showStats = function () {
    var t = REPORT.totals;
    var rate = RTVS.passRate();
    var messages = rate >= 80
        ? ["Great consistency.", "You are getting sharper.", "The release team salutes you."]
        : ["Every failure found here is one the customer never sees.", "Coffee first, then the failed cases."];
    if (t.total > 500) messages = ["Do you even sleep, or just run RTVS?", "HR is concerned. So are we."];

    document.getElementById("popupTitle").textContent = t.total + " case(s), " + rate + "% passed";
    document.getElementById("popupMessage").textContent = messages[Math.floor(Math.random() * messages.length)];
    document.getElementById("statPopup").hidden = false;
    RTVS.launchConfetti();
};

RTVS.hideStats = function () {
    document.getElementById("statPopup").hidden = true;
};

RTVS.launchConfetti = function () {
    var canvas = document.getElementById("confettiCanvas");
    var ctx = canvas.getContext("2d");
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
    var colors = [RTVS.cssVar("--ok-dot"), RTVS.cssVar("--bad-dot"), RTVS.cssVar("--info-dot"),
        RTVS.cssVar("--warn-dot"), RTVS.cssVar("--accent")];
    var pieces = [];
    for (var i = 0; i < 160; i++) {
        pieces.push({
            x: Math.random() * canvas.width,
            y: Math.random() * -canvas.height,
            w: Math.random() * 6 + 4,
            h: Math.random() * 10 + 6,
            speed: Math.random() * 3 + 2.5,
            drift: Math.random() * 2 - 1,
            spin: Math.random() * 0.2 - 0.1,
            angle: Math.random() * Math.PI,
            color: colors[Math.floor(Math.random() * colors.length)]
        });
    }
    var frame = 0;
    function draw() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        pieces.forEach(function (p) {
            p.y += p.speed;
            p.x += p.drift + Math.sin(frame / 20 + p.angle);
            p.angle += p.spin;
            ctx.save();
            ctx.translate(p.x, p.y);
            ctx.rotate(p.angle);
            ctx.fillStyle = p.color;
            ctx.fillRect(-p.w / 2, -p.h / 2, p.w, p.h);
            ctx.restore();
        });
        if (++frame < 200) requestAnimationFrame(draw);
        else ctx.clearRect(0, 0, canvas.width, canvas.height);
    }
    draw();
};

RTVS.initProfile = function () {
    RTVS.loadProfile();
    document.getElementById("showStats").addEventListener("click", RTVS.showStats);
    document.getElementById("closeStats").addEventListener("click", RTVS.hideStats);
    document.getElementById("statPopup").addEventListener("click", function (e) {
        if (e.target === e.currentTarget) RTVS.hideStats();
    });
    document.addEventListener("keydown", function (e) {
        if (e.key === "Escape") RTVS.hideStats();
    });
};
