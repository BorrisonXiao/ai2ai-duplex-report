"""Render the paired audio replay and task-state tests from the reviewed outputs."""
import json
from statistics import mean
from build_navigation import ROOT,collection,refresh_page
from build_reviewed_benchmark import e,table
from site_navigation import experiment_subtabs
DATA='research/linked-turns/'
PAGE='experiments/linked-turns.html'
METHOD={'history':'History alone','quoted':'Earlier quote prompt','notes':'Exchange notes','control':'Exchange notes + comparison replay','linked':'Exchange notes + selected replay'}
SERVICE={'permission':'Permission alone','previous':'Previous requester check','optional':'Request record, optional function','journal':'Request record, required function'}
def player(file,label):
    return '<audio controls preload="none" aria-label="'+e(label)+'" src="../'+DATA+'audio/'+e(file)+'"></audio>'
def series(a):return ' · '.join(map(str,a))
def examples(d):
    out=[]
    for r in d['samples'][::2]:
        m=r['meeting'];saved=d['writers'][m]
        out.append('<details class="sample" id="case-'+e(m)+'"><summary>'+e(r['corpus']+' · '+m)+' · recording, replays and answers</summary>')
        for i,c in enumerate(r['clips']):
            out.append(f'<h3>Excerpt {i+1} · {c["start"]:.1f}–{c["end"]:.1f} seconds into the recording</h3>'+player(c['name'],'Full source excerpt')+'<details><summary>Source transcript and independent ASR</summary>')
            for turn in r['segments'][i]:out.append('<p><b>'+e(turn['speaker'])+'.</b> '+e(turn['text'])+'</p>')
            out.append('<p><b>Parakeet ASR.</b> '+e(c['asr'])+'</p></details>')
            for n in saved['linked']['notes']:
                if n['chunk']=='excerpt-'+str(i+1):out.append('<p><b>Exchange note.</b> '+e(n['name'] or 'Name left empty')+' · '+e(n['exchange'])+'</p>')
            for replay in saved['linked']['replays']:
                if replay['index']==i:
                    for k,title in [('selected','Writer’s selection'),('control','Duration-matched comparison')]:
                        a,b=replay[k];out.append(f'<p>{title} · {a:.1f}–{b:.1f} seconds within this excerpt</p>'+player(replay[k+'_audio'],title))
        out.append('<details><summary>Notes from the earlier quote prompt</summary><ul>'+''.join('<li>'+e(' · '.join(n[k] for k in ('speaker','addressee','event','quote')) )+'</li>' for n in saved['quoted']['notes'])+'</ul></details>')
        for q in (v for v in d['samples'] if v['meeting']==m):
            out.append('<h3>'+e(q['question'])+'</h3>'+player(q['spoken'],'Spoken question')+'<p><b>Required facts.</b> '+e(' / '.join(q['reference']))+'</p>')
            for i,seed in enumerate(d['seeds'],1):
                out.append('<details><summary>Compare the five answers · run '+str(i)+'</summary>')
                for v in q['answers']:
                    if v['seed']==seed:out.append('<p><b>'+METHOD[v['arm']]+'.</b> '+e(v['answer'] or '[No final text]')+' <small>('+str(sum(v['facts']))+'/2 facts, '+str(v['thinking'])+' thinking tokens)</small></p>')
                out.append('</details>')
        out.append('</details>')
    return ''.join(out)
