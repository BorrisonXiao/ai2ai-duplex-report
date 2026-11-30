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

SOUND_ARMS = {'reactive':'Reactive', 'time':'Sound times', 'topic':'Times and topic', 'quote':'Times and ASR quote'}


def placement_result(case, arm):
    correct = [v['version'] for v in case['versions'] if v['outputs'][arm]['label']=='fully_supported']
    return {(): 'Neither', (1,): 'First only', (2,): 'Second only', (1,2): 'Both'}[tuple(correct)]


def note_text(note, arm):
    excerpt = note['chunk'].split('-')[1]
    location = f"Excerpt {excerpt}, {note['start']:.2f}–{note['end']:.2f} s · {note['sound']}"
    if arm=='time':
        return e(location)
    if arm=='quote':
        return e(location)+' · '+e(note['local_speaker'])+' · '+(e(note['quotation']) or '<em>Empty quotation</em>')
    if 'nearby_topic' in note:
        return e(location)+' · '+e(note['speaker_or_turn'])+' · '+e(note['nearby_topic'])
    return e(location)+' · <em>The writer returned no topic.</em>'


def placement_recording(case, version):
    index=version['version']
    lo,hi=version['interval']
    sound='Muffling' if case['sound']=='muffled' else 'Chime'
    parts=[f'<section><h4>Sound in excerpt {index}</h4><p>{sound} at {lo:.2f}–{hi:.2f} s in this recording.</p>',
           f'<audio controls preload="none" aria-label="{e(case["meeting"])} with sound in excerpt {index}" src="../{e(version["clip"])}"></audio>',
           '<p><b>Reference answer.</b> '+e(version['reference'])+'</p>',
           '<details><summary>Relevant source transcript with player times</summary><ul>']
    for turn in version['speech']:
        parts.append(f'<li>{turn["at"]:.1f} s · {e(turn["speaker"])} · {e(turn["text"])}</li>')
    parts.append('</ul></details>')
    for arm,label in SOUND_ARMS.items():
        record=version['outputs'][arm]
        parts.append('<div class="placement-answer"><p><b>'+label+'</b> · '+e(LABEL[record['label']])+'</p>')
        if record['notes']:
            parts.append('<ul>'+''.join('<li>'+note_text(n,arm)+'</li>' for n in record['notes'])+'</ul>')
        elif record['reused']:
            parts.append('<p>No event was detected. The system reused the reactive answer.</p>')
        parts.append('<blockquote>'+e(record['answer'])+'</blockquote>')
        if arm=='topic' and version['covers_reference'] is not None:
            coverage = 'Covers every main point in the reference.' if version['covers_reference'] else 'Identifies the subject and omits a main point in the reference.'
            parts.append('<p><b>Detail check.</b> '+coverage+'</p>')
        parts.append('</div>')
    return ''.join(parts)+'</section>'


def sound_placement_review(cases, numbers):
    table_number=next(numbers)
    rows=[[c['meeting']+' · '+c['title'],*[placement_result(c,arm) for arm in SOUND_ARMS]] for c in cases]
    rows.append(['Both versions correct',*[f'{sum(placement_result(c,a)=="Both" for c in cases)}/{len(cases)}' for a in SOUND_ARMS]])
    body=['<section id="sound-placement-review"><h2>Which notes helped when the sound moved?</h2>',
          '<p>Each question has two recordings with the same speech and spoken request. Moving the muffling or chime to the other excerpt changes whose remark answers the question. All four conditions hear both excerpts. Codex checked all 64 Qwen answers against the speaker-labelled transcripts, the locations of the edits and the notes supplied to the thinker.</p>',
          '<ul><li>Topic notes identified the right subject in both recordings for four of eight questions, three in development and one held out. An ASR quote also succeeded on three of those four.</li>',
          '<li>On the legislation question, the note saved the analyst’s name and whether legislation would remove the need for a Supreme Court ruling. The ASR quote ended before the analyst stated that issue.</li>',
          '<li>On two of the four successful pairs the answers also covered every main point in both references. On the other two, an answer identified the right subject and left out a part of the request or work plan described in the reference.</li></ul>',
          f'<p>Table {table_number} shows which recording earned full credit under the benchmark’s topic criterion. “First only” means the answer was correct only when the sound occurred in the first excerpt.</p>',
          table(table_number,'Qwen answers that identified the marked speaker’s topic. The first four rows earned full credit for both placements with topic notes.',
                ['Recording and subject',*SOUND_ARMS.values()],rows),
          '<p>Both chime questions were held out. The detector missed all four chimes, so the three note conditions reused the reactive answers on those recordings. The six muffling questions provide the comparisons with actual notes.</p>',
          '<h3>Recordings, supplied notes and model answers</h3><p>Open a question to hear both versions. The edit and transcript use the player clock. Times in a saved note start at the beginning of the named excerpt. A note can contain a speaker’s name, a greeting or a topic heard later in that same audio segment.</p>']
    for case in cases:
        body.extend(['<details class="sample" id="sound-'+e(case['id'])+'"><summary>'+e(case['corpus']+' · '+case['meeting']+' · '+case['title'])+'</summary>',
                     '<p id="audio-'+e(case['id'])+'"><b>Spoken request.</b> '+e(case['question'])+'</p><p>'+e(case['review'])+'</p>'])
        body.extend(placement_recording(case,v) for v in case['versions'])
        body.append('</details>')
    body.extend(['<h3>Two scoring corrections</h3><p>On ConEC 4330115, the timing-only answer said the question was unclear when Paul asked about Amazon sellers. Removing its full credit moves timing alone from two successful pairs to one. On ConEC 4346818, the ASR-quote answer correctly identified Andy’s question about April orders and power-tool customers. Restoring its credit changes that recording’s score. The other placement still fails, leaving the quote condition at three successful pairs. The main tables include both corrections.</p>',
                 '<p>The benchmark topic condition supplied both a speaker description and a nearby topic.</p></section>'])
    return ''.join(body)


