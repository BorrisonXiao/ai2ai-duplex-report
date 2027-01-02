"""Review page for the latest interaction-model training data (versions 17 and 19): statistics by source, the sources, and one
training sample per case with its audio and second-by-second targets. Reads exp/interaction_20261212/sft/review17/
(written by research/interaction_20261212/sft/export9.py)."""
import shutil

from build_navigation import ROOT, collection, refresh_page
from build_reviewed_benchmark import e
from site_navigation import experiment_subtabs
from build_training_data import STYLE, load, tbl, timeline

SRC = ROOT.parent / "exp/interaction_20261212/sft/review17"
DATA = "research/interaction-training-latest"
PAGE = "experiments/training-data-latest.html"


def card(s):
    out = f'<article class="sample" id="{e(s["id"])}"><h3>{e(s["case"])}</h3><p class="muted">{e(s["what"])}</p>'
    out += (f'<p class="k"><b>What MiniCPM hears</b></p><audio controls preload="none" src="../{DATA}/{e(s["audio"])}" aria-label="Input audio, {e(s["case"])}"></audio>')
    if s.get("voiced"):
        out += (f'<p class="k"><b>Voiced: the same audio with MiniCPM saying its training targets</b> (its own voice, every word and '
                f'pause forced to the target)</p><audio controls preload="none" src="../{DATA}/{e(s["voiced"])}" aria-label="Voiced training target, {e(s["case"])}"></audio>')
    facts = [("Source", e(s["source"])), ("Assistant's name", e(s["name"]))]
    if s.get("turns"):
        facts.append(("User turns", "<br>".join(f"{i + 1}. “{e(t)}”" for i, t in enumerate(s["turns"]))))
    else:
        facts.append(("Request" if s["kind"] != "non-target" else "Utterance", "“" + e(s["request"]) + "”"))
    if s.get("barge"):
        facts.append(("Barge-in", f'turn {s["barge"]["turn"] + 1} starts at {s["barge"]["onset"]:.1f} s while MiniCPM is talking; it ends its turn at second {s["barge"]["stop_unit"]}'))
    if s.get("ack"):
        facts.append(("MiniCPM says first", "“" + e(s["ack"]) + "”"))
    if s.get("thinker"):
        mode = {"block": "finished reasoning in one block, answer a few seconds later", "stream": "reasoning streamed every 2 s"}.get(s.get("mode"), "answer only")
        pace = f' · pace ×{1 / s["time_scale"]:.2f}' if s.get("time_scale") and abs(s["time_scale"] - 1) > 1e-6 else ""
        facts.append(("Thinker", e(s["thinker"]) + " · " + e(mode) + e(pace)))
    if s.get("thinker_answer"):
        facts.append(("Thinker's answer (as handed over)", "“" + e(s["thinker_answer"]) + "”"))
    if s.get("finished_line"):
        facts.append(("Line from the finished reasoning", "“" + e(s["finished_line"]) + "”"))
    if s.get("lines"):
        facts.append(("Teacher lines", "<br>".join(f'[{e(x["kind"])}] “{e(x["text"])}”' for x in s["lines"])))
    if s["kind"] == "non-target":
        facts.append(("Target", "stay silent: <code>&lt;|listen|&gt;</code> every second"))
    if s["kind"] == "solo-quick":
        facts.append(("Target", "MiniCPM's own recorded replies, token for token"))
    out += tbl(["", ""], facts).replace('<thead><tr><th scope="col"></th><th scope="col"></th></tr></thead>', "")
    out += '<details><summary>Second-by-second training target</summary>' + timeline(s) + '</details></article>'
    return out


