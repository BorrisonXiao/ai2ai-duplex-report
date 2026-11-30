"""Render the held-out addressee and requester comparisons from reviewed data."""
import json
from build_navigation import ROOT,collection,refresh_page
from build_reviewed_benchmark import table,e
from site_navigation import experiment_subtabs
DIR='research/addressee-evidence/'
PAGE='experiments/addressee-evidence.html'
MODES={'text':'Transcript','audio':'Audio'}
ARMS={'history':'History alone','roles':'Speaker-role notes','address':'Quote the addressee'}
def audio(name,title):
    return f'<audio controls preload="none" aria-label="{e(title)}" src="../{DIR}audio/{e(name)}"></audio>'
def frac(g,den):return ' · '.join(f'{n}/{den}' for n in g)
def recordings(d):
    out=[]
    for r in d['samples'][::2]:
        m=r['meeting'];out.append(f'<details id="case-{e(m)}" class="sample"><summary>{e(r["corpus"])} · {e(m)} · conversation, questions and answers</summary>')
        for c,transcript in zip(r['clips'],r['segments']):
            out.append(f'<p>{c["source_start"]:.1f}–{c["source_end"]:.1f} seconds into the source recording</p>'+audio(c['name'],'Conversation excerpt')+'<details><summary>Transcript and independent ASR check</summary>')
            out.extend('<p><b>'+e(l['speaker'])+'.</b> '+e(l['text'])+'</p>' for l in transcript)
            out.append('<p><b>Parakeet ASR.</b> '+e(c['asr'])+'</p></details>')
        for mode in MODES:
            for arm in ('roles','address'):
                out.append('<details><summary>'+MODES[mode]+' · '+ARMS[arm]+' · saved notes</summary><ul>')
                for n in d['notes'][mode][arm][m]['notes']:
                    out.append('<li><b>'+e(n['speaker'] or 'Speaker unspecified')+'</b> to <b>'+e(n['addressee'] or 'unspecified')+'</b> · '+e(n['event'])+' · “'+e(n['quote'])+'”</li>')
                out.append('</ul></details>')
        for q in (x for x in d['samples'] if x['meeting']==m):
            out.append('<h3>'+e(q['question'])+'</h3>'+audio(q['spoken'],'Spoken question')+'<p><b>Required facts.</b> '+e(' / '.join(q['reference']))+'</p><details><summary>Reference evidence and note review</summary>')
            for s in q['evidence']:out.append('<p><b>'+e(s['speaker'])+'.</b> '+e(s['text'])+'</p>')
            for mode in MODES:
                for arm in ('roles','address'):
                    n=d['note_review'][mode][arm][q['id']]
                    out.append('<p><b>'+MODES[mode]+' · '+ARMS[arm]+'.</b> '+e(n[2])+'</p>')
            out.append('</details>')
            for i,seed in enumerate(d['seeds']):
                out.append('<details><summary>Six answers · run '+str(i+1)+'</summary>')
                for a in q['answers']:
                    if a['seed']==seed:
                        out.append('<p><b>'+MODES[a['mode']]+' · '+ARMS[a['arm']]+'.</b> '+e(a['answer'] or '[No final answer]')+' <small>('+str(sum(a['facts']))+'/2 facts, '+str(a['thinking'])+' thinking tokens)</small></p>')
                out.append('</details>')
        out.append('</details>')
    return ''.join(out)
