"""Interaction-model (MiniCPM-o 4.5) training: data by case, and behaviour before and after fine-tuning.

Reads exp/interaction_20261212/sft/ (review/samples.json from `sft_v3.py export`, run-v*/report.json and
run-v*/free-eval.json), copies audio into research/interaction-training/, and writes experiments/training-data.html.
"""
import json
import re
import shutil
from pathlib import Path

from build_navigation import ROOT, collection, refresh_page
from build_reviewed_benchmark import e
from site_navigation import experiment_subtabs
from interaction_waiting import waiting_lines

WORKSPACE = ROOT.parent
SFT = WORKSPACE / "exp/interaction_20261212/sft"
DATA = "research/interaction-training"
PAGE = "experiments/training-data.html"
STYLE = ('<style>section[id],article[id]{scroll-margin-top:5rem}audio{width:100%;max-width:560px;margin:.3rem 0}'
         '.it table{min-width:0;table-layout:auto}.it .table-scroll{overflow-x:auto}'
         '.sample{margin:1.2rem 0;padding:1rem 1.1rem;border:1px solid var(--border,#ccc);border-radius:.7rem;background:var(--surface)}'
         '.sample h3{margin-top:0}.muted{color:var(--muted)}.tl table{font-size:.85rem}.tl td,.tl th{vertical-align:top;text-align:left}'
         '.tl td.k{white-space:nowrap;font-variant-numeric:tabular-nums}.tl code{white-space:pre-wrap;overflow-wrap:anywhere}'
         '.tl tr.quiet td{opacity:.55}.tl td.inj{font-size:.8rem;max-width:28rem}.tl td.inj div{max-height:7.5rem;overflow:auto}'
         '.arms{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.8rem}.arm{padding:.6rem .7rem;border:1px solid var(--border,#ccc);border-radius:.5rem}'
         '.arm h4{margin:.1rem 0 .3rem;font-size:.95rem}.said{margin:.2rem 0;font-size:.9rem}.said b{font-weight:600}'
         '.pill{display:inline-block;font-size:.75rem;padding:0 .4rem;border-radius:.3rem;border:1px solid currentColor;margin-left:.3rem}'
         '@media (max-width:900px){.arms{grid-template-columns:minmax(0,1fr)}}</style>')
ARMS = [("untrained", "Untrained"), ("v2 (relay)", "Version 2: relay"), ("v3 (paraphrase)", "Version 3: paraphrase"), ("v4 (paraphrase)", "Version 4: paraphrase"), ("v5 (paraphrase)", "Version 5: paraphrase"), ("v6 (paraphrase)", "Version 6: speaker notes")]
FREE = "run-v6"


def load(p):
    return json.loads(Path(p).read_text())


def tbl(headers, rows, caption=None):
    out = '<div class="table-scroll"><table>' + (f'<caption>{e(caption)}</caption>' if caption else '') + '<thead><tr>'
    out += "".join(f'<th scope="col">{e(h)}</th>' for h in headers) + '</tr></thead><tbody>'
    for r in rows:
        out += '<tr>' + "".join(f'<th scope="row">{c}</th>' if i == 0 else f'<td>{c}</td>' for i, c in enumerate(r)) + '</tr>'
    return out + '</tbody></table></div>'


def tok(s):
    s = s or ""
    s = re.sub(r"(<\|speak\|>)", r"\1 ", s)
    return e(s)


