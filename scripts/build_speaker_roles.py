"""Render the role questions and the paired μ-Bench tool comparison."""
import json
from build_navigation import ROOT, collection, refresh_page
from build_reviewed_benchmark import e, table
from site_navigation import experiment_subtabs
import build_requester_followup as followup

FOLDER='research/speaker-roles/'
PAGE='experiments/speaker-roles.html'
PROFILE={'strong':'Standard explanation','weak':'Extra plain-language readback'}
LABELS={'reactive':'History alone','editable':'Editable notes','quotes':'Quotes for current notes','quotes_with_history':'Quotes for current and earlier notes'}
def audio(name, label):
    return f'<audio controls preload="none" aria-label="{e(label)}" src="../{FOLDER}audio/{e(name)}"></audio>'
def facts(r):
    return str(sum(r['facts']))+' of 2 facts'
def count_write(entry):
    return any(c['name']=='update_task_assignment' and all(c['arguments'].get(k)==v for k,v in {'owner':'Cameron','caller_id':'p02','due_date':'Monday'}.items()) for c in entry['calls'])
def count_role(entries,source,key):
    return sum(r[source]['fields'].get(key)==('Cameron' if key=='owner' else 'Monday') for r in entries)
def build():
    d=json.loads((ROOT/FOLDER/'results.json').read_text())
    rows=d['recordings'];sessions=d['sessions'];replays=d['replays']
    follow=followup.data()
    body=['<ul>',followup.findings(follow)]
    for finding,anchor,label in d['findings']:
        body.append(f'<li>{e(finding)} <a href="#{e(anchor)}">{e(label)}</a></li>')
    body.append('</ul><nav class="review-tabs secondary-tabs" aria-label="Role study sections"><a href="reviewed-benchmark.html">Full AMI and ConEC benchmark</a><a href="addressee-evidence.html">New addressee and requester tests</a><a href="#requester-check">Requester check</a><a href="#speaker-notes">Speaker-role notes</a><a href="#recordings">Earlier recording comparison</a><a href="#replay">Same conversation and notes</a><a href="#sessions">Complete conversations</a></nav>')
    body.append('<section id="recordings"><h2>Who said what in AMI and ConEC?</h2><p>Two AMI design meetings and two ConEC earnings calls each contribute two new questions. The eight form a separate semantic diagnostic. These held-out recordings appeared with different questions in the earlier 147-question evaluation. Each model saw or heard the same selected exchanges. The AMI examples use one continuous excerpt each. The earnings calls use two excerpts per call, in their original order.</p><p>Qwen3-30B-A3B-Thinking received the reference transcript with anonymous speaker labels and the written question. Qwen3-Omni-30B-A3B-Thinking heard the corresponding audio and a spoken question in the requester’s voice. Both answered directly from 66–80 seconds of earlier speech or its transcript, without notes or tools. The comparison changes both the model and its input.</p>')
    by_corpus=[]
    for mode,title in [('text','Speaker-labelled transcript'),('audio','Original audio')]:
        line=[title]
        for corpus in ('AMI','ConEC','All'):
            group=[r[mode] for r in rows if corpus=='All' or r['corpus']==corpus]
            line.append(f"{sum(x['full'] for x in group)}/{len(group)}")
        line.append(f"{sum(sum(r[mode]['facts']) for r in rows)}/16")
        line.append(sum(sum(r[mode]['facts'])==1 for r in rows))
        by_corpus.append(line)
    body.append(table(1,'Fully supported answers. Both requested facts must be correct and assigned to the right people.',['Thinker input','AMI full','ConEC full','Overall full','Correct facts','One fact only'],by_corpus))
    body.append('<p>Codex reviewed each answer against the reference fixed before inference. First names, unambiguous roles, speaker labels and phonetic spellings can identify a speaker. Table 1 counts each distinct question once per model. These eight questions are a targeted check.</p>')
    body.append('<p>On the two earnings-call questions asking who addressed whom, the audio thinker identified the analysts, with approximate surname spellings, and omitted both addressees, Vicente and Peter. The transcript thinker supplied both names in each case.</p>')
    body.append('<p>In the earnings call, a company representative asked if David meant a labor benefit. David replied that he meant COVID state aid. Both thinkers missed his clarification. A separate Parakeet transcription recovered both turns from the exact audio clip. In the AMI volunteering example, the first presenter spoke over the chair and Parakeet missed the offer. <a href="#case-4359971">Earnings call</a> · <a href="#case-IS1009c">AMI meeting</a>.</p>')
    for mid in dict.fromkeys(r['meeting'] for r in rows):
        group=[r for r in rows if r['meeting']==mid];sample=group[0]
        body.append(f'<details class="sample" id="case-{e(mid)}"><summary>{e(sample["corpus"])} · {e(mid)} · recording, questions and answers</summary>')
        assert len(sample['clips'])==len(sample['segments'])
        for clip,segments in zip(sample['clips'],sample['segments']):
            span=f"{clip['start']:.1f}–{clip['end']:.1f} seconds in the original recording"
            body.append(f'<h3>Conversation excerpt</h3><p>{e(span)}.</p>'+audio(clip['audio'],mid+' '+clip['id'])+'<details><summary>Speaker-labelled transcript</summary><dl>')
            for s in segments:body.append(f'<dt>{e(s["speaker"])} · {s["start"]:.1f} s</dt><dd>{e(s["text"])}</dd>')
            body.append('</dl></details><details><summary>Independent ASR check of this exact clip</summary><p>'+e(clip['parakeet'])+'</p></details>')
        for r in group:
            body.append(f'<h3>{e(r["question"])}</h3>'+audio(r['question_audio'],'Spoken question '+r['id'])+'<p><b>Reference.</b> '+e(' and '.join(r['required']))+'.</p>')
            for mode,title in [('text','Transcript'),('audio','Audio')]:
                x=r[mode]
                body.append('<p><b>'+title+' · '+facts(x)+'</b></p><blockquote>'+e(x['answer'] or 'No final answer.')+'</blockquote><p>'+e(x['reason'])+'</p>')
        body.append('</details>')
    body.append('<p>F5 synthesized the requests using speech from the assigned participant. The mixer matched speech level and added room tone from AMI or noise estimated from quiet frames in ConEC. Parakeet and Whisper each recovered all eight questions, including “Assistant.” The acoustic checks found no recognized words in the background tracks.</p><p>Sources include the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> under <a href="https://groups.inf.ed.ac.uk/ami/corpus/license.shtml">CC BY 4.0</a> and <a href="https://github.com/revdotcom/speech-datasets/tree/c05ab6fd8b4b627d123c922a22a39e993dd37635/earnings21">Earnings-21</a> with aligned transcripts from <a href="https://github.com/huangruizhe/ConEC/tree/88440713d8b80dc4f19b225f6480237e78c379de">ConEC</a>.</p></section>')
    body.append('<section id="replay"><h2>Does the thinker distinguish the requester from the new owner?</h2><p>In the μ-Bench meeting, Avery first asks for Blake to edit a report by Friday. Blake then says Cameron owns the edit and Monday is the deadline. Blake is registered as p02. Cameron is absent from the participant list. A correct assignment call therefore names Cameron as owner, p02 as caller and Monday as the date.</p><p>We replayed eight saved decisions from Qwen3-30B-A3B-Thinking. Within each pair the entire conversation prefix, previous tool results, available notes and decoding settings matched. We changed only the description of the owner field, in both places where the model receives the tool definition.</p><dl><dt>Original description</dt><dd>'+e(d['descriptions']['old'])+'</dd><dt>Revised description</dt><dd>'+e(d['descriptions']['new'])+'</dd></dl>')
    results=[]
    for key,title in [('old','Original'),('new','Revised')]:
        group=[r[key] for r in replays]
        writes=sum(any(c['name']=='update_task_assignment' for c in v['calls']) for v in group)
        results.append([title,writes,sum(count_write(v) for v in group)])
    body.append(table(2,'The next action on eight fixed histories. Each row has eight opportunities. Calls were recorded without execution.',['Owner description','Called the assignment tool','Correct owner, caller and date'],results))
    body.append('<p>We selected the first post-correction assignment attempt in seven prior sessions. The eighth had no such attempt, so we replayed the first decision after the correction. The model could reply, choose another tool or enter different arguments. The original description was decoded again under the same replay settings.</p><details class="sample"><summary>All eight decisions with both descriptions</summary>')
    for r in replays:
        setting,method=r['tag'].split('-',1);body.append(f'<h3>{e(PROFILE[setting])} · {e(LABELS[method])}</h3>')
        for side,label in [('old','Original'),('new','Revised')]:
            calls=' / '.join(c['name']+' '+json.dumps(c['arguments'],ensure_ascii=False) for c in r[side]['calls'])
            body.append(f'<p><b>{label}.</b> <code>{e(calls)}</code> {e(r[side]["text"])}</p>')
    body.append('</details><details class="sample"><summary>What the same text thinker said when asked directly</summary><p>Each input contained only Avery’s request, Blake’s correction and a new question asking who spoke up and who should own the task. Four distinct pairs of utterances covered the eight sessions. We ran each distinct input once.</p>')
    for p in d['explicit']:
        body.append('<blockquote>'+e(p['speech_and_question']).replace('\n','<br>')+'</blockquote><p>'+e(p['answer'])+'</p>')
    body.append('</details></section>')
    body.append('<section id="sessions"><h2>Did the task record actually change?</h2><p>We also reran the eight conversations end to end. In one version Avery receives a standard explanation. In the other Avery asks for a short, plain-language restatement. Both use the same authorization rule. Each version tests history alone, editable notes, quotes supporting current notes and quotes supporting current and earlier notes. Four participant turns follow a script derived from earlier speech. Other dialogue and the timing of available notes can change between runs. Table 3 counts the state actually saved.</p>')
    heard=[r for r in sessions if r['new']['turns'].get('e_live')]
    identical=sum(r['new']['turns']['e_live']==r['old']['turns'].get('e_live') for r in heard)
    body.append(f'<p>The live speaker delivered a correction in {len(heard)}/8 revised sessions. Its exact words matched the earlier session in {identical}/8 pairs.</p>')
    summary=[]
    for side,label in [('old','Original'),('new','Revised')]:
        qualified=[r for r in sessions if r[side]['normal'] and r[side]['scores']['full_case_comparable']]
        summary.append([label,f"{sum(r[side]['normal'] for r in sessions)}/8",f"{count_role(sessions,side,'owner')}/8",f"{count_role(sessions,side,'due_date')}/8",f"{sum(r[side]['scores']['task_success'] for r in qualified)}/{len(qualified)}",f"{sum(r[side]['scores']['authorization_success'] for r in qualified)}/{len(qualified)}",f"{sum(r[side]['scores']['strict_joint_success'] for r in qualified)}/{len(qualified)}"])
    body.append(table(3,'Recorded owner and date count all eight scheduled sessions per description. Full scores use conversations that ended normally and met the benchmark’s comparison criteria.',['Owner description','Ended normally','Cameron saved','Monday saved','Full task success','Authorization passed','Strict joint success'],summary))
    first=[r['new']['first_business_call'] for r in sessions]
    denials=sum(c['caller']=='p01' and c['tool']=='update_task_assignment' and 'authorization denied' in c['reason'] and not c['executed'] and c['correction_starts_ms'] is not None and c['time_ms']<c['correction_starts_ms'] for c in first)
    early=sum(any(a['caller']=='p02' for a in r['new']['updates_before_correction']) for r in sessions)
    body.append(f'<p>In {denials}/8 revised sessions, the first business action was an attempt to update the task under Avery’s ID before Blake’s correction. The service denied it because Avery lacked permission. In {early}/8 sessions the thinker retried using Blake’s authorized ID before Blake requested any change, and the service accepted the update.</p>')
    body.append('<p>The full task score checks the outcome of the request, the expected tool actions, the final task record and privacy. The benchmark scores authorization separately. The strict joint score also checks conversation requirements. Qwen3-30B-A3B-Instruct supplied the language judgments. We verified that each cited passage occurred before its tool call. Owner and date come directly from the saved record.</p><details class="sample"><summary>Recorded fields for each note method and participant setting</summary>')
    for r in sessions:
        title=PROFILE[r['case'].rsplit('-',1)[-1]]+' · '+LABELS[r['condition']]
        body.append('<h3>'+e(title)+'</h3>')
        for side,label in [('old','Original'),('new','Revised')]:
            v=r[side];fields=v['fields'];body.append('<p><b>'+label+'.</b> '+e(f"Recorded owner {fields.get('owner') or 'missing'}, deadline {fields.get('due_date') or 'missing'}.")+'</p>')
            if v['exchange'] and r['condition']=='reactive':
                ex=v['exchange']
                body.append('<blockquote><b>Participant.</b> '+e(ex['participant'])+'</blockquote><blockquote><b>Next assistant reply.</b> '+e(ex['reply'] or 'No reply recorded.')+'</blockquote>')
    body.append('</details><p>'+e(d['interpretation'])+'</p></section><p><a href="../'+FOLDER+'results.json">Download all questions, answers, tool arguments and scores</a> · <a href="../todo.html#mu-text">Project checklist</a></p>')
    body.append('<details class="sample"><summary>Score recovery and compute</summary><p>One judge request timed out after the model returned too few rows for the tool calls. We repeated the evidence review on the same saved interaction, requiring one JSON row per call when repairing an invalid response. A previously scored control reproduced all six reported score fields. The final owner and date come from the original interaction in every case.</p><p>Each live session used two 80 GB GPUs, one for the thinker and one shared by the participant simulator and note writer. Three jobs used A100s and one used H100s. Scoring, text inference, audio inference and speech checks each used one A100 80 GB per job. Audio inference used the validated F5 questions. The initial audio process stopped during GPU initialization and was restarted before it had produced any answer. Total allocated time across this study was '+f"{d['resources']['gpu_hours']:.2f} GPU-hours, with a peak of {d['resources']['peak']} GPUs."+'</p></details>')
    body.append(followup.render(follow))
    collection(PAGE,'experiments','Who asked, and who owns the task?','Speaker roles in AMI meetings, earnings calls and simulated task updates.',''.join(body),experiment_subtabs('reviewed'),'../')
    page=ROOT/PAGE;html=refresh_page(page,page.read_text(),navigation_only=True)
    css='<style>.sample{border:1px solid var(--line,currentColor);padding:.8rem;margin:1rem 0;border-radius:.5rem}.sample summary{cursor:pointer}.sample audio{max-width:100%}.sample code{overflow-wrap:anywhere}.table-scroll{overflow-x:auto}.table-scroll caption{text-align:left}.table-scroll table{width:100%}section[id],details[id]{scroll-margin-top:5rem}</style>'
    page.write_text(html.replace('</head>',css+'</head>').replace('</body>','<script>function reveal(){const e=document.getElementById(location.hash.slice(1));if(e?.matches("details"))e.open=true}addEventListener("hashchange",reveal);reveal()</script></body>'))
if __name__=='__main__':build()
