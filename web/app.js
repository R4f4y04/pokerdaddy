"use strict";

const $ = (selector) => document.querySelector(selector);
const streetNames = ["Preflop", "Flop", "Turn", "River"];
const boardLengths = [0, 3, 4, 5];
const suits = { c: "♣", d: "♦", h: "♥", s: "♠" };
const suitNames = { c: "clubs", d: "diamonds", h: "hearts", s: "spades" };
const rankNames = { A: "Ace", K: "King", Q: "Queen", J: "Jack", T: "Ten" };
const percent = (value, digits = 1) => (value * 100).toFixed(digits) + "%";
const number = (value) => new Intl.NumberFormat("en").format(value);
const clone = (value) => JSON.parse(JSON.stringify(value));
const initialSeats = (count) => Array.from({ length: count }, (_, i) => ({ id: i + 1, active: true }));

function exampleState() {
  return {
    hero: ["As", "Qs"], board: ["Js", "7d", "2s", "Ts", "2d"],
    street: 0, seats: initialSeats(3), pot: 80, call: 20,
    trials: 200000, mode: "static", workers: 4, seed: "2026", chunk: 1024,
    example: true,
  };
}

let state = exampleState();
let result = null;
let history = [];
let revision = 0;
let debounceTimer;
let analysisRunning = false;
let comparing = false;
let pendingAnalysis = null;
let pickerTarget = null;
let maxWorkers = 8;
let pendingActionLabel = "";
let recordedRuns = [];
let nextRunId = 1;
const computationView = new window.PokerComputationView();

function selectView(view, focusTab = false) {
  const selected = view === "computation" ? "computation" : "hand";
  $("#hand-view").hidden = selected !== "hand";
  $("#computation-view").hidden = selected !== "computation";
  document.querySelectorAll(".app-tab").forEach((tab) => {
    const active = tab.dataset.view === selected;
    tab.classList.toggle("active", active);
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    if (active && focusTab) tab.focus();
  });
  window.history.replaceState(null, "", selected === "computation" ? "#computation" : location.pathname);
  if (selected === "computation") computationView.renderTimeline();
}

document.querySelector(".app-tabs").addEventListener("keydown", (event) => {
  if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
  event.preventDefault();
  const current = $("#computation-tab").getAttribute("aria-selected") === "true";
  const next = event.key === "Home" ? "hand" : event.key === "End" ? "computation" : current ? "hand" : "computation";
  selectView(next, true);
});

function activeOpponents() {
  return state.seats.filter((seat) => seat.active).length;
}

function payload() {
  return {
    hero: state.hero, board: state.board.slice(0, boardLengths[state.street]),
    opponents: activeOpponents(), pot: state.pot, call: state.call,
    trials: state.trials, mode: state.mode, workers: state.workers,
    seed: state.seed, chunk: state.chunk,
  };
}

function cardsComplete() {
  return state.hero.every(Boolean) && state.board.slice(0, boardLengths[state.street]).every(Boolean);
}

function cardName(card) {
  return (rankNames[card[0]] || card[0]) + " of " + suitNames[card[1]];
}

function cardMarkup(card, kind, index, future = false) {
  const label = kind === "hero" ? "your " + (index ? "second" : "first") + " card" : "community card " + (index + 1);
  if (!card || future) {
    return '<button class="playing-card unrevealed' + (future ? ' future' : '') +
      '" data-card-kind="' + kind + '" data-card-index="' + index + '" aria-label="Choose ' + label +
      '"><span class="card-placeholder" aria-hidden="true">' + (future ? "·" : "+") + "</span></button>";
  }
  const red = card[1] === "d" || card[1] === "h";
  return '<button class="playing-card' + (red ? " red" : "") +
    '" data-card-kind="' + kind + '" data-card-index="' + index + '" aria-label="' + cardName(card) + ", change " + label +
    '"><span class="card-rank" aria-hidden="true">' + (card[0] === "T" ? "10" : card[0]) +
    '</span><span class="card-suit" aria-hidden="true">' + suits[card[1]] +
    '</span><span class="card-center-suit" aria-hidden="true">' + suits[card[1]] + "</span></button>";
}

