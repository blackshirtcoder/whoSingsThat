import assert from "node:assert/strict";
import test from "node:test";

import {
  MusicOutputWorkflow,
  musicOutputCheckUrlForTests,
} from "../../src/who_sings_that/web/static/music-output.js";

class FakeMedia extends EventTarget {
  constructor(src = "") {
    super();
    this.currentTime = 4;
    this.src = src;
    this.playCalls = 0;
    this.pauseCalls = 0;
    this.playBehavior = () => Promise.resolve();
  }

  cloneNode() { return new FakeMedia(this.src); }
  replaceWith(media) { this.replacement = media; }
  removeAttribute(name) { if (name === "src") this.src = ""; }
  load() {}
  emit(name) { this.dispatchEvent(new Event(name)); }
  play() { this.playCalls += 1; return this.playBehavior(); }
  pause() { this.pauseCalls += 1; }
}

class FakeMysteryPlayer {
  confirmations = 0;
  resets = 0;
  status = { browserAudioUsable: false };
  confirmOutputFromDedicatedCheck() {
    this.confirmations += 1;
    this.status.browserAudioUsable = true;
  }
  reset(reason, { retainCapability = false } = {}) {
    this.resets += 1;
    if (!retainCapability) this.status.browserAudioUsable = false;
  }
}

function makeWorkflow(mediaSrc = "", storage) {
  const media = new FakeMedia(mediaSrc);
  const player = new FakeMysteryPlayer();
  const commands = [];
  const issues = [];
  const workflow = new MusicOutputWorkflow({
    mediaElement: media,
    storage,
    mysteryPlayer: player,
    sendCommand: async (type, payload) => { commands.push({ type, payload }); return {}; },
    onError: (message) => issues.push(message),
  });
  return { workflow, media, player, commands, issues };
}

test("music output uses the packaged full WAV and claims no capability before audible confirmation", async () => {
  const { workflow, media, player, commands } = makeWorkflow(
    "/static/sounds/audio-ready.wav?v=stale",
  );
  assert.equal(media.src, musicOutputCheckUrlForTests);
  assert.equal(workflow.begin(), true);
  assert.equal(media.playCalls, 1);
  assert.equal(player.confirmations, 0);
  assert.deepEqual(commands, []);
  assert.equal(await workflow.confirmHeard(), false);

  // A successful play promise and even browser playback evidence are not the
  // human's confirmation.
  await Promise.resolve();
  media.emit("playing");
  assert.equal(player.confirmations, 0);
  assert.deepEqual(commands, []);
});

test("I heard it enables preference then capability without cutting off the spoken phrase", async () => {
  const { workflow, media, player, commands } = makeWorkflow();
  workflow.begin();
  media.emit("playing");
  assert.equal(await workflow.confirmHeard(), true);
  assert.equal(player.confirmations, 1);
  assert.equal(media.pauseCalls, 0, "confirmation lets audio-ready.wav finish");
  assert.deepEqual(commands, [
    { type: "set_audio_preference", payload: { audio_enabled: true } },
    { type: "set_audio_capability", payload: { browser_audio_usable: true } },
  ]);
});

test("output check can replay and cancellation leaves the device unselected", async () => {
  const { workflow, media, player, commands } = makeWorkflow();
  workflow.begin();
  media.emit("playing");
  assert.equal(workflow.replay(), true);
  const replay = media.replacement;
  assert.equal(media.pauseCalls, 1);
  assert.equal(media.src, "");
  assert.equal(replay.playCalls, 1);
  assert.equal(replay.currentTime, 0);
  assert.equal(replay.src, musicOutputCheckUrlForTests);
  const cancellation = workflow.cancel();
  assert.equal(replay.pauseCalls, 1);
  assert.equal(await cancellation, true);
  assert.equal(player.confirmations, 0);
  assert.equal(player.resets, 1);
  assert.ok(media.pauseCalls > 0);
  assert.deepEqual(commands, [
    { type: "set_audio_preference", payload: { audio_enabled: false } },
    { type: "set_audio_capability", payload: { browser_audio_usable: false } },
  ]);
});

