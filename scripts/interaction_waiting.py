"""Versions 13–19 section of the interaction-training page: lines while the thinker works, compared with version 9.

Reads exp/interaction_20261212/sft/run-v9 and run-v19 (eval7-scored.json, free-eval-*.json, fillers-*.json,
eval7-configs.json, demos7/) and review17/samples.json.
"""
import json
import shutil

from build_reviewed_benchmark import e

ARMS = {"v9": "Version 9", "v16": "Version 16", "v17": "Version 17", "v19": "Version 19"}
DEMOS = [("AUTH-bread", "Earlier control: a simple question"), ("AUTH-pet", "Earlier control: a suggestion"),
         ("AUTH-math", "Earlier control: needs the thinker"), ("S7v-q01223", "Two quick questions"),
         ("S7v-r01293", "A quick question, then a calculation"), ("S7v-o01341", "A question, then talk to the dog"),
         ("S7v-r01298", "A quick question, then a word problem"),
         ("LONG-IN1008", "5-minute meeting, two requests"), ("LONG-ES2011a", "Another 5-minute meeting, two requests")]


def load(p):
    return json.loads(p.read_text())


def filler_stats(sft, arms_all=("v9", "v16", "v17", "v19")):
    """Thinker-wait tests on a fixed set of waits. The front end holds the answer until a line ends, so a talkative model
    gets its answer later; each item's answer time is therefore the earliest across models (the thinker's own), and only
    items where the thinker needs 4 s or more after its first output count. Per model: a line started before that time,
    and a silence of 4 s or more between the thinker call and that time."""
    import collections
    runs = {a: {(x["set"], x["id"]): x for x in load(sft / f"run-{a}/fillers-{a}.json")["runs"] if not x.get("error")}
            for a in arms_all if (sft / f"run-{a}/fillers-{a}.json").is_file()}

    def units(x):
        t = x["turns"][-1]
        c = t["consult_unit"]
        if c is None:
            return None
        tl = x["timeline"]
        th = [u["unit"] for u in tl if u["input"] == "text" and u["unit"] >= c and any(i.startswith(("[thinking]", "[reasoning finished]")) for i in u["injected"])]
        ans = next((u["unit"] for u in tl if u["input"] == "text" and u["unit"] >= c and any("[answer]" in i for i in u["injected"])), None)
        return (c, th[0], ans) if th and ans is not None else None
    out = {}
    for tag in ("fillers-slow", "fillers-block"):
        keys = set.intersection(*[{k for k in r if k[0] == tag} for r in runs.values()])
        res = {a: collections.Counter() for a in runs}
        for k in sorted(keys):
            ku = {a: units(runs[a][k]) for a in runs}
            if any(v is None for v in ku.values()):
                continue
            first, ans = min(v[1] for v in ku.values()), min(v[2] for v in ku.values())
            if ans - first < 4:
                continue
            for a in runs:
                aud = {u["unit"]: u for u in runs[a][k]["timeline"] if u["input"] == "audio"}
                talk = lambda m: bool(aud.get(m) and aud[m]["text"].strip())
                c = ku[a][0]
                j = c
                while talk(j):
                    j += 1
                run = best = 0
                for m in range(c, ans + 1):
                    run = 0 if talk(m) else run + 1
                    best = max(best, run)
                res[a]["n"] += 1
                res[a]["line"] += any(talk(m) and not talk(m - 1) and m > j for m in range(first, ans))
                res[a]["sil4"] += best >= 4
        out[tag] = res
    return out


