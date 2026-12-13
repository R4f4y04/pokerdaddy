#!/usr/bin/env python3
"""Build the course report from saved measurements and evidence (requires reportlab)."""
import csv
import html
import json
from pathlib import Path
import statistics

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether
from reportlab.graphics.shapes import Drawing, String, Line
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.graphics import renderSVG

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/report"
DATA = ROOT / "docs/measurements/submission-2026-12-13"
WIDTH = A4[0] - 104
NAVY = colors.HexColor("#233f56")
GREEN = colors.HexColor("#35765b")
GRAY = colors.HexColor("#66727b")


def load():
    summaries = list(csv.DictReader((DATA / "summary.csv").open(newline="")))
    raw = list(csv.DictReader((DATA / "raw.csv").open(newline="")))
    metadata = json.loads((DATA / "metadata.json").read_text())
    cases = json.loads((OUT / "evidence/correctness-cases.json").read_text())
    env = json.loads((OUT / "evidence/environment.json").read_text())
    for row in summaries:
        samples = [float(r["elapsed_ms"]) for r in raw if r["trials"] == row["trials"] and r["mode"] == row["mode"] and r["requested_workers"] == row["workers"]]
        assert float(row["median_ms"]) == statistics.median(samples)
    assert len(raw) == 42 and metadata["all_integer_counts_match"]
    return summaries, raw, metadata, cases, env


def speedup_chart(summary):
    d = Drawing(WIDTH, 192)
    for panel, size in enumerate([100000, 1000000]):
        offset = panel * (WIDTH / 2)
        lp = LinePlot()
        lp.x, lp.y, lp.width, lp.height = offset + 29, 37, WIDTH / 2 - 43, 124
        lp.data = [
            [(int(r["workers"]), float(r["speedup"])) for r in summary if int(r["trials"]) == size and r["mode"] == mode]
            for mode in ["static", "dynamic"]
        ] + [[(1, 1), (2, 2), (4, 4)]]
        lp.xValueAxis.valueMin, lp.xValueAxis.valueMax = 1, 4
        lp.xValueAxis.valueSteps = [1, 2, 4]
        lp.yValueAxis.valueMin, lp.yValueAxis.valueMax, lp.yValueAxis.valueStep = 0, 4, 1
        for axis in [lp.xValueAxis, lp.yValueAxis]:
            axis.labels.fontName, axis.labels.fontSize = "Body", 8
            axis.strokeColor = colors.HexColor("#aeb7bc")
        for i, color in enumerate([NAVY, GREEN, colors.HexColor("#b0b5b8")]):
            lp.lines[i].strokeColor, lp.lines[i].strokeWidth = color, 1.5
            if i < 2:
                lp.lines[i].symbol = makeMarker("FilledCircle")
                lp.lines[i].symbol.size = 4
                lp.lines[i].symbol.fillColor = color
        lp.lines[2].strokeDashArray = [3, 3]
        d.add(lp)
        d.add(String(offset + 31, 174, f"{size:,} trials", fontName="BodyBold", fontSize=11))
        d.add(String(offset + WIDTH / 4 - 13, 14, "Workers", fontName="Body", fontSize=9))
    for x, label, color in [(10, "Static", NAVY), (80, "Dynamic", GREEN), (170, "Ideal linear speedup", colors.HexColor("#a0a6aa"))]:
        d.add(Line(x, 2, x + 13, 2, strokeColor=color, strokeWidth=1.6))
        d.add(String(x + 18, -1, label, fontName="Body", fontSize=8))
    return d


