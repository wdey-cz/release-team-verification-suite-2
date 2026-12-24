/* ============================================================
   snake.js
   Canvas snake game using the report theme colours. Arrow keys
   or WASD. Leaving the Snake page ends the current game.
   ============================================================ */

RTVS.snake = {
    BOX: 20,
    TICK_MS: 120,
    running: false,
    loop: null,
    clock: null
};

RTVS.snakeColors = function () {
    return {
        bg: RTVS.cssVar("--surface-alt"),
        grid: RTVS.cssVar("--divider"),
        head: RTVS.cssVar("--accent"),
        body: RTVS.cssVar("--ok-dot"),
        food: RTVS.cssVar("--bad-dot"),
        text: RTVS.cssVar("--text-strong"),
        overlay: RTVS.cssVar("--surface")
    };
};

RTVS.snakeDrawBoard = function () {
    var s = RTVS.snake;
    var canvas = document.getElementById("snakeCanvas");
    var ctx = canvas.getContext("2d");
    var c = RTVS.snakeColors();

    ctx.fillStyle = c.bg;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = c.grid;
    ctx.lineWidth = 1;
    for (var x = 0; x <= canvas.width; x += s.BOX) {
        ctx.beginPath(); ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, canvas.height); ctx.stroke();
    }
    for (var y = 0; y <= canvas.height; y += s.BOX) {
        ctx.beginPath(); ctx.moveTo(0, y + 0.5); ctx.lineTo(canvas.width, y + 0.5); ctx.stroke();
    }
    return { canvas: canvas, ctx: ctx, colors: c };
};

RTVS.snakeMessage = function (title, subtitle) {
    var board = RTVS.snakeDrawBoard();
    var ctx = board.ctx, canvas = board.canvas, c = board.colors;
    if (RTVS.snake.body) RTVS.snakeDrawPieces(ctx, c);
    ctx.globalAlpha = 0.85;
    ctx.fillStyle = c.overlay;
    ctx.fillRect(0, canvas.height / 2 - 70, canvas.width, 140);
    ctx.globalAlpha = 1;
    ctx.fillStyle = c.text;
    ctx.textAlign = "center";
    ctx.font = "700 34px Inter, Segoe UI, sans-serif";
    ctx.fillText(title, canvas.width / 2, canvas.height / 2 - 6);
    ctx.font = "16px Inter, Segoe UI, sans-serif";
    ctx.fillText(subtitle, canvas.width / 2, canvas.height / 2 + 30);
};

RTVS.snakeDrawPieces = function (ctx, c) {
    var s = RTVS.snake;
    var r = 5;
    ctx.fillStyle = c.food;
    ctx.beginPath();
    ctx.arc(s.food.x + s.BOX / 2, s.food.y + s.BOX / 2, s.BOX / 2 - 2, 0, Math.PI * 2);
    ctx.fill();
    s.body.forEach(function (part, i) {
        ctx.fillStyle = i === 0 ? c.head : c.body;
        var x = part.x + 1, y = part.y + 1, w = s.BOX - 2;
        ctx.beginPath();
        ctx.moveTo(x + r, y);
        ctx.arcTo(x + w, y, x + w, y + w, r);
        ctx.arcTo(x + w, y + w, x, y + w, r);
        ctx.arcTo(x, y + w, x, y, r);
        ctx.arcTo(x, y, x + w, y, r);
        ctx.fill();
    });
};

RTVS.snakeRandomFood = function () {
    var s = RTVS.snake;
    var canvas = document.getElementById("snakeCanvas");
    var food;
    do {
        food = {
            x: Math.floor(Math.random() * (canvas.width / s.BOX)) * s.BOX,
            y: Math.floor(Math.random() * (canvas.height / s.BOX)) * s.BOX
        };
    } while (s.body && s.body.some(function (p) { return p.x === food.x && p.y === food.y; }));
    return food;
};