def waiting_lines(sft, target, data, tbl):
    p = sft / "run-v19/eval7-scored.json"
    if not p.is_file():
        return ""
    d = load(p)
    sm, runs = d["summary"], d["runs"]
    meet = {a: next(iter(load(sft / f"run-{a}/free-eval-{a}.json")["summary"].values())) for a in ARMS}
    fl = filler_stats(sft)
    rv = load(sft / "review17/samples.json")
    st, ov = rv["stats"], rv["overlay"]
    (target / "demos19").mkdir(exist_ok=True)
    out = ('<section id="waiting"><h2>Lines while the thinker works (versions 8–19)</h2>'
           '<p>Versions 8–19 keep the one-to-one setup of version 7, add sessions where the user talks over the reply and meetings with '
           'two requests, and change what MiniCPM says while it waits. Version 9 lines were short and flat (“I’m looking at lost write '
           'access to data.”). From version 10 on, Qwen4-35B-A3B (FP8) reads the reasoning so far and writes one hedged line of 10–20 '
           'words with fillers (“hmm”, “okay, so”) that sums up where the thinking stands and keeps its numbers and names; lines that '
           'give away the final answer are dropped. Version 11 adds short lines (5–9 words) when the answer is only 1–3 s away '
           f'({ov["short_added"]}) and starts each line in the second new reasoning reaches MiniCPM. Version 12 adds short lines after '
           f'finished reasoning that arrives in one block ({ov["finished_added"]}). Version 13 replays {ov["slow_wanted"]} one-to-one Thinking traces three to four times slower with fresh lines, and counts the 56 barge-in sessions with a quick question twice. Versions 14 and 15 train on the same data as version 13 but weight the first token of each waiting line, the decision to start talking when new reasoning arrives, five times (version 14) or three times (version 15) in the loss. Version 16 keeps the version 15 weighting and adds a copy of 300 meeting requests with a 0.8–1.5 s pause inside (MiniCPM keeps listening through it and calls the thinker at the end), and a short stall line (“Give me a second.”) 3 s after the acknowledgement in block mode, when nothing has arrived yet. Version 17 is version 16 with the block-mode stall line 2 s after the acknowledgement. Version 19 trains on the version 17 data but counts the listening targets through a pause inside the request four times in the loss (version 18, with more pause copies instead, did not help). Data: {sum(v["samples"] for v in st.values()):,} samples, '
           f'{sum(v["hours"] for v in st.values()):.0f} hours. See the <a href="training-data-latest.html">training data review</a> for samples and their voiced targets.</p>')
    a2 = list(ARMS)
    c = lambda a, s, k: str(sm[a][s][k])
    rows = [
        ["One-to-one quick questions answered (of 88)"] + [c(a, "solo quick turns", "replied") for a in a2],
        ["… good (judge)"] + [c(a, "solo quick turns", "good") for a in a2],
        ["… median time to the first word"] + [f'{sm[a]["solo quick turns"]["first_speech_median_s"]:.2f} s' for a in a2],
        ["… previous reply ran on into the next question"] + [c(a, "solo quick turns", "spoke_during_turn") for a in a2],
        ["One-to-one reasoning: thinker within 2 s (of 30)"] + [c(a, "solo reasoning (last turn)", "consult_within_2s") for a in a2],
        ["One-to-one reasoning: good answers (judge)"] + [c(a, "solo reasoning (last turn)", "good") for a in a2],
        ["Speech for someone else: spoke (of 14)"] + [c(a, "solo other (last turn)", "replied") for a in a2],
        ["FD-Bench user segments: good (judge, of 139)"] + [c(a, "FD-Bench turns", "good") for a in a2],
        ["5-minute meetings: thinker within 2 s (of 16 requests)"] + [c(a, "long meetings", "consult_within_2s") for a in a2],
        ["Meeting test: thinker within 2 s (of 40)"] + [str(meet[a]["consult_within_2s"]) for a in a2],
        ["Meeting test: thinker called and had an answer (of 40)"] + [str(meet[a]["answered"]) for a in a2],
        ["Meeting test: thinker called for non-target speech (of 20)"] + [str(meet[a]["false_consult"]) for a in a2],
    ]
    pp = lambda a: next((q for q in (sft / f"run-{a}/free-eval-pause-{a}.json", sft / f"run-v16/free-eval-pause-{a}.json") if q.is_file()), None)
    pz = {a: next(iter(load(pp(a))["summary"].values())) for a in a2 if pp(a)}
    rows += [["Requests with a pause inside: thinker called during the pause (of 40)"] + [str(pz[a]["consult_in_pause"]) if a in pz else "–" for a in a2],
             ["… thinker called within 2 s of the real end"] + [str(pz[a]["consult_within_2s"]) if a in pz else "–" for a in a2]]
    for tag, name in (("fillers-slow", "slow thinker (×3), streamed"), ("fillers-block", "finished reasoning in one block")):
        rows += [[f"Waits, {name}: a line starts before the answer"] + [f'{fl[tag][a]["line"]} of {fl[tag][a]["n"]}' for a in a2],
                 ["… waits with 4 s or more of silence"] + [f'{fl[tag][a]["sil4"]} of {fl[tag][a]["n"]}' for a in a2]]
    out += ('<p>Held-out sessions, voices and meetings; FD-Bench is test-only and its audio is not reproduced. The wait tests replay '
            '49 reasoning requests with a thinker three times slower, and 49 where the finished reasoning arrives at once, 4 s before the '
            'answer. The front end holds the answer until a line ends, so a talkative model gets its answer later; the wait rows therefore use the same waits for every version (the thinker needs 4 s or more after its first output) and the earliest answer time across versions.</p>')
    out += tbl([""] + [ARMS[a] for a in a2], rows)
    out += ('<p>Version 19 is the candidate. With a pause inside the request, the thinker is called during the pause in 1 of 40 '
            'held-out requests (version 17: 5 in two seeds, version 16: 2 and 5), and 38 calls come within 2 s of the real end. The '
            'long-meeting request that earlier versions called during a mid-request pause (“…what the target age group is”) is now called '
            'at its end; 15 of 16 long-meeting requests get their call within 2 s. It keeps the version 17 waits (block mode: 3 of 46 with '
            '4 s of silence; slow thinker: none), answers 86 of 88 quick questions with 84 good (untrained: 85 and 83), and stays silent '
            'for all 14 remarks meant for someone else. Meeting test: 39 of 40 on time and 37 answered, none for non-target speech. '
            'Weaker: the judge marks 11 of 16 long-meeting answers good (version 17: 14); the answers that changed verdict say nearly the '
            'same thing in both versions. The one meeting request that no version called the thinker for had lost the assistant’s name in '
            'its recording (Whisper checks found 17 such clips; 3 more are likely mishearings). With the 17 recorded again, version 19 '
            'calls the thinker on time for all 40 meeting requests (38 answered) and for 39 of 40 pause-test requests. Still wrong: one '
            'block-mode wait of 13 s gets no stall line. Retraining on the corrected clips (version 21) gives about the same results.</p>')
    by = {}
    for x in runs:
        if x.get("demo_audio") and x["arm"] in ARMS:
            by.setdefault(x["id"], {})[x["arm"]] = x
    out += '<h3>Demos on the earlier tasks</h3><p>Each player mixes what MiniCPM heard with what it said.</p>'
    for sid, title in DEMOS:
        if sid not in by:
            continue
        x0 = next(iter(by[sid].values()))
        body = f'<article class="sample" id="demo19-{e(sid)}"><h3>{e(title)}</h3><ul>' + "".join(f'<li>“{e(t["text"] or "")}”</li>' for t in x0["turns"]) + '</ul><div class="arms">'
        for arm in ARMS:
            if arm not in by[sid]:
                continue
            x = by[sid][arm]
            shutil.copy2(sft / f"run-{arm}/demos7" / x["demo_audio"], target / "demos19" / x["demo_audio"])
            body += f'<div class="arm"><h4>{e(ARMS[arm])}</h4><audio controls preload="none" src="../{data}/demos19/{e(x["demo_audio"])}" aria-label="{e(ARMS[arm])} demo"></audio>'
            for i, t in enumerate(x["turns"]):
                what = ("Called the thinker. " if t["consult_unit"] is not None else "") + (f'“{e(t["reply"][:300])}”' if t["reply"] else "Stayed silent.")
                body += f'<p class="said"><b>Turn {i + 1}:</b> {what}</p>'
            body += '</div>'
        out += body + '</div></article>'
    label = {"thinking": "Thinking, real speed", "thinking-slow": "Thinking, three times slower",
             "block": "Thinking, finished reasoning in one block", "instruct": "Instruct (no reasoning)"}
    cr = load(sft / "run-v19/eval7-configs.json")["runs"]
    out += '<h3>Same request, different thinkers (version 19)</h3><p>The thinker’s answer differs between settings; MiniCPM says what it is given.</p>'
    for rid in dict.fromkeys(x["id"] for x in cr):
        cs = [x for x in cr if x["id"] == rid]
        body = f'<article class="sample"><h3>“{e(cs[0]["request"])}”</h3><div class="arms">'
        for x in cs:
            shutil.copy2(sft / "run-v19/demos7" / x["demo_audio"], target / "demos19" / x["demo_audio"])
            body += (f'<div class="arm"><h4>{e(label[x["tag"]])}</h4><audio controls preload="none" src="../{data}/demos19/{e(x["demo_audio"])}" aria-label="{e(label[x["tag"]])}"></audio>'
                     f'<p class="muted">Thinker done after {x["thinker_seconds"]:.1f} s.</p><p class="said">“{e(x["turn"]["reply"][:400])}”</p></div>')
        out += body + '</div></article>'
    return out + '</section>'