def build_content(summary, raw, metadata, cases, env):
    def row(n, mode, workers):
        return next(r for r in summary if int(r["trials"]) == n and r["mode"] == mode and int(r["workers"]) == workers)
    s4, d4 = row(1000000, "static", 4), row(1000000, "dynamic", 4)
    ss, ds = row(100000, "static", 4), row(100000, "dynamic", 4)
    serial = row(1000000, "serial", 1)
    improvement = (1 - float(d4["median_ms"]) / float(s4["median_ms"])) * 100
    f = lambda r: f'{float(r["median_ms"]):.3f}'
    sp = lambda r: f'{float(r["speedup"]):.2f}'
    def p(text): return {"type": "p", "text": text}
    def h(text): return {"type": "h", "text": text}
    def table(headers, rows, widths): return {"type": "table", "headers": headers, "rows": rows, "widths": widths}
    def image(file, max_height, caption): return {"type": "image", "file": file, "height": max_height, "caption": caption}
    normal = cases["normal"]["results"]["serial"]["counts"]
    uneven = cases["uneven"]["results"]["static"]
    indexed_sum = uneven["counts"]["trial_index_sum"]
    normal_counts = f'{normal["wins"]} wins, {normal["ties"]} ties, {normal["losses"]} losses'
    def timing_table(n):
        rows = []
        for r in summary:
            if int(r["trials"]) == n:
                rows.append([r["mode"].capitalize(), r["workers"], f'{float(r["median_ms"]):.3f}',
                             f'{float(r["min_ms"]):.3f}–{float(r["max_ms"]):.3f}', f'{float(r["speedup"]):.2f}x'])
        return table(["Design", "Workers", "Median ms", "Min–max ms", "Speedup"], rows, [1.0,.65,.95,1.55,.75])
    worker_rows = []
    for mode in ["static", "dynamic"]:
        selected = [r for r in raw if r["trials"] == "1000000" and r["mode"] == mode and r["requested_workers"] == "4"]
        loops = [statistics.median(json.loads(r["worker_loop_ms"])[i] for r in selected) for i in range(4)]
        waits = [statistics.median(json.loads(r["worker_barrier_wait_ms"])[i] for r in selected) for i in range(4)]
        worker_rows.append([mode.capitalize(), " / ".join(f"{x:.1f}" for x in loops), " / ".join(f"{x:.1f}" for x in waits)])
    return [
        [
            {"type":"title","text":"PokerDaddy Project Report"},
            {"type":"subtitle","text":"Parallel Processing Programming Project"},
            p("13 December 2026"),
            table(["Team member", "Student ID"], [
                ["Muhammad Rafay Akram", "2023491"], ["Mohammad Musa Ali", "2023330"],
                ["Ahmad Talal", "2023668"]], [3.7,1.3]),
            h("Project overview"),
            p("PokerDaddy lets a player review a Texas Hold’em hand from preflop to river. The player enters two private cards, reveals community cards and records opponents folding. The system estimates outright wins, ties, losses and equity, which is the expected share of the pot after split pots are included."),
            p("We use Monte Carlo simulation because the unknown cards create a large set of possible deals. Each trial completes the board and opponents’ hands, compares the best five-card hands and adds to the result. These trials are independent, so they give us a useful workload for comparing serial execution with OpenMP."),
            image("hand-review.png", 230, "Figure 1. The live Hand review screen with the example flop. Cards and active opponents are inputs to the simulation."),
            p("The first version supports up to eight opponents, one common pot and uniformly random unknown opponent hands. It also compares equity with the price of a simple call. Side pots and opponent strategy inference are outside this version."),
        ],
        [
            h("Simulation and equity calculation"),
            p("Known cards are removed from a 52-card deck before trials start. Within a trial, missing board cards are drawn first, followed by two cards for every active opponent. A partial shuffle samples without replacement, so the same card cannot appear twice in one deal. Different trials can revisit the same final deal."),
            p("The evaluator ranks the strongest five cards from each player’s seven available cards. An outright win contributes one pot to hero’s total share; a tie between k winners contributes 1/k. A loss contributes zero."),
            {"type":"equation","text":"Win probability = W / N     Tie probability = T / N     Loss probability = L / N"},
            {"type":"equation","text":"Equity = (W + S2 / 2 + S3 / 3 + ... + S9 / 9) / N"},
            h("Example at the turn"),
            p("With As Qs, board Js 7d 2s Ts and two opponents, six cards are known and 46 are unseen. Each trial fills one river card and four opponent cards, then ranks three hands. At 200,000 trials, this means 600,000 simulated hand evaluations."),
            p("For seed 2026, this state produces 197,048 outright wins, no ties and 2,952 losses. The estimated equity is 197,048 / 200,000 = 98.524%. The turn is already a flush, but the sampled river can still let an opponent make a stronger hand."),
            image("equity-calculation.png", 145, "Figure 2. The calculation inspector displays the actual outcome formula and sampling range for the recorded turn."),
            p("For a pot of 80 chips and a call of 20, break-even equity is 20 / (80 + 20) = 20%. Call EV is equity × (pot + call) − call. This assumes no fees and no further betting after the call."),
            p("The 95% sampling range uses the conservative Hoeffding radius sqrt(ln(40) / (2N)). It describes sampling uncertainty under the model, not the accuracy of the random-opponent assumption."),
        ],
        [
            h("Serial and parallel implementation"),
            p("The main workload is written in C++17. Python serves the local browser interface and passes validated arguments to the executable. The HTML, CSS and JavaScript interface keeps the hand state, displays results and stores recent calculation records."),
            table(["Version", "How the trials are assigned", "Source"], [
                ["Serial reference", "Plain loop from trial 0 to N − 1.", "src/serial.cpp"],
                ["Static OpenMP", "Approximately equal contiguous portions assigned to the worker team.", "src/parallel.cpp"],
                ["Dynamic OpenMP", "Workers request another chunk after finishing their current chunk.", "src/parallel.cpp"],
            ], [.95,2.9,1.15]),
            h("Data ownership and dependencies"),
            p("The prepared scenario and unseen-card list are shared read-only. Every trial uses a local deck, generator and temporary hands. Every worker accumulates its own integer counters. No shared win counter is updated inside the trial loop."),
            p("The random stream depends on the user seed and trial index, rather than worker ID. Changing worker count or scheduling therefore keeps the same deals. After the parallel region finishes, the calling thread merges the counters and calculates probabilities and equity once."),
            h("OpenMP operations"),
            p("omp_set_schedule selects static or dynamic scheduling. The parallel region requests the chosen worker count; omp_get_num_threads records the team actually created. A for loop with schedule(runtime) and nowait evaluates the trials, followed by an explicit barrier. omp_get_wtime measures each worker’s loop and final barrier intervals."),
            p("Partial result records are aligned to cache-line boundaries. Local decks and counters use a little more memory as workers are added, while avoiding synchronization on every trial. For this workload, that is a reasonable tradeoff."),
            h("Design question"),
            p("Our comparison asks whether dynamic scheduling reduces waiting enough to cover its extra coordination. The same evaluator, seed, trial count and opponent count are used for both designs. At one million trials, a dynamic chunk of 1,024 creates 977 work chunks; static scheduling assigns roughly one large portion per worker."),
            p("The dependency between stages is straightforward: prepare the known state, partition trial indices, evaluate independent deals, merge partial counts, then display the estimate. There are no dependencies between individual trials."),
        ],
        [
            h("Correctness checks"),
            p("Correctness was checked before using the timings. Integer outcome counts must match exactly across serial, static and dynamic execution. Floating-point comparisons use a stated tolerance of 1e-12 where needed; derived equity is exactly equal across modes within the same compiled engine."),
            table(["Check", "Input or coverage", "Observed result"], [
                ["Normal input", "Flop Js 7d 2s; As Qs; 3 opponents; 1,000 trials.", normal_counts + ". Counts match in all three modes."],
                ["Uneven partition", "1,003 trials with 4 workers.", "Static worker totals 251 / 251 / 251 / 250; all 1,003 trials included."],
                ["Royal board", "As Ks Qs Js Ts; hero 2c 3d; 2 opponents.", "1,003 ties; equity 1/3 in all modes."],
                ["All opponents folded", "0 active opponents.", "Terminal equity 1; no trials or worker team."],
                ["More workers than trials", "3 trials with 8 requested workers.", "Exactly 3 trials completed; counts match serial."],
                ["Five-card evaluator", "All 2,598,960 five-card hands.", "Complete ranks agree with an independent reference; category totals match."],
                ["Seven-card evaluator", "10,000 deterministic hands; all 21 five-card subsets per hand.", "Optimized result agrees with the best reference subset."],
            ], [1.0,1.95,2.05]),
            p(f"The uneven case also checks worker totals and trial-index fingerprints. For indices 0 through 1,002, the expected sum is {int(indexed_sum):,}. These diagnostic checks supplement the exact outcome comparisons; the fingerprints alone are not a proof of uniqueness."),
            p("The three CTest suites passed, including HTTP/CLI integration. Eight additional JavaScript analytics tests passed. These cover exact combination counts, split weighting, terminal states and exports that exclude unrevealed cards."),
            {"type":"code","text":"ctest --test-dir build -C Release --output-on-failure\nnode --test tests/analytics.test.cjs"},
            p("The captured outputs and case-by-case engine JSON are in docs/report/evidence/. Source tests remain in tests/."),
        ],
        [
            h("Experimental setup and timing results"),
            p("Measurements were recorded on 13 December 2026 on an Intel Core i7-6820HQ laptop with 4 physical cores and 8 logical processors, running 64-bit Windows. The Release build uses GCC 15.2.0, C++17, -O3 -DNDEBUG and -fopenmp (OpenMP 4.5). CMake 4.2.0 and Python 3.13.7 were used."),
            p("The workload is As Qs on flop Js 7d 2s against three opponents, seed 2026. Input size is the trial count: 100,000 or 1,000,000. Worker configurations are 1, 2 and 4; the dynamic chunk is 1,024."),
            p("There are 42 measured runs. Each configuration has three repetitions and an unmeasured warm-up. Configuration order is shuffled with a fixed seed. Required thread coordination and merging are inside the C++ timer; process startup, Python, HTTP and rendering are outside it. Whole-process wall time is also saved separately."),
            h("One hundred thousand trials"),
            timing_table(100000),
            h("One million trials"),
            timing_table(1000000),
            p("All times are milliseconds. Speedup is median serial time divided by median design time for the same input size. Full precision, every repetition and per-worker details are retained in docs/measurements/submission-2026-12-13/."),
        ],
        [
            h("Findings from the measurements"),
            {"type":"chart"},
            {"type":"caption","text":"Figure 3. Speedup calculated from the recorded medians. The dashed line is an ideal reference, not a measured result."},
            p(f"Using four workers made a clear difference. At one million trials, serial execution took {f(serial)} ms at the median. Static scheduling brought that down to {f(s4)} ms, or {sp(s4)}x speedup. Dynamic scheduling finished in {f(d4)} ms, giving {sp(d4)}x. Most of the benefit here comes from sharing the trial evaluations across cores."),
            p(f"The smaller input did not scale as well. Four workers gave {sp(ss)}x with static scheduling and {sp(ds)}x with dynamic scheduling. The larger job gave the threads more useful work relative to setup and coordination. We would still avoid reading too much into the exact difference, because each configuration only has three samples."),
            p(f"Dynamic scheduling was faster than static at four workers in this run. For one million trials, its median time was about {improvement:.1f}% lower. This answers our design question for the measured input: requesting smaller chunks paid off here, even though static assigned equal trial counts. It does not mean dynamic scheduling will always be the better option."),
            p("The serial million-trial samples were 552.5495, 606.9329 and 512.9656 ms. We kept the slow 606.9329 ms sample instead of removing it. The spread matters because every reported speedup uses the serial median as its baseline."),
            p("There is also a useful warning in the one-worker results. Static OpenMP at one million trials had a 518.6095 ms median, below the serial median even though it used only one worker. That is not a gain from extra parallelism. It shows execution-path or machine-state variation, so these measurements should not be treated as fixed performance guarantees."),
            p("The laptop was used as a normal development machine. Power mode, AC/battery state, CPU affinity and unrelated background activity were not controlled. More repeats under controlled conditions would make a stronger comparison. The current results support the benefit of multiple workers more clearly than a universal claim about one scheduler."),
        ],
        [
            h("Waiting and the scheduling tradeoff"),
            p("Equal amounts of work did not give equal finishing times. In the million-trial static runs, each of the four workers received exactly 250,000 trials. Some workers still reached the final barrier earlier and waited for the slowest worker."),
            table(["Design", "Median loop ms for workers 1 / 2 / 3 / 4", "Median barrier wait ms for workers 1 / 2 / 3 / 4"],
                  worker_rows, [.75,2.2,2.05]),
            p("With dynamic scheduling, workers completed different trial counts but finished their loops closer together. In the first million-trial dynamic run, the counts were 264,192, 244,736, 253,504 and 237,568. Their sum was still exactly one million."),
            p("This final synchronization point is one observed bottleneck: the merge cannot start until the whole team finishes. Dynamic chunks reduced the measured final waits in this dataset, which is consistent with the lower elapsed time. Those waits cannot explain every timing difference, and adding them together would not give wall-clock overhead."),
            image("parallel-comparison.png", 235, "Figure 4. The live Parallel computing view exposes worker counts, loop/wait intervals and three measurements per design. This screenshot uses 200,000 trials; the report tables use the separate 100,000/1,000,000-trial benchmark matrix."),
            p("Static scheduling needs less work-request coordination. Dynamic scheduling can compensate for workers progressing at different rates, but requests more chunks from the runtime. Thread-local decks and tallies avoid frequent locking at the cost of small per-worker storage. The measurements help us choose between these costs rather than assuming finer balancing is free."),
        ],
        [
            h("Running the submitted system"),
            p("Extract the ZIP, open PowerShell in the PokerDaddy folder and run the command below. The helper finds a standard MSYS2 toolchain, builds the executable and starts the local server. Open http://127.0.0.1:8000 in a browser and leave the terminal running."),
            {"type":"code","text":"powershell -ExecutionPolicy Bypass -File .\\scripts\\run.ps1"},
            p("README.md contains prerequisites, manual build commands and Linux instructions. The source has separate serial and parallel runners. The ZIP also includes raw measurements, correctness evidence, screenshots, the original vision document and this report in PDF and editable HTML."),
            h("Scope and limitations"),
            p("Unknown opponents are uniformly random. A raise changes the pot and amount to call, but does not imply stronger cards. We handle one pot without fees, unequal all-ins or side-pot eligibility. Call EV assumes no further betting. History is held in the current browser session; JSON exports preserve selected calculation records."),
            p("Testing was performed on Windows. Linux build/run instructions are provided, but this submission does not claim Linux execution was verified. The probability range describes Monte Carlo sampling error, not errors caused by the simplified opponent model."),
            h("Team contributions"),
            table(["Member", "Contribution"], [
                ["Muhammad Rafay Akram\n2023491", "System backend, hand-analysis engine, and serial and parallel logic."],
                ["Mohammad Musa Ali\n2023330", "Helped Rafay with the frontend; documentation, report preparation and reporting findings."],
                ["Ahmad Talal\n2023668", "Manual testing of PokerDaddy and preparation of the project demo."],
            ], [1.8,3.2]),
            h("Credits and references"),
            p("The random generator uses the SplitMix64 transition and constants from Sebastiano Vigna’s public-domain implementation [1]. Its notice is reproduced in docs/credits.md. The evaluator and simulation integration are implemented in this project. OpenAI Codex assisted with development and report drafting."),
            p("[1] Sebastiano Vigna, SplitMix64 implementation. https://prng.di.unimi.it/splitmix64.c<br/>[2] OpenMP Architecture Review Board, OpenMP API specification. https://www.openmp.org/specifications/<br/>[3] PokerStars, Comparing Poker Hands. https://www.pokerstars.com/poker/games/rules/hand-rankings/comparing-poker-hands/<br/>[4] Parallel Processing Programming Project brief supplied for the course."),
        ],
    ]