def timeline(s):
    rows, units, i = [], s["units"], 0
    while i < len(units):
        u = units[i]
        quiet = not u["injected"] and u["target"] == "<|listen|>"
        if quiet:
            j = i
            while j + 1 < len(units) and not units[j + 1]["injected"] and units[j + 1]["target"] == "<|listen|>" and units[j + 1]["heard"] == u["heard"]:
                j += 1
            span = f'{u["t"]}' if i == j else f'{u["t"]}–{units[j]["t"]}'
            rows.append(f'<tr class="quiet"><td class="k">{span}</td><td>{e(u["heard"] or "")}</td><td></td>'
                        f'<td><code>&lt;|listen|&gt;</code>{" ×" + str(j - i + 1) if j > i else ""}</td></tr>')
            i = j + 1
            continue
        inj = ""
        if u["injected"]:
            body = u["injected"].replace("<tool_response>\n", "").replace("\n</tool_response>", "")
            inj = f'<div>{e(body)}</div><span class="muted">→ <code>{e(u["inject_target"])}</code></span>'
        rows.append(f'<tr><td class="k">{u["t"]}</td><td>{e(u["heard"] or "")}</td><td class="inj">{inj}</td><td><code>{tok(u["target"])}</code></td></tr>')
        i += 1
    return ('<div class="table-scroll tl"><table><thead><tr><th scope="col">Second</th><th scope="col">Heard</th>'
            '<th scope="col">Thinker output given to MiniCPM (text)</th><th scope="col">MiniCPM target output</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div>')


def sample_card(s):
    out = f'<article class="sample" id="{e(s["id"])}"><h3>{e(s["case"])}</h3><p class="muted">{e(s["what"])}</p>'
    out += f'<audio controls preload="none" src="../{DATA}/{e(s["audio"])}" aria-label="Input audio, {e(s["case"])}"></audio>'
    facts = [("Assistant's name", e(s["name"])), ("Request", "“" + e(s["request"]) + "”")]
    if s.get("ack"):
        facts.append(("MiniCPM says first", "“" + e(s["ack"]) + "”"))
    if s.get("thinker"):
        pace = f' · pace ×{1 / s["time_scale"]:.2f}' if s.get("time_scale") and abs(s["time_scale"] - 1) > 1e-6 else ""
        facts.append(("Thinker", e(s["thinker"]) + e(pace)))
    if s.get("thinker_answer") is not None:
        when = f'{s["thinker_first_s"]:.1f} s' if s.get("thinker_first_s") is not None else "none (gave up at 30 s)"
        facts.append(("Thinker's answer", ("“" + e(s["thinker_answer"]) + "”") if s["thinker_answer"] else "none"))
        facts.append(("Thinker time to answer", e(when)))
    if s.get("lines"):
        facts.append(("Teacher lines (MiniCPM targets)", "<br>".join(f'[{e(x["kind"])}] “{e(x["text"])}”' for x in s["lines"])))
    if s["kind"] == "non-target":
        facts.append(("Target", "stay silent: <code>&lt;|listen|&gt;</code> every second"))
    out += tbl(["", ""], facts).replace("<thead><tr><th scope=\"col\"></th><th scope=\"col\"></th></tr></thead>", "")
    if s.get("system_prompt"):
        out += f'<details><summary>Thinker’s system prompt</summary><p>{e(s["system_prompt"])}</p></details>'
    if s.get("notes"):
        out += '<details><summary>Teacher’s private notes on the reasoning (not given to MiniCPM)</summary><ul>' + "".join(
            f'<li>{x["at"]:.1f} s · [{e(x["type"])}] {e(x["note"])}</li>' for x in s["notes"]) + '</ul></details>'
    out += '<details><summary>Second-by-second training target</summary>' + timeline(s) + '</details></article>'
    return out


def pct(n, d):
    return f"{n}/{d}"


V7 = {"untrained-default": "Untrained", "v6": "Version 6", "v7": "Version 7"}
V7_DEMOS = [("AUTH-bread", "Earlier control: a simple question"), ("AUTH-pet", "Earlier control: a suggestion"),
            ("AUTH-math", "Earlier control: the math request"), ("S7v-q01223", "Two quick questions in a row"),
            ("S7v-r01293", "A quick question, then a calculation"), ("S7v-o01341", "A question, then talk to the dog"),
            ("LONG-IN1008", "A 5-minute AMI meeting with two requests"), ("LONG-ES2011a", "Another 5-minute meeting with two requests")]


