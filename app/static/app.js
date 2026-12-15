(() => {
  "use strict";

  const PIPELINE_ORDER = ["microphone", "vosk", "normalise", "rules", "personality", "output"];
  const REDUCED_MOTION = window.matchMedia("(prefers-reduced-motion: reduce)");

  const dom = {
    body: document.body,
    modePill: document.getElementById("mode-pill"),
    statusModel: document.getElementById("status-model"),
    statusMic: document.getElementById("status-mic"),
    statusThreshold: document.getElementById("status-threshold"),
    toggleHoodBtn: document.getElementById("toggle-hood-btn"),
    workspace: document.querySelector(".workspace"),
    hoodPanel: document.getElementById("hood-panel"),
    orbCanvas: document.getElementById("orb-canvas"),
    stateLabel: document.getElementById("agent-state-label"),
    levelLabel: document.getElementById("mic-level-label"),
    stageWhisper: document.getElementById("stage-whisper"),
    errorBanner: document.getElementById("error-banner"),
    errorText: document.getElementById("error-text"),
    errorDismissBtn: document.getElementById("error-dismiss-btn"),
    transcript: document.getElementById("transcript"),
    transcriptEmpty: document.getElementById("transcript-empty"),
    listenBtn: document.getElementById("listen-btn"),
    textForm: document.getElementById("text-form"),
    textInput: document.getElementById("text-input"),
    modeButtons: Array.from(document.querySelectorAll("[data-mode-btn]")),
    secretChip: document.getElementById("secret-chip"),
    resetBtn: document.getElementById("reset-btn"),
    pipelineSource: document.getElementById("pipeline-source"),
    pipelineNodes: Array.from(document.querySelectorAll(".pipeline-node")),
    lastRuleValue: document.getElementById("last-rule-value"),
    memName: document.getElementById("mem-name"),
    memMode: document.getElementById("mem-mode"),
    memTurns: document.getElementById("mem-turns"),
    memJokes: document.getElementById("mem-jokes"),
    memFacts: document.getElementById("mem-facts"),
    historyList: document.getElementById("history-list"),
  };

  const state = {
    ws: null,
    reconnectTimer: null,
    backendState: "idle",
    isReplying: false,
    mode: "normal",
    targetLevel: 0,
    smoothedLevel: 0,
    micConnected: false,
    activeTypewriterTimer: null,
    pipelineResetTimer: null,
    accentRgb: "225, 232, 242",
  };

  function readAccentRgb() {
    const computed = getComputedStyle(dom.body).getPropertyValue("--accent-rgb").trim();
    if (computed) {
      state.accentRgb = computed;
    }
  }

  function effectiveVisualState() {
    if (state.isReplying) {
      return "replying";
    }
    return state.backendState;
  }

  function updateOrbLabels() {
    const visual = effectiveVisualState();
    dom.body.setAttribute("data-state", visual);
    dom.stateLabel.textContent = visual.toUpperCase();
    dom.levelLabel.textContent = `${Math.round(state.targetLevel * 100)}%`;

    const whispers = {
      idle: "Microphone dark. Press Start listening or type below.",
      listening: "Listening through PipeWire. Speak when ready.",
      hearing: "Speech energy detected — capturing phrase...",
      processing: "Normalising text and evaluating ordered rules...",
      replying: "Formulating reply through active personality...",
    };
    dom.stageWhisper.textContent = whispers[visual] || whispers.idle;
  }

  function setStatusDot(container, text, dotClass) {
    const dot = container.querySelector(".dot");
    const label = container.querySelector("span:last-child");
    dot.className = `dot ${dotClass}`.trim();
    label.textContent = text;
  }

  function updateSystemStrip(msg) {
    state.micConnected = Boolean(msg.mic_connected);

    if (msg.model_loaded) {
      setStatusDot(dom.statusModel, "Loaded", "is-ready");
    } else {
      setStatusDot(dom.statusModel, "Standby", "");
    }

    if (msg.mic_connected) {
      setStatusDot(dom.statusMic, "Connected", "is-ready");
    } else {
      setStatusDot(dom.statusMic, "Offline", "");
    }

    dom.statusThreshold.textContent =
      msg.threshold !== null && msg.threshold !== undefined ? `${Math.round(msg.threshold)}` : "\u2014";

    updateListenButton();
  }

  function updateListenButton() {
    const active = state.micConnected || state.backendState === "listening" || state.backendState === "hearing";
    if (active) {
      dom.listenBtn.textContent = "Stop listening";
      dom.listenBtn.classList.add("is-stopping");
    } else {
      dom.listenBtn.textContent = "Start listening";
      dom.listenBtn.classList.remove("is-stopping");
    }
  }

  function setMode(mode) {
    state.mode = mode;
    dom.body.setAttribute("data-mode", mode);
    dom.modePill.textContent = `MODE: ${mode.toUpperCase()}`;
    readAccentRgb();

    for (const btn of dom.modeButtons) {
      const btnMode = btn.getAttribute("data-mode-btn");
      const active = btnMode === mode;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", String(active));
    }

    dom.secretChip.hidden = mode !== "secret";
  }

  function showError(message) {
    dom.errorText.textContent = message;
    dom.errorBanner.hidden = false;
  }

  function hideError() {
    dom.errorBanner.hidden = true;
    dom.errorText.textContent = "";
  }

  function ensureTranscriptActive() {
    if (dom.transcriptEmpty) {
      dom.transcriptEmpty.hidden = true;
    }
  }

  function scrollTranscriptToBottom() {
    dom.transcript.scrollTop = dom.transcript.scrollHeight;
  }

  function appendUserLine(text) {
    ensureTranscriptActive();
    const wrapper = document.createElement("div");
    wrapper.className = "turn-entry turn-user";

    const header = document.createElement("div");
    header.className = "turn-header";
    const speaker = document.createElement("span");
    speaker.className = "speaker-you";
    speaker.textContent = "YOU";
    header.appendChild(speaker);

    const body = document.createElement("p");
    body.className = "turn-text";
    body.textContent = text;

    wrapper.appendChild(header);
    wrapper.appendChild(body);
    dom.transcript.appendChild(wrapper);
    scrollTranscriptToBottom();
  }

  function stopActiveTypewriter() {
    if (state.activeTypewriterTimer !== null) {
      clearTimeout(state.activeTypewriterTimer);
      state.activeTypewriterTimer = null;
    }
    state.isReplying = false;
  }

  function appendReplyLine(text, rule, mode) {
    ensureTranscriptActive();
    stopActiveTypewriter();

    const isCrisis = rule === "crisis";
    dom.body.classList.toggle("crisis-active", isCrisis);

    if (!isCrisis && mode) {
      setMode(mode);
    }

    const wrapper = document.createElement("div");
    wrapper.className = isCrisis ? "turn-entry turn-reply is-crisis" : "turn-entry turn-reply";

    const header = document.createElement("div");
    header.className = "turn-header";

    const speaker = document.createElement("span");
    speaker.className = "speaker-white";
    speaker.textContent = "MR. WHITE";
    header.appendChild(speaker);

    if (!isCrisis && rule) {
      const ruleTag = document.createElement("span");
      ruleTag.className = "rule-tag";
      ruleTag.textContent = rule;
      header.appendChild(ruleTag);
    }

    const body = document.createElement("p");
    body.className = "turn-text";

    wrapper.appendChild(header);
    wrapper.appendChild(body);
    dom.transcript.appendChild(wrapper);

    if (rule) {
      dom.lastRuleValue.textContent = rule;
    }

    // Hard rule #7 & reduced motion: crisis replies render calmly, plainly, and immediately.
    if (isCrisis || REDUCED_MOTION.matches || mode === "serious") {
      body.textContent = text;
      scrollTranscriptToBottom();
      updateOrbLabels();
      return;
    }

    state.isReplying = true;
    updateOrbLabels();

    let index = 0;
    const stepSize = Math.max(1, Math.ceil(text.length / 55));
    const stepMs = 15;

    function tick() {
      index = Math.min(text.length, index + stepSize);
      body.textContent = text.slice(0, index);
      scrollTranscriptToBottom();

      if (index < text.length) {
        state.activeTypewriterTimer = window.setTimeout(tick, stepMs);
      } else {
        state.activeTypewriterTimer = null;
        state.isReplying = false;
        updateOrbLabels();
      }
    }

    tick();
  }

  function updatePipeline(stage, source) {
    if (state.pipelineResetTimer !== null) {
      clearTimeout(state.pipelineResetTimer);
      state.pipelineResetTimer = null;
    }

    const idx = PIPELINE_ORDER.indexOf(stage);
    dom.pipelineSource.textContent = (source || stage || "idle").toUpperCase();

    for (const node of dom.pipelineNodes) {
      const nodeStage = node.getAttribute("data-stage");
      const nodeIdx = PIPELINE_ORDER.indexOf(nodeStage);
      node.classList.remove("is-active", "is-passed");

      if (stage === "idle" || idx === -1) {
        continue;
      }
      if (source === "text" && (nodeStage === "microphone" || nodeStage === "vosk")) {
        continue;
      }
      if (nodeIdx === idx) {
        node.classList.add("is-active");
      } else if (nodeIdx < idx) {
        node.classList.add("is-passed");
      }
    }

    if (stage === "output") {
      state.pipelineResetTimer = window.setTimeout(() => {
        if (state.backendState === "listening") {
          updatePipeline("microphone", "voice");
        }
      }, 1400);
    }
  }

  function updateSessionPanel(msg) {
    if (!dom.body.classList.contains("crisis-active") && msg.mode) {
      setMode(msg.mode);
    }

    dom.memName.textContent = msg.name || "\u2014";
    dom.memMode.textContent = msg.mode || "normal";
    dom.memTurns.textContent = String(msg.turns ?? 0);
    dom.memJokes.textContent = String(msg.jokes_told ?? 0);
    dom.memFacts.textContent = String(msg.facts_told ?? 0);

    const recent = Array.isArray(msg.history) ? msg.history.slice(-10) : [];
    dom.historyList.innerHTML = "";

    if (recent.length === 0) {
      const empty = document.createElement("li");
      empty.className = "history-empty";
      empty.textContent = "No entries recorded yet.";
      dom.historyList.appendChild(empty);
      return;
    }

    for (const entry of recent) {
      const [who, line] = entry;
      const li = document.createElement("li");
      li.className = "history-item";

      const tag = document.createElement("span");
      tag.className = "history-speaker";
      tag.textContent = who === "mr_white" ? "MR. WHITE" : "YOU";

      const textNode = document.createTextNode(line);
      li.appendChild(tag);
      li.appendChild(textNode);
      dom.historyList.appendChild(li);
    }
  }

  function handleResetView() {
    stopActiveTypewriter();
    dom.body.classList.remove("crisis-active");
    dom.transcript.querySelectorAll(".turn-entry").forEach((el) => el.remove());
    if (dom.transcriptEmpty) {
      dom.transcriptEmpty.hidden = false;
    }
    dom.lastRuleValue.textContent = "none";
    updateOrbLabels();
  }

  function sendCommand(payload) {
    if (!state.ws || state.ws.readyState !== WebSocket.OPEN) {
      showError("WebSocket is disconnected. Reconnecting...");
      return;
    }
    state.ws.send(JSON.stringify(payload));
  }

  function connectWebSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${proto}//${window.location.host}/ws`;
    const ws = new WebSocket(wsUrl);
    state.ws = ws;

    ws.addEventListener("message", (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }

      switch (msg.type) {
        case "status":
          state.backendState = msg.state || "idle";
          if (state.backendState === "idle") {
            state.targetLevel = 0;
          }
          updateOrbLabels();
          updateListenButton();
          break;
        case "level":
          state.targetLevel = Math.max(0, Math.min(1, Number(msg.value) || 0));
          dom.levelLabel.textContent = `${Math.round(state.targetLevel * 100)}%`;
          break;
        case "heard":
          appendUserLine(msg.text || "");
          break;
        case "reply":
          appendReplyLine(msg.text || "", msg.rule || "", msg.mode || "");
          break;
        case "session":
          updateSessionPanel(msg);
          break;
        case "system":
          updateSystemStrip(msg);
          break;
        case "pipeline":
          updatePipeline(msg.stage, msg.source);
          break;
        case "error":
          showError(msg.message || "Unexpected agent error.");
          break;
      }
    });

    ws.addEventListener("close", () => {
      if (state.ws === ws) {
        state.ws = null;
      }
      state.backendState = "idle";
      state.micConnected = false;
      state.targetLevel = 0;
      updateOrbLabels();
      updateListenButton();

      if (state.reconnectTimer === null) {
        state.reconnectTimer = window.setTimeout(() => {
          state.reconnectTimer = null;
          connectWebSocket();
        }, 1500);
      }
    });
  }

  function renderOrb(nowMs) {
    const canvas = dom.orbCanvas;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      return;
    }

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const targetPx = Math.round(canvas.clientWidth * dpr);
    if (targetPx > 0 && (canvas.width !== targetPx || canvas.height !== targetPx)) {
      canvas.width = targetPx;
      canvas.height = targetPx;
    }

    const w = canvas.width;
    const h = canvas.height;
    const cx = w / 2;
    const cy = h / 2;
    const baseRadius = Math.min(w, h) * 0.28;
    const t = nowMs * 0.001;
    const reduced = REDUCED_MOTION.matches || state.mode === "serious";

    // Smooth mic level envelope
    state.smoothedLevel += (state.targetLevel - state.smoothedLevel) * 0.24;
    const lvl = state.smoothedLevel;
    const visual = effectiveVisualState();

    ctx.clearRect(0, 0, w, h);

    const rgb = dom.body.classList.contains("crisis-active") ? "203, 213, 225" : state.accentRgb;

    // Subtle radial halo
    const haloRadius = baseRadius * (1.55 + lvl * 0.45);
    const halo = ctx.createRadialGradient(cx, cy, baseRadius * 0.35, cx, cy, haloRadius);
    halo.addColorStop(0, `rgba(${rgb}, ${0.14 + lvl * 0.22})`);
    halo.addColorStop(1, `rgba(${rgb}, 0)`);
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(cx, cy, haloRadius, 0, Math.PI * 2);
    ctx.fill();

    // Waveform / orb ring
    const points = 96;
    const breathe = reduced ? 0 : Math.sin(t * 1.4) * 2.5;
    const pulse = visual === "processing" && !reduced ? Math.sin(t * 6.0) * 5.0 : 0;
    const replyWave = visual === "replying" && !reduced ? Math.sin(t * 7.5) * 4.0 : 0;

    ctx.beginPath();
    for (let i = 0; i <= points; i += 1) {
      const angle = (i / points) * Math.PI * 2;
      let ripple = 0;
      if (!reduced) {
        if (visual === "hearing" || visual === "listening") {
          const amp = (visual === "hearing" ? 18 : 7) * Math.max(lvl, 0.06);
          ripple =
            Math.sin(angle * 6 + t * 5.2) * amp * 0.65 +
            Math.cos(angle * 11 - t * 3.8) * amp * 0.35;
        } else if (visual === "processing") {
          ripple = Math.sin(angle * 4 - t * 6.5) * 4.5;
        } else if (visual === "replying") {
          ripple = Math.sin(angle * 5 + t * 8.0) * 5.0;
        }
      }

      const r = baseRadius + breathe + pulse + replyWave + lvl * (baseRadius * 0.35) + ripple;
      const x = cx + Math.cos(angle) * r;
      const y = cy + Math.sin(angle) * r;
      if (i === 0) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }
    }
    ctx.closePath();
    ctx.strokeStyle = `rgba(${rgb}, ${0.58 + lvl * 0.38})`;
    ctx.lineWidth = Math.max(1.5, w * 0.009);
    ctx.stroke();

    // Inner quiet ring
    ctx.beginPath();
    ctx.arc(cx, cy, baseRadius * 0.74 + breathe * 0.4, 0, Math.PI * 2);
    ctx.strokeStyle = `rgba(${rgb}, 0.25)`;
    ctx.lineWidth = Math.max(1, w * 0.004);
    ctx.stroke();

    window.requestAnimationFrame(renderOrb);
  }

  // Event bindings
  dom.listenBtn.addEventListener("click", () => {
    hideError();
    const active = state.micConnected || state.backendState === "listening" || state.backendState === "hearing";
    sendCommand({ type: active ? "stop" : "start" });
  });

  dom.textForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = dom.textInput.value.trim();
    if (!text) {
      return;
    }
    hideError();
    sendCommand({ type: "text", text });
    dom.textInput.value = "";
  });

  for (const btn of dom.modeButtons) {
    btn.addEventListener("click", () => {
      const mode = btn.getAttribute("data-mode-btn");
      dom.body.classList.remove("crisis-active");
      sendCommand({ type: "set_mode", mode });
    });
  }

  dom.resetBtn.addEventListener("click", () => {
    hideError();
    handleResetView();
    sendCommand({ type: "reset_memory" });
  });

  dom.errorDismissBtn.addEventListener("click", hideError);

  dom.toggleHoodBtn.addEventListener("click", () => {
    const collapsed = dom.hoodPanel.hidden;
    dom.hoodPanel.hidden = !collapsed;
    dom.workspace.classList.toggle("hood-collapsed", !collapsed);
    dom.toggleHoodBtn.setAttribute("aria-expanded", String(collapsed));
  });

  // Start collapsed on narrow phone screens by default so stage stays front and center
  if (window.innerWidth <= 720) {
    dom.hoodPanel.hidden = true;
    dom.workspace.classList.add("hood-collapsed");
    dom.toggleHoodBtn.setAttribute("aria-expanded", "false");
  }

  readAccentRgb();
  updateOrbLabels();
  connectWebSocket();
  window.requestAnimationFrame(renderOrb);
})();
