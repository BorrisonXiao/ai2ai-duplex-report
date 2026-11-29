"""Build the twelve-conversation direct-quote report from source-checked results."""
import json
from itertools import groupby
from build_navigation import ROOT,collection,refresh_page
from build_reviewed_benchmark import e,table
from site_navigation import experiment_subtabs
ARMS={'times':'Sound times','original':'Qwen quotes','hybrid':'Qwen quotes + direct recovery','direct':'Direct quotes throughout'}
SEEDS=('23','37','71')
PATH='experiments/quote-challenge.html'
def heldout_section(folder):
    data=json.loads((folder/'heldout.json').read_text())
    labels={'times':'Sound times only','direct':'Sound times + direct quote when available','agreement':'Sound times + quote when both recognizers agree'}
    parts=['<section id="heldout"><h2>Does a second recognizer help on new conversations?</h2><p>We fixed the agreement rule before generating answers on two new AMI meetings and two new ConEC calls. For each conversation, Qwen3-Omni answered the same spoken question with the muffling placed in either excerpt. Three decoding runs gave 24 answers per condition. Every condition included the same audio and detected sound times.</p>',
           '<p>Direct selection supplies the eligible words from Parakeet. The agreement rule also runs Whisper on the same short audio window and keeps the quote only if its main words occur in order in both transcripts. When the two disagree, the thinker receives just the sound time for that passage.</p>']
    rows=[]
    for key,label in labels.items():
        v=data['modes'][key]
        rows.append([label,v['counts']['full'],v['counts']['partial'],v['counts']['incorrect'],v['both'],f"{v['thinking']:.0f}",f"{v['first_s']:.2f}"])
    parts.append(table(4,'Held-out answers across three runs. Each condition has 24 answers and 12 opportunities to answer both sound placements correctly. The last two columns give means after the question.', ['Information supplied','Full / 24','Partial / 24','Incorrect / 24','Both placements correct / 12','Thinking tokens','Seconds to first answer text'],rows))
    parts.append('<p>Direct quotes gave four more fully supported answers than sound times alone and used 25% fewer request-time thinking tokens. Adding the agreement rule gained three full answers and lost four relative to direct quotes. The full-answer counts out of eight were 4, 4, 4 for sound times, 5, 5, 6 for direct quotes, and 5, 5, 5 for agreement. These runs reuse the same four conversations. Time to first answer excludes earlier recognition work.</p>')
    parts.append('<ul><li><b>A misheard financial term.</b> A caller asked about the acquisition landscape and “cap rates.” Parakeet supplied “cat marriage,” and two of three direct-quote answers repeated it. Agreement removed the quote. All three answers then identified the acquisition topic, but none recovered “cap rates.” <a href="#heldout-4366302-2">Hear the call and compare answers</a>.</li><li><b>A useful number lost.</b> In AMI, “fifty percent of users” and “50% of users” expressed the same survey result. The rule discarded the quote, and one previously correct answer dropped which users the statistic described. <a href="#heldout-IS1001b-2">Hear the survey result</a>.</li><li><b>A useful quote retained.</b> On the second earnings call, both quote conditions identified the speaker’s goal of improving margins in all three runs. With sound times alone, none of the three answers earned full credit. <a href="#heldout-4366429-2">Hear the margin discussion</a>.</li></ul>')
    parts.append('<details><summary>How answers were scored</summary><p>Codex compared the model text with the original speaker’s source transcript and the reference fixed before inference. A separate Whisper transcription of each unedited source excerpt provided a second check on terms and numbers. Full credit requires a specific supported point from the marked speaker. An answer to one part of a compound question can earn full credit. An incorrect number, term or speaker attribution can reduce it to partial credit. Answers about the wrong excerpt earn no credit.</p><p>There were 39 distinct model calls and 37 distinct combinations of recording and answer text. Identical inputs and decoding settings reused one result. One agreement answer correctly identified acquisitions but assigned a request to repeat the question to the wrong person. Counting it as fully correct would tie agreement with direct quotes at 16/24. <a href="../research/quote-challenge/heldout-answers.csv">All 72 answers, references, scores, scoring reasons, notes and token counts (CSV)</a>.</p></details>')
    parts.append('<h3>Listen to the eight held-out recordings</h3><p>Each recording plays both excerpts and then the spoken request. Open a recording for the reference, both recognizers’ words when a quote was available, and the three answers from the first run.</p>')
    for rec in data['recordings']:
        ident='heldout-'+rec['meeting']+'-'+str(rec['placement'])
        title=f"{rec['corpus']} · {rec['meeting']} · muffling in excerpt {rec['placement']}"
        parts.append(f'<details class="sample" id="{e(ident)}"><summary>{e(title)}</summary><p>{e(rec["question"])}</p><audio controls preload="none" aria-label="{e(title)}" src="../{e(rec["audio"])}"></audio><p>Muffled speech at {rec["sound"][0]:.1f}–{rec["sound"][1]:.1f} seconds. <b>Reference answer.</b> {e(rec["reference"])}</p>')
        parts.append('<details><summary>Whisper transcript of the original excerpt before muffling</summary><p>'+e(rec['original_transcript'])+'</p></details>')
        for q in rec['candidates']:
            decision='Kept' if q['kept'] else 'Discarded'
            parts.append(f'<p><b>{decision} quote from excerpt {q["excerpt"]}.</b> Parakeet wrote “{e(q["parakeet"])}” and Whisper wrote “{e(q["whisper"])}”</p>')
        if not rec['candidates']:parts.append('<p>No eligible quote was found.</p>')
        for ans in rec['example']:
            parts.append(f'<p><b>{e(labels[ans["arm"]])} ({e(ans["rating"])}).</b> {e(ans["answer"])}</p>')
        parts.append('</details>')
    parts.append('</section>')
    return ''.join(parts)

