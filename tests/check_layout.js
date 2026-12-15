// Browser console layout verifier for Mr. White (ui-redesign).
// Usage: open http://127.0.0.1:8000, open DevTools Console, paste this script, and call:
//   verifyMrWhiteLayout()
// Or test with long/crisis text injected locally without altering backend state:
//   verifyMrWhiteLayoutWithSamples()

function verifyMrWhiteLayout(label = `${window.innerWidth}x${window.innerHeight}`) {
  const vh = window.innerHeight;
  const vw = window.innerWidth;
  const topBar = document.getElementById("top-bar");
  const subtitleStage = document.getElementById("subtitle-stage");
  const dockRow = document.getElementById("dock-row");
  const crisisPanel = document.getElementById("crisis-panel");

  const docScrollHeight = document.documentElement.scrollHeight;
  const topRect = topBar.getBoundingClientRect();
  const subRect = subtitleStage.getBoundingClientRect();
  const dockRect = dockRow.getBoundingClientRect();

  const controls = Array.from(
    document.querySelectorAll("#top-bar button, #dock button, #dock input")
  ).filter((el) => {
    const style = window.getComputedStyle(el);
    return style.display !== "none" && style.visibility !== "hidden" && el.offsetParent !== null;
  });

  const outOfBounds = controls
    .map((el) => ({ id: el.id || el.dataset.mode || el.tagName, r: el.getBoundingClientRect() }))
    .filter(({ r }) => r.top < -0.5 || r.left < -0.5 || r.bottom > vh + 0.5 || r.right > vw + 0.5);

  const activeTextContainer = !crisisPanel.hidden ? crisisPanel : subtitleStage;
  const fullTextVisible =
    subtitleStage.scrollHeight <= subtitleStage.clientHeight + 2 &&
    activeTextContainer.scrollHeight <= activeTextContainer.clientHeight + 2;

  const checks = {
    viewport: label,
    noPageScroll: docScrollHeight <= vh,
    topBarAtZero: Math.abs(topRect.top) <= 0.5,
    controlsInsideViewport: outOfBounds.length === 0,
    subtitlesAboveDock: subRect.bottom <= dockRect.top + 0.5,
    fullTextVisible,
    details: {
      docScrollHeight,
      innerHeight: vh,
      topBarTop: Math.round(topRect.top),
      subtitleBottom: Math.round(subRect.bottom),
      dockTop: Math.round(dockRect.top),
      outOfBounds: outOfBounds.map((x) => x.id),
    },
  };

  console.table([checks]);
  const passed =
    checks.noPageScroll &&
    checks.topBarAtZero &&
    checks.controlsInsideViewport &&
    checks.subtitlesAboveDock &&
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
