"""Render the reviewed AMI and ConEC benchmark from the published data file."""
import itertools
import json
from html import escape
from pathlib import Path
from build_navigation import ROOT, collection, refresh_page
from site_navigation import experiment_subtabs

DATA = ROOT/'research/reviewed-benchmark/results.json'
LABEL = {'fully_supported':'Fully supported','partial':'Partly supported','incorrect':'Incorrect','needs_review':'Needs source review'}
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
                overlap=('<p><b>Text while the participant was asking.</b> '+e(o['during'])+'</p>') if o.get('during') else ''
                if o['notes']:
                    note='<details><summary>Latest notes supplied to the thinker</summary><ul>'+''.join('<li>'+e(' · '.join(str(x) for x in n.values()))+'</li>' for n in o['notes'])+'</ul></details>'
                observed+=f'<p><b>{e(o["condition"])}</b>{cost}</p><blockquote>{response}</blockquote><p><strong>{e(LABEL[o["label"]])}.</strong> {reason}</p>{overlap}{note}'
            title=f'Sound in excerpt {a["version"]}' if a['version'] else ('Last seconds and question' if a['kind']=='continuous' else 'Two excerpts and question')
            cards.append(f'<section><h4>{e(title)}</h4><audio controls preload="none" aria-label="{e(title)}" src="../{e(a["clip"])}"></audio><p><b>Reference answer.</b> {e(a["reference"])}</p>{observed}</section>')
        blocks.append('<details class="sample"><summary>'+e(v['corpus']+' · '+v['meeting']+' · '+v['question'])+'</summary>'+''.join(cards)+'</details>')
    return ''.join(blocks)

def result_tables(data,numbers,names):
    rows=data['results']
    if not rows:return ''
    numeric=lambda v:'—' if v is None else f'{v:,.1f}'
    frac=lambda n,d:f'{100*n/d:.1f}%'
    def accuracy(r):
        low=frac(r['weighted_correct'],r['question_count'])
        if not r['under_review']:return low
        high=frac(r['weighted_correct']+r['weighted_unresolved'],r['question_count'])
        return low+' to '+high
    out=table(next(numbers),'Answer accuracy and request-time thinking. Each question has equal weight.',
              ['System','Fully supported','AMI','ConEC','Both sound placements correct','Blank recordings','Recordings under review','Mean thinking tokens'],
              [[names[r['condition']],accuracy(r),
                *[frac(*r['accuracy_by'][x]) for x in ['AMI','ConEC']],f'{r["both"]}/{r["pairs"]}',r['blank'],r['under_review'],numeric(r['thinking'])] for r in rows])
    out+=table(next(numbers),'Paired changes against reactive Qwen on the same questions.',
               ['Notes','Higher accuracy','Lower accuracy','Same accuracy','Questions under review','Mean change in thinking tokens'],
               [[names[r['condition']],r['improved'],r['declined'],r['unchanged'],r['unresolved'],numeric(r['delta_thinking'])] for r in data['paired']])
    if any(r['under_review'] for r in rows):
        out+='<p>Where a score needs source review, the accuracy range gives both possibilities for that answer. Corpus and question-type percentages and the count correct on both placements give confirmed full credit. Paired accuracy changes use questions with resolved scores in both conditions. Thinking counts use all requests.</p>'
    out+='<details><summary>Timing, earlier note costs and results by question type</summary>'
    out+=table(next(numbers),'Mean time to the first answer among recordings with text and prior processing across this set.',
         ['System','Qwen cold replay (s)','Duplex audio clock (s)','Earlier generated tokens','Total request tokens¹','Detector CPU (s)','ASR and diarization CPU (s)'],
         [[names[r['condition']],numeric(r['first']),numeric(r['native_delay']),r['generated_before'] if r['condition'] in ('topic','time','quote','reactive') else '—',
           r['answer_tokens'] if r['condition'] not in ('moshi','minicpm') else '—',numeric(r['detector_seconds']),numeric(r['asr_seconds'])] for r in rows])
    out+='<p>¹ Request tokens include reasoning, answer text and delimiters across every recording. Identical inputs can reuse the same answer across conditions. Earlier work counts each distinct source chunk once within a condition. Cold replay includes encoding the history after the request. Native delay uses elapsed incoming audio after the question ends.</p>'
    writer=next(r for r in rows if r['condition']=='topic')
    out+='<p>The topic writer returned a valid note for '+str(writer['writer_events']-writer['writer_missing'])+' of '+str(writer['writer_events'])+' distinct sound events. When it reached its token limit or returned an invalid function call, the thinker received the sound and time alone. Earlier token totals include those attempts.</p>'
    out+='<p>Some duplex replies start while the participant is still asking. '+ ' '.join(f"{names[r['condition']]} produced text during the request on {r['during_request']} of {r['recordings']} recordings, including {r['only_during']} with no subsequent text." for r in rows if r['condition'] in ('moshi','minicpm'))+' The examples identify any text spoken during the request separately.</p>'
    keys={'continuous':'Continuous semantic','paired-semantic':'Two-excerpt semantic','controlled':'Moved sound','laughter':'Natural laughter','held-out':'Held-out subset'}
    out+=table(next(numbers),'Fully supported answers by question type and on the held-out subset.', ['System']+list(keys.values()),
               [[names[r['condition']]]+[frac(*r['accuracy_by'][x]) if x in r['accuracy_by'] else '—' for x in keys] for r in rows])
    return out+'</details>'