function renderTable() {
  document.querySelectorAll("[data-street]").forEach((button) => {
    const selected = Number(button.dataset.street) === state.street;
    button.classList.toggle("active", selected);
    button.setAttribute("aria-pressed", String(selected));
  });
  $("#street-caption").textContent = ["No community cards yet", "Three cards on the board", "One card to come", "The board is complete"][state.street];
  $("#board-cards").innerHTML = state.board.map((card, index) => cardMarkup(card, "board", index, index >= boardLengths[state.street])).join("");
  $("#hero-cards").innerHTML = state.hero.map((card, index) => cardMarkup(card, "hero", index)).join("");
  $("#opponent-count").value = state.seats.length;
  $("#opponent-seats").innerHTML = state.seats.map((seat) =>
    '<button class="opponent-seat' + (seat.active ? "" : " folded") +
    '" data-seat="' + seat.id + '" aria-label="' + (seat.active ? "Fold opponent " : "Restore opponent ") + seat.id +
    '" aria-pressed="' + !seat.active + '"><span class="seat-icon" aria-hidden="true">♠</span><span>Opp. ' + seat.id +
    (seat.active ? "" : " · folded") + "</span></button>").join("");
  $("#board-message").textContent = activeOpponents() === 0 ? "Everyone else has folded." :
    activeOpponents() + (activeOpponents() === 1 ? " opponent still in" : " opponents still in");
  $("#next-street").hidden = state.street === 3 || activeOpponents() === 0;
  $("#next-street").textContent = (state.example ? "Reveal " : "Add ") + (streetNames[state.street + 1] || "").toLowerCase();
  $("#example-label").hidden = !state.example;
  $("#action-button").disabled = activeOpponents() === 0;
}

function syncInputs() {
  $("#pot-input").value = state.pot;
  $("#call-input").value = state.call;
  $("#trials-input").value = state.trials;
  $("#mode-input").value = state.mode;
  $("#workers-input").value = state.workers;
  $("#seed-input").value = state.seed;
  $("#chunk-input").value = state.chunk;
  $("#workers-input").disabled = state.mode === "serial";
  $("#chunk-field").hidden = state.mode !== "dynamic";
}

function showError(message) {
  $("#error-banner").hidden = !message;
  $("#error-banner").textContent = message || "";
}

function setStatus(text, busy = false) {
  $("#estimate-status").textContent = text;
  $("#estimate-status").classList.toggle("busy", busy);
  $(".equity-panel").classList.toggle("stale", busy);
  computationView.setStatus(text, busy);
  $("#compare-button").disabled = analysisRunning || comparing || !result || result.terminal || !cardsComplete();
}

function clearResults() {
  result = null;
  $("#equity-value").textContent = "—";
  $("#equity-range").textContent = "Complete your cards to calculate equity";
  $("#equity-description").textContent = "Estimated share of the pot";
  $("#made-hand").textContent = "Choose your cards";
  ["#win-value", "#tie-value", "#loss-value", "#ev-value"].forEach((id) => $(id).textContent = "—");
  $("#outcome-bar").querySelectorAll("span").forEach((segment) => segment.style.width = "0%");
  $("#call-verdict").textContent = "Waiting for an estimate.";
  $("#performance-summary").textContent = "Waiting for a complete hand";
  $("#worker-bars").replaceChildren();
  $("#trial-total").textContent = "— trials";
  computationView.clearCurrent();
  setStatus("Choose cards");
}