def build():
    folder=ROOT/'research/quote-challenge';d=json.loads((folder/'results.json').read_text());f=json.loads((folder/'findings.json').read_text())
    records=d['records'];scores=d['stats']['all'];parts=['<ul>']
    assert len(f['lead'])==3
    for line,link,label in zip(f['lead'],['scores','timing','attribution'],['Scores','Thinking and latency','Source review']):
        parts.append('<li>'+e(line)+' <a href="#'+link+'">'+label+'</a></li>')
    parts.append('<li>On four new conversations, requiring a second recognizer to agree removed a copied financial error but also discarded a useful survey statistic. <a href="#heldout">Held-out answers and audio</a></li>')
    parts.append('</ul><nav class="review-tabs secondary-tabs" aria-label="Study sections"><a href="reviewed-benchmark.html">AMI and ConEC benchmark</a><a href="fresh-sound-pairs.html#speaker-recovery">Earlier speaker test</a><a href="#design">Methods</a><a href="#scores">Accuracy</a><a href="#timing">Timing</a><a href="#attribution">Quote errors</a><a href="#heldout">Held-out test</a><a href="#recordings">Development recordings</a></nav>')
    parts.append('<section id="design"><h2>What the thinker heard</h2><p>We chose six AMI design meetings and six ConEC earnings calls before answer generation. Each question has two recordings. Both contain the same two excerpts in the same order, followed by the same spoken question. We muffled a short solo passage from a different speaker in each version, changing the correct answer. All 12 AMI versions have annotated simultaneous speech within 12 seconds of the edit. The ConEC questions cover financial or industry terms; their timed words show no overlap in that window. Corpus comparisons therefore combine differences in speech, content and recording conditions.</p>')
    parts.append('<p>Every condition uses Qwen3-Omni-30B-A3B-Thinking and the recorded participant question, synthesized with F5 and mixed with recording-matched background noise. Before the question, a detector marks muffled speech, Parakeet transcribes the excerpts and Sortformer estimates who spoke. Notes use only audio heard so far. The speaker number determines which words are eligible and stays out of the final prompt.</p><ul><li><b>Sound times.</b> The thinker hears the audio and receives the detected times.</li><li><b>Qwen quotes.</b> Before the request, Qwen can select 2–12 consecutive ASR words attributed to the speaker during the sound. It can leave the note empty.</li><li><b>Qwen quotes + direct recovery.</b> Keep those quotes. When the speaker was initially unknown and the same voice is clear on both sides, add a quote directly from that speaker’s transcript.</li><li><b>Direct quotes throughout.</b> Select directly for every eligible speaker, including those recovered from surrounding speech. This version requires no Qwen note-writing calls.</li></ul>')
    parts.append('<details><summary>Speaker recovery, quote selection and scoring</summary><p>For a missing label on a sound up to 4.25 seconds long, examine 1.5 seconds on each side. Both sides must contain at least 0.75 seconds from the same local speaker, with speech within 0.65 seconds of the boundary and no more than 0.16 seconds from others. The direct selector takes the longest eligible ASR span, breaking ties by distance from the midpoint of the sound. The earlier writer selects from the same type of candidates. Its function call returns an index, with zero meaning that no quote is useful.</p><p>Codex checked each distinct answer against the source with the condition and decoding seed hidden. Full credit requires the correct speaker’s specific point. A material technical error loses full credit. The reference speaker and reference answer are used only for scoring. Each matched pair requires full credit for both placements in the same run. The three runs use different decoding seeds; the 24 recordings are the same in every run. We reuse an answer and its counters only when the prompt, audio and seed are identical.</p></details></section>')
    prompts=json.loads((folder/'prompts.json').read_text())
    parts.append('<details><summary>Instructions supplied to Qwen</summary><p><b>Before the question.</b> '+e(prompts['writer'])+'</p><p>The caller then supplies the detected interval, the numbered candidate quotes and the save_quote function.</p><p><b>At the question.</b> '+e(prompts['answer'])+'</p><p>The caller appends the saved sound times and any selected quotes. The audio contains both excerpts and the spoken request.</p></details>')
    parts.append('<section id="scores"><h2>Answer accuracy</h2><p>'+e(f['accuracy'])+' Table 1 gives the count in each run.</p>')
    rows=[]
    for arm,name in ARMS.items():
        rows.append([name,*[f"{scores[s][arm]['full']}/24" for s in SEEDS],*[f"{scores[s][arm]['pairs']}/12" for s in SEEDS]])
    parts.append(table(1,'Correct recordings and complete question pairs per decoding run.', ['Information supplied','Recordings · 1','Recordings · 2','Recordings · 3','Pairs · 1','Pairs · 2','Pairs · 3'],rows))
    parts.append('<p>'+e(f['corpus'])+' <a href="#case-4360717">Listen to the two analysts</a>.</p></section><section id="timing"><h2>Thinking and time to first answer</h2><p>'+e(f['timing'])+' Table 2 reports means across all 24 recordings.</p>')
    rows=[[name,*[f"{scores[s][a]['thinking']:.1f}" for s in SEEDS],*[f"{scores[s][a]['first']:.2f}" for s in SEEDS]] for a,name in ARMS.items()]
    parts.append(table(2,'Mean thinking tokens after the request and seconds until the first answer text. Timing includes audio preprocessing, with the request cache cleared.', ['Information supplied','Tokens · 1','Tokens · 2','Tokens · 3','Seconds · 1','Seconds · 2','Seconds · 3'],rows))
    parts.append('<p>'+e(f['interval'])+'</p><p>'+e(f['writer'])+'</p></section><section id="attribution"><h2>Whose words reached the answer?</h2><p>'+e(f['coverage'])+'</p><p>'+e(f['errors'])+'</p><p>'+e(f['example'])+' <a href="#case-4363614">Bank call</a> · <a href="#case-TS3011b">Voice-control discussion</a>.</p>')
    source_rows=[]
    for arm in ('original','hybrid','direct'):
        selected=[(n['hit'],q) for r in records for n in r['notes'] if (q:=n['quotes'].get('direct' if arm=='direct' or (arm=='hybrid' and n['recovered']) else 'original'))]
        supplied=[v for r in records for seed in SEEDS if (v:=r['answers'][seed][arm])['technical_errors_supplied']]
        source_rows.append([ARMS[arm],f"{sum(hit for hit,q in selected)}/24",sum(q['source_speaker']=='other' for hit,q in selected),sum(bool(q['technical_error']) for hit,q in selected),f"{sum(bool(v['errors_repeated']) for v in supplied)}/{len(supplied)}"])
    parts.append(table(3,'Source checks for selected quotes. The last column counts answers that repeat a specific error among answers supplied with that error, across the three runs.', ['Quote selection','Edits with a quote','Wrong-speaker quotes','Quotes with a material ASR error','Answers repeating the error'],source_rows)+'</section>')
    parts.append(heldout_section(folder))
    parts.append('<section id="recordings"><h2>Development recordings</h2><p>Each player contains the two excerpts and the participant’s request. Select a recording to see its source reference, saved quotes, and all model answers. <a href="../research/quote-challenge/results.json">Download results and per-recording counters</a>.</p>')
    for mid,group in groupby(records,key=lambda x:x['id']):
        vs=list(group);row=vs[0];parts.append('<details class="sample" id="case-'+e(mid)+'"><summary>'+e(row['corpus']+' · '+mid+' · '+f['titles'][mid])+'</summary><p><b>Spoken question.</b> '+e(row['question'])+'</p>')
        for v in vs:
            parts.append(f'<section><h3>Muffling in excerpt {v["version"]}</h3><audio controls preload="none" aria-label="{mid}, version {v["version"]}" src="../'+e(v['audio'])+'"></audio><p>'+e(f"Edited speech at {v['player_edit'][0]:.1f}–{v['player_edit'][1]:.1f} seconds in the player.")+'</p><p><b>Reference.</b> '+e(v['reference'])+' (source speaker '+e(v['speaker'])+')</p><details><summary>Source and automatic transcripts</summary>')
            for i,t in enumerate(v['transcripts'],1):
                parts.append(f'<p><b>Excerpt {i}</b> · {t["source_span"][0]:.2f}–{t["source_span"][1]:.2f} seconds in the original recording.</p>')
                parts.append('<p>'+' '.join('<b>'+e(u['speaker'])+'</b> '+e(u['text']) for u in t['speaker_words'])+'</p><p><b>Automatic transcript.</b> '+e(t['automatic'])+'</p>')
            parts.append('</details><details><summary>Detected times and selected quotes</summary>')
            for n in v['notes']:
                parts.append(f'<p><b>Excerpt {n["excerpt"]}</b> · {n["event"]["start"]:.2f}–{n["event"]["end"]:.2f} seconds, '+('overlaps the sound edit.' if n['hit'] else 'additional detection outside the edit.')+'</p>')
                for a,name in [('original','Qwen quote'),('direct','Direct quote')]:
                    q=n['quotes'].get(a,{});parts.append('<p><b>'+name+'.</b> '+e(q.get('text','No quote saved.'))+(' '+e(q['technical_error']) if q.get('technical_error') else '')+'</p>')
                if n['recovered']:parts.append('<p>The two surrounding voices agreed, so the hybrid method uses the direct quote here.</p>')
            if not v['notes']:parts.append('<p>No sound was detected.</p>')
            parts.append('</details>')
            for i,s in enumerate(SEEDS,1):
                parts.append(f'<details><summary>Run {i} · four answers</summary><dl>')
                for a,name in ARMS.items():
                    z=v['answers'][s][a];parts.append('<dt><b>'+e(name)+'</b> · '+{'full':'Fully supported','incorrect':'Incorrect','partial':'Partly supported'}[z['score']]+' · '+str(z['thinking'])+' thinking tokens</dt><dd>'+e(z['text'] or 'No final answer.')+'</dd>')
                parts.append('</dl></details>')
            parts.append('</section>')
        parts.append('</details>')
    parts.append('</section><p>Audio and annotations come from the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> (<a href="https://groups.inf.ed.ac.uk/ami/corpus/license.shtml">CC BY 4.0</a>) and <a href="https://github.com/revdotcom/speech-datasets/tree/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21">Earnings-21</a>, with aligned words from <a href="https://github.com/huangruizhe/ConEC/tree/88440713d8b80dc4f19b225f6480237e78c379de">ConEC</a>. <a href="https://github.com/revdotcom/speech-datasets/blob/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21/LICENSE.md">Earnings-21 transcript and alignment license</a>.</p><p id="next"><b>Next step.</b> Test whether treating number words and digits as equivalent preserves useful quantities, then evaluate on fresh conversations.</p>')
    collection(PATH,'experiments','Direct quotes in overlap and technical speech','Twelve development conversations and four held-out conversations from AMI and ConEC.',''.join(parts),experiment_subtabs('reviewed'),'../')
    p=ROOT/PATH;h=refresh_page(p,p.read_text(),navigation_only=True)
    h=h.replace('</body>', '<script>function openRecording(){const el=document.getElementById(location.hash.slice(1));if(el?.matches("details.sample"))el.open=true}addEventListener("hashchange",openRecording);openRecording()</script></body>')
    p.write_text(h.replace('</head>','<style>.table-scroll{overflow-x:auto}.table-scroll table{width:100%}.table-scroll caption{text-align:left}.sample{border:1px solid var(--line,currentColor);border-radius:.5rem;margin:.75rem 0;padding:.7rem}.sample audio{max-width:100%}.sample summary{cursor:pointer}.sample details{margin:.45rem 0}section[id]{scroll-margin-top:5rem}</style></head>'))
if __name__=='__main__':build()
