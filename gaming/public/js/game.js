(() => {
  const canvas = document.getElementById("arena-canvas");
  const ctx = canvas.getContext("2d");

  // UI elements
  const lobbyOverlay = document.getElementById("lobby-overlay");
  const hud = document.getElementById("hud");
  const nameInput = document.getElementById("player-name");
  const roomInput = document.getElementById("room-code");
  const withBotsInput = document.getElementById("with-bots");
  const btnJoin = document.getElementById("btn-join");
  const btnCreate = document.getElementById("btn-create");
  const btnRefreshRooms = document.getElementById("btn-refresh-rooms");
  const roomListEl = document.getElementById("room-list");
  const lobbyErrorEl = document.getElementById("lobby-error");

  const hudRoom = document.getElementById("hud-room");
  const hudPing = document.getElementById("hud-ping");
  const hudTimer = document.getElementById("hud-timer");
  const hudGoal = document.getElementById("hud-goal");
  const scoreboardEl = document.getElementById("scoreboard");
  const killFeedEl = document.getElementById("kill-feed");
  const chatLogEl = document.getElementById("chat-log");
  const chatForm = document.getElementById("chat-form");
  const chatInput = document.getElementById("chat-input");
  const hpText = document.getElementById("hp-text");
  const hpFill = document.getElementById("hp-fill");
  const shieldText = document.getElementById("shield-text");
  const shieldFill = document.getElementById("shield-fill");
  const dashBadge = document.getElementById("dash-badge");
  const buffPills = document.getElementById("buff-pills");
  const centerBanner = document.getElementById("center-banner");

  const btnCopyRoom = document.getElementById("btn-copy-room");
  const btnAddBot = document.getElementById("btn-add-bot");
  const btnRemBot = document.getElementById("btn-rem-bot");
  const btnReset = document.getElementById("btn-reset");
  const btnMute = document.getElementById("btn-mute");
  const btnLeave = document.getElementById("btn-leave");

  // Saved callsign & URL ?room= support
  nameInput.value = localStorage.getItem("neon_arena_name") || `Pilot${Math.floor(10 + Math.random() * 89)}`;
  const urlParams = new URLSearchParams(window.location.search);
  if (urlParams.get("room")) {
    roomInput.value = urlParams.get("room").toUpperCase();
  }

  let ws = null;
  let myId = null;
  let inRoom = false;
  let arena = { width: 1600, height: 1000, obstacles: [] };
  let serverState = null;
  let interpPlayers = new Map();
  let particles = [];
  let floatingTexts = [];
  let screenShake = 0;
  let camera = { x: 800, y: 500 };

  const keys = { up: false, down: false, left: false, right: false, shoot: false };
  let mouse = { x: window.innerWidth / 2, y: window.innerHeight / 2, down: false };
  let pendingDash = false;
  let lastPingSent = 0;
  let latencyMs = 0;

  function resizeCanvas() {
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(window.innerWidth * dpr);
    canvas.height = Math.floor(window.innerHeight * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  window.addEventListener("resize", resizeCanvas);
  resizeCanvas();

  function showLobbyError(msg) {
    lobbyErrorEl.textContent = msg;
    lobbyErrorEl.classList.remove("hidden");
  }

  function clearLobbyError() {
    lobbyErrorEl.classList.add("hidden");
  }

  function connectSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${window.location.host}/ws`;
    ws = new WebSocket(wsUrl);

    ws.addEventListener("open", () => {
      clearLobbyError();
      send({ type: "list_rooms" });
    });

    ws.addEventListener("close", () => {
      if (inRoom) {
        inRoom = false;
        hud.classList.add("hidden");
        lobbyOverlay.classList.remove("hidden");
        centerBanner.classList.add("hidden");
      }
      showLobbyError("Connection lost. Reconnecting...");
      setTimeout(connectSocket, 1500);
    });

    ws.addEventListener("message", (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }
      handleServerMessage(msg);
    });
  }

  function send(payload) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(payload));
    }
  }

  function handleServerMessage(msg) {
    if (msg.type === "welcome") {
      arena = msg.arena || arena;
      renderRoomList(msg.rooms || []);
      return;
    }

    if (msg.type === "rooms") {
      renderRoomList(msg.rooms || []);
      return;
    }

    if (msg.type === "pong") {
      latencyMs = Math.max(1, Math.round(performance.now() - msg.t));
      hudPing.textContent = `${latencyMs} ms`;
      return;
    }

    if (msg.type === "error") {
      if (!inRoom) {
        showLobbyError(msg.message);
      } else {
        appendChat("System", "#ff595e", msg.message);
      }
      return;
    }

    if (msg.type === "joined") {
      myId = msg.playerId;
      arena = msg.arena || arena;
      inRoom = true;
      hudRoom.textContent = msg.room;
      roomInput.value = msg.room;
      lobbyOverlay.classList.add("hidden");
      hud.classList.remove("hidden");
      interpPlayers.clear();
      particles = [];
      floatingTexts = [];
      chatLogEl.innerHTML = "";
      killFeedEl.innerHTML = "";
      appendChat("System", "#00f5d4", `Connected to room ${msg.room}. Share the code for others to join!`);
      return;
    }

    if (msg.type === "left") {
      inRoom = false;
      myId = null;
      serverState = null;
      hud.classList.add("hidden");
      centerBanner.classList.add("hidden");
      lobbyOverlay.classList.remove("hidden");
      renderRoomList(msg.rooms || []);
      return;
    }

    if (msg.type === "chat") {
      appendChat(msg.sender, msg.color || "#e2e8f0", msg.text);
      return;
    }

    if (msg.type === "state") {
      serverState = msg;
      updateInterpolationTargets(msg.players || []);
      processEvents(msg.events || []);
      updateHud(msg);
    }
  }

  function renderRoomList(rooms) {
    if (!rooms.length) {
      roomListEl.innerHTML = '<div class="room-empty">No active rooms yet. Create one!</div>';
      return;
    }
    roomListEl.innerHTML = "";
    for (const r of rooms) {
      const el = document.createElement("div");
      el.className = "room-item";
      el.innerHTML = `
        <span><strong>${r.code}</strong> ${r.isPublic ? "(Public)" : "(Private)"}</span>
        <span>${r.humans} players · ${r.total}/${r.maxPlayers} total</span>
      `;
      el.addEventListener("click", () => {
        roomInput.value = r.code;
        joinRoom("join");
      });
      roomListEl.appendChild(el);
    }
  }

  function joinRoom(mode) {
    const name = nameInput.value.trim() || "Pilot";
    localStorage.setItem("neon_arena_name", name);
    clearLobbyError();
    send({
      type: "join",
      mode,
      name,
      room: roomInput.value.trim().toUpperCase() || "ARENA1",
      withBots: withBotsInput.checked,
    });
  }

  btnJoin.addEventListener("click", () => joinRoom("join"));
  btnCreate.addEventListener("click", () => joinRoom("create"));
  btnRefreshRooms.addEventListener("click", () => send({ type: "list_rooms" }));

  btnCopyRoom.addEventListener("click", async () => {
    const code = hudRoom.textContent;
    const shareUrl = `${window.location.origin}/?room=${encodeURIComponent(code)}`;
    try {
      await navigator.clipboard.writeText(shareUrl);
      btnCopyRoom.textContent = "Copied!";
      setTimeout(() => { btnCopyRoom.textContent = "Copy"; }, 1200);
    } catch {
      btnCopyRoom.textContent = code;
    }
  });

  btnAddBot.addEventListener("click", () => send({ type: "add_bot" }));
  btnRemBot.addEventListener("click", () => send({ type: "remove_bot" }));
  btnReset.addEventListener("click", () => send({ type: "reset_match" }));
  btnLeave.addEventListener("click", () => send({ type: "leave" }));
  btnMute.addEventListener("click", () => {
    const muted = window.soundEngine.toggleMute();
    btnMute.textContent = muted ? "Sound: Off" : "Sound: On";
  });

  chatForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = chatInput.value.trim();
    if (text) {
      send({ type: "chat", text });
      chatInput.value = "";
    }
    chatInput.blur();
  });

  function appendChat(sender, color, text) {
    const div = document.createElement("div");
    div.className = "chat-msg";
    const strong = document.createElement("strong");
    strong.style.color = color;
    strong.textContent = `${sender}: `;
    div.appendChild(strong);
    div.appendChild(document.createTextNode(text));
    chatLogEl.appendChild(div);
    chatLogEl.scrollTop = chatLogEl.scrollHeight;
    while (chatLogEl.children.length > 40) {
      chatLogEl.firstChild.remove();
    }
  }

  function pushKillFeed(html) {
    const item = document.createElement("div");
    item.className = "kill-item";
    item.innerHTML = html;
    killFeedEl.appendChild(item);
    setTimeout(() => item.remove(), 4200);
    while (killFeedEl.children.length > 4) {
      killFeedEl.firstChild.remove();
    }
  }

  function spawnParticles(x, y, color, count, speed = 180) {
    for (let i = 0; i < count; i++) {
      const a = Math.random() * Math.PI * 2;
      const spd = (0.3 + Math.random() * 0.8) * speed;
      particles.push({
        x,
        y,
        vx: Math.cos(a) * spd,
        vy: Math.sin(a) * spd,
        life: 0.28 + Math.random() * 0.25,
        maxLife: 0.5,
        size: 2 + Math.random() * 3,
        color,
      });
    }
  }

  function processEvents(events) {
    for (const ev of events) {
      if (ev.type === "shoot") {
        if (ev.playerId === myId) window.soundEngine.shoot();
      } else if (ev.type === "dash") {
        spawnParticles(ev.x, ev.y, ev.color || "#00f5d4", 10, 150);
        if (ev.playerId === myId) window.soundEngine.dash();
      } else if (ev.type === "spark") {
        spawnParticles(ev.x, ev.y, ev.color || "#ffffff", 6, 120);
      } else if (ev.type === "hit") {
        spawnParticles(ev.x, ev.y, ev.color || "#ff4d8d", 8, 170);
        floatingTexts.push({ x: ev.x, y: ev.y - 10, text: `-${ev.damage}`, color: "#ff9f1c", life: 0.6 });
        if (ev.targetId === myId) {
          screenShake = 6;
          window.soundEngine.hit();
        }
      } else if (ev.type === "powerup") {
        spawnParticles(ev.x, ev.y, "#fee440", 14, 210);
        if (ev.playerId === myId) {
          window.soundEngine.powerup();
          floatingTexts.push({ x: ev.x, y: ev.y - 14, text: `+${ev.kind.toUpperCase()}`, color: "#00f5d4", life: 0.9 });
        }
      } else if (ev.type === "kill") {
        spawnParticles(ev.x, ev.y, ev.victimColor || "#ff595e", 24, 280);
        if (ev.killerId === myId || ev.victimId === myId) {
          screenShake = 10;
          window.soundEngine.kill();
        }
        pushKillFeed(
          `<span style="color:${ev.killerColor};font-weight:700">${escapeHtml(ev.killerName)}</span>` +
          ` eliminated ` +
          `<span style="color:${ev.victimColor};font-weight:700">${escapeHtml(ev.victimName)}</span>`
        );
      } else if (ev.type === "join" || ev.type === "leave" || ev.type === "system" || ev.type === "gameover") {
        appendChat("Arena", ev.color || "#00f5d4", ev.text);
      }
    }
  }

  function escapeHtml(str) {
    return str.replace(/[&<>"']/g, (ch) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[ch]));
  }

  function updateInterpolationTargets(players) {
    const activeIds = new Set();
    for (const p of players) {
      activeIds.add(p.id);
      const prev = interpPlayers.get(p.id);
      if (!prev) {
        interpPlayers.set(p.id, { ...p, renderX: p.x, renderY: p.y });
      } else {
        Object.assign(prev, p);
      }
    }
    for (const id of interpPlayers.keys()) {
      if (!activeIds.has(id)) interpPlayers.delete(id);
    }
  }

  function updateHud(state) {
    const secs = Math.ceil(state.timeLeft || 0);
    const m = String(Math.floor(secs / 60)).padStart(2, "0");
    const s = String(secs % 60).padStart(2, "0");
    hudTimer.textContent = `${m}:${s}`;
    hudGoal.textContent = `Goal: ${state.scoreLimit}`;

    scoreboardEl.innerHTML = "";
    for (const p of state.players || []) {
      const row = document.createElement("div");
      row.className = `score-row${p.id === myId ? " me" : ""}`;
      row.innerHTML = `
        <div class="score-name">
          <span class="swatch" style="background:${p.color}"></span>
          <span>${escapeHtml(p.name)}${p.isBot ? " [AI]" : ""}</span>
        </div>
        <span><strong>${p.kills}</strong> / ${p.deaths}</span>
      `;
      scoreboardEl.appendChild(row);
    }

    const me = (state.players || []).find((p) => p.id === myId);
    if (me) {
      hpText.textContent = `${me.hp}`;
      hpFill.style.width = `${Math.max(0, (me.hp / me.maxHp) * 100)}%`;
      shieldText.textContent = `${me.shield}`;
      shieldFill.style.width = `${Math.min(100, (me.shield / 60) * 100)}%`;

      if (me.dashCd <= 0) {
        dashBadge.textContent = "DASH READY";
        dashBadge.classList.add("ready");
      } else {
        dashBadge.textContent = `DASH ${me.dashCd.toFixed(1)}s`;
        dashBadge.classList.remove("ready");
      }

      buffPills.innerHTML = "";
      if (me.buffs?.speed > 0) addBuffPill(`SPD ${me.buffs.speed.toFixed(0)}s`);
      if (me.buffs?.triple > 0) addBuffPill(`3X ${me.buffs.triple.toFixed(0)}s`);
      if (me.buffs?.rapid > 0) addBuffPill(`RAPID ${me.buffs.rapid.toFixed(0)}s`);

      if (state.phase === "gameover") {
        centerBanner.classList.remove("hidden");
        centerBanner.innerHTML = `
          <h2>${escapeHtml(state.winner || "Match Over")} Wins!</h2>
          <p>Next match starts in ${Math.ceil(state.gameoverTimer || 0)}s...</p>
        `;
      } else if (!me.alive) {
        centerBanner.classList.remove("hidden");
        centerBanner.innerHTML = `
          <h2>Eliminated</h2>
          <p>Respawning in ${me.respawn.toFixed(1)}s...</p>
        `;
      } else {
        centerBanner.classList.add("hidden");
      }
    }
  }

  function addBuffPill(label) {
    const span = document.createElement("span");
    span.className = "buff-tag";
    span.textContent = label;
    buffPills.appendChild(span);
  }

  // Input handlers
  window.addEventListener("keydown", (e) => {
    if (document.activeElement === chatInput) {
      if (e.key === "Escape") chatInput.blur();
      return;
    }
    if (e.key === "Enter" && inRoom) {
      e.preventDefault();
      chatInput.focus();
      return;
    }
    if (!inRoom) return;
    if (e.code === "KeyW" || e.code === "ArrowUp") keys.up = true;
    if (e.code === "KeyS" || e.code === "ArrowDown") keys.down = true;
    if (e.code === "KeyA" || e.code === "ArrowLeft") keys.left = true;
    if (e.code === "KeyD" || e.code === "ArrowRight") keys.right = true;
    if (e.code === "Space") {
      e.preventDefault();
      keys.shoot = true;
    }
    if (e.code === "ShiftLeft" || e.code === "ShiftRight") {
      pendingDash = true;
    }
  });

  window.addEventListener("keyup", (e) => {
    if (e.code === "KeyW" || e.code === "ArrowUp") keys.up = false;
    if (e.code === "KeyS" || e.code === "ArrowDown") keys.down = false;
    if (e.code === "KeyA" || e.code === "ArrowLeft") keys.left = false;
    if (e.code === "KeyD" || e.code === "ArrowRight") keys.right = false;
    if (e.code === "Space") keys.shoot = false;
  });

  canvas.addEventListener("mousemove", (e) => {
    mouse.x = e.clientX;
    mouse.y = e.clientY;
  });

  canvas.addEventListener("mousedown", (e) => {
    if (!inRoom) return;
    if (e.button === 0) mouse.down = true;
    if (e.button === 2) pendingDash = true;
  });

  window.addEventListener("mouseup", (e) => {
    if (e.button === 0) mouse.down = false;
  });

  canvas.addEventListener("contextmenu", (e) => e.preventDefault());

  // Send player inputs at 30 Hz
  setInterval(() => {
    if (!inRoom || !myId) return;
    const me = interpPlayers.get(myId);
    const screenCx = window.innerWidth / 2;
    const screenCy = window.innerHeight / 2;
    const worldMouseX = camera.x + (mouse.x - screenCx);
    const worldMouseY = camera.y + (mouse.y - screenCy);
    const angle = me
      ? Math.atan2(worldMouseY - me.renderY, worldMouseX - me.renderX)
      : 0;

    send({
      type: "input",
      up: keys.up,
      down: keys.down,
      left: keys.left,
      right: keys.right,
      shoot: keys.shoot || mouse.down,
      dash: pendingDash,
      angle,
    });
    pendingDash = false;

    const now = performance.now();
    if (now - lastPingSent > 2000) {
      lastPingSent = now;
      send({ type: "ping", t: now });
    }
  }, 33);

  // Render loop (60 FPS)
  let lastFrameTime = performance.now();
  function renderFrame(now) {
    const dt = Math.min(0.05, (now - lastFrameTime) / 1000);
    lastFrameTime = now;

    const w = window.innerWidth;
    const h = window.innerHeight;
    ctx.fillStyle = "#070b14";
    ctx.fillRect(0, 0, w, h);

    // Interpolate players
    for (const p of interpPlayers.values()) {
      p.renderX += (p.x - p.renderX) * Math.min(1, dt * 16);
      p.renderY += (p.y - p.renderY) * Math.min(1, dt * 16);
    }

    const me = myId ? interpPlayers.get(myId) : null;
    if (me) {
      camera.x += (me.renderX - camera.x) * Math.min(1, dt * 10);
      camera.y += (me.renderY - camera.y) * Math.min(1, dt * 10);
    } else {
      camera.x = arena.width / 2;
      camera.y = arena.height / 2;
    }

    screenShake = Math.max(0, screenShake - dt * 28);
    const shakeX = (Math.random() - 0.5) * screenShake;
    const shakeY = (Math.random() - 0.5) * screenShake;

    ctx.save();
    ctx.translate(w / 2 - camera.x + shakeX, h / 2 - camera.y + shakeY);

    // Arena floor grid
    drawArenaFloor();
    drawObstacles();
    if (serverState) {
      drawPowerups(serverState.powerups || [], now);
      drawBullets(serverState.bullets || []);
    }
    drawPlayers();
    updateAndDrawParticles(dt);
    updateAndDrawFloatingTexts(dt);

    ctx.restore();
    requestAnimationFrame(renderFrame);
  }

  function drawArenaFloor() {
    ctx.fillStyle = "#0b1120";
    ctx.fillRect(0, 0, arena.width, arena.height);

    ctx.strokeStyle = "rgba(56, 189, 248, 0.08)";
    ctx.lineWidth = 1;
    const step = 80;
    ctx.beginPath();
    for (let x = 0; x <= arena.width; x += step) {
      ctx.moveTo(x, 0);
      ctx.lineTo(x, arena.height);
    }
    for (let y = 0; y <= arena.height; y += step) {
      ctx.moveTo(0, y);
      ctx.lineTo(arena.width, y);
    }
    ctx.stroke();

    // Arena neon border
    ctx.strokeStyle = "#00f5d4";
    ctx.lineWidth = 4;
    ctx.strokeRect(0, 0, arena.width, arena.height);
  }

  function drawObstacles() {
    for (const obs of arena.obstacles || []) {
      ctx.fillStyle = "#162038";
      ctx.fillRect(obs.x, obs.y, obs.w, obs.h);
      ctx.strokeStyle = "rgba(0, 245, 212, 0.45)";
      ctx.lineWidth = 2;
      ctx.strokeRect(obs.x, obs.y, obs.w, obs.h);
    }
  }

  function drawPowerups(powerups, now) {
    const labels = { heal: "+", shield: "S", speed: ">>", triple: "3X", rapid: "R" };
    const colors = {
      heal: "#7ae582",
      shield: "#9b5de5",
      speed: "#00bbf9",
      triple: "#fee440",
      rapid: "#ff4d8d",
    };
    for (const pu of powerups) {
      const pulse = 1 + Math.sin(now * 0.006) * 0.12;
      const color = colors[pu.kind] || "#ffffff";
      ctx.save();
      ctx.translate(pu.x, pu.y);
      ctx.scale(pulse, pulse);
      ctx.beginPath();
      ctx.arc(0, 0, 16, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(15, 23, 42, 0.9)";
      ctx.fill();
      ctx.lineWidth = 2.5;
      ctx.strokeStyle = color;
      ctx.stroke();

      ctx.fillStyle = color;
      ctx.font = "bold 12px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(labels[pu.kind] || "?", 0, 1);
      ctx.restore();
    }
  }

  function drawBullets(bullets) {
    for (const b of bullets) {
      ctx.save();
      ctx.beginPath();
      ctx.arc(b.x, b.y, 6, 0, Math.PI * 2);
      ctx.fillStyle = b.color || "#00f5d4";
      ctx.shadowBlur = 12;
      ctx.shadowColor = b.color || "#00f5d4";
      ctx.fill();
      ctx.restore();
    }
  }

  function drawPlayers() {
    for (const p of interpPlayers.values()) {
      if (!p.alive) continue;
      ctx.save();
      ctx.translate(p.renderX, p.renderY);

      // Shield ring
      if (p.shield > 0) {
        ctx.beginPath();
        ctx.arc(0, 0, 27, 0, Math.PI * 2);
        ctx.strokeStyle = "rgba(155, 93, 229, 0.85)";
        ctx.lineWidth = 3;
        ctx.stroke();
      }

      // Ship / Fighter body
      ctx.save();
      ctx.rotate(p.angle);
      ctx.shadowBlur = p.dashing ? 22 : 12;
      ctx.shadowColor = p.color;

      // Barrel
      ctx.fillStyle = "#e2e8f0";
      ctx.fillRect(10, -4, 18, 8);

      // Core circle
      ctx.beginPath();
      ctx.arc(0, 0, 20, 0, Math.PI * 2);
      ctx.fillStyle = p.color;
      ctx.fill();

      ctx.beginPath();
      ctx.arc(0, 0, 12, 0, Math.PI * 2);
      ctx.fillStyle = "#0b1120";
      ctx.fill();
      ctx.restore();

      // Name & HP bar above fighter
      ctx.fillStyle = "#e2e8f0";
      ctx.font = "600 12px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(p.name, 0, -34);

      const barW = 42;
      ctx.fillStyle = "rgba(15, 23, 42, 0.85)";
      ctx.fillRect(-barW / 2, -28, barW, 5);
      ctx.fillStyle = p.hp > 35 ? "#00f5d4" : "#ff595e";
      ctx.fillRect(-barW / 2, -28, barW * (p.hp / p.maxHp), 5);

      ctx.restore();
    }
  }

  function updateAndDrawParticles(dt) {
    const alive = [];
    for (const pt of particles) {
      pt.x += pt.vx * dt;
      pt.y += pt.vy * dt;
      pt.life -= dt;
      if (pt.life <= 0) continue;
      alive.push(pt);
      ctx.globalAlpha = Math.max(0, pt.life / pt.maxLife);
      ctx.fillStyle = pt.color;
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, pt.size, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    particles = alive;
  }

  function updateAndDrawFloatingTexts(dt) {
    const alive = [];
    for (const ft of floatingTexts) {
      ft.y -= 28 * dt;
      ft.life -= dt;
      if (ft.life <= 0) continue;
      alive.push(ft);
      ctx.globalAlpha = Math.min(1, ft.life * 2);
      ctx.fillStyle = ft.color;
      ctx.font = "bold 14px Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(ft.text, ft.x, ft.y);
    }
    ctx.globalAlpha = 1;
    floatingTexts = alive;
  }

  connectSocket();
  requestAnimationFrame(renderFrame);
})();