RTVS.snakeStart = function () {
    var s = RTVS.snake;
    var canvas = document.getElementById("snakeCanvas");
    RTVS.snakeStop();
    var cx = Math.floor(canvas.width / s.BOX / 2) * s.BOX;
    var cy = Math.floor(canvas.height / s.BOX / 2) * s.BOX;
    s.body = [{ x: cx, y: cy }, { x: cx - s.BOX, y: cy }, { x: cx - 2 * s.BOX, y: cy }];
    s.direction = "RIGHT";
    s.nextDirection = "RIGHT";
    s.food = RTVS.snakeRandomFood();
    s.score = 0;
    s.seconds = 0;
    s.running = true;
    document.getElementById("score").textContent = "0";
    document.getElementById("time").textContent = "0";
    document.getElementById("snakeStart").textContent = "Restart";

    s.clock = setInterval(function () {
        s.seconds++;
        document.getElementById("time").textContent = s.seconds;
    }, 1000);
    s.loop = setInterval(RTVS.snakeTick, s.TICK_MS);
    RTVS.snakeTick();
};

RTVS.snakeStop = function () {
    var s = RTVS.snake;
    clearInterval(s.loop);
    clearInterval(s.clock);
    s.running = false;
    document.getElementById("snakeStart").textContent = "Start";
};

RTVS.snakeTick = function () {
    var s = RTVS.snake;
    var canvas = document.getElementById("snakeCanvas");
    s.direction = s.nextDirection;
    var head = { x: s.body[0].x, y: s.body[0].y };
    if (s.direction === "UP") head.y -= s.BOX;
    if (s.direction === "DOWN") head.y += s.BOX;
    if (s.direction === "LEFT") head.x -= s.BOX;
    if (s.direction === "RIGHT") head.x += s.BOX;

    var hitWall = head.x < 0 || head.y < 0 || head.x >= canvas.width || head.y >= canvas.height;
    var ate = head.x === s.food.x && head.y === s.food.y;
    var bodyToCheck = ate ? s.body : s.body.slice(0, -1);
    var hitSelf = bodyToCheck.some(function (p) { return p.x === head.x && p.y === head.y; });
    if (hitWall || hitSelf) {
        RTVS.snakeGameOver();
        return;
    }

    s.body.unshift(head);
    if (ate) {
        s.score++;
        document.getElementById("score").textContent = s.score;
        s.food = RTVS.snakeRandomFood();
    } else {
        s.body.pop();
    }

    var board = RTVS.snakeDrawBoard();
    RTVS.snakeDrawPieces(board.ctx, board.colors);
};

RTVS.snakeGameOver = function () {
    var s = RTVS.snake;
    RTVS.snakeStop();
    var best = parseInt(RTVS.storageGet("rtvsSnakeBest") || "0", 10);
    if (s.score > best) {
        best = s.score;
        RTVS.storageSet("rtvsSnakeBest", String(best));
    }
    document.getElementById("best").textContent = best;
    RTVS.snakeMessage("Game over", "Score " + s.score + ". Press Start to play again.");
};

RTVS.initSnake = function () {
    document.getElementById("best").textContent = RTVS.storageGet("rtvsSnakeBest") || "0";
    document.getElementById("snakeStart").addEventListener("click", function () {
        this.blur();
        RTVS.snakeStart();
    });

    var keys = {
        ArrowUp: "UP", ArrowDown: "DOWN", ArrowLeft: "LEFT", ArrowRight: "RIGHT",
        w: "UP", s: "DOWN", a: "LEFT", d: "RIGHT"
    };
    var opposite = { UP: "DOWN", DOWN: "UP", LEFT: "RIGHT", RIGHT: "LEFT" };
    document.addEventListener("keydown", function (e) {
        if (RTVS.currentPage !== "snake") return;
        if (e.target && (e.target.tagName === "INPUT" || e.target.tagName === "TEXTAREA")) return;
        var dir = keys[e.key] || keys[(e.key || "").toLowerCase()];
        if (!dir) return;
        e.preventDefault();
        if (!RTVS.snake.running) return;
        if (dir !== opposite[RTVS.snake.direction]) RTVS.snake.nextDirection = dir;
    });

    window.addEventListener("rtvs-page", function (e) {
        if (e.detail === "snake") {
            if (!RTVS.snake.running) RTVS.snakeMessage("Snake", "Press Start, then use the arrow keys or WASD.");
        } else if (RTVS.snake.running) {
            RTVS.snakeStop();
        }
    });
    window.addEventListener("rtvs-theme", function () {
        if (RTVS.currentPage === "snake" && !RTVS.snake.running) {
            RTVS.snakeMessage("Snake", "Press Start, then use the arrow keys or WASD.");
        }
    });
};