FIELD_NAMES = {'reactive':'Audio alone','time':'Sound times','turn':'Times + speaker or turn','subject':'Times + topic','both':'Times + both fields'}

def sound_fields(d,numbers):
    stats=d['summary']
    n=next(numbers)
    body=['<section id="sound-note-fields"><h2>What did the speaker and topic fields contribute?</h2>',
          '<p>Six questions refer to a speaker whose voice briefly sounds muffled. Each question has two edited recordings. To answer both correctly, Qwen3-Omni-30B-A3B-Thinking must change its answer when the muffling moves to the other speaker. Four questions come from the development set and two were held out.</p>',
          '<p>We replayed the same audio excerpts and spoken request. In each note condition the thinker saw the same automatically detected sound, excerpt number and times. We kept either the original speaker-or-turn field, the original topic field, both fields or neither. The note writer heard the audio segment before the question. We kept its errors, including an empty description for one workshop recording.</p>',
          '<p>'+e(d['findings']['accuracy'])+' '+e(d['findings']['held_out'])+'</p>',
          f'<p>Table {n} counts individual recordings and questions answered correctly in both placements. Codex reviewed answers against the marked speaker’s actual remarks using the same subject-level criterion as the benchmark. The two repeats use different decoding seeds on the same six questions.</p>']
    rows=[]
    for arm in d['arms']:
        row=[FIELD_NAMES[arm]]
        for seed in d['seeds']:
            a=stats[str(seed)][arm]
            row.extend([str(a['individual'])+'/12',str(a['pairs'])+'/6'])
        rows.append(row)
    body.append(table(n,'Accuracy across three runs on the same audio. A pair earns credit only when both recordings receive a supported answer.',
        ['Input to thinker','Original · recordings','Original · pairs','Repeat 1 · recordings','Repeat 1 · pairs','Repeat 2 · recordings','Repeat 2 · pairs'],rows))
    n=next(numbers)
    body.extend([f'<p>Table {n} gives the mean number of thinking tokens generated after the spoken request, across the same 12 recordings per run. '+e(d['findings']['tokens'])+' Seconds include audio processing and decoding through the first answer text on one A100 per run, with the model loaded and the request caches cleared. The field comparison reuses the original writer output. Removing a field at answer time saves none of the earlier work of generating that note.</p>',
        table(n,'Mean thinking tokens and time to first answer text after the request. The original run and repeats use decoding seeds 23, 37 and 71.',
              ['Input to thinker','Original · tokens','Repeat 1 · tokens','Repeat 2 · tokens','Original · seconds','Repeat 1 · seconds','Repeat 2 · seconds'],[[FIELD_NAMES[arm],*[f"{stats[str(s)][arm]['thinking']:.1f}" for s in d['seeds']],*[f"{stats[str(s)][arm]['first_text_seconds']:.2f}" for s in d['seeds']]] for arm in d['arms']]),
        '<h3>What the fields actually said</h3><ul>'+''.join('<li>'+e(x)+'</li>' for x in d['findings']['examples'])+'</ul>',
        '<p>Open a question for its original notes, reference answers and model outputs. Each recording includes the two repeats. <a href="../research/reviewed-benchmark/note-fields.json">Download all scores, outputs and token counts</a>.</p>'])
    for c in d['cases']:
        body.append('<details class="sample"><summary>'+e(c['corpus']+' · '+c['title'])+'</summary><p>'+e(c['question'])+'</p>')
        body.append('<p><a href="#audio-'+e(c['id'])+'">Hear both recordings and read the speaker transcript</a></p>')
        for v in c['versions']:
            body.append('<section><h4>Muffling in excerpt '+str(v['version'])+'</h4><p><b>Reference answer.</b> '+e(v['reference'])+'</p><ul>')
            for note in v['notes']:
                who=note.get('speaker_or_turn','Field absent')
                topic=note.get('nearby_topic','Field absent')
                body.append('<li>'+e(f"{note['chunk']}, {note['start']:.2f}–{note['end']:.2f} s.")+' <b>Speaker or turn.</b> '+e(who)+' <b>Topic.</b> '+e(topic)+'</li>')
            body.append('</ul>')
            for seed,title in zip(d['seeds'],['Original run','Repeat 1','Repeat 2']):
                body.append('<details><summary>'+title+' · answers for all five inputs</summary><dl>')
                for arm in d['arms']:
                    r=v['answers'][str(seed)][arm]
                    body.append('<dt><b>'+e(FIELD_NAMES[arm])+'</b> · '+e(LABEL[r['label']])+' · '+str(r['thinking'])+' thinking tokens</dt><dd>'+e(r['answer'])+('<p><small>Score review. '+e(r['review'])+'</small></p>' if r.get('review') else '')+'</dd>')
                body.append('</dl></details>')
            body.append('</section>')
        body.append('</details>')
    body.append('<p><b>Next test.</b> '+e(d['findings']['next'])+'</p></section>')
    return ''.join(body)


