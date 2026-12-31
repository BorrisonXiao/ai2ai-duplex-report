"""Version 12 section of the interaction-training page: lines while the thinker works, compared with version 9.

Reads exp/interaction_20261212/sft/run-v9 and run-v12 (eval7-scored.json, free-eval-*.json, fillers-*.json,
eval7-configs.json, demos7/) and review12/samples.json.
"""
import json
import shutil

from build_reviewed_benchmark import e

ARMS = {"v9": "Version 9", "v12": "Version 12 (final)"}
DEMOS = [("AUTH-bread", "Earlier control: a simple question"), ("AUTH-pet", "Earlier control: a suggestion"),
         ("AUTH-math", "Earlier control: needs the thinker"), ("S7v-q01223", "Two quick questions"),
         ("S7v-r01293", "A quick question, then a calculation"), ("S7v-o01341", "A question, then talk to the dog"),
         ("S7v-r01298", "A quick question, then a word problem"),
         ("LONG-IN1008", "5-minute meeting, two requests"), ("LONG-ES2011a", "Another 5-minute meeting, two requests")]


def load(p):
    return json.loads(p.read_text())


def filler_stats(sft, arm):
    """Thinker-wait tests: waits with 4 s or more of silence, and whether a new line was said in long waits."""
    d = load(sft / f"run-{arm}/fillers-{arm}.json")
    out = {}
    for tag in ("fillers-slow", "fillers-block"):
        n = long_n = long_spoke = sil4 = 0
        for x in d["runs"]:
            if x["set"] != tag or x.get("error"):
                continue
            t = x["turns"][-1]
            c = t["consult_unit"]
            if c is None:
                continue
            tl = x["timeline"]
            texts = [u for u in tl if u["input"] == "text" and u["unit"] >= int(t["start"])]
            first = next((u["unit"] for u in texts if any(i.startswith(("[thinking]", "[reasoning finished]")) for i in u["injected"])), None)
            ans = next((u["unit"] for u in texts if any("[answer]" in i for i in u["injected"])), None)
            if first is None or ans is None:
                continue
            aud = {u["unit"]: u for u in tl if u["input"] == "audio"}
            run = best = 0
            for k in range(c, ans + 1):
                run = 0 if (aud.get(k) and aud[k]["text"].strip()) else run + 1
                best = max(best, run)
            n += 1
            sil4 += best >= 4
            k = c
            while k < ans and aud.get(k) and aud[k]["text"].strip():
                k += 1
            if ans - max(k, first) < 4:
                continue
            said, cur, ok = [], [], False
            for k2 in range(first, ans + 1):
                u, prev = aud.get(k2), aud.get(k2 - 1)
                if u and u["text"].strip():
                    if not cur:
                        ok = not (prev and prev["text"].strip() and not prev["end_of_turn"])
                    cur.append(u["text"].strip())
                if u and (u["end_of_turn"] or not u["text"].strip()) and cur:
                    if ok:
                        said.append(" ".join(cur))
                    cur = []
            long_n += 1
            long_spoke += any(len(s.split()) >= 3 for s in said)
        out[tag] = dict(n=n, sil4=sil4, long_n=long_n, long_spoke=long_spoke)
    return out