function renderPrice() {
  const pot = state.pot, call = state.call;
  const valid = Number.isFinite(pot) && Number.isFinite(call) && pot >= 0 && call >= 0 && pot <= 1e12 && call <= 1e12;
  $("#threshold-value").textContent = valid ? percent(call > 0 ? call / (pot + call) : 0) : "—";
  const evNode = $("#ev-value");
  evNode.classList.remove("positive", "negative");
  if (!result || !valid || result.terminal) {
    evNode.textContent = "—";
    $("#call-verdict").textContent = result?.terminal ? "The hand is over. There is no call to make." : "Enter the pot and call amount to compare the price.";
    return;
  }
  const threshold = call > 0 ? call / (pot + call) : 0;
  const ev = result.equity * (pot + call) - call;
  evNode.textContent = (ev >= 0 ? "+" : "−") + Math.abs(ev).toFixed(2);
  evNode.classList.add(ev >= 0 ? "positive" : "negative");
  if (call === 0) $("#call-verdict").textContent = "No chips are needed to continue. This calculation does not compare betting options.";
  else if (threshold >= result.equity_interval.low && threshold <= result.equity_interval.high) {
    $("#call-verdict").textContent = "The call is close within the sampling range. Try more trials.";
  } else {
    $("#call-verdict").textContent = ev >= 0 ? "Your estimated equity is above the call threshold." : "Your estimated equity is below the call threshold.";
  }
}

function renderResult(value) {
  result = value;
  $("#equity-value").textContent = (value.equity * 100).toFixed(1);
  $("#equity-description").textContent = value.terminal ? "You win the pot without a showdown" : "Estimated share of the pot";
  $("#equity-range").textContent = value.terminal ? "All opponents have folded" :
    "95% sampling range: " + percent(value.equity_interval.low) + "–" + percent(value.equity_interval.high);
  $("#win-value").textContent = percent(value.probabilities.win);
  $("#tie-value").textContent = percent(value.probabilities.tie);
  $("#loss-value").textContent = percent(value.probabilities.loss);
  $("#outcome-bar .win-segment").style.width = percent(value.probabilities.win, 5);
  $("#outcome-bar .tie-segment").style.width = percent(value.probabilities.tie, 5);
  $("#outcome-bar .loss-segment").style.width = percent(value.probabilities.loss, 5);
  $("#made-hand").textContent = value.made_hand;
  $("#performance-summary").textContent = value.terminal ? "No simulation needed" :
    value.elapsed_ms.toFixed(0) + " ms · " + value.actual_workers + (value.actual_workers === 1 ? " worker" : " workers");
  $("#trial-total").textContent = number(value.trials_completed) + " trials";
  const max = Math.max(1, ...value.workers.map((worker) => worker.trials));
  $("#worker-bars").innerHTML = value.workers.length ? value.workers.map((worker) =>
    '<div class="worker-row"><span>Worker ' + (worker.id + 1) +
    '</span><div class="worker-track" aria-hidden="true"><div class="worker-fill" style="width:' + (worker.trials / max * 100).toFixed(2) +
    '%"></div></div><span class="worker-detail">' + number(worker.trials) +
    '<span class="worker-time">' + worker.loop_ms.toFixed(1) + " ms · " + worker.barrier_wait_ms.toFixed(1) + " wait</span></span></div>"
  ).join("") : '<p class="empty-history">The remaining player receives the pot.</p>';
  computationView.updateCurrent(value);
  renderPrice();
  setStatus(value.terminal ? "Hand complete" : "Estimated");
}

function rememberHand() {
  const snapshot = clone(state);
  const record = { id: nextRunId++, snapshot, result: clone(result), recordedAt: new Date().toISOString() };
  recordedRuns.push(record);
  recordedRuns = recordedRuns.slice(-32);
  const key = JSON.stringify([snapshot.hero, snapshot.board.slice(0, boardLengths[snapshot.street]),
    snapshot.street, snapshot.seats, snapshot.pot, snapshot.call]);
  if (history.length && history[history.length - 1].key === key) {
    Object.assign(history[history.length - 1], {
      snapshot, equity: result.equity, record,
      action: pendingActionLabel || history[history.length - 1].action,
    });
  } else {
    history.push({ key, snapshot, equity: result.equity, action: pendingActionLabel, record });
    history = history.slice(-12);
  }
  renderHistory();
}

