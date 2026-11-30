"""Build the audio replay comparison and its listening appendix."""
import json

from build_navigation import ROOT, collection, refresh_page
from build_reviewed_benchmark import e, table
from site_navigation import experiment_subtabs

DATA = 'research/on-demand-replay/'
PAGE = 'experiments/on-demand-replay.html'
ARMS = {'none': 'No replay', 'automatic': 'Automatic replay', 'choice': 'Thinker chooses'}
STYLE = '<style>section[id],details[id]{scroll-margin-top:5rem}.recording{margin:1rem 0;padding:.8rem;border:1px solid var(--line,currentColor);border-radius:.5rem}.recording summary{cursor:pointer}audio{max-width:100%}.table-scroll{overflow-x:auto}.table-scroll table{width:100%}.table-scroll caption{text-align:left}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>'


def audio(path, label):
    return '<audio controls preload="none" aria-label="'+e(label)+'" src="../'+e(path)+'"></audio>'


def sequence(values):
    return ' / '.join(map(str, values))


def example_list(d):
    items=[]
    for m, recording in d['meetings'].items():
        cases=[q for q in d['samples'] if q['meeting']==m]
        items.append('<details class="recording" id="case-'+e(m)+'"><summary>'+e(cases[0]['corpus']+' · '+m)+' · three questions</summary>')
        for i,clip in enumerate(recording['clips'],1):
            items.append(f'<h3>Excerpt {i} · {clip["source_start"]:.1f}–{clip["source_end"]:.1f} seconds into the recording</h3>'+audio(clip['path'],'Conversation excerpt '+str(i)))
            items.append('<details><summary>Source transcript</summary>'+''.join('<p><b>'+e(s['speaker'])+'.</b> '+e(s['text'])+'</p>' for s in clip['segments'])+'</details>')
        items.append('<h3>Saved notes and replay clips</h3>')
        if not recording['catalog']:
            items.append('<p>The writer saved no playable exchanges.</p>')
        for exchange,clip in recording['catalog'].items():
            n=clip['note'];lo,hi=clip['window']
            items.append('<p><b>'+e(exchange)+'</b> · '+e(n['name'] or 'Name left empty')+' · '+e(n['exchange'])+f' <small>Excerpt {clip["source"]+1}, {lo:.1f}–{hi:.1f} seconds.</small></p>'+audio(clip['audio'],exchange))
        for q in cases:
            items.append('<h3>'+e(q['question'])+'</h3>'+audio(q['audio'],'Spoken question')+'<p><b>Required facts.</b> '+e(' / '.join(q['reference']))+'</p>')
            for ix,seed in enumerate(d['seeds'],1):
                items.append(f'<details><summary>Answers and replay decisions · run {ix}</summary>')
                for a in (a for a in q['answers'] if a['seed']==seed):
                    clips=', '.join(a['delivered']) or 'none'
                    items.append('<p><b>'+ARMS[a['arm']]+'.</b> '+e(a['answer'] or '[No final answer]')+' <small>('+str(sum(a['facts']))+'/'+str(len(a['facts']))+' facts, '+str(a['thinking'])+' thinking tokens, clips replayed: '+e(clips)+')</small></p>')
                    if a['errors']:
                        items.append('<p>Tool feedback · '+e(str(a['errors']))+'</p>')
                items.append('</details>')
        items.append('</details>')
    return ''.join(items)