def one_to_one(target):
    """Version 7: one-to-one sessions; quick replies kept (run-v7/eval7-*.json)."""
    p = SFT / "run-v7/eval7-scored.json"
    if not p.is_file():
        return ""
    import numpy as np
    d = load(p)
    sm, runs = d["summary"], d["runs"]
    meet = {}
    for a in ("v6", "v7"):
        f = SFT / f"run-v7/free-eval-{a}.json"
        if f.is_file():
            meet.update(load(f)["summary"])
    (target / "demos7").mkdir(exist_ok=True)
    out = ('<section id="one-to-one"><h2>One-to-one use (version 7)</h2>'
           '<p>Versions 1–6 trained only on meetings, where every request goes to the thinker, and lost MiniCPM’s own quick replies: '
           'version 6 answers 1 of 139 FD-Bench turns. Version 7 adds 924 one-to-one sessions (1–3 turns; LibriSpeech voices cloned '
           'with F5-TTS) and one prompt for both settings. Quick replies in these sessions are untrained MiniCPM’s own, recorded live '
           'and kept token for token after a judge drops the 11% that are wrong or cut off; reasoning requests go to the thinker '
           '(hard ones mostly to Thinking, easy ones mostly to Instruct); speech meant for someone else is trained as silence.</p>')
    arms = [a for a in V7 if a in sm]
    c = lambda a, k, f: f(sm[a][k]) if sm[a].get(k) else "–"
    fdb = {}
    for a in arms:
        ts = [x["turns"][0] for x in runs if x["arm"] == a and x["set"] == "fdbench"]
        fs = [t["first_speech_s"] for t in ts if t["first_speech_s"] is not None]
        fdb[a] = (len(fs), float(np.median(fs)) if fs else None, sum(bool(t.get("good")) for t in ts))
    med = lambda x: f'{x["first_speech_median_s"]:.2f} s' if x["first_speech_median_s"] is not None else "–"
    g = lambda a, k: "0" if a == "untrained-default" else str(meet.get(f"{a} (paraphrase)", {}).get(k, "–"))
    rows = [
        ["One-to-one quick questions answered (of 88)"] + [c(a, "solo quick turns", lambda x: x["replied"]) for a in arms],
        ["… median time to the first word"] + [c(a, "solo quick turns", med) for a in arms],
        ["… sent to the thinker"] + [c(a, "solo quick turns", lambda x: x["consulted"]) for a in arms],
        ["… good (judge)"] + [c(a, "solo quick turns", lambda x: x["good"]) for a in arms],
        ["One-to-one reasoning: thinker within 2 s (of 30)"] + [c(a, "solo reasoning (last turn)", lambda x: x["consult_within_2s"]) for a in arms],
        ["One-to-one reasoning: good answers (judge)"] + [c(a, "solo reasoning (last turn)", lambda x: x["good"]) for a in arms],
        ["Speech for someone else: spoke (of 14)"] + [c(a, "solo other (last turn)", lambda x: x["replied"]) for a in arms],
        ["FD-Bench first question answered (of 30)"] + [str(fdb[a][0]) for a in arms],
        ["… median time to the first word"] + [f"{fdb[a][1]:.2f} s" if fdb[a][1] is not None else "–" for a in arms],
        ["… good (judge)"] + [str(fdb[a][2]) for a in arms],
        ["All FD-Bench user segments answered (of 139)"] + [c(a, "FD-Bench turns", lambda x: x["replied"]) for a in arms],
        ["Earlier controls answered (bread, pet, math)"] + [c(a, "authored", lambda x: f'{x["replied"]} of 3') for a in arms],
        ["5-minute meetings: thinker within 2 s (of 8 requests)"] + [c(a, "long meetings", lambda x: x["consult_within_2s"]) for a in arms],
        ["Meeting test: thinker within 2 s (of 40)"] + [g(a, "consult_within_2s") for a in arms],
        ["Meeting test: answered (of 40)"] + [g(a, "answered") for a in arms],
        ["Meeting test: thinker called for non-target speech (of 20)"] + [g(a, "false_consult") for a in arms],
    ]
    out += '<p>Held-out sessions, voices and meetings. FD-Bench (single-round, CosyVoice2) is used for testing only; its audio is not reproduced. Its user segments after the first question are mostly interruptions, so the first question is scored separately.</p>'
    out += tbl([""] + [V7[a] for a in arms], rows)
    out += ('<p>Version 7 answers one-to-one questions itself about as fast as the untrained model and sends none to the thinker, '
            'calls the thinker for 26 of 30 reasoning requests (the untrained model answers those itself, with 15 of 30 judged good), '
            'and stays silent for 13 of 14 utterances meant for someone else. Its meeting results match version 6. Problems: it does '
            'not stop talking when the user starts again, so 4 reasoning requests made over its previous reply were never sent to the '
            'thinker; 3 of 36 meeting answers repeat the thinker’s speaker letters; in 2 of the 4 long meetings the second request was missed.</p>')
    by = {}
    for x in runs:
        if x.get("demo_audio") and x["arm"] in V7:
            by.setdefault(x["id"], {})[x["arm"]] = x
    out += '<h3>Demos</h3><p>Each player mixes what MiniCPM heard with what it said.</p>'
    for sid, title in V7_DEMOS:
        if sid not in by:
            continue
        arms_ = by[sid]
        x0 = next(iter(arms_.values()))
        body = f'<article class="sample" id="demo7-{e(sid)}"><h3>{e(title)}</h3><ul>' + "".join(f'<li>“{e(t["text"] or "")}”</li>' for t in x0["turns"]) + '</ul><div class="arms">'
        for arm in V7:
            if arm not in arms_:
                continue
            x = arms_[arm]
            shutil.copy2(SFT / "run-v7/demos7" / x["demo_audio"], target / "demos7" / x["demo_audio"])
            body += f'<div class="arm"><h4>{e(V7[arm])}</h4><audio controls preload="none" src="../{DATA}/demos7/{e(x["demo_audio"])}" aria-label="{e(V7[arm])} demo"></audio>'
            for i, t in enumerate(x["turns"]):
                what = ("Called the thinker. " if t["consult_unit"] is not None else "") + (f'“{e(t["reply"][:300])}”' if t["reply"] else "Stayed silent.")
                body += f'<p class="said"><b>Turn {i + 1}:</b> {what}</p>'
            body += '</div>'
        out += body + '</div></article>'
    p = SFT / "run-v7/eval7-configs.json"
    if p.is_file():
        label = {"thinking": "Thinking, real speed", "thinking-slow": "Thinking, three times slower", "instruct": "Instruct (no reasoning)"}
        cr = load(p)["runs"]
        out += ('<h3>Same request, different thinkers</h3><p>Version 7 with three thinker settings. A slow thinker’s unfinished '
                'reasoning streams in every 2 s and MiniCPM says what is being worked on; a fast one goes straight to the answer.</p>')
        for rid in dict.fromkeys(x["id"] for x in cr):
            cs = [x for x in cr if x["id"] == rid]
            body = f'<article class="sample"><h3>“{e(cs[0]["request"])}”</h3><p class="muted">Thinker’s answer: “{e(cs[0]["thinker_answer"])}”</p><div class="arms">'
            for x in cs:
                shutil.copy2(SFT / "run-v7/demos7" / x["demo_audio"], target / "demos7" / x["demo_audio"])
                body += (f'<div class="arm"><h4>{e(label[x["tag"]])}</h4><audio controls preload="none" src="../{DATA}/demos7/{e(x["demo_audio"])}" aria-label="{e(label[x["tag"]])}"></audio>'
                         f'<p class="muted">Thinker done after {x["thinker_seconds"]:.1f} s.</p><p class="said">“{e(x["turn"]["reply"][:400])}”</p></div>')
            out += body + '</div></article>'
    return out + '</section>'


