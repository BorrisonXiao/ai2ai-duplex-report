"""Render the whole-exchange audio and replay-choice study."""
import json
from build_navigation import ROOT,collection,refresh_page
from build_reviewed_benchmark import e,table
from build_on_demand_replay import STYLE,audio
from site_navigation import experiment_subtabs
DATA='research/exchange-coverage/results.json'
PAGE='experiments/exchange-coverage.html'
LABEL={'direct':'Answer directly','native':'Thinker chooses','rule':'Name-check rule'}
def examples(d):
    out=''
    for meeting,clips in d['recordings'].items():
        qs=[q for q in d['cases'] if q['meeting']==meeting]
        out+='<details class="recording" id="case-'+e(meeting)+'"><summary>'+e(qs[0]['corpus']+' · '+meeting)+' · audio, notes and all answers</summary>'
        for j,c in enumerate(clips,1):
            out+=f'<h3>Exchange {j} · {c["seconds"]:.1f} seconds</h3>'+audio(c['audio'],'Whole exchange '+str(j))
            out+='<p>Saved note · '+e(c['note'] or 'No note was generated.')+'</p><details><summary>Compare the recordings and their automatic transcripts</summary><p>Whole exchange · '+e(c['text'])+'</p>'
            if c['short_audio']:out+=audio(c['short_audio'],'Earlier 12-second clip')+'<p>Earlier clip · '+e(c['short_text'])+'</p>'
            else:out+='<p>The earlier method saved no clip for this exchange.</p>'
            out+='</details>'
        for q in qs:
            out+='<h3>'+e(q['question'])+'</h3>'+audio(q['audio'],'Spoken question')+'<p>Reference answer · '+e(' / '.join(q['ref']))+'</p><p>'+e(q['coverage']['comment'])+'</p>'
            out+='<details><summary>Source transcript and rule decision</summary>'+''.join('<p><b>'+e(u['speaker'])+'</b> · '+e(u['text'])+'</p>' for u in q['evidence'])+'<p>Question as transcribed · '+e(q['heard_question'])+'</p><p>Rule · '+e(q['rule']['clip'] or 'Answer directly')+'</p></details>'
            for j,v in enumerate(q['runs'],1):
                out+=f'<details><summary>Run {j} · decisions, answers and scores</summary>'
                out+='<p>Recorded thinker action · <code>'+e(v['action'])+'</code></p>'
                for a,name in LABEL.items():
                    o=v['results'][a];choice=('Invalid call' if not o['valid'] else (o['clip'] or 'Answer directly'))
                    out+='<p><b>'+e(name)+'</b> · '+e(choice)+' · '+str(sum(o['facts']))+'/'+str(len(o['facts']))+' facts · '+e(o['answer'] or '(No final answer)')+'</p>'
                for k,name in [('short','Earlier clip for the reference exchange'),('exchange_1','Force exchange 1'),('exchange_2','Force exchange 2')]:
                    o=v['clips'][k];out+='<p>'+e(name)+' · '+str(sum(o['facts']))+'/'+str(len(o['facts']))+' facts · '+e(o['answer'] or '(No final answer)')+'</p>'
                out+='</details>'
        out+='</details>'
    return out