def development(d):
    dev=d.get('development')
    if not dev:
        return ''
    n=len(dev['records'])
    counts=dev['counts']
    out=['<section id="decision"><h2>What changes if the thinker must choose an action?</h2><p>We selected the Francis handoff and the clay-model discussion after reviewing the primary results. We repeated all six questions from those recordings three times. Before answering, the thinker had to issue one native function call. It could proceed with <code>answer_now()</code> or request one clip with <code>replay_exchange(exchange_id)</code>. Both actions required a second turn for the final answer. Neither action was labelled as preferred.</p>']
    out.append(f"<p>The thinker chose to replay audio on {counts['replay_exchange']}/{n} requests, chose to answer immediately on {counts['answer_now']}/{n}, and returned {counts['invalid']} invalid decisions. It supplied all required facts on {dev['correct']}/{n} requests.</p>")
    out.extend('<p>'+e(s)+'</p>' for s in dev['interpretation'])
    out.append(table(4,'The same six development questions, repeated three times. The explicit action was tested after the two recordings were selected.',['Question','Replays / 3','Correct with explicit choice / 3','Correct with optional replay / 3','Correct with automatic replay / 3'],[
        [q['question'].removeprefix('Assistant, '),sum(bool(r['clip']) for r in dev['records'] if r['id']==q['id']),sum(r['correct'] for r in dev['records'] if r['id']==q['id'])]+[sum(a['correct'] for a in q['answers'] if a['arm']==k) for k in ('choice','automatic')]
        for q in d['samples'] if any(r['id']==q['id'] for r in dev['records'])]))
    out.append('<details><summary>Exact decision prompt, actions and final answers</summary><p>'+e(dev['prompt'])+'</p>')
    for q in d['samples']:
        rows=[r for r in dev['records'] if r['id']==q['id']]
        if not rows:
            continue
        out.append('<h3>'+e(q['question'])+'</h3>')
        for i,r in enumerate(rows,1):
            out.append('<p><b>Run '+str(i)+' · '+e(r['action'])+'</b> '+e(r['clip'] or '')+' · '+e(r['answer'] or '[No final answer]')+' <small>('+str(sum(r['facts']))+'/'+str(len(r['facts']))+' facts, '+str(r['thinking'])+' thinking tokens)</small></p>')
        out.append('<a href="#case-'+e(q['meeting'])+'">Hear the question and available clips</a>')
    out.append('</details></section>')
    return ''.join(out)