test("disable is independent of interface notification sounds", async () => {
  const { workflow, player, commands } = makeWorkflow();
  const interfaceSounds = { enabled: false, events: [] };
  assert.equal(await workflow.disable(), true);
  assert.equal(player.resets, 1);
  assert.deepEqual(interfaceSounds, { enabled: false, events: [] });
  assert.deepEqual(commands.map((command) => command.type), [
    "set_audio_preference",
    "set_audio_capability",
  ]);
});

test("blocked check offers retry or cancel without claiming capability", async () => {
  const { workflow, media, player, commands, issues } = makeWorkflow();
  media.playBehavior = () => Promise.reject(new Error("blocked"));
  workflow.begin();
  await Promise.resolve();
  await Promise.resolve();
  assert.equal(workflow.state, "error");
  assert.equal(player.confirmations, 0);
  assert.deepEqual(commands, []);
  assert.match(issues.at(-1), /blocked/i);

  assert.equal(workflow.replay(), true);
  assert.equal(media.replacement.playCalls, 1);
});

test("obsolete playback evidence, completion, and rejection cannot affect Play Again", async () => {
  const { workflow, media, issues } = makeWorkflow();
  const first = Promise.withResolvers();
  media.playBehavior = () => first.promise;
  workflow.begin();
  workflow.replay();

  media.emit("playing");
  media.emit("ended");
  media.emit("error");
  assert.equal(await workflow.confirmHeard(), false);
  media.replacement.emit("playing");
  first.reject(new Error("old playback was blocked"));
  await Promise.resolve();
  assert.equal(workflow.state, "checking");
  assert.equal(workflow.playbackStarted, true);
  assert.deepEqual(issues, []);
  assert.equal(await workflow.confirmHeard(), true);
  media.replacement.emit("ended");
  assert.equal(media.replacement.pauseCalls, 0);
});

test("reset and dismissal invalidate old speaker evidence even after a new check starts", async () => {
  const { workflow, media, issues } = makeWorkflow();
  const first = Promise.withResolvers();
  media.playBehavior = () => first.promise;
  workflow.begin();
  workflow.dismissUnconfirmedCheck();
  workflow.begin();
  const second = media.replacement;
  workflow.reset();
  workflow.begin();
  assert.equal(media.pauseCalls, 1);
  assert.equal(second.pauseCalls, 1);
  media.emit("playing");
  second.emit("playing");
  first.reject(new Error("obsolete rejection"));
  assert.equal(await workflow.confirmHeard(), false);
  assert.deepEqual(issues, []);
  second.replacement.emit("error");
  assert.equal(workflow.playbackStarted, false);
  assert.match(issues.at(-1), /could not play/);
});

test("a rejected disable leaves confirmed local playback usable", async () => {
  const { workflow, player, commands, issues } = makeWorkflow();
  player.confirmOutputFromDedicatedCheck();
  const preference = Promise.withResolvers();
  workflow.sendCommand = (type) => {
    commands.push(type);
    return preference.promise;
  };
  const disabling = workflow.disable();
  assert.equal(player.status.browserAudioUsable, true);
  preference.reject(new Error("That operation is not allowed in the current game state."));
  assert.equal(await disabling, false);
  assert.equal(player.status.browserAudioUsable, true);
  assert.equal(player.resets, 0);
  assert.deepEqual(commands, ["set_audio_preference"]);
  assert.match(issues.at(-1), /not allowed/);
});

test("disable clears capability only after the preference succeeds", async () => {
  const { workflow, player, commands } = makeWorkflow();
  player.confirmOutputFromDedicatedCheck();
  const preference = Promise.withResolvers();
  workflow.sendCommand = (type) => {
    commands.push(type);
    return type === "set_audio_preference" ? preference.promise : Promise.resolve();
  };
  const disabling = workflow.disable();
  assert.equal(player.status.browserAudioUsable, true);
  assert.deepEqual(commands, ["set_audio_preference"]);
  preference.resolve();
  assert.equal(await disabling, true);
  assert.equal(player.status.browserAudioUsable, false);
  assert.deepEqual(commands, ["set_audio_preference", "set_audio_capability"]);
});

