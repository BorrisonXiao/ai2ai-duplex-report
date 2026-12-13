"""Render review samples of interaction-model (MiniCPM-o 4.5) training data.

Reads exp/interaction_20261212/samples/samples.json from the workspace, copies the input-channel audio and
the sample data into research/training-data/, and writes experiments/training-data.html.
"""
import json
import shutil
from pathlib import Path

from build_navigation import ROOT, collection, refresh_page
from build_reviewed_benchmark import e
from site_navigation import experiment_subtabs

WORKSPACE = ROOT.parent
SRC = WORKSPACE / "exp/interaction_20261212/samples"
DATA = "research/training-data"
PAGE = "experiments/training-data.html"
STYLE = ('<style>section[id],article[id]{scroll-margin-top:5rem}audio{max-width:100%;margin:.4rem 0}'
         '.sample{margin:1.4rem 0;padding:1rem;border:1px solid var(--line,#ccc);border-radius:.6rem}'
         '.status{display:inline-block;font-size:.8rem;padding:.05rem .45rem;border-radius:.3rem;border:1px solid currentColor;margin-left:.4rem}'
         '.table-scroll{overflow-x:auto}.tl{overflow-x:auto}.tl table{width:100%;border-collapse:collapse;font-size:.88rem}'
         '.tl td,.tl th{padding:.25rem .4rem;border-bottom:1px solid var(--line,#ddd);vertical-align:top;text-align:left}'
         '.tl td.k{white-space:nowrap;font-variant-numeric:tabular-nums}.tl code{white-space:pre-wrap}'
         '.tl tr.quiet td{opacity:.6}.tl td.inj{font-style:italic}.legend{overflow-x:auto}.legend table{width:100%}.legend td,.legend th{text-align:left;vertical-align:top}'
         '.sample code,.legend code,.tl td{overflow-wrap:anywhere;word-break:break-word;white-space:pre-wrap}</style>')
STATUS = {"automatic": "Automatic", "drafted": "Drafted for review", "planned": "Planned (text only)"}