def build():
    d=json.loads((ROOT/DATA/'results.json').read_text())
    analysis=d['analysis'];s=d['summary']['all']
    body='<ul>'+''.join('<li>'+e(msg)+' <a href="#'+anchor+'">'+label+'</a></li>' for msg,anchor,label in analysis['findings'])+'</ul>'
    body+='<nav class="secondary-tabs" aria-label="Study sections"><a href="#design">Study design</a><a href="#scores">Accuracy and timing</a><a href="#choices">Replay decisions</a><a href="#decision">Explicit action test</a><a href="post-question-replay.html">Replay after the question</a><a href="#examples">Listen and compare</a><a href="#next">Next steps</a></nav>'
    body+='<section id="design"><h2>What could the thinker replay?</h2><p>Qwen3-Omni-30B-A3B-Thinking heard conversation excerpts followed by a spoken question. Before seeing any questions, the same model listened to each excerpt and could save a name, a description of the exchange and a time. That time identified a clip of up to 12 seconds. Every condition received the same conversation audio, saved notes and question recording.</p><ul><li><b>No replay.</b> The thinker answered after hearing the question.</li><li><b>Automatic replay.</b> The system played every saved clip just before the question.</li><li><b>Thinker chooses.</b> After hearing the question, the thinker could answer immediately or call <code>replay_exchange(exchange_id)</code>. The function returned the original audio for that exchange. The catalog contained 18 clips from 19 source excerpts across the eight recordings. The thinker could then answer or request another clip. Each clip could be requested once.</li></ul><p>We used four AMI meetings and four ConEC earnings calls from earlier speaker studies. Each recording contributed two existing questions asking for a speaker and a second fact, plus one new question about what was said. We kept the recordings and notes fixed across three runs per condition. The eight content questions use the same exchanges as the speaker questions. For example, one asks who announced a purchase and what company was being bought, while another asks only which company was being bought. Each of the 24 questions was asked three times, giving 72 answers per condition.</p><details><summary>Exact prompts, function and scoring</summary><p><b>Note writer.</b> '+e(analysis['writer_prompt'])+'</p><p><b>Shared answer instruction.</b> '+e(analysis['prompt'])+'</p><p><b>Additional instruction when replay was optional.</b> '+e(analysis['option'])+'</p><details><summary>Replay function supplied to the thinker</summary><pre>'+e(json.dumps(analysis['function'],indent=2))+'</pre></details><p><b>Scoring.</b> Codex checked distinct answers against the source and the frozen facts with condition and run hidden. An answer had to supply every requested fact. A recognizable name or an unambiguous role earned identity credit. An empty answer earned zero. Corpus transcripts and reference answers were available for scoring only. Thinking tokens count reasoning generated after the question across every tool turn. The 4,096-token limit includes reasoning, calls and the final answer. The model processed the supplied audio at inference speed. Each request started with empty model and audio caches, and subsequent tool turns could reuse the cache. Earlier note generation is shared across all three conditions.</p></details></section>'
    body+='<section id="scores"><h2>Answer accuracy and time to first answer</h2>'
    body+=table(1,'Each run used the same 24 questions. The last two columns give means per request. Time starts with processing the request and ends with the first word of the final answer, including any wait for a tool call. Timing uses the '+str(s['choice']['timed'])+' requests that produced an answer in every condition.', ['Condition','Correct / 24 in runs 1 / 2 / 3','Correct / 72','Thinking tokens','Seconds to first answer'],[[label,sequence(s[arm]['byseed']),s[arm]['full'],f"{s[arm]['thinking']:.0f}",f"{s[arm]['first']:.2f}"] for arm,label in ARMS.items()])
    body+=table(2,'Fully correct answers across the same three runs, grouped by question type and corpus. Speaker questions require two facts and content questions require one.', ['Condition','Speaker / 48','Content / 24','AMI / 36','ConEC / 36'],[[label]+[d['summary'][g][arm]['full'] for g in ('speaker','content','AMI','ConEC')] for arm,label in ARMS.items()])
    body+=''.join('<p>'+e(t)+'</p>' for t in analysis['accuracy'])+'</section>'
    body+='<section id="choices"><h2>When did the thinker ask to listen again?</h2>'
    body+=table(3,'A replay request counts once even if the thinker listened to several clips. Audio duration is the total across all 72 answers.', ['Condition','Answers with replay / 72','Speaker questions replayed / 48','Content questions replayed / 24','Clips played','Seconds of replay audio'],[[label,s[arm]['any_audio'],d['summary']['speaker'][arm]['any_audio'],d['summary']['content'][arm]['any_audio'],s[arm]['clips'],f"{s[arm]['duration_mean']*s[arm]['n']:.1f}"] for arm,label in ARMS.items()])
    body+=''.join('<p>'+e(t)+'</p>' for t in analysis['decisions'])
    for ex in analysis['examples']:
        body+='<p>'+e(ex['text'])+' <a href="#case-'+e(ex['meeting'])+'">Hear the exchange and question</a></p>'
    body+='<details><summary>Verify that a tool call delivered audible speech</summary><p>We held the call and its text receipt fixed and substituted two different recordings. The thinker identified an elephant in the first and a tiger in the second. This separate check used a required call and was excluded from the accuracy scores.</p></details></section>'+development(d)+'<section id="examples"><h2>Listen to the inputs and compare the answers</h2><p>Each recording includes the original excerpts, source transcripts, available replay clips, spoken questions and all three runs.</p>'+example_list(d)+'</section>'
    body+='<section id="next"><h2>Next steps and goals</h2><ul>'+''.join('<li>'+e(t)+'</li>' for t in analysis['next'])+'</ul></section>'
    body+='<details><summary>Question audio, sources and compute</summary><p>The 16 earlier spoken questions were reused unchanged. For the eight new questions, F5-TTS used voice examples from the requester. The mixer matched levels and added sampled background sound. Two recognizers checked the spoken request. One enrollment used later speech for voice synthesis only. The thinker heard only the excerpts and questions listed above. Sources include the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a>, <a href="https://github.com/revdotcom/speech-datasets/tree/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21">Earnings-21</a> and <a href="https://github.com/huangruizhe/ConEC/tree/88440713d8b80dc4f19b225f6480237e78c379de">ConEC alignments</a>.</p><p>'+e(analysis['compute']+' '+d.get('development',{}).get('compute_text',''))+'</p></details>'
    body+='<p><a href="../'+DATA+'results.json">Download answers, calls, fact scores and timing</a> · <a href="linked-turns.html#audio">Earlier fixed-replay comparison</a> · <a href="../todo.html">Project checklist</a></p>'
    collection(PAGE,'experiments','On-demand audio replay','Can a speech thinker decide when to hear an exchange again?',body,experiment_subtabs('reviewed'),'../')
    p=ROOT/PAGE
    p.write_text(refresh_page(p,p.read_text(),navigation_only=True).replace('</head>',STYLE+'</head>').replace('</body>','<script>function openCase(){const x=document.getElementById(location.hash.slice(1));if(x?.matches("details"))x.open=true}addEventListener("hashchange",openCase);openCase()</script></body>'))


if __name__=='__main__':
    build()