function renderHistory() {
  $("#history-count").textContent = history.length ? history.length + (history.length === 1 ? " recorded moment" : " recorded moments") : "No recorded moments";
  $("#history-list").innerHTML = history.length ? history.slice().reverse().map((entry, reverseIndex) => {
    const opponents = entry.snapshot.seats.filter((seat) => seat.active).length;
    const board = entry.snapshot.board.slice(0, boardLengths[entry.snapshot.street]).join(" ");
    return '<button class="history-row' + (reverseIndex === 0 ? " latest" : "") +
      '" data-history="' + (history.length - 1 - reverseIndex) + '"><span class="history-marker" aria-hidden="true"></span><span>' +
      streetNames[entry.snapshot.street] + '<span class="history-description">' +
      opponents + (opponents === 1 ? " opponent" : " opponents") + (entry.action ? " · " + entry.action : board ? " · " + board : "") +
      "</span></span><strong>" + percent(entry.equity) + "</strong></button>";
  }).join("") : '<p class="empty-history">Your estimates will appear here.</p>';
  computationView.updateRecords(recordedRuns, history);
}

function resetComparison() {
  if (comparing) return;
  computationView.resetComparison();
  $("#comparison-results").innerHTML = '<p class="comparison-placeholder">Run serial, static, and dynamic execution on this exact hand. Three measurements per design, with matching deals.</p>';
}

async function post(path, body) {
  const response = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "The calculation could not finish.");
  return data;
}

function queueAnalysis(actionLabel = "") {
  pendingActionLabel = actionLabel;
  revision += 1;
  const requestedRevision = revision;
  clearTimeout(debounceTimer);
  showError("");
  resetComparison();
  renderPrice();
  if (!cardsComplete()) {
    pendingAnalysis = null;
    clearResults();
    return;
  }
  setStatus("Calculating", true);
  debounceTimer = setTimeout(() => analyze(requestedRevision), 160);
}

async function analyze(requestedRevision) {
  if (requestedRevision !== revision) return;
  if (analysisRunning || comparing) {
    pendingAnalysis = requestedRevision;
    return;
  }
  analysisRunning = true;
  setStatus("Calculating", true);
  try {
    const value = await post("/api/analyze", payload());
    if (requestedRevision === revision) {
      renderResult(value);
      rememberHand();
    }
  } catch (error) {
    if (requestedRevision === revision) {
      clearResults();
      showError(error.message || "Could not reach the local engine. Check that the server is running.");
      setStatus("Check inputs");
    }
  } finally {
    analysisRunning = false;
    if (pendingAnalysis !== null) {
      const next = pendingAnalysis;
      pendingAnalysis = null;
      analyze(next);
    } else if (requestedRevision === revision && result) {
      setStatus(result.terminal ? "Hand complete" : "Estimated");
    }
  }
}

function openPicker(kind, index) {
  if (kind === "board" && index >= boardLengths[state.street]) {
    state.street = index < 3 ? 1 : index === 3 ? 2 : 3;
    renderTable();
    queueAnalysis();
  }
  pickerTarget = { kind, index };
  renderPicker();
  if (!$("#card-picker").open) $("#card-picker").showModal();
}

function renderPicker() {
  const { kind, index } = pickerTarget;
  $("#picker-title").textContent = kind === "hero" ? "Your " + (index ? "second" : "first") + " card" :
    index < 3 ? "Flop card " + (index + 1) : index === 3 ? "The turn" : "The river";
  const selected = state[kind][index];
  const used = new Set([...state.hero, ...state.board.slice(0, boardLengths[state.street])].filter(Boolean));
  if (selected) used.delete(selected);
  $("#deck-grid").innerHTML = ["c", "d", "h", "s"].map((suit) =>
    [..."AKQJT98765432"].map((rank) => {
      const card = rank + suit;
      return '<button class="deck-card' + (suit === "d" || suit === "h" ? " red" : "") +
        (card === selected ? " selected" : "") + '" data-deck-card="' + card +
        '" aria-label="' + cardName(card) + '"' + (used.has(card) ? " disabled" : "") +
        '><span aria-hidden="true">' + (rank === "T" ? "10" : rank) + '</span><span aria-hidden="true">' + suits[suit] + "</span></button>";
    }).join("")
  ).join("");
  $("#clear-card").disabled = !selected;
}

