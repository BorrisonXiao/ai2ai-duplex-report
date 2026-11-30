"""Render the controlled post-question replay study from its reviewed answers."""
import json
from build_navigation import ROOT,collection,refresh_page
from build_reviewed_benchmark import e,table
from build_on_demand_replay import STYLE,audio
from site_navigation import experiment_subtabs
DATA='research/post-question-replay/'
PAGE='experiments/post-question-replay.html'
ARMS={'empty':'No clip','other':'Unrelated clip','relevant':'Relevant clip'}
def pct(v):return f'{100*v:+.1f}'
def examples(d):
    body=[]
    for m,rec in d['meetings'].items():
        qs=[q for q in d['records'] if q['meeting']==m]
        body.append('<details class="recording" id="case-'+e(m)+'"><summary>'+e(qs[0]['corpus']+' · '+m)+' · three questions</summary>')
        body.append('<p>Unrelated passage, included once in the history for every condition.</p>'+audio(qs[0]['clips']['other']['audio'],'Unrelated passage')+'<details><summary>Independent transcription of the unrelated clip</summary><p>'+e(qs[0]['clips']['other']['asr'])+'</p></details>')
        for i,c in enumerate(rec['source'],1):
            body.append(f'<h3>Conversation excerpt {i}</h3>'+audio(c['path'],'Conversation excerpt '+str(i))+'<details><summary>Source transcript</summary>'+''.join('<p><b>'+e(v['speaker'])+'.</b> '+e(v['text'])+'</p>' for v in c['segments'])+'</details>')
        body.append('<details><summary>Notes available to the thinker</summary>'+''.join('<p>'+e(v['exchange_id']+' · '+(v['name'] or 'Name left empty')+' · '+v['exchange'])+'</p>' for v in rec['notes'])+'</details>')
        for q in qs:
            c=q['clips']['relevant']
            body.append('<h3>'+e(q['question'])+'</h3>'+audio(q['question_audio'],'Spoken question')+f'<p>Relevant passage, {c["start"]:.1f}–{c["end"]:.1f} seconds into the recording.</p>'+audio(c['audio'],'Relevant passage')+'<details><summary>Independent transcription of the relevant clip</summary><p>'+e(c['asr'])+'</p></details><p><b>Required facts.</b> '+e(' / '.join(q['facts']))+'</p>')
            for i,seed in enumerate((23,37,71),1):
                body.append(f'<details><summary>Compare answers · run {i}</summary>')
                for a in q['answers']:
                    if a['seed']==seed:body.append('<p><b>'+ARMS[a['arm']]+'.</b> '+e(a['answer'] or '[No final answer]')+' <small>('+str(sum(a['facts']))+'/'+str(len(a['facts']))+' facts, '+str(a['thinking'])+' thinking tokens)</small></p>')
                body.append('</details>')
        body.append('</details>')
    return ''.join(body)
