const svgNamespace = "http://www.w3.org/2000/svg";
const plot = { left: 37, right: 286, top: 13, bottom: 74 };
const categories = ["artist", "title", "both"];
const boundaryNumber = new Intl.NumberFormat("en-US", {
  maximumSignificantDigits: 6,
  useGrouping: false,
});

function formatBoundary(value) {
  const number = Number(value);
  if (number !== 0 && (number < 0.001 || number >= 1e6)) return number.toExponential(4);
  const formatted = boundaryNumber.format(number);
  return Number(formatted) === number ? formatted : `≈${formatted}`;
}

function graphX(rules, elapsed) {
  return plot.left + (plot.right - plot.left) * (elapsed / rules.duration_seconds);
}

function graphY(rules, multiplier) {
  const range = rules.maximum_multiplier - rules.minimum_multiplier;
  return range > 0
    ? plot.top + (plot.bottom - plot.top) * (rules.maximum_multiplier - multiplier) / range
    : plot.top;
}

export function scoringPosition(rules, elapsedSeconds) {
  const { duration_seconds: duration, plateau_end_seconds: plateauEnd,
    maximum_multiplier: maximum, timeout_multiplier: atTimeout } = rules;
  const elapsed = Math.min(duration, Math.max(0, elapsedSeconds));
  let multiplier = maximum;
  if (elapsed === duration) multiplier = atTimeout;
  else if (elapsed > plateauEnd) {
    multiplier += (atTimeout - maximum) * ((elapsed - plateauEnd) / (duration - plateauEnd));
  }
  return {
    x: graphX(rules, elapsed),
    y: graphY(rules, multiplier),
    multiplier,
    remaining: duration - elapsed,
  };
}

export function previewPoints({ initial_points: initial, drop_times: drops }, elapsed) {
  const nextDrop = drops.findIndex((time) => time > elapsed);
  return initial - (nextDrop === -1 ? drops.length : nextDrop);
}

export function drawScoringGraph(svg, rules, plateauPercent) {
  const labeledTimeAxis = plateauPercent !== undefined;
  const document = svg.ownerDocument;
  const element = (tag, attributes, text) => {
    const node = document.createElementNS(svgNamespace, tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const reference = (x1, y1, x2, y2) =>
    element("line", { x1, y1, x2, y2, class: "scoring-reference" });
  const { duration_seconds: duration, plateau_end_seconds: plateauEnd,
    maximum_multiplier: maximum, minimum_multiplier: minimum } = rules;
  const group = svg.querySelector(".scoring-geometry");
  const start = scoringPosition(rules, 0);
  const plateauX = graphX(rules, plateauEnd);
  const end = scoringPosition(rules, duration);
  const yLevels = maximum === minimum ? [maximum] : [maximum, minimum];
  const nodes = [];
  for (const multiplier of yLevels) {
    const y = graphY(rules, multiplier);
    const label = `${multiplier}×`;
    nodes.push(reference(plot.left, y, plot.right, y));
    nodes.push(element("text", { x: plot.left - 6, y, "text-anchor": "end",
      "dominant-baseline": "central", class: "scoring-multiplier-label",
      ...(label.length > 3 ? { textLength: 29, lengthAdjust: "spacingAndGlyphs" } : {}),
    }, label));
  }
  const xLevels = [...new Set([start.x, plateauX, end.x])];
  for (const x of xLevels) nodes.push(reference(x, plot.top, x, plot.bottom));
  nodes.push(element("path", {
    d: `M ${start.x} ${start.y} L ${plateauX} ${start.y} L ${end.x} ${end.y}`,
    class: "scoring-curve-line",
  }));
  if (labeledTimeAxis) {
    const timeLabel = (x, y, anchor, time, percent) => element("text", {
      x, y, "text-anchor": anchor, class: "scoring-time-label",
    }, `${formatBoundary(time)}s (${formatBoundary(percent)}%)`);
    nodes.push(timeLabel(start.x, 94, "start", 0, 0));
    if (plateauEnd > 0 && plateauEnd < duration) {
      // Keep the intermediate label in bounds even when the tick is near an edge.
      const labelX = Math.min(220, Math.max(80, plateauX));
      nodes.push(timeLabel(labelX, -6, "middle", plateauEnd, plateauPercent));
      nodes.push(element("path", {
        d: `M ${plateauX} 11 L ${labelX} -2`,
        class: "scoring-plateau-tick",
      }));
    }
    nodes.push(timeLabel(end.x, 94, "end", duration, 100));
  }
  group.replaceChildren(...nodes);
}

export class LiveScoring {
  constructor(panel) {
    this.panel = panel;
    this.svg = panel.querySelector("svg");
    this.marker = panel.querySelector("circle");
    this.values = Object.fromEntries(
      Array.from(panel.querySelectorAll("[data-score-value]"), (node) => [node.dataset.scoreValue, node]),
    );
    this.frame = null;
  }

  receive(state) {
    const roundId = state.current_round?.round_id;
    const roundKey = state.active && roundId ? `${state.game_session_id}/${roundId}` : null;
    if (roundKey !== this.roundKey) {
      this.stop();
      this.roundKey = roundKey;
      this.shown = false;
      this.lockedOut = false;
      this.started = null;
    }
    const sample = state.playback_elapsed_seconds;
    this.rules = state.scoring;
    this.drops = state.current_round?.point_drops;
    if (state.state === "playing" && Number.isFinite(sample)) {
      const estimatedStart = performance.now() - Math.max(0, sample) * 1000;
      // A later update can improve the delivery estimate without moving the dot backward.
      this.started = Math.min(this.started ?? estimatedStart, estimatedStart);
    }
  }

  render(eligible, reserveSpace = false) {
    const visible = eligible && !this.lockedOut && this.started != null && !!this.rules && !!this.drops;
    if (visible && !this.shown) {
      drawScoringGraph(this.svg, this.rules);
      this.shown = true;
    }
    const retainHeight = this.shown && (reserveSpace || (eligible && this.lockedOut));
    this.panel.hidden = !visible && !retainHeight;
    this.panel.classList.toggle("is-live", visible);
    if (!visible) this.stop();
    else if (this.frame === null) this.update(performance.now());
  }

  lockOut() {
    this.lockedOut = true;
  }

  stop() {
    if (this.frame !== null) cancelAnimationFrame(this.frame);
    this.frame = null;
  }

  update(now) {
    const elapsed = Math.max(0, (now - this.started) / 1000);
    const position = scoringPosition(this.rules, elapsed);
    this.marker.setAttribute("cx", position.x);
    this.marker.setAttribute("cy", position.y);
    const write = (key, value) => {
      const node = this.values[key];
      if (node.textContent !== value) node.textContent = value;
    };
    for (const choice of categories) {
      write(choice, position.remaining > 0 ? String(previewPoints(this.drops[choice], elapsed)) : "—");
    }
    write("multiplier", `${position.multiplier.toFixed(2)}×`);
    write("remaining", `${(Math.ceil(position.remaining * 10) / 10).toFixed(1)}s`);
    this.frame = position.remaining > 0 ? requestAnimationFrame((time) => this.update(time)) : null;
  }
}