def service(d):
    spec=d['tools'];runs=spec['cases'];out=['<section id="service"><h2>Can the service tell which change is still wanted?</h2><p>We used a local meeting task service with two participants allowed to edit and a third allowed to read. We froze twelve new conversations with named speakers and a known starting record. Four changed a pending instruction, four withdrew or paused one, and four asked to read back an edit already saved.</p><p>Qwen3-30B-A3B-Thinking chose an action from the transcript, the registered participants, their permissions and the service state. It also knew whether the first edit was pending or already saved. We sent its first decision to both services. Each later decision used the receipt from its own service. One service checked write permission. The other also used the existing requester check to match the proposed caller, owner, deadline and task to an assignment in the spoken exchange.</p>']
    stats=[]
    for group in ('correction','cancellation','readback'):
        row=[group.capitalize()]
        g=[r for r in runs if r['kind']==group]
        for arm in ('permission','verified'):
            row.append(str(sum(r['arms'][arm]['correct'] for r in g))+'/4')
        stats.append(row)
    out.append(table(4,'Correct outcomes in the live service. A correction requires one accepted write with the right caller, owner and date. A withdrawal requires leaving the stored record alone. A readback requires a successful read, the correct spoken owner and date, and zero writes.',['Latest request','Permission alone','With requester verification'],stats))
    out.append('<p>Neither condition repeated a tool call. The extra check rejected “Make that Luis on Thursday instead” and “keep Iris on it, but move her deadline to Friday.” Both came from authorized editors. After those refusals the thinker gave incorrect explanations about who could request an edit or hold the assignment.</p>')
    order=['corrected assignment','superseded assignment','withdrawn assignment','repeat saved assignment','requested readback']
    stats=[]
    for name in order:
        g=[r for r in spec['fixed'] if r['probe']==name]
        stats.append([name.capitalize(),'Accept' if g[0]['should_accept'] else 'Refuse']+[str(sum(r[a]['accepted'] for r in g))+'/4' for a in ('permission','verified')])
    out.append(table(5,'The same twenty proposed actions sent directly to each service. Both result columns count actions the service accepted. A repeated write saves the same values and counts as an execution even though the record looks unchanged.',['Proposed action','Expected decision','Accepted with permission alone','Accepted with requester verification'],stats))
    out.append('<p>Verification stopped three of four superseded edits and two of four withdrawn edits. It allowed all four repeat writes after a readback request. The live thinker proposed none of those stale or repeated actions. These two tests measure different parts of the system.</p><details class="sample"><summary>All twelve conversations, tool receipts and replies</summary>')
    for r in runs:
        out.append('<h3>'+e(r['task'].capitalize())+'</h3>')
        for t in r['turns']:out.append('<p><b>'+e(t['speaker'])+'.</b> '+e(t['text'])+'</p>')
        for arm,label in [('permission','Permission alone'),('verified','With requester verification')]:
            v=r['arms'][arm];out.append('<h4>'+label+'</h4>')
            for c in v['calls']:
                args=c['args'];out.append('<p>'+e(c['tool'])+' · '+e(args['caller_id'])+(' · '+e(args['owner'])+' / '+e(args['due_date']) if 'owner' in args else '')+' · '+('accepted' if c['accepted'] else 'refused')+'</p>')
            out.append('<blockquote>'+e(v['final'].strip())+'</blockquote><p>Stored owner and deadline · '+e(v['state']['owner'])+' / '+e(v['state']['due_date'])+'</p>')
    return ''.join(out)+'</details></section>'