def fresh(d):
    f=d.get('fresh')
    if not f:return ''
    body='<section id="fresh"><h2>Can an independent name check guide replay?</h2><p>We used two further AMI meetings and two further ConEC calls. Each recording had two speaker questions and one content question. Before any question, Qwen saved exchanges and Whisper-large-v3 transcribed each saved clip. A check recorded whether the full name in the note appeared with the same spelling in that transcript. Missing names and unconfirmed spellings had separate labels. The thinker could see the label in one condition and received the same notes without labels in the other. The Whisper transcript and reference answer stayed with the evaluator.</p><p>After hearing a question, the thinker chose <code>answer_now()</code> or <code>replay_exchange(exchange_id)</code>. Both conditions used the same instructions and generation budget. After the actual answer in the condition with labels, we also compared returning no audio and returning the available clip that overlapped most with the source utterance for the first required fact. The evaluator chose that clip. If the catalog missed the utterance, the evaluator returned no audio.</p>'
    body+=table(3,'All twelve questions were repeated three times. A correct answer supplies every requested fact. Time includes the decision and final answer and uses requests with final text in both conditions.',['Name check','Correct / 12 by run','Speaker / 24','Content / 12','Replay calls / 36','Thinking tokens','Seconds to first answer'],[[title,' / '.join(map(str,f['stats'][k]['byseed'])),f['stats'][k]['speaker'],f['stats'][k]['content'],f['stats'][k]['calls'],f"{f['stats'][k]['thinking']:.0f}",f"{f['stats'][k]['first']:.2f}"] for k,title in [('hidden','Hidden'),('shown','Shown')]])
    if 'permissive' in f:
        body+='<h3>Allowing the spelling <code>answer_now()</code></h3><p>In 30 decisions, the thinker wrote this exact action as plain text. The strict interface rejected it and ended the request. We accepted that one spelling, kept the recorded decision, and let the thinker answer with the same seed and remaining token budget. One output mixed a sentence with a call and remained invalid. All other answers came from the original runs.</p>'
        u=f['permissive']['stats']
        body+=table(4,'Scores after allowing the plain-text answer-now action. Every request stays in the denominator. Timings across the two separate jobs are omitted.',['Name check','Correct / 12 by run','Total / 36','Speaker / 24','Content / 12','Replay calls / 36','Thinking tokens'],[[t,' / '.join(map(str,u[k]['byseed'])),u[k]['correct'],u[k]['speaker'],u[k]['content'],u[k]['calls'],f"{u[k]['thinking']:.0f}"] for k,t in [('hidden','Hidden'),('shown','Shown')]])
    body+=''.join('<p>'+e(t)+'</p>' for t in f['interpretation'])
    body+='<details><summary>Exact decision instruction</summary><p>'+e(f['prompt'])+'</p></details>'
    for m,recording in f['meetings'].items():
        body+='<details class="recording" id="fresh-'+e(m)+'"><summary>'+e(recording['corpus']+' · '+m)+' · clips, name checks and answers</summary>'
        for k,v in recording['bank'].items():body+='<p><b>'+e(k)+'</b> · '+e(v['note']['exchange'])+'</p><p>Saved name · '+e(v['note']['name'] or 'empty')+'</p><p>Independent check · '+e(v['check'])+'</p>'+audio(v['path'],k)+'<details><summary>What Whisper heard</summary><p>'+e(v['asr'])+'</p></details>'
        for ix,c in enumerate(recording['history'],1):body+='<p>Conversation excerpt '+str(ix)+'</p>'+audio(c['path'],'Fresh conversation')+'<details><summary>Source transcript</summary>'+''.join('<p><b>'+e(r['speaker'])+'.</b> '+e(r['text'])+'</p>' for r in c['transcript'])+'</details>'
        for q in recording['cases']:
            body+='<h3>'+e(q['question'])+'</h3>'+audio(q['audio'],'Fresh question')+'<p>Required facts · '+e(' / '.join(q['facts']))+'</p>'
            for ix,seed in enumerate((23,37,71),1):
                body+=f'<details><summary>Actions and answers · run {ix}</summary>'
                for a in q['outputs']:
                    if a['seed']==seed:body+='<p><b>'+e(a['label'])+'.</b> '+e(a['action']+' · '+(a['clip'] or 'no clip'))+'. '+e(a['answer'] or '[No final answer]')+' <small>('+str(sum(a['facts']))+'/'+str(len(q['facts']))+' facts)</small></p>'
                for a in q.get('permissive',[]):
                    if a['seed']==seed:body+='<p><b>Plain-text call accepted · '+e(a['label'])+'.</b> '+e(a['answer'] or '[No final answer]')+' <small>('+str(sum(a['facts']))+'/'+str(len(q['facts']))+' facts)</small></p>'
                body+='</details>'
        body+='</details>'
    return body+'</section>'
