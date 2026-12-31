"use strict";
const $ = id => document.getElementById(id);
const queue = JSON.parse($("player").dataset.queue);
const audio = document.querySelector("audio");
const media = navigator.mediaSession;
let index = 0, wanted = false, generation = 0, attempts = 0, retryTimer, watchdog;
let resumeAt = 0, pendingSeek = null, checkpoint = 0, dragging = false, failed = false;
const seconds = () => Number.isFinite(audio.duration) ? audio.duration : queue[index].seconds;
const time = n => Math.floor(n / 60) + ":" + String(Math.floor(n % 60)).padStart(2, "0");
const message = text => $("status").textContent = text;

// Temporary engineering traces. No titles, listener IDs, URLs or cookies.
const run = Array.from(crypto.getRandomValues(new Uint8Array(8)), n => n.toString(16).padStart(2, "0")).join("");
const browser = navigator.userAgent.match(/(Firefox|Chrome)\/(\d+)/);
const events = [];
let sequence = 0, upload, lastSaved = 0;
async function flush(leaving = false) {
    clearTimeout(upload);
    const through = sequence;
    const body = JSON.stringify([run, browser?.[1] || "Other", Number(browser?.[2] || 0), events]);
    let issue = "No response. Reopen this panel to resend.";
    try {
        // Reserve keepalive for leaving the page. A lost connection must not
        // leave routine snapshots waiting indefinitely on the old network.
        const result = await fetch("/events", {
            method:"POST", body, keepalive:leaving,
            signal: AbortSignal.timeout?.(12000)
        });
        if (result.ok) {
            lastSaved = Math.max(lastSaved, through);
            if (through === sequence) $("offline").textContent = "";
        } else issue = "Server returned HTTP " + result.status + ".";
        if (result.status === 401) message("Session expired. Reopen the player to sign in.");
    } catch { /* The next event sends the complete bounded snapshot. */ }
    if (through === sequence) {
        $("delivery").textContent = lastSaved === sequence ? "Trace saved." : "Trace pending. " + issue;
    }
}
function record(event, detail = 0) {
    events.push([++sequence, Date.now(), event, index + 1, Math.round(audio.currentTime * 1000), document.hidden, detail]);
    if (events.length > 256) events.shift();
    try { localStorage.setItem("mp03-recent", JSON.stringify(events)); } catch { /* storage optional */ }
    $("events").textContent = events.slice(-12).map(([,stamp,name,num,pos,hidden]) =>
        new Date(stamp).toISOString().slice(11,19) + " UTC · " + num + " · " + time(pos/1000) + " " + name + (hidden ? " (hidden)" : "")
    ).join("\n");
    if (document.hidden || event === "pagehide") void flush(event === "pagehide");
    else {
        clearTimeout(upload);
        upload = setTimeout(flush, 250);
    }
}
$("delivery").closest("details").ontoggle = e => { if (e.target.open) void flush(); };
function render() {
    const duration = seconds();
    $("seek").max = duration;
    if (!dragging) $("seek").value = pendingSeek ?? audio.currentTime;
    $("elapsed").textContent = time(Number($("seek").value));
    $("length").textContent = time(duration);
    $("toggle").textContent = wanted ? "Pause" : failed ? "Retry" : "Play";
    $("prev").disabled = index === 0;
    $("next").disabled = index === queue.length - 1;
}
function reportPosition() {
    if (!media?.setPositionState || !(seconds() > 0)) return;
    try {
        media.setPositionState({duration:seconds(), playbackRate:audio.playbackRate,
            position:Math.min(seconds(), Math.max(0, audio.currentTime))});
    } catch { /* Some Android browsers expose only a subset. */ }
}
function state(value) {
    if (media) {
        try { media.playbackState = value; } catch { /* optional */ }
    }
    render();
}
function cancelTimers() {
    clearTimeout(retryTimer);
    clearTimeout(watchdog);
    retryTimer = null;
}
function pause() {
    generation++;
    wanted = false;
    cancelTimers();
    audio.pause();
    record("pause");
    message("Paused");
    state("paused");
}
// This watchdog only recovers stalled delivery. Only ended advances the queue.
function watch() {
    clearTimeout(watchdog);
    if (!wanted || retryTimer) return;
    const start = audio.currentTime;
    watchdog = setTimeout(() => {
        if (wanted && !audio.ended && audio.currentTime === start) recover();
    }, 15000);
}
function recover() {
    if (!wanted || retryTimer) return;
    generation++;
    clearTimeout(watchdog);
    audio.pause();
    failed = true;
    if (attempts >= 3) {
        wanted = false;
        record("exhausted");
        message("Unable to load this track. Check your connection or sign-in, then tap Retry.");
        state("paused");
        return;
    }
    const delay = [2000, 5000, 10000][attempts++];
    message("Track unavailable or connection interrupted. Retrying here in " + delay / 1000 + " seconds…");
    record("retry", attempts);
    retryTimer = setTimeout(reload, delay);
}
function reload() {
    cancelTimers();
    if (!wanted) return;
    pendingSeek = resumeAt;
    audio.load();
    start();
}
function start() {
    const request = ++generation;
    wanted = true;
    message("Loading…");
    render();
    watch();
    audio.play().catch(error => {
        if (request !== generation || !wanted) return;
        record("rejected", error.name === "NotAllowedError" ? 1 : 0);
        if (error.name !== "NotAllowedError") {
            recover();
            return;
        }
        cancelTimers();
        wanted = false;
        message("Browser paused playback. Tap Play to continue.");
        state("paused");
    });
}
function play() {
    if (wanted) return;
    attempts = 0;
    wanted = true;
    if (audio.ended && !failed) select(0, "play");
    else if (failed || audio.error) reload();
    else start();
}
function select(target, reason, detail = 0) {
    if (target < 0 || target >= queue.length) return;
    cancelTimers();
    generation++;
    index = target;
    dragging = failed = false;
    checkpoint = attempts = resumeAt = 0;
    pendingSeek = null;
    const track = queue[index];
    $("title").textContent = track.title;
    $("by").textContent = track.artist;
    $("position").textContent = "Track " + (index + 1) + " of " + queue.length;
    if (media && window.MediaMetadata) {
        try { media.metadata = new MediaMetadata({artist:track.artist, title:track.title}); } catch { /* optional */ }
    }
    audio.src = "/audio/" + (index + 1);
    audio.load();
    record(reason, detail);
    if (wanted) start();
    else {
        state("paused");
        message("Ready. Tap Play to start.");
    }
}
function seek(position) {
    if (!Number.isFinite(position)) return;
    dragging = false;
    resumeAt = Math.max(0, Math.min(position,seconds()));
    if (audio.readyState && !audio.error) audio.currentTime = resumeAt;
    else pendingSeek = resumeAt;
    record("seek");
    render();
}
audio.onloadedmetadata = () => {
    // On Android a new track can load without a corresponding online event.
    $("offline").textContent = "";
    if (pendingSeek !== null) {
        audio.currentTime = Math.min(pendingSeek, seconds());
        pendingSeek = null;
    }
    record("loaded");
    render();
    reportPosition();
};
audio.onplay = () => record("play");
audio.onplaying = () => {
    if (!wanted) return;
    failed = false;
    cancelTimers();
    record("playing");
    state("playing");
    reportPosition();
    message("Playing");
};
audio.ontimeupdate = () => {
    if (!audio.error && !audio.ended && !audio.seeking && pendingSeek === null && audio.readyState) {
        resumeAt = audio.currentTime;
        if (Math.abs(resumeAt - checkpoint) >= 60) {
            checkpoint = resumeAt;
            record("progress");
            reportPosition();
        }
    }
    render();
};
audio.onseeked = () => { record("seeked"); reportPosition(); };
audio.onpause = () => {
    if (audio.paused && wanted && !audio.ended && !audio.error && !retryTimer && audio.readyState) {
        record("interruption");
        pause();
    }
};
audio.onended = () => {
    if (!audio.ended || !wanted) return;
    if (audio.error || audio.currentTime + 1 < queue[index].seconds) {
        record("interruption");
        recover();
        return;
    }
    cancelTimers();
    record("ended");
    if (index + 1 < queue.length) select(index + 1, "auto");
    else {
        wanted = false;
        record("done");
        state("none");
        message("Queue finished. Tap Play to start again.");
    }
};
audio.onerror = () => {
    if (!audio.error) return;
    failed = true;
    record("error", audio.error.code);
    if (wanted) recover();
    else {
        message("Track unavailable. Check your connection, then tap Retry.");
        render();
    }
};
for (const event of ["waiting","stalled"]) audio.addEventListener(event, () => {
    record(event);
    if (wanted && !retryTimer && audio.readyState < 3) {
        message("Buffering…");
        watch();
    }
});
$("toggle").onclick = () => wanted ? pause() : play();
const previous = () => select(index - 1, "previous");
const next = () => select(index + 1, "next");
$("prev").onclick = previous;
$("next").onclick = next;
$("seek").oninput = () => { dragging = true; render(); };
$("seek").onchange = () => seek(Number($("seek").value));
const actions = {
    play, pause, previoustrack:previous, nexttrack:next,
    seekto: e => seek(e.seekTime),
    seekforward: e => seek(audio.currentTime + (e.seekOffset || 10)),
    seekbackward: e => seek(audio.currentTime - (e.seekOffset || 10)),
    stop: () => { pause(); seek(0); record("stop"); }
};
let supported = 0;
Object.entries(actions).forEach(([name,handler],bit) => {
    try {
        if (media?.setActionHandler) {
            media.setActionHandler(name,handler);
            supported |= 1 << bit;
        }
    } catch { /* An unavailable hardware action must not block playback. */ }
});
window.onoffline = () => {
    $("offline").textContent = "Connection lost. Buffered music can still play.";
    record("offline");
};
window.ononline = () => {
    $("offline").textContent = "";
    record("online");
    if (wanted && retryTimer) reload();
};
document.onvisibilitychange = () => record(document.hidden ? "hidden" : "visible");
for (const event of ["freeze","resume"]) document.addEventListener(event, () => record(event));
for (const event of ["pageshow","pagehide"]) window.addEventListener(event, () => record(event));
select(0,"open",supported);
