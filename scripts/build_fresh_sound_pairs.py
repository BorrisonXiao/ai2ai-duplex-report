"""Render the new-conversation test from reviewed answers and saved function notes."""
import json
from itertools import count
from pathlib import Path
from build_reviewed_benchmark import e,table
from build_navigation import ROOT,collection,refresh_page
from site_navigation import experiment_subtabs
from render_speaker_recovery import section as recovery_section

LABELS={'reactive':'Audio alone','time':'Times','label':'Times + speaker label','quote':'Times + quote','both':'Times + label and quote','previous':'Times + speaker description and topic'}
SCORES={'full':'Correct subject','partial':'Partly supported','incorrect':'Incorrect'}
TITLES={'ES2011a':'Dolphin or horse','ES2013b':'Paying for appearance or for speech recognition','ES2014d':'Button colours or button shapes','4341191':'Spare engines or cost cuts','4346923':'Regional savings or working capital','4359732':'Returning to the office or credit insurance'}
PATH='experiments/fresh-sound-pairs.html'
def build():
    d=json.loads((ROOT/'research/fresh-sound-pairs/results.json').read_text())
    story=json.loads((ROOT/'research/fresh-sound-pairs/findings.json').read_text())
    st=d['stats'];seeds=[str(s) for s in d['seeds']];n=count(1);f=d['coverage'];cost=d['writer_cost']
    b=['<ul><li><a href="#speaker-recovery">Can surrounding speech recover a missing quote? Results on four more conversations.</a></li>'+''.join('<li>'+e(line)+' <a href="#'+anchor+'">'+label+'</a></li>' for line,anchor,label in zip(story['lead'],['scores','coverage','cost'],['Accuracy','What the notes retained','Thinking and latency']))+'</ul>',
       '<nav aria-label="Study sections" class="review-tabs secondary-tabs"><a href="reviewed-benchmark.html#sound-note-fields">Earlier six questions</a><a href="#design">Experimental design</a><a href="#scores">Accuracy</a><a href="#coverage">Saved notes</a><a href="#examples">Recordings and answers</a><a href="#speaker-recovery">Speaker recovery</a></nav>',
       '<section id="design"><h2>Experimental design</h2><p>Three AMI meetings and three ConEC earnings calls are new to this project’s 147-question benchmark. Each has one new spoken question and two recordings. Both recordings contain the same two excerpts, in the same order, followed by the same request. A short stretch of one person’s speech is band-pass filtered from 300 to 1,450 Hz. Moving that edit to the other person changes the reference answer.</p>',
       '<p>Qwen3-Omni-30B-A3B-Thinking hears both excerpts and the participant’s question in every condition. The reactive condition hears audio alone. The other conditions also receive the excerpt number and detected times. We use the same detector, audio and answer prompt across those conditions. A saved note can add the following information.</p>',
       '<ul><li><b>Speaker label.</b> Sortformer assigns speakers a number in the order it first detects their voices within an excerpt. The note contains that number or “unknown.” The numbers restart for the second excerpt. The thinker hears the original audio without separate labelled voice examples.</li>',
       '<li><b>Quote.</b> Parakeet transcribes the excerpt. Before the request, Qwen selects a 2–12-word span from the detected speaker within 12 seconds of the sound. A function call saves the chosen words exactly as transcribed. The note can be empty when the system cannot assign a speaker, find a suitable span or select one.</li>',
       '<li><b>Label and quote.</b> The thinker receives both fields from the same saved note. The quote-only condition uses the same speaker assignment to select candidate words and hides the resulting speaker number from the answerer.</li>',
       '<li><b>Earlier writer.</b> The previous prompt asks Qwen to describe the speaking turn and summarize the topic freely from the same flagged excerpt.</li></ul>',
       '<details><summary>Writer prompt and function call</summary><p>'+e(story['writer_prompt'])+'</p><p>The writer receives the detected interval and a numbered list of eligible ASR spans. It returns <code>save_quote(index)</code>. Zero declines all spans. The earlier writer returns <code>save_context(speaker_or_turn, nearby_topic)</code>.</p></details>',
       '<p>We froze the questions, references and scoring criterion before reading answers. Codex reviewed each distinct candidate against the marked speaker’s source transcript with the condition and decoding seed hidden. Full credit requires the correct subject or distinction asked for. A response that chooses both subjects, picks the other speaker or reverses a material fact loses full credit. The scores below use six questions in each run. The three runs differ only in their answer-decoding seed.</p></section>',
       '<section id="scores"><h2>Can the thinker follow the muffled speaker?</h2><p>'+e(story['accuracy'])+' Table 1 counts correct recordings and pairs. A pair requires a correct answer in both placements of the sound.</p>']
    b.append(table(next(n),'Accuracy on 12 recordings of six questions per run. The columns show single recordings and complete pairs.', ['Input to thinker','Run 1 · recordings','Run 1 · pairs','Run 2 · recordings','Run 2 · pairs','Run 3 · recordings','Run 3 · pairs'],[[LABELS[a],*[v for s in seeds for v in (str(st[a][s]['recordings'])+'/12',str(st[a][s]['pairs'])+'/6')]] for a in d['arms']]))
    b.append('<p>'+e(story['corpus'])+'</p><p>'+e(story['quote_effect'])+'</p></section><section id="coverage"><h2>What survived in the notes?</h2>')
    b.append('<p>'+e(story['coverage'])+'</p><p>We also ran the same speaker-assignment and quote-selection rules up to the candidate stage at the same detected times on the unedited counterparts. This paired check isolates how the audio change affects the inputs to the note writer. '+e(story['clean'])+'</p><ul>'+''.join('<li>'+e(x)+'</li>' for x in story['examples'])+'</ul></section>')
    b.append('<section id="cost"><h2>Thinking after the request</h2><p>'+e(story['cost'])+' Table 2 shows per-recording means. Timing starts before audio preprocessing and ends when the thinker first produces answer text, after its reasoning. All jobs used the same A100 model with weights loaded and request caches cleared.</p>')
    b.append(table(next(n),'Mean post-request thinking tokens and seconds to first answer text. The three runs use seeds 23, 37 and 71.', ['Input to thinker','Run 1 · tokens','Run 2 · tokens','Run 3 · tokens','Run 1 · seconds','Run 2 · seconds','Run 3 · seconds'],[[LABELS[a],*[st[a][s]['thinking'] for s in seeds],*[format(st[a][s]['first'],'.2f') for s in seeds]] for a in d['arms']]))
    b.append('<p>Before any participant request, quote selection used '+str(cost['selected_quote']['calls'])+' Qwen calls and '+format(cost['selected_quote']['thinking'],',')+' thinking tokens. The earlier writer used '+str(cost['free_fields']['calls'])+' calls and '+format(cost['free_fields']['thinking'],',')+' thinking tokens. These totals count each distinct flagged audio excerpt once. The quote procedure also requires ASR and diarization. Table 2 covers only work after the request.</p></section>')
    b.append('<section id="examples"><h2>Listen to the questions and inspect the answers</h2><p>Each player includes both excerpts, the original F5 participant request and a short wait. A brief pause separates the excerpts in the listening copy. Times beneath the player show the edited sound on its clock. Each excerpt includes its speaker-labelled source transcript and the automatic transcript of that version. The reference answer uses AMI or ConEC’s speaker-attributed source transcript. <a href="../research/fresh-sound-pairs/results.json">Download the notes, model answers and scores</a>.</p>')
    for c in d['cases']:
        b.append('<details class="sample" id="case-'+e(c['id'])+'"><summary>'+e(c['corpus']+' · '+c['id']+' · '+TITLES[c['id']])+'</summary><p><b>Spoken request.</b> '+e(c['question'])+'</p>')
        for v in c['versions']:
            b.append('<section><h3>Muffling in excerpt '+str(v['version'])+'</h3><audio controls preload="none" src="../'+e(v['audio'])+'"></audio><p>'+e(f"Sound at {v['edit'][0]:.1f}–{v['edit'][1]:.1f} s. Participant request at {v['question_at']:.1f} s.")+'</p><p><b>Reference answer.</b> '+e(v['reference'])+' (source speaker '+e(v['speaker'])+')</p><p><b>Words from the source speaker.</b> '+e(' … '.join('“'+line+'”' for line in v['evidence']))+'</p><details><summary>Source times and speaker-labelled transcripts</summary>')
            for i,p in enumerate(v['parts'],1):
                b.append('<p><b>'+e(f"Excerpt {i} · {p['source'][0]:.2f}–{p['source'][1]:.2f} s in the original recording.")+'</b> '+'</p><p>'.join('<strong>'+e(x['speaker'])+'</strong> · '+e(x['text']) for x in p['source_transcript'])+'</p><p><b>Automatic transcript of this recording.</b> '+e(p['transcript'])+'</p>')
            b.append('</details><details><summary>Actual notes supplied to the thinker</summary>')
            for z in v['notes']:
                old=z['previous']
                b.append('<p><b>'+e(f"Excerpt {z['excerpt']} · {z['start']:.2f}–{z['end']:.2f} s")+'</b></p><ul><li>Speaker label · '+e(z['label'])+'</li><li>Selected quote · '+e(z['quotation'] or 'No quote saved')+'</li><li>Earlier speaker description · '+e(old.get('speaker_or_turn','No field saved'))+'</li><li>Earlier topic · '+e(old.get('nearby_topic','No field saved'))+'</li></ul>')
            b.append('</details>')
            for i,s in enumerate(seeds,1):
                b.append('<details><summary>Run '+str(i)+' · six answers</summary><dl>')
                for a in d['arms']:
                    r=v['answers'][s][a];b.append('<dt><b>'+e(LABELS[a])+'</b> · '+SCORES[r['label']]+(' (identified the subject)' if r['label']=='partial' and r['right_subject'] else '')+' · '+str(r['thinking'])+' thinking tokens</dt><dd>'+e(r['text'] or 'No final answer.')+'</dd>')
                b.append('</dl></details>')
            b.append('</section>')
        b.append('</details>')
    b.append('<p>Meeting audio and annotations come from the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> under <a href="https://groups.inf.ed.ac.uk/ami/corpus/license.shtml">CC BY 4.0</a>. Earnings-call audio comes from <a href="https://github.com/revdotcom/speech-datasets/tree/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21">Earnings-21</a>, with aligned words from <a href="https://github.com/huangruizhe/ConEC/tree/88440713d8b80dc4f19b225f6480237e78c379de">ConEC</a>. Earnings-21 releases its transcript and alignment text under <a href="https://github.com/revdotcom/speech-datasets/blob/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21/LICENSE.md">CC BY-SA 4.0</a>. The previews combine excerpts, simulated muffling and synthesized participant questions.</p>')
    b.append('</section>')
    b.append(recovery_section(n))
    collection(PATH,'experiments','Speaker labels and quotes on new conversations','Six AMI and ConEC questions about a muffled speaker, followed by a speaker-recovery test on four more conversations.',''.join(b),experiment_subtabs('reviewed'),'../')
    p=ROOT/PATH;h=refresh_page(p,p.read_text(),navigation_only=True)
    p.write_text(h.replace('</head>','<style>.table-scroll{overflow-x:auto;max-width:100%}.table-scroll table{width:100%}.table-scroll caption{text-align:left;font-weight:600}.sample{border:1px solid var(--line,currentColor);border-radius:.5rem;padding:.7rem;margin:.7rem 0}.sample details{margin:.5rem}.sample summary{cursor:pointer}.sample audio{max-width:100%}section[id]{scroll-margin-top:5rem}</style></head>'))
if __name__=='__main__':build()