def main():
    d=json.loads(DATA.read_text());complete=d['stage']=='complete';nums=itertools.count(1)
    fields_path=DATA.with_name('note-fields.json')
    fields=json.loads(fields_path.read_text()) if fields_path.exists() else None
    fresh_path=ROOT/'research/fresh-sound-pairs/findings.json'
    fresh=json.loads(fresh_path.read_text()) if fresh_path.exists() else None
    body='<ul><li>The six conditions use the same 155 recordings of 147 questions. <a href="#full-set">Full set</a></li><li>The balanced comparison gives AMI and ConEC 44 questions each and reuses the same model answers. <a href="#balanced-set">Balanced set</a></li>'
    if d.get('sound_pairs'):
        body+='<li>Topic notes got both sound placements right on four questions. An ASR quote also succeeded on three of those four. <a href="#sound-placement-review">Review the notes and recordings</a></li>'
    elif complete:body+='<li>Paired results show how saved notes changed accuracy and post-request thinking. <a href="#balanced-set">Paired comparisons</a></li>'
    else:body+='<li>Inference is underway. The examples include source-checked model responses. Aggregate scores will follow the scoring check. <a href="#balanced-examples">Hear a sound move between speakers</a></li>'
    if fields:
        body+='<li>'+e(fields['findings']['lead'])+' <a href="#sound-note-fields">Compare the two note fields</a></li>'
    if fresh:
        body+='<li>'+e(fresh['benchmark_lead'])+' <a href="fresh-sound-pairs.html">Results on new conversations</a></li>'
    body+='</ul><nav class="review-tabs secondary-tabs" aria-label="Benchmark views"><a href="#full-set">Full set · 147</a><a href="#balanced-set">Balanced set · 88</a>'+('<a href="#sound-placement-review">Sound-placement review</a>' if d.get('sound_pairs') else '')+('<a href="#sound-note-fields">Speaker and topic fields</a>' if fields else '')+('<a href="fresh-sound-pairs.html">New conversations</a>' if fresh else '')+'<a href="quote-challenge.html">Overlap and technical terms</a><a href="speaker-roles.html">Speaker roles and task updates</a><a href="addressee-evidence.html">Who was the question for?</a><a href="linked-turns.html">Replaying a named exchange</a><a href="on-demand-replay.html">On-demand audio replay</a><a href="post-question-replay.html">Replay after the question</a><a href="exchange-coverage.html">Whole-exchange replay</a><a href="#methods">Systems and scoring</a></nav>'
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
    if d.get('sound_pairs'):
        body+=sound_placement_review(d['sound_pairs'],nums)
    if fields:
        body+=sound_fields(fields,nums)
        if fresh:body=body.replace('<p><b>Next test.</b> '+e(fields['findings']['next'])+'</p>', '<p><a href="fresh-sound-pairs.html">Results of the follow-up on six new conversations</a></p>')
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
