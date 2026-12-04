import {
  ToastMessageCenter,
  participantElement,
  playerNamePresentation,
} from "/src/who_sings_that/web/static/production-ui.js?v=4";

const fixture = document.querySelector("#fixture");
const results = document.querySelector("#results");

function assertEqual(actual, expected, message) {
  if (actual !== expected) {
    throw new Error(`${message}: expected ${expected}, received ${actual}`);
  }
}

function checkNativeWindowTimers() {
  const errorElement = document.createElement("div");
  errorElement.hidden = true;
  const noticeElement = document.createElement("div");
  noticeElement.hidden = true;
  const messages = new ToastMessageCenter({
    errorElement,
    noticeElement,
    appShell: fixture,
    noticeDurationMs: 10_000,
  });

  messages.showNotice("Connected.");
  assertEqual(noticeElement.hidden, false, "notice was shown");
  messages.clear();
  assertEqual(noticeElement.hidden, true, "notice was cleared");
  assertEqual(fixture.classList.contains("has-bottom-message"), false, "toast clearance was removed");
}

function checkComputedRosterColors() {
  const songmaster = participantElement(document, {
    displayName: "Songmaster",
    isSelf: false,
    isSongmaster: true,
    connected: true,
    musicOutputReady: true,
  });
  const contestant = participantElement(document, {
    displayName: "Contestant",
    isSelf: false,
    isSongmaster: false,
    connected: true,
    musicOutputReady: false,
  });
  fixture.append(songmaster, contestant);

  assertEqual(getComputedStyle(songmaster.querySelector(".participant-role")).color, "rgb(243, 184, 75)", "Songmaster role color");
  assertEqual(getComputedStyle(songmaster.querySelector(".connection-state")).color, "rgb(34, 197, 94)", "connected status color");
  assertEqual(getComputedStyle(songmaster.querySelector(".music-output-indicator")).color, "rgb(34, 197, 94)", "music-output diamond color");
  assertEqual(getComputedStyle(contestant.querySelector(".participant-role")).color, "rgb(177, 170, 152)", "Contestant role color");
  assertEqual(contestant.querySelector(".music-output-indicator"), null, "unconfirmed output has no diamond");
}

function checkSharedBrowserNameWorkflow() {
  const returning = playerNamePresentation({
    availability: "returning",
    display_name: "Alice",
    message: "Existing score restored.",
  }, "aLIcE");
  const joining = playerNamePresentation({
    availability: "new",
    display_name: "Eve",
    message: "Starts at zero.",
  }, "Eve");
  const unavailable = playerNamePresentation({
    availability: "unavailable",
    display_name: "Alice",
    message: "That name belongs to another browser.",
  }, "Alice");
  assertEqual(returning.label, "Return as Alice", "returning action label");
  assertEqual(joining.label, "Join as Eve", "new-player action label");
  assertEqual(unavailable.actionable, false, "unavailable player is not actionable");
}

try {
  checkNativeWindowTimers();
  checkComputedRosterColors();
  checkSharedBrowserNameWorkflow();
  results.className = "pass";
  results.textContent = "PASS: native timers, roster colors, and shared-browser name workflow";
  document.title = "WST browser regressions: PASS";
} catch (error) {
  results.className = "fail";
  results.textContent = `FAIL: ${error.stack ?? error}`;
  document.title = "WST browser regressions: FAIL";
  throw error;
}
