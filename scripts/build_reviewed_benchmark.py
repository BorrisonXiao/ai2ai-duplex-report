"""Render the reviewed AMI and ConEC benchmark from the published data file."""
import itertools
import json
from html import escape
from pathlib import Path
from build_navigation import ROOT, collection, refresh_page
from site_navigation import experiment_subtabs

DATA = ROOT/'research/reviewed-benchmark/results.json'
LABEL = {'fully_supported':'Fully supported','partial':'Partly supported','incorrect':'Incorrect'}
def e(v):return escape(str(v),quote=True)

def table(number,caption,headers,rows):
    return ('<div class="table-scroll"><table><caption>Table '+str(number)+'. '+e(caption)+'</caption><thead><tr>'+
            ''.join('<th scope="col">'+e(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+
            ''.join('<tr><th scope="row">'+e(row[0])+'</th>'+''.join('<td>'+e(x)+'</td>' for x in row[1:])+'</tr>' for row in rows)+'</tbody></table></div>')

def examples(items):
    blocks=[]
    for q,group in itertools.groupby(items,key=lambda a:a['id']):
        variants=list(group);v=variants[0]
        cards=[]
        for a in variants:
            observed=''
            for o in a['answers']:
                reason=e(o['reason'])
                response=e(o['response']) or '<em>No answer text.</em>'
                cost=f" · {o['thinking']} thinking tokens" if o['thinking'] is not None else ''
                note=''
                if o['notes']:
                    note='<details><summary>Latest notes supplied to the thinker</summary><ul>'+''.join('<li>'+e(' · '.join(str(x) for x in n.values()))+'</li>' for n in o['notes'])+'</ul></details>'
                observed+=f'<p><b>{e(o["condition"])}</b>{cost}</p><blockquote>{response}</blockquote><p><strong>{e(LABEL[o["label"]])}.</strong> {reason}</p>{note}'
            title=f'Sound in excerpt {a["version"]}' if a['version'] else ('Last seconds and question' if a['kind']=='continuous' else 'Two excerpts and question')
            cards.append(f'<section><h4>{e(title)}</h4><audio controls preload="none" aria-label="{e(title)}" src="../{e(a["clip"])}"></audio><p><b>Reference answer.</b> {e(a["reference"])}</p>{observed}</section>')
        blocks.append('<details class="sample"><summary>'+e(v['corpus']+' · '+v['meeting']+' · '+v['question'])+'</summary>'+''.join(cards)+'</details>')
    return ''.join(blocks)

def result_tables(data,numbers,names):
    rows=data['results']
    if not rows:return ''
    numeric=lambda v:'—' if v is None else f'{v:,.1f}'
    frac=lambda n,d:f'{100*n/d:.1f}%'
    out=table(next(numbers),'Answer accuracy and request-time thinking. Each question has equal weight.',
              ['System','Fully supported','AMI','ConEC','Both sound placements correct','Blank recordings','Mean thinking tokens'],
              [[names[r['condition']],frac(r['weighted_correct'],r['question_count']),
                *[frac(*r['accuracy_by'][x]) for x in ['AMI','ConEC']],f'{r["both"]}/{r["pairs"]}',r['blank'],numeric(r['thinking'])] for r in rows])
    out+=table(next(numbers),'Paired changes against reactive Qwen on the same questions.',
               ['Notes','Higher accuracy','Lower accuracy','Same accuracy','Mean change in thinking tokens'],
               [[names[r['condition']],r['improved'],r['declined'],r['unchanged'],numeric(r['delta_thinking'])] for r in data['paired']])
    out+='<details><summary>Timing, earlier note costs and results by question type</summary>'
    out+=table(next(numbers),'Mean time to the first answer among recordings with text and prior processing across this set.',
         ['System','Qwen cold replay (s)','Duplex audio clock (s)','Earlier generated tokens','Total request tokens¹','Detector CPU (s)','ASR and diarization CPU (s)'],
         [[names[r['condition']],numeric(r['first']),numeric(r['native_delay']),r['generated_before'] if r['condition'] in ('topic','time','quote','reactive') else '—',
           r['answer_tokens'] if r['condition'] not in ('moshi','minicpm') else '—',numeric(r['detector_seconds']),numeric(r['asr_seconds'])] for r in rows])
    out+='<p>¹ Request tokens include reasoning, answer text and delimiters across every recording. Identical inputs can reuse the same answer across conditions. Earlier work counts each distinct source chunk once within a condition. Cold replay includes encoding the history after the request. Native delay uses elapsed incoming audio after the question ends.</p>'
    keys={'continuous':'Continuous semantic','paired-semantic':'Two-excerpt semantic','controlled':'Moved sound','laughter':'Natural laughter','held-out':'Held-out subset'}
    out+=table(next(numbers),'Fully supported answers by question type and on the held-out subset.', ['System']+list(keys.values()),
               [[names[r['condition']]]+[frac(*r['accuracy_by'][x]) if x in r['accuracy_by'] else '—' for x in keys] for r in rows])
    return out+'</details>'

def main():
    d=json.loads(DATA.read_text());complete=d['stage']=='complete';nums=itertools.count(1)
    body='<ul><li>The six conditions use the same 155 recordings of 147 questions. <a href="#full-set">Full set</a></li><li>The balanced comparison gives AMI and ConEC 44 questions each and reuses the same model answers. <a href="#balanced-set">Balanced set</a></li>'
    if complete:body+='<li>Paired results show when saved notes changed the answer and how many thinking tokens the model used after the request. <a href="#balanced-set">Paired comparisons</a></li>'
    else:body+='<li>Inference is underway. The examples include source-checked model responses. Aggregate scores will follow the scoring check. <a href="#balanced-examples">Hear a sound move between speakers</a></li>'
    body+='</ul><nav class="review-tabs secondary-tabs" aria-label="Benchmark views"><a href="#full-set">Full set · 147</a><a href="#balanced-set">Balanced set · 88</a><a href="#methods">Systems and scoring</a></nav>'
    for view,anchor,title in [('all','full-set','Full set · 147 questions'),('balanced','balanced-set','Balanced set · 88 questions')]:
        v=d['views'][view]
        body+=f'<section id="{anchor}"><h2>{title}</h2>'
        if view=='all':
            body+='<p>AMI contributes 102 questions and ConEC contributes 45. The additional 59 questions comprise 57 AMI questions about meeting content and one listener-reviewed laughter question from each corpus. The full-set average therefore gives more weight to AMI.</p>'
        else:
            body+='<p>Each corpus contributes 40 questions about what people said and four that require a sound to identify the relevant speaker or turn. There are 76 development questions and 12 held-out questions. Eight controlled questions each have two sound placements, giving 96 recordings.</p>'
        body+=result_tables(v,nums,d['conditions'])
        if not complete:
            if view=='all':matrix=[['AMI',97,4,1,102,106],['ConEC',40,4,1,45,49],['Total',137,8,2,147,155]]
            else:matrix=[['AMI',40,4,0,44,48],['ConEC',40,4,0,44,48],['Total',80,8,0,88,96]]
            body+=table(next(nums),'Benchmark coverage by corpus. A moved sound creates two recordings of one question.',['Corpus','Semantic','Moved sound','Natural laughter','Questions','Recordings'],matrix)
        body+=f'<h3 id="{view}-examples">Questions, recordings and answers</h3>'
        if view=='balanced':body+='<p>In the workshop example, moving the muffled voice changes the answer from calls for contributions to scheduling talks and posters. Listen to both recordings to check whether a model followed the sound.</p>'
        else:body+='<p>The AMI example tests who volunteered to take notes. The ConEC example tests whether the model can connect laughter to a remark about the speaker’s family.</p>'
        body+=examples(v['examples'])+'</section>'
    body+='<section id="methods"><h2>Systems and scoring</h2><p>For 129 questions the model hears the original recording from its beginning through the reviewed request. The other 18 questions use two excerpts followed by the request. The participant asks the question in a matched voice synthesized with F5-TTS and mixed with sound sampled from the recording. The audio player for a continuous case plays the end of that input. <a href="recording-review.html">Review recordings and transcripts</a>.</p>'
    body+=table(next(nums),'What each system hears and saves before the participant asks.',['System','Input and answer procedure'],[
        ['Moshi','Processes audio in 80 ms frames with native feedback throughout the recording. We score its native text in the 19.2 seconds after the question.'],
        ['MiniCPM-o 4.5','Processes the same recording in one-second segments with native feedback and the same response window.'],
        ['Qwen3-Omni-30B-A3B-Thinking · reactive','Answers the spoken request from the preceding audio.'],
        ['Qwen · sound times','Also receives the audio segment and times of automatically detected muffling, laughter or a chime.'],
        ['Qwen · sound times and topic','The same thinker listens to the flagged segment and saves a short note about the speaking turn and topic with a function call.'],
        ['Qwen · sound times and ASR quote','Parakeet transcribes the flagged speech. Sortformer estimates speaker turns. The note copies nearby words and a segment-local speaker label.']])
    body+='<p>The detector processes about 30 seconds at a time. It retains at most one event of each type per segment. All note conditions use the same detections and keep up to 24 recent notes within the text budget. The writer hears the segment before the request and has no access to the question. Chime localization remains exploratory because the earlier development examples used muffled speech.</p><p>A fully supported answer supplies each fact the participant asks for, allows paraphrases and includes no material factual error. An empty response scores zero. The scorer receives the question, the reference for that recording, the relevant transcript and the native answer text. We check it on hand-labelled examples including a change of speaker, an incorrect amount and a missing part of a question. For the eight questions with two sound placements, a question earns one half if only one answer is fully supported. We also report how many were correct in both recordings.</p><p>Post-request thinking tokens count the Qwen thinker’s reasoning after it hears the question. Tokens spent writing earlier notes are counted separately. Moshi and MiniCPM do not expose a separate reasoning count in these native loops.</p></section>'
    path='experiments/reviewed-benchmark.html'
    collection(path,'experiments','AMI and ConEC benchmark','Spoken questions about meeting decisions, earnings calls and sounds that identify a speaker.',body,experiment_subtabs('reviewed'),'../')
    page=ROOT/path
    html=refresh_page(page,page.read_text(),navigation_only=True)
    style='<style>.table-scroll{overflow-x:auto;max-width:100%}.table-scroll table{width:100%}.table-scroll caption{text-align:left;font-weight:600;margin:.75rem 0}.sample{margin:.7rem 0;padding:.75rem;border:1px solid var(--line,currentColor);border-radius:.5rem}.sample summary{cursor:pointer;font-weight:600}.sample section{margin:1rem 0}.sample audio{max-width:100%}blockquote{margin:.5rem 1rem}section[id]{scroll-margin-top:5rem}</style>'
    page.write_text(html.replace('</head>',style+'</head>'))
if __name__=='__main__':main()
