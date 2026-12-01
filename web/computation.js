(function () {
  "use strict";
  const $ = (selector) => document.querySelector(selector);
  const A = window.PokerAnalytics;
  const count = (value) => new Intl.NumberFormat("en").format(value);
  const compact = (value) => new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 }).format(value);
  const pct = (value, digits = 1) => (value * 100).toFixed(digits) + "%";
  const escape = (value) => String(value).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
  const street = (value) => ({ 0: "Preflop", 3: "Flop", 4: "Turn", 5: "River" }[value.scenario.board.length]);
  const modeName = (mode) => ({ serial: "Serial", static: "Static", dynamic: "Dynamic" }[mode]);
  const suit = { c: "♣", d: "♦", h: "♥", s: "♠" };

  function cards(values) {
    return values.map((card) => '<span class="mini-card' + ("dh".includes(card[1]) ? " red" : "") + '">' +
      escape((card[0] === "T" ? "10" : card[0]) + suit[card[1]]) + "</span>").join("");
  }

  class ComputationView {
    constructor() {
      this.records = [];
      this.history = [];
      this.selectedId = null;
      this.comparison = null;
      window.addEventListener("resize", () => this.renderTimeline());
      $("#calculation-run").addEventListener("change", (event) => {
        this.selectedId = event.target.value === "latest" ? null : Number(event.target.value);
        this.renderSelected();
        this.renderTimeline();
      });
      $("#export-run").addEventListener("click", () => this.export());
      $("#equity-timeline").addEventListener("click", (event) => {
        const button = event.target.closest("[data-inspect-run]");
        if (!button) return;
        this.selectedId = Number(button.dataset.inspectRun);
        $("#calculation-run").value = this.selectedId;
        this.renderSelected();
        this.renderTimeline();
        $(".calculation-section").scrollIntoView({ block: "start" });
      });
    }

    setStatus(text, busy) {
      $("#lab-status").textContent = text;
      $("#lab-status").classList.toggle("busy", busy);
      $(".lab-current").classList.toggle("stale", busy);
      $(".lab-current").setAttribute("aria-busy", String(busy));
    }

    clearCurrent() {
      for (const id of ["lab-trials", "lab-elapsed", "lab-throughput", "lab-workers"]) $("#" + id).textContent = "—";
      $("#lab-hand-context").textContent = "Complete your cards in Hand review to run a simulation.";
      $("#worker-timing").innerHTML = '<p class="empty-history">No current worker measurements.</p>';
    }

    updateCurrent(value) {
      const n = value.trials_completed;
      $("#lab-trials").textContent = count(n);
      $("#lab-elapsed").textContent = value.elapsed_ms.toFixed(1) + " ms";
      $("#lab-throughput").textContent = n ? compact(value.trials_per_second) : "—";
      $("#lab-workers").textContent = value.actual_workers;
      $("#lab-hand-context").innerHTML =
        '<span class="context-street">' + street(value) + '</span><span class="context-cards">' +
        cards(value.scenario.hero) + '<span class="context-divider">/</span>' +
        (value.scenario.board.length ? cards(value.scenario.board) : '<span class="context-empty">Empty board</span>') +
        '</span><span class="context-opponents">' + value.scenario.opponents + " active opponents</span>";
      const maximum = Math.max(1e-9, ...value.workers.map((worker) => worker.loop_ms + worker.barrier_wait_ms));
      $("#worker-timing").innerHTML = value.workers.length ? value.workers.map((worker) =>
        '<div class="worker-timing-row"><span>Worker ' + (worker.id + 1) +
        '</span><div class="timing-track" aria-hidden="true"><span class="timing-loop" style="width:' +
        (worker.loop_ms / maximum * 100).toFixed(3) + '%"></span><span class="timing-wait" style="width:' +
        (worker.barrier_wait_ms / maximum * 100).toFixed(3) + '%"></span></div><span class="timing-values">' +
        worker.loop_ms.toFixed(1) + ' <span class="wait-number">+ ' + worker.barrier_wait_ms.toFixed(1) + " ms</span></span></div>"
      ).join("") : '<p class="empty-history">No worker team was needed.</p>';
    }

    updateRecords(runs, history) {
      const combined = new Map(runs.map((record) => [record.id, record]));
      for (const item of history) if (item.record) combined.set(item.record.id, item.record);
      this.records = [...combined.values()].sort((a, b) => a.id - b.id);
      this.history = history;
      if (this.selectedId !== null && !combined.has(this.selectedId)) this.selectedId = null;
      $("#calculation-run").innerHTML = '<option value="latest">Latest estimate · follows new runs</option>' +
        this.records.slice().reverse().map((record) => {
          const value = record.result;
          return '<option value="' + record.id + '">Run ' + record.id + " · " + street(value) + " · " +
            value.scenario.opponents + " opp. · " + modeName(value.mode) + " · " + compact(value.trials_completed) + " trials</option>";
        }).join("");
      $("#calculation-run").value = this.selectedId === null ? "latest" : this.selectedId;
      this.renderSelected();
      this.renderTimeline();
    }

    selected() {
      return this.records.find((record) => record.id === this.selectedId) || this.records[this.records.length - 1];
    }

    renderSelected() {
      const record = this.selected();
      $("#export-run").disabled = !record;
      if (!record) {
        $("#calculation-report").innerHTML = '<p class="comparison-placeholder">Complete a hand to inspect its inputs, outcome counts, and formulas.</p>';
        return;
      }
      const value = record.result;
      let facts;
      try {
        facts = A.facts(value);
      } catch (error) {
        $("#calculation-report").textContent = error.message;
        $("#export-run").disabled = true;
        return;
      }
      const identity = '<p class="record-identity">' + street(value) + ' · Run ' + record.id + " · " +
        modeName(value.mode) + " · " + value.actual_workers + " workers · Seed " + escape(value.scenario.seed) +
        (this.selectedId === null ? " · Latest estimate" : " · Recorded estimate; current hand unchanged") + "</p>";
      const known = '<div class="known-cards"><span>Your cards</span><div>' + cards(value.scenario.hero) +
        '</div><span>Known board</span><div>' + (value.scenario.board.length ? cards(value.scenario.board) : "None yet") + "</div></div>";
      if (facts.terminal) {
        $("#calculation-report").innerHTML = identity + known +
          '<p class="calculation-narrative">All opponents had folded at this recorded state. The pot is awarded to you directly: <strong>100% equity</strong>. The engine ran <strong>0 simulations</strong> and ranked <strong>0 simulated hands</strong>. This result comes from the terminal poker rule, so no sampling formula or call decision is needed.</p>';
        return;
      }
      const s = facts.space;
      const n = facts.trials;
      const formulaTerms = facts.terms.map((term) =>
        count(term.count) + (term.players > 1 ? " / " + term.players : "")).join(" + ") || "0";
      const splitExplanation = facts.terms.filter((term) => term.players > 1).map((term) =>
        count(term.count) + " " + term.players + "-way splits").join("; ");
      const possibilityFactors = ["C(" + s.unseen + ", " + s.missingBoard + ")",
        ...s.opponentFactors.map((factor) => "C(" + factor.available + ", 2)")].join(" × ");
      const call = value.call_analysis;
      const command = 'pokerdaddy --hero "' + value.scenario.hero.join(" ") + '"' +
        (value.scenario.board.length ? ' --board "' + value.scenario.board.join(" ") + '"' : "") +
        " --opponents " + value.scenario.opponents + " --trials " + n + " --mode " + value.mode +
        " --threads " + value.requested_workers + " --seed " + value.scenario.seed +
        (value.mode === "dynamic" ? " --chunk " + value.chunk_size : "");
      $("#calculation-report").innerHTML = identity + known +
        '<p class="calculation-narrative">For this recorded ' + street(value).toLowerCase() + " estimate, " +
        (2 + value.scenario.board.length) + " cards were known and <strong>" + s.unseen +
        " were unseen</strong>. Each trial filled <strong>" + s.missingBoard + " missing board " +
        (s.missingBoard === 1 ? "card" : "cards") + "</strong> and <strong>" + s.opponentCards +
        " hidden opponent cards</strong> without replacement, then compared the best five-card hands.</p>" +
        '<dl class="calculation-facts"><div><dt>Trials completed</dt><dd>' + count(n) +
        '</dd></div><div><dt>Simulated hands ranked</dt><dd>' + count(n) + " × " + (value.scenario.opponents + 1) +
        " = " + count(facts.handsEvaluated) + '</dd></div><div><dt>Possible final deals</dt><dd>' +
        count(s.finalDeals) + "</dd></div></dl>" +
        '<p class="model-note sampling-note">Trials are random samples, with repeats possible across trials. The possible-deal count is theoretical; it is not a count of unique deals visited.</p>' +
        '<div class="calculation-columns"><div><h3>Showdown counts</h3><table class="calculation-table"><thead><tr><th>Outcome</th><th>Count</th><th>Probability</th></tr></thead><tbody>' +
        [["Outright win", value.counts.wins], ["Tie for best", value.counts.ties], ["Loss", value.counts.losses]].map(([label, total]) =>
          "<tr><td>" + label + "</td><td>" + count(total) + "</td><td>" + count(total) + " / " + count(n) +
          " = " + pct(total / n, 3) + "</td></tr>").join("") +
        '</tbody></table><p class="model-note">The three counts sum to ' + count(n) + " trials." +
        (splitExplanation ? " Ties include " + splitExplanation + "." : "") +
        '</p></div><div class="equity-calculation"><h3>Equity includes your split shares</h3><p class="calculation-equation">(' +
        formulaTerms + ") / " + count(n) + " × 100 = <strong>" + pct(value.equity, 3) +
        '</strong></p><p class="model-note">An outright win contributes one pot. A tie with k total winners contributes 1/k of the pot.</p><h3 class="sampling-heading">Sampling uncertainty</h3><p class="calculation-equation">ε = √(ln(40) / (2 × ' +
        count(n) + ")) = " + (facts.margin * 100).toFixed(3) +
        ' percentage points</p><p class="model-note">The conservative 95% range is ' +
        pct(value.equity_interval.low, 3) + "–" + pct(value.equity_interval.high, 3) +
        ". This measures sampling uncertainty under the random-opponent model.</p></div></div>" +
        (call ? '<div class="call-calculation"><h3>The call calculation for this recorded state</h3><p class="calculation-equation">' +
          (call.amount_to_call === 0 ? "No chips are required to continue; the call threshold is 0%." : "Break-even = " +
          count(call.amount_to_call) + " / (" + count(call.pot_before_call) + " + " + count(call.amount_to_call) +
          ") = " + pct(call.break_even_equity, 3)) +
          '</p><p class="calculation-equation">Call EV = ' + value.equity + " × (" +
          count(call.pot_before_call) + " + " + count(call.amount_to_call) + ") − " + count(call.amount_to_call) +
          " = " + call.expected_chip_value.toFixed(3) + ' chips</p><p class="model-note">Displayed equity is rounded; EV uses full engine precision. One pot, no fees, no further betting.</p></div>' : "") +
        '<details class="calculation-detail"><summary>How the possible-deal count is calculated</summary><p class="calculation-equation">' +
        possibilityFactors + " = " + count(s.finalDeals) +
        '</p><p class="model-note">C(n, k) chooses k cards from n. Missing board cards and each opponent’s private pair are unordered; opponent seats are distinct. Unknown folded cards are marginalized under the uniform model.</p></details>' +
        '<details class="calculation-detail"><summary>Reproduce this simulation</summary><code class="reproduce-command">' +
        escape(command) + '</code><p class="model-note">Run the compiled executable with these arguments. Identical seeds and trial counts reproduce the same deals across serial, static, and dynamic execution.</p></details>';
    }

    renderTimeline() {
      const entries = this.history.filter((item) => item.record);
      if (!entries.length) {
        $("#equity-timeline").innerHTML = '<p class="comparison-placeholder">Recorded equity estimates will appear here.</p>';
        return;
      }
      const width = Math.max(288, $("#equity-timeline").clientWidth || 700);
      const left = 43, right = width - 17, top = 13, bottom = 157;
      const points = entries.map((entry, index) => ({
        x: entries.length === 1 ? (left + right) / 2 : left + index * (right - left) / (entries.length - 1),
        y: bottom - entry.record.result.equity * (bottom - top),
        low: bottom - entry.record.result.equity_interval.low * (bottom - top),
        high: bottom - entry.record.result.equity_interval.high * (bottom - top),
        record: entry.record,
      }));
      const selected = this.selected();
      const svg = '<svg class="equity-chart" viewBox="0 0 ' + width + ' 180" role="img" aria-label="Equity and sampling ranges across ' + entries.length + ' recorded hand states">' +
        [0, 0.5, 1].map((level) => {
          const y = bottom - level * (bottom - top);
          return '<line class="chart-grid-line" x1="' + left + '" x2="' + right + '" y1="' + y + '" y2="' + y +
            '"/><text class="chart-axis-label" x="30" y="' + (y + 4) + '" text-anchor="end">' + pct(level, 0) + "</text>";
        }).join("") +
        '<polyline class="equity-chart-line" points="' + points.map((point) => point.x + "," + point.y).join(" ") + '"/>' +
        points.map((point) => '<line class="chart-whisker" x1="' + point.x + '" x2="' + point.x + '" y1="' + point.high + '" y2="' + point.low +
          '"/><circle class="equity-chart-point' + (selected?.id === point.record.id ? " selected" : "") + '" cx="' + point.x + '" cy="' + point.y + '" r="4"/>').join("") + "</svg>";
      $("#equity-timeline").innerHTML = svg + '<div class="timeline-samples" aria-label="Inspect recorded equity points">' +
        entries.map((entry) => '<button class="timeline-sample' + (selected?.id === entry.record.id ? " selected" : "") +
          '" data-inspect-run="' + entry.record.id + '" aria-label="Inspect run ' + entry.record.id + ", " + street(entry.record.result) +
          ", equity " + pct(entry.equity) + '"><span>' + street(entry.record.result) + "</span><strong>" + pct(entry.equity) +
          '</strong><span class="timeline-opponents">' + entry.record.result.scenario.opponents + " opponents</span></button>").join("") + "</div>";
    }

    showComparison(comparison) {
      this.comparison = comparison;
      const maximum = Math.max(1e-9, ...comparison.runs.flatMap((run) => run.times_ms));
      $("#comparison-results").innerHTML = '<p class="comparison-chart-caption">Engine time · lower is faster</p><div class="comparison-chart">' +
        comparison.runs.map((run) => '<div class="comparison-chart-row"><span>' + modeName(run.mode) +
          '</span><div class="comparison-track" aria-hidden="true"><span class="comparison-fill ' + run.mode + '" style="width:' +
          (run.median_ms / maximum * 100).toFixed(3) + '%"></span>' + run.times_ms.map((time) =>
            '<i class="measurement-dot" style="left:' + (time / maximum * 100).toFixed(3) +
            '%" title="' + time.toFixed(3) + ' ms"></i>').join("") +
          '</div><strong>' + run.median_ms.toFixed(1) + " ms</strong></div>").join("") +
        '</div><p class="model-note comparison-dot-note">Bars show medians; dots show the three measured runs.</p>' +
        '<table class="comparison-table"><thead><tr><th>Design</th><th>Workers</th><th>Speedup</th><th>Efficiency</th></tr></thead><tbody>' +
        comparison.runs.map((run) => "<tr><td>" + modeName(run.mode) + "</td><td>" + (run.actual_workers ?? "Varied") +
          "</td><td>" + run.speedup.toFixed(2) + "×</td><td>" +
          (run.mode === "serial" || !run.actual_workers ? "—" : pct(run.speedup / run.actual_workers)) + "</td></tr>").join("") +
        '</tbody></table><p class="comparison-success">Integer counts match across all nine runs.</p><p class="model-note">Speedup = median serial time / median design time. Efficiency = speedup / actual workers.</p>';
    }

    resetComparison() {
      this.comparison = null;
    }

    export() {
      const record = this.selected();
      if (!record) return;
      const data = A.exportRecord(record, this.comparison);
      const blob = new Blob([JSON.stringify(data, null, 2) + "\n"], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "pokerdaddy-" + street(record.result).toLowerCase() + "-run-" + record.id + ".json";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
  }
  window.PokerComputationView = ComputationView;
})();