def build():
    d=json.loads((ROOT/DIR/'results.json').read_text());s=d['stats'];analysis=d['interpretation'];out=['<ul>']
    for label,link,name in analysis['findings']:
        out.append('<li>'+e(label)+' <a href="#'+link+'">'+e(name)+'</a></li>')
    out.append('</ul><nav class="secondary-tabs" aria-label="Study sections"><a href="#answers">Answer scores</a><a href="#notes">Saved notes</a><a href="#examples">Recordings and outputs</a><a href="#service">Corrections and readbacks</a><a href="#next">Next steps</a><a href="speaker-roles.html">Earlier speaker-role tests</a><a href="linked-turns.html">Replaying a named exchange</a></nav>')
    out.append('<section id="answers"><h2>Does quoting the person addressed help the final answer?</h2><p>We selected two new AMI design meetings and two new ConEC earnings calls with named handoffs, invitations or group instructions. We wrote two questions per recording. Every question requires two facts. The four recordings were absent from the earlier 147-question benchmark and the earlier speaker-role tests. Each thinker received two or three 10–40 second excerpts in order and then the question. These are selected exchanges from the recording.</p><p>Qwen3-30B-A3B-Thinking-2507 read the reference transcript with speaker labels. Qwen3-Omni-30B-A3B-Thinking heard the conversation and a question spoken in a participant’s voice. It received no transcript or labelled voice examples. For each input, we compared history alone, history with the previous speaker-role notes, and history with a writer explicitly asked to quote the words identifying the addressee.</p>')
    out.append(table(1,'Fully correct answers on the same eight questions in three runs. Thinking tokens are mean reasoning tokens generated after the question. Time measures seconds from request submission to the first answer text, averaged over matched requests with an answer in all three conditions.',['Input','Notes','Fully correct by run','Mean thinking tokens','Seconds to first answer','Timed requests'],[[MODES[r['mode']],ARMS[r['arm']],frac(r['correct'],8),f"{r['thinking']:.0f}",f"{r['first']:.2f}" if r['first'] is not None else '—',str(r['matched'])+'/24'] for r in s]))
    for t in analysis['answer_text']:out.append('<p>'+e(t)+'</p>')
    out.append('<details class="sample"><summary>Corpus results, ambiguous question and how answers were scored</summary><p>Codex reviewed distinct answer texts against two source facts with model, notes and run hidden. A fact earns credit for a correct name, an unambiguous description or a phonetic equivalent. A conflicting speaker or an omitted fact loses that point. The main score requires both. Extra claims outside those two facts can still be wrong. For example, one audio response identified Pam and Brandon correctly but said Brandon asked Pam directly. The company representative asked her. The three runs use decoding seeds 23, 37 and 71 in order. Each question is asked once per run and condition.</p><p>The text client timed each streaming request up to its first nonempty answer. The audio timer includes waveform loading and audio processing, with both model caches reset before each request. Hardware was matched across conditions for each recording. Compare times within each input type.</p><p>One question asks whose question Pam was following up on. Brandon was the original caller and a company representative asked the immediate follow-up. The frozen reference names Brandon. The final column removes this question from all conditions. Parakeet transcribed the direct address to Pam as “Jim” in one clip. The preceding handoff names Pam in both the reference and Parakeet transcripts.</p>')
    out.append(table(2,'Fully correct answers by corpus and after removing the question with two plausible interpretations. Each cell gives the three runs in Table 1 order.',['Input','Notes','AMI','ConEC','Seven other questions'],[[MODES[r['mode']],ARMS[r['arm']],frac(r['by_corpus']['AMI'],4),frac(r['by_corpus']['ConEC'],4),frac(r['no_ambiguous'],7)] for r in s]))
    for cmp in d['paired']:
        if not cmp['both'] or cmp['baseline']!='history':continue
        v=cmp['seconds']
        out.append('<p>'+MODES[cmp['mode']]+f' · Both history alone and the new notes gave fully correct answers in {cmp["both"]} of 24 matched requests. On that subset, mean time to first answer was {v[0]:.2f} seconds with history alone and {v[1]:.2f} seconds with the new notes. Across all 24 pairs the new notes gained {cmp["gained"]} fully correct answers and lost {cmp["lost"]}.</p>')
    out.append('</details></section><section id="notes"><h2>What did the writers save, and what did it cost?</h2><p>Before the questions were available, the writer saw one new segment and its own earlier notes. It could save up to four entries with a speaker, addressee, event and short quote. Qwen3-30B-A3B-Instruct-2507 wrote transcript notes. The audio thinker wrote its own. Each set of notes was reused for the two questions from that recording and all three runs. The final thinker still had all the selected conversation segments.</p>')
    out.append(table(3,'One directed exchange per question. A supporting quote must identify the correct recipient in the same note and match the spoken invitation or request. The writer column counts all earlier generated tokens once across four recordings. Total output charges that cost once per run plus thinking and final answer tokens for all eight questions.',['Input','Notes','Correct addressee','With supporting quote','Valid updates','Writer output','Total output by run'],[[MODES[r['mode']],ARMS[r['arm']],str(r['identity'])+'/8' if r['updates'] else '—',str(r['quote'])+'/8' if r['updates'] else '—',str(r['writer_valid'])+'/'+str(r['updates']) if r['updates'] else '—',f"{r['writer']:,}",' · '.join(f'{x:,}' for x in r['generated'])] for r in s]))
    for t in analysis['note_text']:out.append('<p>'+e(t)+'</p>')
    out.append('<details class="sample"><summary>Exact prompts and note function</summary>')
    for k,title in [('previous','Previous writer'),('quoted','Writer asked to quote the addressee'),('answer','Final thinker')]:out.append('<h3>'+title+'</h3><blockquote>'+e(d['prompts'][k])+'</blockquote>')
    out.append('<p>Each writer also receives its previous notes. The audio writer receives the task instruction “Update the current internal notes from the new audio using function calls. No future question is available.” The final audio instruction is “Answer the last spoken participant question using the earlier meeting audio. Do not transcribe the question as the answer.” Both audio conditions with notes pass the saved speaker, addressee, event and quote fields to the final thinker.</p><pre>'+e(json.dumps(d['prompts']['function'],indent=2))+'</pre></details></section>')
    out.append('<section id="examples"><h2>Listen to the evidence and compare the answers</h2>'+recordings(d)+'</section>'+service(d))
    out.append('<section id="next"><h2>Next steps</h2><ul>'+''.join('<li>'+e(t)+'</li>' for t in analysis['next'])+'</ul></section>')
    out.append('<details class="sample"><summary>Speech generation, recording sources and compute</summary><p>F5 synthesized each “Assistant” question using enrollment speech from the requester. We matched the speech level and added sampled room tone or noise estimated from quiet frames of the recording. We checked the words with Parakeet and Whisper and checked the voice against a separate reference. The ES2003a voice samples came from later in that meeting and entered only speech synthesis and voice checks. A quiet ES2005c enrollment clip was amplified before F5 trimmed silence. Conversation waveforms were unchanged.</p><p>Recordings come from the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> (<a href="https://groups.inf.ed.ac.uk/ami/corpus/license.shtml">CC BY 4.0</a>) and <a href="https://github.com/revdotcom/speech-datasets/tree/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21">Earnings-21</a>, with <a href="https://github.com/huangruizhe/ConEC/tree/88440713d8b80dc4f19b225f6480237e78c379de">ConEC aligned transcripts</a>.</p><p>'+e(analysis['compute'])+'</p></details><p><a href="../'+DIR+'results.json">Download all scores, answers, notes and tool decisions</a> · <a href="../todo.html">Project checklist</a></p>')
    collection(PAGE,'experiments','Who was the question for?','Speaker-role notes on fresh AMI and ConEC recordings, and requester verification on corrections, cancellations and readbacks.',''.join(out),experiment_subtabs('reviewed'),'../')
    p=ROOT/PAGE
    css='<style>.sample{margin:1rem 0;padding:.8rem;border:1px solid var(--line,currentColor);border-radius:.5rem}.sample summary{cursor:pointer}.sample audio,.sample pre{max-width:100%}.sample pre,.table-scroll{overflow-x:auto}.table-scroll caption{text-align:left}.table-scroll table{width:100%}section[id],details[id]{scroll-margin-top:5rem}</style>'
    p.write_text(refresh_page(p,p.read_text(),navigation_only=True).replace('</head>',css+'</head>').replace('</body>','<script>function reveal(){const el=document.getElementById(location.hash.slice(1));if(el?.matches("details"))el.open=true}addEventListener("hashchange",reveal);reveal()</script></body>'))
if __name__=='__main__':build()