def timeline(units):
    rows, i = [], 0
    while i < len(units):
        u = units[i]
        quiet = u["injected"] is None and u["target"] == "<|listen|>"
        if quiet:
            j = i
            while j + 1 < len(units) and units[j + 1]["injected"] is None and units[j + 1]["target"] == "<|listen|>":
                j += 1
            heard = " ".join(x["heard"] for x in units[i:j + 1] if x["heard"] and x["heard"] != "…")
            span = f"{i}" if i == j else f"{i}–{j}"
            rows.append(f'<tr class="quiet"><td class="k">{span}</td><td>{e(heard) or ("(speech continues)" if any(x["heard"] for x in units[i:j+1]) else "(silence)")}</td>'
                        f'<td></td><td><code>&lt;|listen|&gt;</code>{" ×" + str(j - i + 1) if j > i else ""}</td></tr>')
            i = j + 1
            continue
        rows.append(f'<tr><td class="k">{i}</td><td>{e(u["heard"])}</td><td class="inj">{e(u["injected"] or "")}</td><td><code>{e(u["target"])}</code></td></tr>')
        i += 1
    return ('<div class="tl"><table><thead><tr><th scope="col">Unit (s)</th><th scope="col">Heard in this unit</th>'
            '<th scope="col">Injected from the thinking layer</th><th scope="col">Target output</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def sample_block(n, s):
    out = f'<article class="sample" id="{e(s["id"])}"><h3>{n}. {e(s["title"])}<span class="status">{e(STATUS[s["status"]])}</span></h3>'
    out += f'<p><b>Condition:</b> {e(s["condition"])}</p><p>{e(s["summary"])}</p>'
    if s["status"] == "planned":
        out += '<div class="tl"><table><tbody>' + "".join(f'<tr><th scope="row">{e(a)}</th><td><code>{e(b)}</code></td></tr>' for a, b in s["script"]) + "</tbody></table></div></article>"
        return out
    out += f'<p><b>Source:</b> {e(s["source"])} · <b>Length:</b> {s["duration_s"]:.1f} s · <b>Assistant name in the system prompt:</b> {e(s["assistant_name"])}</p>'
    out += f'<audio controls preload="none" aria-label="Input audio for sample {n}" src="../{DATA}/{e(s["audio"])}"></audio>'
    out += f'<details><summary>System prompt</summary><p><code>{e(s["system_prompt"])}</code></p></details>'
    if s.get("thinker"):
        t = s["thinker"]
        out += f'<p><b>Thinker:</b> {e(t["model"])}, first answer token {t["first_answer_s"]:.2f} s after it started (December run). Recorded answer: “{e(t["answer"])}”</p>'
    if s.get("reference"):
        out += f'<p><b>Reference answer:</b> {e(s["reference"])}</p>'
    if s.get("notes") and len(s["notes"]) > 1:
        out += '<details open><summary>Notes from the thinking layer and the narration targets</summary><ul>' + "".join(
            f'<li>{x["arrival"]:.1f} s after <code>&lt;consult&gt;</code> · [{e(x["type"])}] {e(x["note"])}</li>' for x in s["notes"]) + '</ul><ul>' + "".join(
            f'<li>Speak from {x["start"]:.1f} s · “{e(x["text"])}”</li>' for x in s["narration"]) + '</ul></details>'
    if s.get("sentence_ends_s"):
        out += '<p><b>Eligible sentence ends (s):</b> ' + e(", ".join(f"{x:.2f}" for x in s["sentence_ends_s"])) + '</p>'
    out += '<details><summary>Unit-by-unit timeline</summary>' + timeline(s["units"]) + '</details></article>'
    return out


def build():
    d = json.loads((SRC / "samples.json").read_text())
    target = ROOT / DATA
    (target / "audio").mkdir(parents=True, exist_ok=True)
    for s in d["samples"]:
        if s.get("audio"):
            shutil.copy2(SRC / s["audio"], target / s["audio"])
    (target / "samples.json").write_text(json.dumps(d, indent=1) + "\n")
    jobs = json.loads((WORKSPACE / "research/interaction_20261212/jobs-snapshot.json").read_text())
    body = '<ul>'
    body += '<li>Each sample is a timeline of 1-second units in MiniCPM-o 4.5’s duplex format: the audio heard in the unit, any text injected from the thinking layer, and the token sequence the model should emit. The audio player plays the model’s input channel only; its own speech is never an input.</li>'
    body += '<li><b>Automatic</b> samples derive targets by rule from corpus annotations or recorded thinker outputs. <b>Drafted</b> samples use notes and narration written for this review from the reference evidence; the trace pilot will replace them with notes summarised from real reasoning traces. <b>Planned</b> conditions are text only until their audio is synthesised with the frozen F5-TTS participant recipe.</li>'
    body += '<li>Only sample 1 is training tonight: a boundary adapter (LoRA) on 70 AMI meetings plus 14 for validation, 47.6 hours with 28,304 boundary units. These meetings come from AMI series that never appear in the benchmark. Samples 2–11 show proposed formats for the main interaction-model data, which waits for your review.</li>'
    body += '<li>The assistant’s name lives in the system prompt. These examples use “Aria” (Duplex-MPE) and “Assistant” (AMI and ConEC). Synthesised training requests will draw names from a pool and place them anywhere in the sentence, and will include implicit requests and turns that mention the name without asking anything.</li></ul>'
    body += '<nav aria-label="Page sections" class="review-tabs secondary-tabs"><a href="#format">Format</a><a href="#samples">Samples</a><a href="#jobs">Jobs</a><a href="#next">Next steps</a></nav>'
    body += '<section id="format"><h2>Format</h2><div class="table-scroll legend"><table><thead><tr><th scope="col">Token or field</th><th scope="col">Meaning</th></tr></thead><tbody>'
    for a, b in [("<|listen|>", "Native MiniCPM decision: stay silent and keep listening in this unit."),
                 ("<|vad_end|>", "Boundary adapter only: replaces <|listen|> in a unit where a sentence of at least four words ended at least 0.5 s before the unit’s end."),
                 ("<consult>", "Proposed new token: start the thinker on the current request. Emitted in the unit where the request’s intent is complete."),
                 ("<cancel>", "Proposed new token: drop the outstanding request (a person answered it, or the requester withdrew or changed it)."),
                 ("<|speak|> … <|chunk_eos|>", "Native speech for one unit, about 2.5 words per second; <|turn_eos|> ends the reply."),
                 ("<tool_response>[type] …</tool_response>", "Text injected into a text-only unit when a note arrives. Types: interpretation, evidence, guess, revision, final.")]:
        body += f'<tr><th scope="row"><code>{e(a)}</code></th><td>{e(b)}</td></tr>'
    body += '</tbody></table></div><p>Rules for narration targets: say what is being looked for first; voice evidence with its source; keep guesses tentative; never state the answer before the final note; correct earlier statements explicitly; stay silent when another person speaks; answer directly when the result arrives within about two seconds.</p></section>'
    body += '<section id="samples"><h2>Samples</h2>' + "".join(sample_block(i, s) for i, s in enumerate(d["samples"], 1)) + '</section>'
    body += '<section id="jobs"><h2>Jobs launched on 12 December</h2><div class="table-scroll"><table><thead><tr><th scope="col">Job</th><th scope="col">Purpose</th><th scope="col">GPUs per job</th><th scope="col">State at publication</th></tr></thead><tbody>'
    for j in jobs["jobs"]:
        body += f'<tr><th scope="row">{e(j["id"])}</th><td>{e(j["purpose"])}</td><td>{e(j["gpus"])}</td><td>{e(j["state"])}</td></tr>'
    body += f'</tbody></table></div><p>Snapshot taken {e(jobs["taken"])}. Every GPU job loads its own models on GPU 0.</p></section>'
    body += '<section id="next"><h2>Next steps and goals</h2><ul>'
    for t in ["Review samples 2–11 and mark changes to tokens, timing or wording. Goal: freeze the data format before generating the main training set.",
              "Replace drafted notes with trace-pilot notes once job 2744672 finishes. Goal: narration targets grounded in real reasoning, with measured arrival times.",
              "Check the boundary adapter’s fidelity record and validation curve when job 2744824 runs. Goal: a frozen boundary arm for the held-out cut comparison.",
              "After review, synthesise new requests in more training conversations (more AMI meetings, other meeting and call corpora, and generated multi-party scenarios with varied assistant names). Goal: a main training set that generalises beyond one corpus and one name."]:
        body += f'<li>{e(t)}</li>'
    body += '</ul></section>'
    body += f'<p><a href="../{DATA}/samples.json">Download all sample timelines</a> · Audio sources: <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> (CC BY 4.0) and <a href="https://huggingface.co/datasets/ChengqianMa/Duplex-MPE">Duplex-MPE</a> (CC BY 4.0).</p>'
    collection(PAGE, "experiments", "Interaction-model training data: samples for review",
               "Proposed 1-second unit targets for fine-tuning MiniCPM-o 4.5 as the interaction model: eight audio examples and three text-only plans.",
               body, experiment_subtabs("training-data"), "../")
    p = ROOT / PAGE
    p.write_text(refresh_page(p, p.read_text(), navigation_only=True).replace("</head>", STYLE + "</head>"))


if __name__ == "__main__":
    build()
