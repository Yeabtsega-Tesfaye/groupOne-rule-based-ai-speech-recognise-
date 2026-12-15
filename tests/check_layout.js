// Browser console layout verifier for Mr. White (ui-redesign).
// Usage: open http://127.0.0.1:8000, open DevTools Console, paste this script, and call:
//   verifyMrWhiteLayout()
// Or test with long/crisis text injected locally without altering backend state:
//   verifyMrWhiteLayoutWithSamples()

function rectsIntersect(a, b) {
  return !(
    a.right <= b.left + 0.5 ||
    b.right <= a.left + 0.5 ||
    a.bottom <= b.top + 0.5 ||
    b.bottom <= a.top + 0.5
  );
}

function verifyMrWhiteLayout(label = `${window.innerWidth}x${window.innerHeight}`) {
  const vh = window.innerHeight;
  const vw = window.innerWidth;
  const topBar = document.getElementById("top-bar");
  const band = document.getElementById("visualizer-band");
  const mainArea = document.querySelector(".main-area");
  const subtitleStage = document.getElementById("subtitle-stage");
  const dockRow = document.getElementById("dock-row");
  const dock = document.getElementById("dock");
  const crisisPanel = document.getElementById("crisis-panel");

  const docScrollHeight = document.documentElement.scrollHeight;
  const docScrollWidth = document.documentElement.scrollWidth;
  const topRect = topBar.getBoundingClientRect();
  const bandRect = band.getBoundingClientRect();
  const mainRect = mainArea.getBoundingClientRect();
  const subRect = subtitleStage.getBoundingClientRect();
  const dockRowRect = dockRow.getBoundingClientRect();
  const dockRect = dock.getBoundingClientRect();

  const controls = Array.from(
    document.querySelectorAll("#top-bar button, #dock button, #dock input")
  ).filter((el) => {
    const style = window.getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden" && el.offsetParent !== null;
  });

  const outOfBounds = controls
    .map((el) => ({ id: el.id || el.dataset.mode || el.tagName, r: el.getBoundingClientRect() }))
    .filter(({ r }) => r.top < -0.5 || r.left < -0.5 || r.bottom > vh + 0.5 || r.right > vw + 0.5);

  const dockInsideViewport =
    dockRect.top >= -0.5 &&
    dockRect.left >= -0.5 &&
    dockRect.bottom <= vh + 0.5 &&
    dockRect.right <= vw + 0.5 &&
    outOfBounds.length === 0;

  const bandIntersectsSubtitles = rectsIntersect(bandRect, subRect) || rectsIntersect(bandRect, mainRect);
  const activeTextContainer = !crisisPanel.hidden ? crisisPanel : subtitleStage;
  const fullTextVisible =
    subtitleStage.scrollHeight <= subtitleStage.clientHeight + 2 &&
    activeTextContainer.scrollHeight <= activeTextContainer.clientHeight + 2;
  const stageStats = window.BarStage ? window.BarStage.getStats() : null;

  const checks = {
    viewport: label,
    noPageScroll: docScrollHeight <= vh && docScrollWidth <= vw,
    topBarAtZero: Math.abs(topRect.top) <= 0.5,
    bandAboveSubtitles: !bandIntersectsSubtitles && bandRect.bottom <= subRect.top + 0.5,
    bandEmpty: band.textContent.trim() === "",
    bandHeightValid: bandRect.height >= 71.5 && bandRect.height <= 170.5,
    subtitlesAboveDock: subRect.bottom <= dockRowRect.top + 0.5,
    dockInsideViewport,
    fullTextVisible,
    fps: stageStats ? stageStats.fps : null,
    bars: stageStats ? stageStats.bars : null,
    details: {
      docScrollHeight,
      innerHeight: vh,
      topBarTop: Math.round(topRect.top),
      bandBottom: Math.round(bandRect.bottom),
      bandHeight: Math.round(bandRect.height),
      subtitleTop: Math.round(subRect.top),
      subtitleBottom: Math.round(subRect.bottom),
      dockTop: Math.round(dockRect.top),
      dockBottom: Math.round(dockRect.bottom),
      outOfBounds: outOfBounds.map((x) => x.id),
    },
  };

  console.table([checks]);
  const passed =
    checks.noPageScroll &&
    checks.topBarAtZero &&
    checks.bandAboveSubtitles &&
    checks.bandEmpty &&
    checks.bandHeightValid &&
    checks.subtitlesAboveDock &&
    checks.dockInsideViewport &&
    checks.fullTextVisible;
  if (!passed) {
    console.error("Layout check FAILED:", checks);
  } else {
    console.log("Layout check PASSED for", label);
  }
  return checks;
}

function verifyMrWhiteLayoutWithSamples() {
  const crisisText =
    "I'm switching the jokes off for a moment. I'm only a rule-based program, so I can't give " +
    "you the help a person can, but I'm taking what you said seriously. Please talk to someone " +
    "you trust right now, like a friend, a family member or a teacher, or contact your local " +
    "emergency number or a crisis line. You deserve real support, and you don't have to carry " +
    "this alone.";
  const multiLineReply =
    "Line one: first line of a long structured response.\n" +
    "    Line two: indented secondary line to test wrapping and height growth.\n" +
    "    Line three: final line checking that the dock stays anchored and nothing clips.";

  const crisisPanel = document.getElementById("crisis-panel");
  const subtitleStack = document.getElementById("subtitle-stack");

  // 1. Check crisis panel
  subtitleStack.replaceChildren();
  crisisPanel.textContent = crisisText;
  crisisPanel.hidden = false;
  const crisisResult = verifyMrWhiteLayout(`crisis@${window.innerWidth}x${window.innerHeight}`);

  // 2. Check multi-line reply
  crisisPanel.hidden = true;
  crisisPanel.textContent = "";
  const turn = document.createElement("div");
  turn.className = "subtitle-turn";
  const you = document.createElement("div");
  you.className = "subtitle-you";
  you.textContent = "Show me a multi-line layout verification message";
  const white = document.createElement("div");
  white.className = "subtitle-white is-long";
  white.textContent = multiLineReply;
  turn.appendChild(you);
  turn.appendChild(white);
  subtitleStack.replaceChildren(turn);

  const multilineResult = verifyMrWhiteLayout(`multiline@${window.innerWidth}x${window.innerHeight}`);
  return { crisisResult, multilineResult };
}

async function verifyMrWhitePerformance(durationMs = 1000) {
  if (!window.BarStage) throw new Error("BarStage not found");
  window.BarStage.setCrisis(false);
  window.BarStage.setState("hearing");
  window.BarStage.setLevel(0.68);
  const start = performance.now();
  const f0 = window.BarStage.getStats().frames;
  await new Promise((resolve) => setTimeout(resolve, durationMs));
  const elapsed = performance.now() - start;
  const stats = window.BarStage.getStats();
  const deltaFrames = stats.frames - f0;
  const measuredFps = Math.round((deltaFrames * 1000) / Math.max(1, elapsed));
  console.log("BarStage FPS check:", { measuredFps, emaFps: stats.fps, deltaFrames, elapsedMs: Math.round(elapsed), bars: stats.bars });
  return { measuredFps, emaFps: stats.fps, deltaFrames, bars: stats.bars };
}