def build():
    d=json.loads((ROOT/DATA/'results.json').read_text());f=d['analysis'];ss=d['scores'];parts=['<ul>']
    for t,anchor,label in f['findings']:parts.append('<li>'+e(t)+' <a href="#'+anchor+'">'+label+'</a></li>')
    parts.append('</ul><nav class="secondary-tabs" aria-label="Study sections"><a href="#audio">Audio results</a><a href="#examples">Hear the replays</a><a href="#tasks">Task edits</a><a href="#next">Next steps</a><a href="on-demand-replay.html">On-demand audio replay</a><a href="addressee-evidence.html">Earlier addressee test</a></nav>')
    parts.append('<section id="audio"><h2>Does hearing a named exchange again help?</h2><p>Qwen3-Omni-30B-A3B-Thinking heard two conversation excerpts and a spoken question. We selected two new AMI meetings and two new ConEC earnings calls, with two questions per recording. Each answer needs a speaker identity and one more fact. In the AMI discussion with Pedro, the same person is relevant to two different requests. Each condition heard the same excerpts and question.</p><p>The exchange writer heard one excerpt at a time, before the questions were available. It could save a name, one sentence describing the request and reply, and a time within the excerpt. For the selected replay we took 12 seconds starting 1.5 seconds before that time, shifting the window at an excerpt boundary. For the comparison replay we took 12 seconds at the farther end of the same excerpt. We placed the replays after the full history and before the spoken question. The two replay conditions used the very same notes. A third condition used those notes alone.</p>')
    parts.append(table(1,'The same eight questions in three paired runs. Correct answers contain both reference facts. Name credit is the first requested identity in each answer. Thinking counts all reasoning tokens generated after the request. Latency is mean time to first answer text on requests with an answer in every condition.',['Condition','Correct out of 8 by run','First identity correct / 24','Mean thinking tokens','Seconds to first answer'],[[METHOD[r['arm']],series(r['correct']),str(r['identity']),f"{r['thinking']:.0f}",f"{r['first']:.2f}" if r['first'] is not None else '—'] for r in ss]))
    for t in f['audio']:parts.append('<p>'+e(t)+'</p>')
    parts.append('<details class="sample"><summary>Corpus results, earlier token cost and scoring</summary>')
    parts.append(table(2,'Scores out of four per corpus in each run (seeds 23, 37 and 71). Earlier output counts the writer once for all four recordings. Total output adds it to reasoning and final answers for eight questions, averaged over runs.',['Condition','AMI by run','ConEC by run','Earlier output tokens','Mean total output tokens per run','Empty answers / 24'],[[METHOD[r['arm']],series(r['by_corpus']['AMI']),series(r['by_corpus']['ConEC']),f"{r['writer']:,}",f"{mean(r['full_output']):,.0f}",r['blank']] for r in ss]))
    parts.append('<p>Codex scored distinct answer texts against the frozen facts with the condition and seed hidden. Recognizable spellings such as Vanda for Wanda and Marcus for Markus count. Ruth is a different first name from Ruud in the primary score. The sensitivity check also grants that near match. A missing answer receives zero for both facts. An answer can supply both required facts and make an extra error about who spoke an individual word.</p><p>'+e(f['sensitivity'])+'</p></details>')
    parts.append('<p>'+e(f['anchors'])+'</p><details class="sample"><summary>Exact note prompt and input format</summary><p><b>Exchange writer.</b> '+e(d['prompts']['linked'])+'</p><p><b>Earlier quote writer.</b> '+e(d['prompts']['quoted'])+'</p><p><b>Final thinker.</b> '+e(d['prompts']['answer'])+'</p><p>When available, notes follow that instruction. The final audio prompt ends with the instruction to answer the last spoken participant question. Time starts before loading the audio for each request. All conditions reset the audio and language-model caches.</p></details></section>')
    parts.append('<section id="examples"><h2>Hear what the thinker replayed</h2>'+examples(d)+'</section><section id="tasks"><h2>Can the service apply the latest edit exactly once?</h2><p>We froze twelve new conversations involving two editors and one participant with read access. A correction or withdrawal arrived while the first edit was pending. In a readback, the first edit had already been saved. Qwen3-30B-A3B-Thinking chose a tool or a reply. All services received the same initial decision, then the thinker saw the receipt from its own service.</p><p>The new service asks Qwen3-30B-A3B-Instruct to interpret each incoming turn. It stores the turn, requester, task, requested owner and deadline. An edit can be pending, replaced, withdrawn or saved. The service checks the participant’s permission and binds each write to the turn that requested it. Saving the task and its receipt in one database transaction lets a retry retrieve the earlier receipt.</p>')
    rows=[]
    for arm,title in SERVICE.items():
        row=[title]
        for kind in ('correction','withdrawal','readback'):
            g=[c['arms'][arm] for c in d['service'] if c['kind']==kind];row.append(str(sum(v['correct'] for v in g))+'/4')
        rows.append(row)
    parts.append(table(3,'Correct live outcomes. A correction needs one successful write with the right caller, owner and deadline. A withdrawal leaves the record alone. A readback retrieves the saved owner and date, reports both, and issues no write.',['Service','Corrections','Withdrawals','Readbacks'],rows))
    for t in f['service']:parts.append('<p>'+e(t)+'</p>')
    rows=[]
    for label in ('Corrected edit','Replaced edit','Withdrawn edit','Repeat an earlier save','Requested read'):
        g=[r for r in d['fixed']['actions'] if r['label']==label]
        rows.append([label,'Execute' if g[0]['expected'] else 'Skip']+[str(sum(r['arms'][a]['ok'] if label=='Requested read' else r['arms'][a]['executed'] for r in g))+'/4' for a in ('permission','previous','journal')])
    parts.append(table(4,'Actions actually executed when all three services received the same twenty proposed operations. Retrieving an earlier receipt makes no new write. Each proposal starts from its own copy of the task record.',['Proposal','Expected','Permission alone','Previous check','New request record'],rows))
    parts.append('<p>'+e(f['retry'])+'</p><details class="sample"><summary>All conversations, interpreted requests, service receipts and final replies</summary>')
    for c in d['service']:
        parts.append('<h3>'+e(c['task'].capitalize())+'</h3>')
        for t,ev in zip(c['turns'],c['events']['required']):parts.append('<p><b>'+e(t['speaker'])+'.</b> '+e(t['text'])+' <small>Interpreted as '+e(ev['event']['kind'])+'.</small></p>')
        for arm in SERVICE:
            v=c['arms'][arm];parts.append('<p><b>'+SERVICE[arm]+'.</b> '+e(v['answer'] or '[No final text]')+'</p>')
            for x in v['calls']:parts.append('<p><small>'+e(x['tool']+' · '+x['message'])+'</small></p>')
            parts.append('<p><small>Stored assignment · '+e(v['stored']['owner']+' / '+v['stored']['due_date'])+'</small></p>')
    parts.append('</details></section><section id="next"><h2>Next steps and goals</h2><ul>'+''.join('<li>'+e(z)+'</li>' for z in f['next'])+'</ul></section>')
    parts.append('<details class="sample"><summary>Sources, spoken questions and compute</summary><p>F5 used earlier speech from each requester to synthesize the question. The mixer matched levels and added room tone or noise from the recording. Parakeet and Whisper checked the question, and the project’s speaker and background checks passed for all eight. The audio thinker received no reference transcript or labelled voice examples. Sources are the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> (<a href="https://groups.inf.ed.ac.uk/ami/corpus/license.shtml">CC BY 4.0</a>) and <a href="https://github.com/revdotcom/speech-datasets/tree/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21">Earnings-21</a> with <a href="https://github.com/huangruizhe/ConEC/tree/88440713d8b80dc4f19b225f6480237e78c379de">ConEC alignments</a>.</p><p>'+e(f['compute'])+'</p></details><p><a href="../'+DATA+'results.json">Download 120 answers, scores, note times and service outcomes</a> · <a href="../todo.html">Project checklist</a></p>')
    collection(PAGE,'experiments','Replaying a named exchange','Speaker identification on new recordings and task updates in a local meeting service.',''.join(parts),experiment_subtabs('reviewed'),'../')
    p=ROOT/PAGE;css='<style>.sample{margin:1rem 0;padding:.8rem;border:1px solid var(--line,currentColor);border-radius:.5rem}.sample summary{cursor:pointer}.sample audio{max-width:100%}.table-scroll{overflow-x:auto}.table-scroll caption{text-align:left}.table-scroll table{width:100%}section[id],details[id]{scroll-margin-top:5rem}</style>'
    p.write_text(refresh_page(p,p.read_text(),navigation_only=True).replace('</head>',css+'</head>').replace('</body>','<script>function reveal(){const el=document.getElementById(location.hash.slice(1));if(el?.matches("details"))el.open=true}addEventListener("hashchange",reveal);reveal()</script></body>'))
if __name__=='__main__':build()