test("late disable results cannot clear capability or show errors after an output reset", async () => {
  for (const retainCapability of [false, true]) {
    for (const accepted of [false, true]) {
      const { workflow, player, commands, issues } = makeWorkflow();
      player.confirmOutputFromDedicatedCheck();
      const preference = Promise.withResolvers();
      workflow.sendCommand = (type) => {
        commands.push(type);
        return preference.promise;
      };
      const disabling = workflow.disable();
      workflow.reset({ retainCapability });
      if (!retainCapability) player.confirmOutputFromDedicatedCheck();
      workflow.begin({ retainOutput: true });
      if (accepted) preference.resolve();
      else preference.reject(new Error("previous membership"));
      assert.equal(await disabling, false);
      assert.equal(workflow.state, "checking");
      assert.equal(player.status.browserAudioUsable, true);
      assert.equal(player.resets, 1);
      assert.deepEqual(commands, ["set_audio_preference"]);
      assert.deepEqual(issues, []);
    }
  }
});

test("a connection reset during confirmation prevents capability from reaching the new membership", async () => {
  const { workflow, media, commands } = makeWorkflow();
  let resolvePreference;
  workflow.sendCommand = (type) => {
    commands.push(type);
    return new Promise((resolve) => { resolvePreference = resolve; });
  };
  workflow.begin();
  media.emit("playing");
  const confirmation = workflow.confirmHeard();
  workflow.reset();
  workflow.begin();
  resolvePreference();

  assert.equal(await confirmation, false);
  assert.deepEqual(commands, ["set_audio_preference"]);
  assert.equal(workflow.state, "checking");
});

test("retesting an already ready speaker leaves its eligibility intact", async () => {
  const { workflow, media, player, commands } = makeWorkflow();
  workflow.begin({ retainOutput: true });
  assert.equal(await workflow.cancel(), true);
  assert.equal(player.resets, 0);

  workflow.begin({ retainOutput: true });
  assert.equal(await workflow.confirmHeard(), false);
  media.replacement.emit("playing");
  assert.equal(await workflow.confirmHeard(), true);
  assert.equal(player.confirmations, 0);
  assert.deepEqual(commands, []);
});

test("only server-enabled targets can reuse the local speaker capability", async () => {
  const staleStorage = { getItem: () => "true" };
  const { workflow, media, commands, player } = makeWorkflow("", staleStorage);
  workflow.begin();
  media.emit("playing");
  assert.equal(await workflow.confirmHeard(), true);
  commands.length = 0;

  const retained = { audio_enabled: true, browser_audio_usable: false };
  workflow.reset({ retainCapability: true });
  await workflow.restoreCapability(retained);
  assert.deepEqual(commands, [
    { type: "set_audio_capability", payload: { browser_audio_usable: true } },
  ]);
  commands.length = 0;
  await workflow.restoreCapability({ ...retained, audio_enabled: false });
  assert.deepEqual(commands, []);
  workflow.reset();
  assert.equal(player.status.browserAudioUsable, false);
  await workflow.restoreCapability(retained);
  assert.deepEqual(commands, []);
});

test("reconfirming a server-enabled target only sends the capability", async () => {
  const { workflow, media, commands } = makeWorkflow();
  workflow.begin({ alreadyEnabled: true });
  await workflow.cancel();
  assert.deepEqual(commands, []);
  workflow.begin({ alreadyEnabled: true });
  media.replacement.emit("playing");
  assert.equal(await workflow.confirmHeard(), true);
  assert.deepEqual(commands, [
    { type: "set_audio_capability", payload: { browser_audio_usable: true } },
  ]);
});