def build():
    d = load(SRC / "samples.json")
    st = d["stats"]
    target = ROOT / DATA
    if target.exists():
        shutil.rmtree(target)
    (target / "audio").mkdir(parents=True)
    for s in d["samples"]:
        shutil.copy2(SRC / s["audio"], target / s["audio"])
        if s.get("voiced"):
            shutil.copy2(SRC / s["voiced"], target / s["voiced"])
    src = list(st)
    tot = lambda k: sum(st[x].get(k, 0) for x in src)
    num = lambda v: f"{v:,}"
    body = '<div class="it">'
    body += ('<nav aria-label="Page sections" class="review-tabs secondary-tabs"><a href="#glance">At a glance</a><a href="#sources">Sources</a>'
             '<a href="#format">What MiniCPM receives</a><a href="#samples">Samples</a></nav>')
    body += '<section id="glance"><h2>At a glance</h2>'
    body += (f'<p>{num(d["captured"])} training sequences, {sum(st[x]["hours"] for x in src):.1f} hours of audio, used to train '
             'the candidate version 19 (LoRA on MiniCPM-o 4.5, 600 steps; the first token of each waiting line weighted three times and the listening targets through a pause inside the request four times; the data is that of version 17). Validation samples come from held-out meeting series and held-out voices.</p>')
    g = lambda k, f=num: [f(st[x].get(k, 0)) for x in src] + [f(tot(k))]
    rows = [
        ["Samples (training / validation)"] + [f'{st[x]["train"]:,} / {st[x]["validation"]:,}' for x in src] + [f'{tot("train"):,} / {tot("validation"):,}'],
        ["Audio (hours)"] + [f'{st[x]["hours"]:.1f}' for x in src] + [f'{sum(st[x]["hours"] for x in src):.1f}'],
        ["Requests sent to the thinker (<code>&lt;consult&gt;</code>)"] + g("consults"),
        ["… Thinking thinker / Instruct thinker"] + [f'{st[x]["thinker"].get("Thinking", 0)} / {st[x]["thinker"].get("Instruct", 0)}' for x in src]
        + [f'{sum(st[x]["thinker"].get("Thinking", 0) for x in src)} / {sum(st[x]["thinker"].get("Instruct", 0) for x in src)}'],
        ["… Thinking: reasoning streamed / finished block"] + [f'{st[x]["mode"].get("stream", 0)} / {st[x]["mode"].get("block", 0)}' for x in src]
        + [f'{sum(st[x]["mode"].get("stream", 0) for x in src)} / {sum(st[x]["mode"].get("block", 0) for x in src)}'],
        ["Progress lines from unfinished reasoning"] + g("progress"),
        ["Lines from finished reasoning (block mode)"] + g("finished"),
        ["Final lines reworded / thinker's answer kept"] + [f'{st[x]["final_reworded"]} / {st[x]["final_verbatim"]}' for x in src]
        + [f'{tot("final_reworded")} / {tot("final_verbatim")}'],
        ["Answers with speaker letters replaced from the notes"] + g("answer_cleaned"),
        ["Speaker notes handed over with the answer"] + g("speakers_note"),
        ["Speech not for the assistant (silence targets)"] + [num(st[x]["kinds"].get("non-target", 0)) for x in src] + [num(sum(st[x]["kinds"].get("non-target", 0) for x in src))],
        ["Seconds of MiniCPM's own recorded quick replies"] + g("quick_units"),
        ["Barge-in sessions"] + g("barge"),
        ["Meeting requests with a pause inside"] + g("pauses"),
        ["Samples with a short stall line (“Give me a second.”)"] + g("stalls"),
        ["Meetings"] + [num(st[x]["meetings"]) if st[x]["meetings"] else "–" for x in src] + ["81 (84 downloaded)"],
    ]
    body += tbl([""] + src + ["all"], rows)
    j7, j8, ov = d["judge"]["one_to_one"], d["judge"]["barge_in"], d["overlay"]
    body += ('<p>Kinds of meeting samples: ' + ", ".join(f'{v} {e(k)}' for k, v in st["meetings"]["kinds"].items())
             + f'. One-to-one sessions: {st["one-to-one"]["kinds"].get("solo-quick", 0)} end with a quick question, '
             f'{st["one-to-one"]["kinds"].get("solo-reason", 0)} with a reasoning request, {st["one-to-one"]["kinds"].get("non-target", 0)} with speech for someone else; '
             f'voices from {d["voices"]} LibriSpeech speakers.</p>')
    body += '</section>'
    body += '<section id="sources"><h2>Sources and checks</h2>'
    body += tbl(["Part", "Source", "Checks"], [
        ("Meeting audio", "AMI Meeting Corpus, 84 meetings outside every benchmark series (Mix-Headset, CC BY 4.0); 70 training and 14 validation meetings, split by series",
         "No benchmark conversation (Duplex-MPE, AMI/ConEC test questions) is used"),
        ("Meeting requests and non-target speech", "Written by Qwen3-30B-A3B-Instruct from the last 4 minutes of the transcript; spoken by F5-TTS in the requester's own voice, mixed into the meeting",
         "Speaking-rate check with re-rendering"),
        ("One-to-one sessions", f'Written by Qwen3-30B-A3B-Instruct (quick questions on 24 topics, calculations on 22, speech for someone else); voices cloned with F5-TTS from {d["voices"]} LibriSpeech speakers (CC BY 4.0), training and validation voices disjoint',
         f'{j7["rejected_live"].get("turn audio missing", 0)} sessions dropped for unrendered audio; phone-call utterances dropped ({j7.get("dropped_phone", 0)})'),
        ("Quick replies", "Untrained MiniCPM-o 4.5 answering each session live with its own prompt; kept token for token",
         f'Judge (Qwen3-30B): {j7["good_replies"]} of {j7["replies"]} replies good; sessions with a bad, overlong or missing reply dropped; kept {j7["kept"]} sessions'),
        ("Barge-in", "The same sessions replayed with the next turn starting 2–4 s into MiniCPM's reply; it ends its turn one second after the user starts",
         f'Judge: {j8["good_replies"]} of {j8["replies"]} replies good; kept {j8["kept"]}'),
        ("Two requests in one meeting", "Two requests from the same training meeting, 90–240 s apart, with the meeting in between", "Same name or no name for the second request"),
        ("Thinker output", "Qwen3-Omni-30B Thinking and Instruct on the request audio, the last 20 s of audio and the transcript; replayed at ×0.5–×2.5 speed. One-to-one: hard requests mostly to Thinking, easy ones mostly to Instruct",
         "Real traces with their recorded timing"),
        ("Progress and final lines", "Teacher: Qwen4-35B-A3B (FP8), reading the reasoning that has arrived so far. Each line is one spoken sentence of 10–20 words that sums up where the thinking stands and gives a tentative conclusion, in a hedged, human style with fillers (\"um\", \"hmm\", \"okay, so\"). A new line is drafted as soon as the previous one has been spoken and new reasoning has arrived; when the answer is only seconds away a shorter line is asked for. Each line starts on the second new reasoning reaches MiniCPM, so it always has a cue to speak", f'Lines must be specific (numbers and names from the reasoning), with no speaker letters, quotes, times or talk about \"the reasoning\"; final lines keep every number and name of the answer ({ov["final_new"]:,} written, {ov["final_retry"]} after a redraft; {ov["final_kept_old"]} kept the earlier line)'),
        ("Lines from finished reasoning", "Teacher, for block-mode samples: a hedged summary of the finished reasoning that holds back the final answer. When the answer follows within 1–3 s, a short line of 5–9 words", f'{ov["finished"]} lines ({ov.get("finished_added", 0)} of them short); {ov["progress"]} progress lines for streamed reasoning; {ov["dropped"]} drafts dropped by the checks'),
        ("Slow one-to-one thinkers", f'{ov.get("slow_wanted", 0)} one-to-one Thinking traces (training split) replayed three to four times slower, with their lines drafted afresh', "The 56 barge-in sessions ending in a quick question count twice in training"),
        ("Requests with a pause inside (version 16)", "A copy of 300 training meeting requests with a 0.8–1.5 s pause inserted at the quietest point 35–75% into the request, filled with the clip's own meeting background. MiniCPM keeps listening through the pause and calls the thinker when the request ends; these listening targets count fully in the loss", "12 copies dropped because their lines no longer fit the clip"),
        ("Short stall lines (versions 16–17)", "In block mode nothing arrives until the reasoning has finished. If nothing has come 2 s after the acknowledgement (3 s in version 16), MiniCPM says a short stall line (“Hmm, still working on it.”, “Give me a second.”, “Hmm, one moment.” or “Still checking.”); other modes keep the stall after 8 s", "Only where the stall fits before the thinker's next output"),
        ("Speaker notes", "Qwen3-30B function calls in 30 s steps, only when the talk says who someone is (name, role, gender)", "Each fact verified against the transcript; 12 of 14 scorable roles match AMI's labels"),
    ])
    body += '</section>'
    body += ('<section id="format"><h2>What MiniCPM receives</h2><p>MiniCPM hears the audio in 1-second steps. When the thinker has '
             'something, the front end hands it over as text between MiniCPM’s lines, never mid-line:</p><ul>'
             '<li><code>[thinking] …</code> new reasoning, every 2 s while the thinker works (speaker letters replaced from the notes)</li>'
             '<li><code>[reasoning finished]</code> the rest of the reasoning when it ends; in block mode the whole finished reasoning arrives this way</li>'
             '<li><code>[speakers] B is Krista, the industrial designer</code> notes for the people the answer mentions</li>'
             '<li><code>[answer] …</code> the thinker’s answer, letters replaced; or <code>[no answer]</code> after 30 s</li></ul>'
             '<p>Targets per second: <code>&lt;|listen|&gt;</code> to stay silent, <code>&lt;consult&gt;</code> to call the thinker, '
             'or <code>&lt;|speak|&gt;</code> and about 2.5 words. Each line ends its turn in a step of its own.</p></section>')
    body += '<section id="samples"><h2>Training samples</h2><p>One training sample per case. The audio plays what MiniCPM hears (meetings from 15 s before the request); MiniCPM’s own speech is not in it. Open the table to see each second’s target.</p>'
    body += "".join(card(s) for s in d["samples"])
    body += '</section>'
    shutil.copy2(SRC / "samples.json", target / "samples.json")
    body += (f'<p><a href="../{DATA}/samples.json">Download these samples and statistics</a> · Audio: '
             '<a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> and <a href="https://www.openslr.org/12">LibriSpeech</a> '
             '(both CC BY 4.0), with synthesised requests.</p></div>')
    collection(PAGE, "experiments", "Interaction-model training data (latest)",
               "What version 19 of the interaction model is trained on: meetings and one-to-one sessions, where each part comes from, "
               "and one example of every case.", body, experiment_subtabs("training-data-latest"), "../")
    p = ROOT / PAGE
    p.write_text(refresh_page(p, p.read_text(), navigation_only=True).replace("</head>", STYLE + "</head>"))


if __name__ == "__main__":
    build()