function setCard(card) {
  const { kind, index } = pickerTarget;
  state[kind][index] = card;
  state.example = false;
  // Future, unrevealed placeholders must not quietly reserve a selected card.
  if (card) state.board.forEach((future, i) => {
    if (i >= boardLengths[state.street] && future === card) state.board[i] = null;
  });
  renderTable();
  queueAnalysis();
  const missing = kind === "hero" ? state.hero.findIndex((value) => !value) :
    state.board.slice(0, boardLengths[state.street]).findIndex((value) => !value);
  if (card && missing !== -1) {
    pickerTarget.index = missing;
    renderPicker();
  } else $("#card-picker").close();
}

document.addEventListener("click", (event) => {
  const viewButton = event.target.closest("[data-view]");
  if (viewButton) selectView(viewButton.dataset.view, !viewButton.classList.contains("app-tab"));
  const card = event.target.closest("[data-card-kind]");
  if (card) openPicker(card.dataset.cardKind, Number(card.dataset.cardIndex));
  const deckCard = event.target.closest("[data-deck-card]");
  if (deckCard) setCard(deckCard.dataset.deckCard);
  const street = event.target.closest("[data-street]");
  if (street) {
    state.street = Number(street.dataset.street);
    renderTable();
    queueAnalysis();
  }
  const seatButton = event.target.closest("[data-seat]");
  if (seatButton) {
    const seat = state.seats.find((entry) => entry.id === Number(seatButton.dataset.seat));
    seat.active = !seat.active;
    renderTable();
    queueAnalysis();
  }
  const historyButton = event.target.closest("[data-history]");
  if (historyButton) {
    state = clone(history[Number(historyButton.dataset.history)].snapshot);
    state.workers = Math.min(state.workers, maxWorkers);
    renderTable();
    syncInputs();
    queueAnalysis();
  }
});