def waiting_lines(sft, target, data, tbl):
    p = sft / "run-v12/eval7-scored.json"
    if not p.is_file():
        return ""
    d = load(p)
    sm, runs = d["summary"], d["runs"]
    meet = {a: next(iter(load(sft / f"run-{a}/free-eval-{a}.json")["summary"].values())) for a in ARMS}
    fl = {a: filler_stats(sft, a) for a in ARMS}
    rv = load(sft / "review12/samples.json")
    st, ov = rv["stats"], rv["overlay"]
    (target / "demos12").mkdir(exist_ok=True)
    out = ('<section id="waiting"><h2>Lines while the thinker works (versions 8–12)</h2>'
           '<p>Versions 8–12 keep the one-to-one setup of version 7, add sessions where the user talks over the reply and meetings with '
           'two requests, and change what MiniCPM says while it waits. Version 9 lines were short and flat (“I’m looking at lost write '
           'access to data.”). From version 10 on, Qwen4-35B-A3B (FP8) reads the reasoning so far and writes one hedged line of 10–20 '
           'words with fillers (“hmm”, “okay, so”) that sums up where the thinking stands and keeps its numbers and names; lines that '
           'give away the final answer are dropped. Version 11 adds short lines (5–9 words) when the answer is only 1–3 s away '
           f'({ov["short_added"]}) and starts each line in the second new reasoning reaches MiniCPM. Version 12 adds short lines after '
           f'finished reasoning that arrives in one block ({ov["finished_added"]}). Final data: {rv["captured"]} samples, '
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
        ["Meeting test: answered (of 40)"] + [str(meet[a]["answered"]) for a in a2],
        ["Meeting test: thinker called for non-target speech (of 20)"] + [str(meet[a]["false_consult"]) for a in a2],
    ]
    for tag, name in (("fillers-slow", "slow thinker (×3), streamed"), ("fillers-block", "finished reasoning in one block")):
        rows += [[f"Waits, {name}: line said in a long wait"] + [f'{fl[a][tag]["long_spoke"]} of {fl[a][tag]["long_n"]}' for a in a2],
                 ["… waits with 4 s or more of silence"] + [f'{fl[a][tag]["sil4"]} of {fl[a][tag]["n"]}' for a in a2]]
    out += ('<p>Held-out sessions, voices and meetings; FD-Bench is test-only and its audio is not reproduced. The wait tests replay '
            '49 reasoning requests with a thinker three times slower, and 49 where the finished reasoning arrives at once, 4 s before the '
            'answer. A long wait has at least 4 s free between the end of the acknowledgement and the answer.</p>')
    out += tbl([""] + [ARMS[a] for a in a2], rows)
    out += ('<p>Version 12 is the final training set. Its lines follow the reasoning and hedge (“it looks like about forty months… '
            'hmm, actually I’m getting closer to thirty-nine”, before the thinker’s 38). With finished reasoning in one block it speaks in '
            '42 of 43 long waits, and fewer waits have 4 s of silence than with version 9 in both tests. Quick replies, thinker calls and '
            'silence for others’ speech are unchanged. Weaker: with a slow thinker its longer acknowledgement often fills the wait, so fewer '
            'separate lines are said (26 of 32); the end of a reply runs on about a second into the next question more often (13 vs 4); '
            'the meeting test answers 36 of 40 against 38.</p>')
    by = {}
    for x in runs:
        if x.get("demo_audio") and x["arm"] in ARMS:
            by.setdefault(x["id"], {})[x["arm"]] = x
    out += '<h3>Demos on the earlier tasks</h3><p>Each player mixes what MiniCPM heard with what it said.</p>'
    for sid, title in DEMOS:
        if sid not in by:
            continue
        x0 = next(iter(by[sid].values()))
        body = f'<article class="sample" id="demo12-{e(sid)}"><h3>{e(title)}</h3><ul>' + "".join(f'<li>“{e(t["text"] or "")}”</li>' for t in x0["turns"]) + '</ul><div class="arms">'
        for arm in ARMS:
            if arm not in by[sid]:
                continue
            x = by[sid][arm]
            shutil.copy2(sft / f"run-{arm}/demos7" / x["demo_audio"], target / "demos12" / x["demo_audio"])
            body += f'<div class="arm"><h4>{e(ARMS[arm])}</h4><audio controls preload="none" src="../{data}/demos12/{e(x["demo_audio"])}" aria-label="{e(ARMS[arm])} demo"></audio>'
            for i, t in enumerate(x["turns"]):
                what = ("Called the thinker. " if t["consult_unit"] is not None else "") + (f'“{e(t["reply"][:300])}”' if t["reply"] else "Stayed silent.")
                body += f'<p class="said"><b>Turn {i + 1}:</b> {what}</p>'
            body += '</div>'
        out += body + '</div></article>'
    label = {"thinking": "Thinking, real speed", "thinking-slow": "Thinking, three times slower",
             "block": "Thinking, finished reasoning in one block", "instruct": "Instruct (no reasoning)"}
    cr = load(sft / "run-v12/eval7-configs.json")["runs"]
    out += '<h3>Same request, different thinkers (version 12)</h3><p>The thinker’s answer differs between settings; MiniCPM says what it is given.</p>'
    for rid in dict.fromkeys(x["id"] for x in cr):
        cs = [x for x in cr if x["id"] == rid]
        body = f'<article class="sample"><h3>“{e(cs[0]["request"])}”</h3><div class="arms">'
        for x in cs:
            shutil.copy2(sft / "run-v12/demos7" / x["demo_audio"], target / "demos12" / x["demo_audio"])
            body += (f'<div class="arm"><h4>{e(label[x["tag"]])}</h4><audio controls preload="none" src="../{data}/demos12/{e(x["demo_audio"])}" aria-label="{e(label[x["tag"]])}"></audio>'
                     f'<p class="muted">Thinker done after {x["thinker_seconds"]:.1f} s.</p><p class="said">“{e(x["turn"]["reply"][:400])}”</p></div>')
        out += body + '</div></article>'
    return out + '</section>'