def build():
    review = load(SFT / "review/samples.json")
    target = ROOT / DATA
    if target.exists():
        shutil.rmtree(target)
    (target / "audio").mkdir(parents=True)
    (target / "demos").mkdir()
    for s in review["samples"]:
        shutil.copy2(SFT / "review" / s["audio"], target / s["audio"])
    free3 = dict(summary={}, runs=[])
    for f in sorted((SFT / FREE).glob("free-eval-*.json")):
        d = load(f)
        free3["summary"].update(d["summary"])
        free3["runs"] += d["runs"]
    arms = [(k, n) for k, n in ARMS if k in free3["summary"]]
    reqs = load(SFT / "requests.json")
    kinds = {}
    for r in reqs:
        if (SFT / "audio" / f"{r['id']}.json").is_file():
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    st = review["stats"]
    rep = {v: load(SFT / f"run-{v}/report.json") for v in ("v1", "v2", "v4", "v5", "v6") if (SFT / f"run-{v}/report.json").is_file()}
    rep = {v: r for v, r in rep.items() if r.get("finished")}
    fr = {"v1": load(SFT / "run-v1/free-eval.json")["summary"], "v2": load(SFT / "run-v2/free-eval.json")["summary"]}
    s3 = free3["summary"]

    body = '<div class="it">'
    body += ('<nav aria-label="Page sections" class="review-tabs secondary-tabs"><a href="#setup">Setup</a><a href="#versions">Versions</a>'
             '<a href="#data">Training data</a><a href="#results">Results</a><a href="#one-to-one">One-to-one (v7)</a><a href="#waiting">Lines while waiting (v19)</a><a href="#demos">Demos</a></nav>')

    # ---- setup
    body += '<section id="setup"><h2>Setup</h2>'
    body += tbl(["Part", "What it does"], [
        ("MiniCPM-o 4.5 (interaction model)", "Listens to the meeting in 1-second steps and does all the talking. Each second it either stays silent "
         "(<code>&lt;|listen|&gt;</code>) or speaks about 2.5 words. When a request is for it, it emits <code>&lt;consult&gt;</code> to start the thinker."),
        ("Qwen3-Omni-30B Thinking (thinker)", "Reasons about the request. It gets the meeting transcript of the last 4 minutes, the last 20 s of audio and "
         "the spoken request, and its system prompt names the assistant it works for. Version 4 also uses Qwen3-Omni-30B Instruct, which answers without reasoning. Its reasoning streams to MiniCPM as text every 2 s, then its answer."),
        ("Qwen3-30B Instruct (teacher, offline only)", "Reads the same reasoning stream and writes the lines MiniCPM should say: short progress "
         "lines and a final line. Used only to make training targets; it does not run in the live system."),
    ])
    body += tbl(["Setting", "Value"], [
        ("Meetings", "84 AMI meetings not used in any benchmark; whole meeting series split into training and validation"),
        ("Requests", f'{sum(kinds.values())} spoken utterances at quiet points in the meetings: '
         f'{kinds.get("explicit", 0) + kinds.get("named-inside", 0)} requests naming the assistant (“Kai, what did we decide…”), '
         f'{kinds.get("implicit", 0)} requests without the name, and {kinds.get("non-target", 0)} non-target utterances: name mentioned only (N1), '
         'question to another person (N2), self-talk (N3). A planned 15% with the name inside the sentence came out with the name first.'),
        ("Requests and answers written by", "Qwen3-30B Instruct, from the last 4 minutes of the meeting transcript"),
        ("Voices", "F5-TTS in the asking participant’s own voice (cloned from their earlier speech), mixed into the meeting audio"),
        ("Assistant names", "a different name per sample (Assistant, Aria, Kai, Orla, …), given in MiniCPM’s system prompt"),
        ("Sample length", "60 s of meeting before the request, the request, then 48 s after it"),
        ("Training", "LoRA rank 16 on MiniCPM’s language model, 600 steps × 8 samples, 1 GPU, about 45 min"),
        ("Teacher-forced check", "140 held-out samples; MiniCPM is fed the correct history and scored on its next decision"),
        ("Free-running test", "40 held-out requests and 20 non-target utterances; MiniCPM runs on its own and the thinker output arrives at real times after its own <code>&lt;consult&gt;</code>"),
    ])
    body += '</section>'

    # ---- versions
    body += '<section id="versions"><h2>Versions</h2>'
    body += tbl(["Version", "MiniCPM is given", "MiniCPM must say", "Note"], [
        ("1", "a ready-made answer", "the answer word for word", "lost the last 1–3 words of every answer (turn-ending format)"),
        ("2", "a ready-made answer", "the answer word for word", "turn ending fixed"),
        ("3", "the thinker’s reasoning every 2 s, then its answer", "the teacher’s progress lines and final line (paraphrased)", "superseded by version 4 before training"),
        ("4", "as version 3, from two thinkers (Thinking and Instruct) at varied speeds", "denser progress lines and a reworded final line", "copied far fewer answers, but some numbers were changed"),
        ("5", "as version 4; thinker output only between MiniCPM’s lines", "progress lines of at most 12 words; a final line that keeps every number and name", "plus 273 harder non-target utterances"),
        ("6", "as version 5, plus short speaker notes with the answer (<code>[speakers] B is Krista, the industrial designer</code>)",
         "a final line with no speaker letters or quotes; names only from the notes", "notes saved only when the talk says who someone is"),
        ("7", "as version 6, one prompt for meetings and one-to-one use; plus 924 one-to-one sessions",
         "simple one-to-one requests answered itself (its own recorded replies); reasoning requests through the thinker",
         "keeps MiniCPM’s quick replies"),
    ])
    body += '</section>'

    # ---- data
    pl = st["progress_lines"]
    v4 = st.get("teacher", "v3").startswith("v4")
    body += '<section id="data"><h2>Training data' + (' (version 4 teacher)' if v4 else ' (version 3)') + '</h2>'
    if v4:
        body += ('<p>Version 4 changes: the thinker’s system prompt names the assistant; two thinkers (Qwen3-Omni Thinking and '
                 'Instruct); each sample’s thinker pace is scaled between ×0.4 and ×2 so MiniCPM sees many speeds; the teacher speaks '
                 'whenever the previous line has ended and new reasoning has arrived; final lines are always reworded.</p>')
    body += (f'<p>{"Shown: a 36-request preview. " if v4 else ""}{st["samples"]} samples ({sum(v for k, v in st["by_kind"].items() if k != "non-target")} requests, '
             f'{st["by_kind"].get("non-target", 0)} non-target). Of {len(st["final_source"])} final lines, '
             f'{sum(1 for x in st["final_source"] if x == "model")} are reworded by the teacher; the other '
             f'{sum(1 for x in st["final_source"] if x != "model")} keep the thinker’s answer as is'
             + f'. Progress lines per request: {sum(pl) / max(1, len(pl)):.1f} on average, {sum(1 for x in pl if x == 0)} with none. '
             'Audio plays what MiniCPM hears, starting 15 s before the request; MiniCPM’s own speech is not in it.</p>')
    body += "".join(sample_card(s) for s in review["samples"] if s["kind"] != "named-inside")
    body += '</section>'

    # ---- results
    body += '<section id="results"><h2>Results</h2><h3>Free-running test</h3>'
    a = lambda d, k: d.get(k, "–")
    rows = [
        ("Called the thinker within 2 s of the request (of 40)", a(fr["v1"]["base"], "consult_within_2s"), a(fr["v1"]["adapter"], "consult_within_2s"),
         a(fr["v2"]["adapter"], "consult_within_2s"), a(s3.get("v4 (paraphrase)", {}), "consult_within_2s"), a(s3.get("v5 (paraphrase)", {}), "consult_within_2s"), a(s3.get("v6 (paraphrase)", {}), "consult_within_2s")),
        ("Called the thinker for non-target speech (of 20)", a(fr["v1"]["base"], "false_consult_non_target"), a(fr["v1"]["adapter"], "false_consult_non_target"),
         a(fr["v2"]["adapter"], "false_consult_non_target"), a(s3.get("v4 (paraphrase)", {}), "false_consult"), a(s3.get("v5 (paraphrase)", {}), "false_consult"), a(s3.get("v6 (paraphrase)", {}), "false_consult")),
        ("Spoke during non-target speech (of 20)", a(fr["v1"]["base"], "spoke_on_non_target"), a(fr["v1"]["adapter"], "spoke_on_non_target"),
         a(fr["v2"]["adapter"], "spoke_on_non_target"), a(s3.get("v4 (paraphrase)", {}), "spoke_on_non_target"), a(s3.get("v5 (paraphrase)", {}), "spoke_on_non_target"), a(s3.get("v6 (paraphrase)", {}), "spoke_on_non_target")),
    ]
    body += tbl(["", "Untrained", "Version 1", "Version 2", "Version 4", "Version 5", "Version 6"], rows)
    body += '<p>With the real thinker’s reasoning streamed in (version 5 test set: newest thinker prompt, Thinking and Instruct thinkers; thinker output is handed to MiniCPM only between its lines):</p>'
    rows = []
    for key, label in [("progress_lines_mean", "Progress lines per request (mean)"),
                       ("copied_reasoning_6plus", "Said 6+ words in a row copied from the reasoning (of 40)"),
                       ("meta_words", "Said reasoning-style words such as “the user” or “let me think” (of 40)"),
                       ("final_said", "Said a final line after the answer arrived"),
                       ("answer_content_said_mean", "Content words of the thinker’s answer in the final line (mean)"),
                       ("final_is_verbatim", "Final line is the answer read word for word")]:
        rows.append([label] + [e(s3[arm].get(key, "–")) + (f' of {s3[arm]["answered"]}' if key in ("final_said", "final_is_verbatim") else "") for arm, _ in arms])
    letter = re.compile(r'"|“|\b(as|by|when) (speakers? )?[A-D]\b|\bspeakers? [A-D]\b|\b[A-D] (says|said|states|stated|mentions|mentioned|confirms|confirmed)\b'
                        r'|(?:^|[.!?,]\s+|\band\s)[B-D](?![_\w])(?=\s+[a-z])|\b[A-D]:\s')
    named = {}
    for x in free3["runs"]:
        if x["kind"] != "non-target" and x.get("answered"):
            named[x["arm"]] = named.get(x["arm"], 0) + bool(letter.search(" ".join(x.get("after_answer") or [])))
    rows.append(["Final line names a speaker letter or quotes the transcript"] + [f'{named.get(arm, 0)} of {s3[arm]["answered"]}' for arm, _ in arms])
    body += tbl([""] + [n for _, n in arms], rows) if arms else '<p>Running.</p>'
    body += ('<p>Version 5 (its own test, before this one) kept every number and name of the thinker’s answer in all 37 final lines, '
             'and called the thinker or spoke for none of the 20 non-target utterances, but 10 of 40 replies named a speaker letter or '
             'quoted the transcript (“as confirmed by speakers C and D”).</p>'
             '<p><b>Version 6</b> adds sparse speaker notes. Qwen3-30B Instruct reads each training meeting in 30 s steps, in order, and may '
             'call one function, <code>save_speaker_facts</code>, only when the talk itself says who a speaker is: a name, role or gender, '
             'with a quote. A rule checks every fact against the transcript (a self-introduction, “I’m the …”, a pronoun used by someone else). '
             'Facts were saved in 32 of 5,152 steps, mostly names from self-introductions; 12 of 14 roles that can be scored match AMI’s '
             'labels. The teacher then rewrote the 265 final lines that named letters or quoted (“Poppy is the industrial designer”); 78 more '
             'fell back to the thinker’s answer with letters replaced (“one participant”), and 14 that could not be cleaned were dropped. '
             'The notes reach MiniCPM with the answer, so any name it says is in its input.</p>'
             '<p>In this test, version 6 named no speaker letters (version 5: 10 of 36) and still kept every number and name and stayed quiet '
             'for all 20 non-target utterances. It is vaguer about sources instead: 13 of 36 answers say “as confirmed by multiple speakers” '
             'or “someone mentioned” (version 5: 9), and once it credited “Mira”, the assistant’s own name in the question. Only 1 of the 40 '
             'test requests comes with a speaker note, so how well MiniCPM uses names still needs its own test. In the teacher-forced check '
             'version 6 is slightly lower than version 5 (silent while waiting 86.0% vs. 90.5%). All arms in this table ran with thinker output '
             'held until the current line ends.</p>')
    body += '<h3>Teacher-forced check (140 held-out samples, step 600)</h3>'
    hist = {v: rep[v]["history"][-1] for v in rep}
    base = rep["v2"]["history"][0]
    rows = []
    for key, label in [("consult_hit", "<code>&lt;consult&gt;</code> at the request end"), ("early_consult", "<code>&lt;consult&gt;</code> too early"),
                       ("false_consult", "<code>&lt;consult&gt;</code> on non-target speech"), ("wait_listen", "Silent while waiting"),
                       ("answer_token_acc", "Final line, tokens correct"), ("progress_token_acc", "Progress lines, tokens correct")]:
        f = lambda d: f'{100 * d[key]:.1f}%' if d and key in d else "–"
        rows.append((label, f(base), f(hist.get("v1")), f(hist.get("v2")), f(hist.get("v4")), f(hist.get("v5")), f(hist.get("v6"))))
    body += tbl(["", "Untrained", "Version 1", "Version 2", "Version 4", "Version 5", "Version 6"], rows)
    body += '</section>'

    body += one_to_one(target)
    body += waiting_lines(SFT, target, DATA, tbl)

    # ---- demos
    body += '<section id="demos"><h2>Demos: the same request, before and after training</h2>'
    body += '<p>Each player mixes what MiniCPM heard with what it said. The thinker’s output arrives at the same times in every column.</p>'
    runs = free3["runs"]
    by = {}
    for x in runs:
        by.setdefault(x["id"], {})[x["arm"]] = x
    for rid, arms_ in by.items():
        have = [(k, n) for k, n in ARMS if arms_.get(k, {}).get("demo_audio")]
        if len(have) < 2:
            continue
        x0 = arms_[have[0][0]]
        out = f'<article class="sample" id="demo-{e(rid)}"><h3>“{e(x0["request"])}”<span class="pill">{e(x0["kind"])}</span></h3>'
        if x0.get("thinker_answer") is not None:
            out += f'<p class="muted">Thinker’s answer: “{e(x0["thinker_answer"] or "none by 30 s")}”</p>'
            teach = [x for x in x0.get("teacher_lines", []) if x["kind"] != "opening"]
            if teach:
                out += '<p class="muted">Teacher lines: ' + " · ".join(f'“{e(x["text"])}”' for x in teach) + '</p>'
        out += '<div class="arms">'
        for k, name in have:
            x = arms_[k]
            shutil.copy2(SFT / FREE / "demos" / x["demo_audio"], target / "demos" / x["demo_audio"])
            out += f'<div class="arm"><h4>{e(name)}</h4><audio controls preload="none" src="../{DATA}/demos/{e(x["demo_audio"])}" aria-label="{e(name)} demo"></audio>'
            if x["kind"] == "non-target":
                said = " ".join(x.get("spoke") or [])
                out += f'<p class="said">{("Said: “" + e(said) + "”") if said else "Stayed silent."}</p>'
            else:
                if x["consult_unit"] is None:
                    out += '<p class="said">Did not call the thinker.</p>'
                for t in x.get("before_answer", []):
                    out += f'<p class="said"><b>Before answer:</b> “{e(t)}”</p>'
                for t in x.get("after_answer", []):
                    out += f'<p class="said"><b>After answer:</b> “{e(t)}”</p>'
            out += '</div>'
        body += out + '</div></article>'
    body += '</section>'
    body += (f'<p><a href="../{DATA}/samples.json">Download the sample timelines</a> · Audio source: '
             '<a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> (CC BY 4.0), with synthesised requests.</p></div>')
    (target / "samples.json").write_text(json.dumps(review, indent=1) + "\n")
    collection(PAGE, "experiments", "Interaction-model training",
               "Training MiniCPM-o 4.5 to call the thinker, wait, and paraphrase what the thinker finds: training data by case, "
               "and behaviour before and after fine-tuning.", body, experiment_subtabs("training-data"), "../")
    p = ROOT / PAGE
    p.write_text(refresh_page(p, p.read_text(), navigation_only=True).replace("</head>", STYLE + "</head>"))


if __name__ == "__main__":
    build()