$("#next-street").addEventListener("click", () => {
  state.street = Math.min(3, state.street + 1);
  renderTable();
  queueAnalysis();
  const missing = state.board.slice(0, boardLengths[state.street]).findIndex((card) => !card);
  if (missing !== -1) openPicker("board", missing);
});
$("#opponent-count").addEventListener("change", (event) => {
  state.seats = initialSeats(Number(event.target.value));
  renderTable();
  queueAnalysis();
});
$("#example-button").addEventListener("click", () => {
  state = exampleState();
  state.workers = Math.min(state.workers, maxWorkers);
  history = [];
  recordedRuns = [];
  nextRunId = 1;
  renderTable();
  syncInputs();
  renderHistory();
  queueAnalysis();
});
$("#new-button").addEventListener("click", () => {
  const settings = { trials: state.trials, workers: state.workers, mode: state.mode, seed: state.seed, chunk: state.chunk };
  state = { ...exampleState(), ...settings, hero: [null, null], board: Array(5).fill(null), example: false };
  history = [];
  recordedRuns = [];
  nextRunId = 1;
  renderTable();
  syncInputs();
  renderHistory();
  queueAnalysis();
});
for (const [selector, key] of [
  ["#pot-input", "pot"], ["#call-input", "call"], ["#trials-input", "trials"],
  ["#mode-input", "mode"], ["#workers-input", "workers"], ["#seed-input", "seed"], ["#chunk-input", "chunk"],
]) {
  $(selector).addEventListener("change", (event) => {
    state[key] = key === "seed" || key === "mode" ? event.target.value : event.target.value === "" ? NaN : Number(event.target.value);
    $("#workers-input").disabled = state.mode === "serial";
    $("#chunk-field").hidden = state.mode !== "dynamic";
    queueAnalysis();
  });
}
$("#close-picker").addEventListener("click", () => $("#card-picker").close());
$("#clear-card").addEventListener("click", () => setCard(null));
$("#action-button").addEventListener("click", () => {
  $("#action-player").innerHTML = state.seats.filter((seat) => seat.active).map((seat) =>
    '<option value="' + seat.id + '">Opponent ' + seat.id + "</option>").join("") + '<option value="hero">You</option>';
  $("#action-call").value = state.call;
  $("#action-chips").value = state.call || 20;
  $("#action-dialog").showModal();
});
$("#close-action").addEventListener("click", () => $("#action-dialog").close());
$("#action-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const chips = Number($("#action-chips").value);
  const amountToCall = Number($("#action-call").value);
  if (!Number.isFinite(chips) || !Number.isFinite(amountToCall) || chips < 0 || amountToCall < 0 ||
      !Number.isFinite(state.pot) || state.pot + chips > 1e12) {
    showError("Enter valid chip amounts. The resulting pot must not exceed 1,000,000,000,000.");
    return;
  }
  const actor = $("#action-player").value === "hero" ? "You" : "Opp. " + Number($("#action-player").value);
  const verb = { bet: "bet", raise: "raised", call: "called" }[$("#action-type").value];
  state.pot += chips;
  state.call = amountToCall;
  syncInputs();
  $("#action-dialog").close();
  queueAnalysis(actor + " " + verb + " " + number(chips));
});
$("#card-picker").addEventListener("click", (event) => {
  if (event.target === $("#card-picker")) {
    const bounds = event.target.getBoundingClientRect();
    if (event.clientX < bounds.left || event.clientX > bounds.right || event.clientY < bounds.top || event.clientY > bounds.bottom) event.target.close();
  }
});

$("#compare-button").addEventListener("click", async () => {
  if (!result || analysisRunning || comparing) return;
  comparing = true;
  computationView.resetComparison();
  const comparedRevision = revision;
  const button = $("#compare-button");
  button.textContent = "Measuring…";
  setStatus("Comparing", true);
  $("#comparison-results").innerHTML = '<p class="comparison-placeholder">Running three measurements per design. This can take a few seconds.</p>';
  try {
    const comparison = await post("/api/compare", payload());
    if (comparedRevision === revision) {
      computationView.showComparison(comparison);
    } else $("#comparison-results").innerHTML = '<p class="comparison-placeholder">The hand changed. Run a new comparison for the current state.</p>';
  } catch (error) {
    $("#comparison-results").replaceChildren();
    const message = document.createElement("p");
    message.className = "comparison-placeholder";
    message.textContent = error.message;
    $("#comparison-results").append(message);
  } finally {
    comparing = false;
    button.textContent = "Run comparison";
    if (pendingAnalysis !== null) {
      const next = pendingAnalysis;
      pendingAnalysis = null;
      analyze(next);
    } else setStatus(result?.terminal ? "Hand complete" : "Estimated");
  }
});

async function start() {
  selectView(location.hash === "#computation" ? "computation" : "hand");
  renderTable();
  syncInputs();
  try {
    const response = await fetch("/api/info");
    if (!response.ok) throw new Error("Could not reach the local engine.");
    const info = await response.json();
    maxWorkers = info.max_workers;
    const choices = [...new Set([1, 2, 4, 8, maxWorkers].filter((value) => value <= maxWorkers))].sort((a, b) => a - b);
    $("#workers-input").innerHTML = choices.map((value) => "<option>" + value + "</option>").join("");
    state.workers = Math.min(4, maxWorkers);
    syncInputs();
    queueAnalysis();
  } catch (error) {
    clearResults();
    showError("Could not reach the local engine. Start the app with python server.py, then open its local address.");
  }
}
start();