def build():
    d=json.loads((ROOT/DATA/'results.json').read_text());a=d['analysis'];s=d['summary']
    body='<ul>'+''.join('<li>'+e(t)+' <a href="#'+k+'">'+e(label)+'</a></li>' for t,k,label in a['findings'])+'</ul>'
    body+='<nav class="secondary-tabs" aria-label="Study sections"><a href="#scores">Matched clip test</a>'+('<a href="#fresh">Independent name check</a>' if d.get('fresh') else '')+'<a href="#examples">Listen and compare</a><a href="#next">Next steps</a><a href="on-demand-replay.html">Earlier optional replay</a></nav>'
    body+='<section id="scores"><h2>Does one clip help after the question?</h2><p>Qwen3-Omni-30B-A3B-Thinking heard the original conversation excerpts, the same saved notes and a spoken participant question. We inserted the same replay function call after every question. The function returned one of three things: the 12 seconds around the source evidence, 12 seconds of unrelated earlier conversation from the same recording, or an empty result. We included the unrelated passage at the beginning of every history, so both audio clips repeated speech the thinker had already heard.</p><p>We selected the relevant window using reference times. For a speaker question it targeted the first requested identity. For a content question it targeted the requested fact. The thinker still had to interpret the speech and recover any other requested fact. For the two audio conditions, the entire text prompt, audio duration and number of input tokens were identical within each question and run.</p>'
    body+=table(1,'Eight recordings, 24 questions, three runs. Speaker questions required two facts. Content questions required one. The identity column scores the first requested person or group independently.',['Returned after the question','Correct / 24 by run','Fully correct / 72','First identity / 48','Both speaker facts / 48','Content / 24'],[[title,' / '.join(map(str,s['all'][k]['byseed'])),s['all'][k]['correct'],s['speaker'][k]['first_fact'],s['speaker'][k]['correct'],s['content'][k]['correct']] for k,title in ARMS.items()])
    body+=''.join('<p>'+e(t)+'</p>' for t in a['fixed'])
    body+=table(2,'Mean thinking tokens after the request over all 72 attempts. Seconds to first final text use the '+str(s['all']['empty']['timed'])+' question–run pairs with a final answer in all three conditions and include processing the recorded audio at inference speed.',['Returned clip','AMI correct / 36','ConEC correct / 36','Thinking tokens','Seconds to first answer','Empty answers / 72'],[[t,s['AMI'][k]['correct'],s['ConEC'][k]['correct'],f"{s['all'][k]['thinking']:.0f}",f"{s['all'][k]['latency']:.2f}",s['all'][k]['blank']] for k,t in ARMS.items()])
    body+='<details><summary>Scoring and the decision to test on fresh recordings</summary><p>Codex scored distinct answer texts against the frozen facts with condition and run hidden. A missing answer earned zero. The primary measure was the first requested identity on 16 speaker questions, including an unambiguous role or a recognizable name. Each question was asked three times. Before inference we specified that the relevant clip had to beat both controls on identity, improve identity over unrelated audio on at least two recordings, and improve full speaker answers over unrelated audio. Confidence intervals resample whole recordings within each corpus. The eight development recordings had been studied previously.</p></details></section>'
    body+=fresh(d)+'<section id="examples"><h2>Hear each development question and both clips</h2>'+examples(d)+'</section><section id="next"><h2>Next steps and goals</h2><ul>'+''.join('<li>'+e(t)+'</li>' for t in a['next'])+'</ul></section>'
    body+='<details><summary>Audio sources and compute</summary><p>The development study reused the previously validated, voice-matched F5 questions. Sources include the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> and <a href="https://github.com/revdotcom/speech-datasets/tree/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21">Earnings-21</a> with <a href="https://github.com/huangruizhe/ConEC/tree/88440713d8b80dc4f19b225f6480237e78c379de">ConEC alignments</a>.</p><p>'+e(a['compute'])+'</p></details><p><a href="../'+DATA+'results.json">Download answers, scores and linked audio paths</a> · <a href="exchange-coverage.html">Whole-exchange replay results</a> · <a href="../todo.html">Project checklist</a></p>'
    collection(PAGE,'experiments','Replaying speech after a question','When does listening to one earlier exchange help identify the speaker?',body,experiment_subtabs('reviewed'),'../')
    p=ROOT/PAGE;p.write_text(refresh_page(p,p.read_text(),navigation_only=True).replace('</head>',STYLE+'</head>').replace('</body>','<script>function openCase(){const x=document.getElementById(location.hash.slice(1));if(x?.matches("details"))x.open=true}addEventListener("hashchange",openCase);openCase()</script></body>'))
if __name__=='__main__':build()