def build():
    d=json.loads((ROOT/DATA).read_text());s=d['stats'];l=d['length'];a=d['analysis']
    body='<ul>'+''.join('<li>'+e(t)+' <a href="#'+k+'">Evidence</a></li>' for k,t in a['bullets'])+'</ul>'
    body+='<nav aria-label="Study sections" class="review-tabs secondary-tabs"><a href="reviewed-benchmark.html">AMI and ConEC benchmark</a><a href="post-question-replay.html">Earlier replay study</a><a href="#coverage">Clip coverage</a><a href="#choice">Replay decisions</a><a href="#examples">Listen and inspect answers</a></nav>'
    body+='<section id="coverage"><h2>What does the replay contain?</h2><p>The earlier note writer saved six 12-second clips from eight conversation excerpts. Here we keep each complete excerpt as soon as it finishes, including the two for which the thinker wrote no note. The eight excerpts last 17.7 to 34.8 seconds. All were heard before the participant asked a question.</p><p>We checked the source transcript and asked Whisper large-v3 to transcribe each saved waveform. Whisper recovered every requested fact for '+str(d['short_heard'])+' of 12 questions from the short clips and '+str(d['whole_heard'])+' from the whole exchanges. A distinctive first name earns identity credit. These counts measure what the recognizer recovered. Each whole exchange also covered at least 97% of the duration of every reference utterance for its question. The listening examples include the original mixed speech.</p>'
    n=d['has_short']*3
    body+=table(1,'A diagnostic selected the exchange using the source transcript. Each question had three runs. When the earlier method saved no clip for that exchange, the thinker answered directly.',['Audio returned','Correct / 36','Earlier clip existed / '+str(n),'Earlier clip missing / '+str(36-n)],[[x,l[k]['correct'],l[k]['available'],l[k]['absent']] for k,x in [('direct','No replay'),('short','Earlier 12-second clip'),('whole','Whole exchange')]])
    body+='<p>'+e(a['length'])+'</p><p>'+e(a['example'])+'</p></section>'
    body+='<section id="choice"><h2>Who should decide to replay?</h2><p>Qwen3-Omni-30B-A3B-Thinking heard two conversation excerpts and a voice-matched spoken question. We compared three ways to answer. Table 2 counts an answer as correct only when it supplies every requested fact. Eight questions asked about people and four asked for a content detail.</p>'
    body+='<ul><li><b>Answer directly.</b> The thinker answers from the original audio and its saved notes.</li><li><b>Thinker chooses.</b> The thinker hears the audio and sees the notes, independent Whisper transcripts of the exchanges and question, and whether Whisper reproduced each saved name. It calls <code>answer_now()</code> or <code>replay_exchange(exchange_id)</code>.</li><li><b>Name-check rule.</b> The rule detects a spoken identity question from its automatic transcript, ranks exchanges by shared content words, and replays if the top note lacks a confirmed name, no words match, or the question asks who twice.</li></ul><p>Both selectors use the same exchange index. After a choice, the final answerer receives the same audio history and saved notes, plus the selected waveform if requested. The selector’s transcript and reasoning stay out of that final prompt. We generated answers for all three possible actions with identical prompts for the same action, so we can score what would have happened after either choice.</p>'
    body+=table(2,'Twelve distinct questions from two AMI meetings and two ConEC calls. Each run has 12 questions. The identity column scores the first requested person on the eight speaker questions.',['Method','Correct / 12 by run','Correct / 36','First identity / 24','Replays / 36','Mean thinking tokens','Seconds to first answer'],[[v,' / '.join(map(str,s[k]['byseed'])),s[k]['correct'],s[k]['identity'],s[k]['calls'],f"{s[k]['thinking']:.0f}",f"{s[k]['first']:.2f}"] for k,v in LABEL.items()])
    body+='<p>'+e(a['decisions'])+'</p><p>'+e(a['cost'])+'</p><details><summary>Time, scoring and scope</summary><p>Time to first final text is the sum of separately timed stages with cold model caches, averaged over '+str(d['timed'])+' matched requests with answers from all methods. The two selectors include question ASR (mean '+f"{d['asr_seconds']:.2f}"+' s). Thinker choice also includes its decision (mean '+f"{d['decision_seconds']:.2f}"+' s). Excerpt transcription happens before the question. Times exclude loading and audio file I/O. This experiment used prerecorded audio; timing a continuous service is a separate test.</p><p>Each generation allowed 4,096 tokens. We counted native reasoning tokens from the decision and final answer. Codex scored distinct final answers against the frozen source facts with the condition and run hidden, reusing earlier grades for exact matches. Empty answers and invalid calls earn zero. These four recordings had already been used in the earlier replay study, and three runs of the same question share the same source evidence.</p></details></section>'
    body+='<section id="examples"><h2>Recordings and scored answers</h2><p>'+e(a['route_example'])+'</p>'+examples(d)+'</section><section id="next"><h2>Next steps and goals</h2><ul>'+''.join('<li>'+e(t)+'</li>' for t in a['next'])+'</ul></section>'
    body+='<details><summary>Compute and source recordings</summary><p>'+e(a['compute'])+'</p><p>Audio comes from the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> and <a href="https://github.com/revdotcom/speech-datasets/tree/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21">Earnings-21</a> with ConEC annotations.</p></details><p><a href="../'+DATA+'">Download per-question results and transcripts</a> · <a href="../todo.html">Project checklist</a></p>'
    collection(PAGE,'experiments','When should the thinker replay a whole exchange?','A matched audio comparison on AMI meetings and earnings calls.',body,experiment_subtabs('reviewed'),'../')
    p=ROOT/PAGE;p.write_text(refresh_page(p,p.read_text(),navigation_only=True).replace('</head>',STYLE+'</head>'))
if __name__=='__main__':build()