def findings(view,names):
    metrics={r['condition']:r for r in view['results']}
    def percentage(c):
        r=metrics[c]
        return 100*r['weighted_correct']/r['question_count']
    if any(r['under_review'] for r in view['results']):
        return '<p>Some answers still need source review. The table shows how much those judgments can change each accuracy estimate.</p>'
    detail=[]
    for p in view['paired']:
        c=p['condition']
        dt=p['delta_thinking']
        delta=percentage(c)-percentage('reactive')
        acc='equal accuracy' if abs(delta)<.001 else f'{abs(delta):.1f} percentage points '+('higher accuracy' if delta>0 else 'lower accuracy')
        thinking='the same mean thinking count' if abs(dt)<.001 else f'{abs(dt):.1f} '+('more' if dt>0 else 'fewer')+' thinking tokens per request'
        detail.append('<li>'+e(names[c].replace('Qwen · ','').capitalize())+' gave '+e(acc)+' and '+e(thinking)+'.</li>')
    pair_counts=', '.join(names[c].replace('Qwen · ','')+' '+str(metrics[c]['both'])+'/8' for c in ('reactive','time','topic','quote'))
    return ('<p>The reactive Qwen thinker gave fully supported answers on '+f'{percentage("reactive"):.1f}%'+
            ' of questions. Moshi scored '+f'{percentage("moshi"):.1f}%'+', and MiniCPM scored '+f'{percentage("minicpm"):.1f}%'+
            ' in the native response window.</p><ul>'+''.join(detail)+'</ul><p>Correct answers on both sound placements were '+e(pair_counts)+'.</p>')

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
        if complete:body+=findings(v,d['conditions'])
        body+=result_tables(v,nums,d['conditions'])
        if complete and view=='balanced' and 'sound_detection' in d:
            parts=[]
            for row in d['sound_detection']:
                sound='muffling' if row['sound']=='muffled' else 'a chime'
                parts.append(f"The detector flagged {sound} during the edited interval in {row['overlap']} of {row['recordings']} recordings, and also flagged that sound in the other excerpt in {row['other']} of {row['recordings']}.")
            body+='<p>'+e(' '.join(parts))+'</p>'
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
        ['Qwen · sound times','Also receives the segment number and start and end times for automatically detected muffling, laughter or a chime.'],
        ['Qwen · sound times and topic','The same thinker listens to the flagged segment and saves a short note about the speaking turn and topic with a function call.'],
        ['Qwen · sound times and ASR quote','Parakeet transcribes the flagged speech. Sortformer estimates speaker turns. The note copies nearby words and a segment-local speaker label.']])
    body+='<p>The detector processes about 30 seconds at a time. It retains at most one event of each type per segment. All note conditions use the same detections and keep up to 24 recent notes within the text budget. The writer hears the segment before the request and has no access to the question. Chime localization remains exploratory because the earlier development examples used muffled speech.</p><p>A fully supported answer supplies each fact the participant asks for, allows paraphrases and includes no material factual error. An empty response scores zero. The scorer receives the question, the reference for that recording, the relevant transcript and the native answer text. We check it on hand-labelled examples including a change of speaker, an incorrect amount and a missing part of a question. For the eight questions with two sound placements, a question earns one half if only one answer is fully supported. We also report how many were correct in both recordings.</p><p>Post-request thinking tokens count the Qwen thinker’s reasoning after it hears the question. Tokens spent writing earlier notes are counted separately. Moshi and MiniCPM do not expose a separate reasoning count in these native loops.</p></section>'
    if complete and d.get('score_review',{}).get('compared'):
        qc=d['score_review']
        body+='<p>The automatic scorer and the separate source review agreed on whether to give full credit for '+str(qc['same_binary'])+' of '+str(qc['compared'])+' selected model answers. The final tables use the source-reviewed decision for those answers. This check includes both sound placements and gives extra weight to sound-linked questions.</p>'
        if qc.get('referred'):
            body+='<p>Source review also resolved '+str(qc['referred'])+' answers that the automatic scorer had left undecided.</p>'
    path='experiments/reviewed-benchmark.html'
    collection(path,'experiments','AMI and ConEC benchmark','Spoken questions about meeting decisions, earnings calls and sounds that identify a speaker.',body,experiment_subtabs('reviewed'),'../')
    page=ROOT/path
    html=refresh_page(page,page.read_text(),navigation_only=True)
    style='<style>.table-scroll{overflow-x:auto;max-width:100%}.table-scroll table{width:100%}.table-scroll caption{text-align:left;font-weight:600;margin:.75rem 0}.sample{margin:.7rem 0;padding:.75rem;border:1px solid var(--line,currentColor);border-radius:.5rem}.sample summary{cursor:pointer;font-weight:600}.sample section{margin:1rem 0}.sample audio{max-width:100%}blockquote{margin:.5rem 1rem}section[id]{scroll-margin-top:5rem}</style>'
    page.write_text(html.replace('</head>',style+'</head>'))
if __name__=='__main__':main()