def main():
    font_dir = Path("C:/Windows/Fonts")
    if (font_dir / "calibri.ttf").exists():
        pdfmetrics.registerFont(TTFont("Body", str(font_dir / "calibri.ttf")))
        pdfmetrics.registerFont(TTFont("BodyBold", str(font_dir / "calibrib.ttf")))
    else:
        # Portable report generation with PDF core fonts; the application itself
        # does not need reportlab or these optional report-building dependencies.
        pdfmetrics.registerFont(pdfmetrics.Font("Body", "Helvetica", "WinAnsiEncoding"))
        pdfmetrics.registerFont(pdfmetrics.Font("BodyBold", "Helvetica-Bold", "WinAnsiEncoding"))
    pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBold", italic="Body", boldItalic="BodyBold")
    summary, raw, metadata, cases, env = load()
    pages = build_content(summary, raw, metadata, cases, env)
    chart = speedup_chart(summary)
    renderSVG.drawToFile(chart, str(OUT / "assets/speedup.svg"))
    styles = {
        "p": ParagraphStyle("p", fontName="Body", fontSize=10.5, leading=14.2, spaceAfter=8),
        "h": ParagraphStyle("h", fontName="BodyBold", fontSize=15, leading=19, spaceBefore=8, spaceAfter=9, textColor=colors.black),
        "title": ParagraphStyle("title", fontName="BodyBold", fontSize=25, leading=29, spaceAfter=6),
        "subtitle": ParagraphStyle("subtitle", fontName="Body", fontSize=13, leading=17, spaceAfter=8),
        "caption": ParagraphStyle("caption", fontName="Body", fontSize=9, leading=12, textColor=GRAY, spaceAfter=10),
        "equation": ParagraphStyle("equation", fontName="Body", fontSize=10.5, leading=15, spaceAfter=9),
        "code": ParagraphStyle("code", fontName="Body", fontSize=9.5, leading=13, spaceAfter=10),
        "cell": ParagraphStyle("cell", fontName="Body", fontSize=9.2, leading=12),
        "head": ParagraphStyle("head", fontName="BodyBold", fontSize=9.2, leading=12, textColor=colors.white),
    }
    story, html_pages = [], []
    for page_index, blocks in enumerate(pages):
        if page_index: story.append(PageBreak())
        markup = []
        for item in blocks:
            kind = item["type"]
            if kind in styles and kind not in ["cell", "head"]:
                content = item["text"]
                if kind == "code":
                    content = html.escape(content).replace("\n", "<br/>")
                story.append(Paragraph(content, styles[kind]))
                tag = {"h":"h2","title":"h1","subtitle":"p","caption":"figcaption","equation":"p","code":"pre"}.get(kind, "p")
                markup.append(f'<{tag} class="{kind}">{content}</{tag}>')
            elif kind == "table":
                rows = [[Paragraph(html.escape(str(c)).replace("\n","<br/>"),styles["head"]) for c in item["headers"]]]
                rows += [[Paragraph(html.escape(str(c)).replace("\n","<br/>"),styles["cell"]) for c in row] for row in item["rows"]]
                ratios = item["widths"]
                t = Table(rows, colWidths=[WIDTH*x/sum(ratios) for x in ratios], repeatRows=1, hAlign="LEFT")
                t.setStyle(TableStyle([
                    ("BACKGROUND",(0,0),(-1,0),NAVY),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f3f5f6")]),
                    ("GRID",(0,0),(-1,-1),.5,colors.HexColor("#d9d9d9")),("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                    ("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),
                    ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
                ]))
                story.extend([t,Spacer(1,9)])
                markup.append("<table><thead><tr>"+"".join("<th>"+html.escape(c)+"</th>" for c in item["headers"])+"</tr></thead><tbody>"+
                              "".join("<tr>"+"".join("<td>"+html.escape(str(c)).replace("\n","<br>")+"</td>" for c in row)+"</tr>" for row in item["rows"])+"</tbody></table>")
            elif kind == "image":
                from PIL import Image as PILImage
                path = OUT / "assets" / item["file"]
                with PILImage.open(path) as im: iw, ih = im.size
                scale = min(WIDTH/iw, item["height"]/ih)
                picture = Image(str(path),width=iw*scale,height=ih*scale)
                picture.hAlign = "CENTER"
                story.append(KeepTogether([picture,Spacer(1,5),Paragraph(item["caption"],styles["caption"])]))
                markup.append('<figure><img src="assets/'+item["file"]+'"><figcaption>'+html.escape(item["caption"])+"</figcaption></figure>")
            elif kind == "chart":
                story.extend([chart,Spacer(1,12)])
                markup.append('<figure><img src="assets/speedup.svg"></figure>')
        html_pages.append('<section class="page">'+"\n".join(markup)+"</section>")
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Body",8.5); canvas.setFillColor(GRAY)
        canvas.drawString(52,A4[1]-29,"PokerDaddy  |  Parallel Processing Programming Project")
        canvas.drawString(52,27,"Team IDs 2023491  |  2023330  |  2023668")
        canvas.drawRightString(A4[0]-52,27,str(doc.page))
        canvas.restoreState()
    doc = SimpleDocTemplate(str(OUT/"PokerDaddy_Project_Report.pdf"),pagesize=A4,rightMargin=52,leftMargin=52,topMargin=49,bottomMargin=44,
                            title="PokerDaddy Project Report",author="Muhammad Rafay Akram, Mohammad Musa Ali and Ahmad Talal")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    css = """body{font:15px/1.5 Calibri,Arial,sans-serif;color:#171717;background:#eceff1;margin:0} .page{box-sizing:border-box;width:210mm;min-height:297mm;margin:20px auto;background:white;padding:18mm}h1{font-size:30px;margin:0 0 8px}h2{font-size:21px;margin:15px 0 9px}p{margin:0 0 11px}table{border-collapse:collapse;width:100%;font-size:13px;margin:10px 0 15px}td,th{border:1px solid #d9d9d9;padding:7px;text-align:left}th{background:#233f56;color:white}tbody tr:nth-child(even){background:#f3f5f6}figure{margin:15px 0;text-align:center}img{max-width:100%;max-height:320px;object-fit:contain}figcaption,.caption{font-size:12px;color:#66727b;text-align:left}pre{white-space:pre-wrap;font-size:13px}.subtitle{font-size:18px}.equation{font-family:Calibri,Arial,sans-serif}@media print{body{background:white}.page{margin:0;break-after:page;min-height:auto;padding:0;width:auto}@page{size:A4;margin:18mm}}"""
    (OUT/"PokerDaddy_Project_Report.html").write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>PokerDaddy Project Report</title><style>'+css+'</style></head><body>'+"".join(html_pages)+"</body></html>",encoding="utf-8")
    (OUT/"report-content.json").write_text(json.dumps(pages,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print("Created report PDF, editable HTML, structured report content, and the vector chart.")


if __name__ == "__main__":
    main()
