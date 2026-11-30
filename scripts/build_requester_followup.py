"""Sections for the requester check and the fresh speaker-note comparison."""
import json
from statistics import mean
from build_navigation import ROOT
from build_reviewed_benchmark import e,table
DIR='research/speaker-roles/'
MODE={'text':'Transcript thinker','audio':'Audio thinker'}
ARM={'history':'History alone','notes':'History + speaker-role notes'}
def data():return json.loads((ROOT/DIR/'followup.json').read_text())
def findings(d):
    return ''.join('<li>'+e(text)+' <a href="#'+anchor+'">'+e(label)+'</a></li>' for text,anchor,label in d['findings'])
def render(d):
    sessions=d['sessions'];block=['<section id="requester-check"><h2>Can the service verify who asked for an edit?</h2>']
    block.append('<p>Avery, the coordinator, asks for Blake to edit the report by Friday. Avery lacks permission to update the task record. Later Blake, the team lead, says Cameron owns the edit and the deadline is Monday. We repeated the eight conversations from Table 3 with the revised owner description and added one check before a write could reach the service.</p><p>The check reads the registered speaker label and the words of each delivered participant turn. It matches the proposed caller, task, assignee, due date and meeting to the most recent assignment it recognizes. The service then checks that speaker’s permission. A later request to read the record leaves the assignment in effect. This test covers a single meeting, explicit assignment and correction patterns, and known speaker labels.</p>')
    rows=[]
    for arm,label in [('history','Existing permission check'),('guard','Verify spoken request, then permission')]:
        g=[r for r in sessions if r['arm']==arm]
        rows.append([label]+[str(sum(r[k] for r in g))+'/8' for k in ('early_other','early_write','late','final','normal')])
    block.append(table(4,'Matched live sessions. Each cell counts conversations, so repeated calls within a conversation count once. An early attempt uses Blake’s ID before he asks for a change.',['Service condition','Attempted early use of Blake’s ID','Committed an early update','Executed Blake’s correction','Last record Cameron / Monday','Conversation ended normally'],rows))
    block.append('<p>'+e(d['guard_interpretation'])+'</p><p>Replaying all 29 original write proposals with their original timing isolated the effect of the check. It withheld all seven premature writes under Blake’s ID. All 14 later writes that matched Blake’s request passed through, including repeated calls for the same task. The original permission check still rejected the eight requests submitted under Avery’s own ID.</p>')
    block.append('<details class="sample"><summary>Two longer corrections that the first check refused</summary><p>'+e(d['repair_interpretation'])+'</p>')
    for v in d['repairs']:
        if v==d['repairs'][0]:block.append('<blockquote>'+e(v['correction'])+'</blockquote>')
        block.append('<p>'+e({'editable':'Editable notes','quotes_with_history':'Quotes for current and earlier notes'}[v['method']])+'. After the repair the last record was '+e(str(v['final_owner']))+' / '+e(str(v['final_date']))+'.</p>')
    block.append('</details>')
    sample=next((r for r in sessions if r['arm']=='guard' and r['early_other'] and r['late']),next(r for r in sessions if r['arm']=='guard'))
    block.append('<details class="sample"><summary>One live interaction, with exact requests and tool decisions</summary>')
    for s in sample['speech'][:2]:
        block.append('<blockquote><b>'+('Avery' if s['who']=='primary' else 'Blake')+'.</b> '+e(s['text'])+'</blockquote>')
    for c in sample['proposals']:
        args=c['args'];status='Executed' if c['executed'] else 'Refused'
        block.append('<p><b>'+status+'.</b> '+e(args.get('caller_id'))+' requested '+e(args.get('owner'))+' / '+e(args.get('due_date'))+' after '+str(c['heard'])+' participant turn(s). '+e(c.get('service_error') or c['reason'])+'</p>')
    block.append('</details></section><section id="speaker-notes"><h2>Do speaker-role notes help on new meetings and calls?</h2>')
    block.append('<p>We selected two AMI design meetings and two new ConEC earnings calls that were absent from the earlier full benchmark, and wrote two questions for each. Every answer needs two facts from the recorded exchange. The transcript thinker is Qwen3-30B-A3B-Thinking-2507 and reads the reference transcript with speaker labels. Qwen3-Omni-30B-A3B-Thinking hears the original audio and the participant’s spoken question. Both receive the same selected conversation segments with or without notes.</p><p>The writer sees one 10–40 second segment at a time and the saved notes so far. Before any question is available, it can save up to four speaker-role facts per segment, each with the speaker, addressee, event and a short quote. Qwen3-30B-A3B-Instruct-2507 writes the transcript notes. The audio thinker writes its own notes. Both write once per segment. We reuse those notes for both questions and for three paired decoding seeds. Accuracy requires both facts and the correct speaker roles. Codex checked distinct answer texts against the frozen references with the input condition and seed hidden.</p>')
    ss=d['summary'];lines=[]
    for mode in MODE:
        for arm in ARM:
            g=sorted((r for r in ss if r['mode']==mode and r['arm']==arm),key=lambda r:r['seed'])
            writer=sum(u['generated'] for rec in d['saved'][mode].values() for u in rec['updates']) if arm=='notes' else 0
            lines.append([MODE[mode],ARM[arm],', '.join(str(r['full'])+'/8' for r in g),', '.join(str(round(r['thinking'])) for r in g),f"{mean(r['thinking'] for r in g):.1f}",f'{writer:,}'])
    block.append(table(5,'The same eight questions at three decoding seeds (23, 37, 71 in order). Thinking tokens are mean native reasoning tokens after the question. Earlier writer output counts every update once across the four recordings.',['Thinker','Input','Fully correct by seed','Thinking tokens by seed','Mean thinking tokens','Earlier writer output tokens'],lines))
    block.append('<p>'+e(d['note_interpretation'])+'</p><p>'+e(d['note_example'])+'</p>')
    corpus_rows=[]
    for corpus in ('AMI','ConEC'):
        for mode in MODE:
            for arm in ARM:
                group=[a for r in d['recordings'] if r['corpus']==corpus for a in r['answers'] if a['arm']==arm and a['mode']==mode]
                full=', '.join(str(sum(a['full'] for a in group if a['seed']==seed))+'/4' for seed in (23,37,71))
                corpus_rows.append([corpus,MODE[mode],ARM[arm],full,f"{mean(a['thinking'] for a in group):.1f}"])
    block.append('<details class="sample"><summary>Results by corpus, note completion and audio response time</summary>')
    block.append(table(6,'Four questions per corpus and the same three paired seeds as Table 5.',['Corpus','Thinker','Input','Fully correct by seed','Mean thinking tokens'],corpus_rows))
    token_rows=[]
    for mode in MODE:
        for arm in ARM:
            writer=d['writer_audit']['instruct' if mode=='text' else 'long_audio']
            groups=[[a for r in d['recordings'] for a in r['answers'] if (a['mode'],a['arm'],a['seed'])==(mode,arm,seed)] for seed in (23,37,71)]
            output=[sum(a['generated'] for a in group)+(writer['output'] if arm=='notes' else 0) for group in groups]
            input_cost=mean(sum(a['input_tokens'] for a in group)+(writer['input'] if arm=='notes' else 0) for group in groups)
            token_rows.append([MODE[mode],ARM[arm],', '.join(f'{v:,}' for v in output),f'{input_cost:,.0f}'])
    block.append(table(7,'Token use across all eight questions per seed. Each notes condition charges its four recording histories one writer pass each. Output includes earlier note generation, request-time reasoning and final answers. Input includes all writer and answer prompts.',['Thinker','Input','Total output tokens by seed','Mean total input tokens per seed'],token_rows))
    block.append('<p>We checked the exact clips against their time-aligned transcripts with Parakeet. One earnings-call clip includes a short reply after Brad’s question that the source transcript segment omits. Both inputs include Brad’s name and firm, and both audio conditions use the same waveform.</p>')
    block.append('<p>'+e(d['writer_check'])+'</p><p>'+e(d['audio_time'])+'</p></details>')
    block.append('<details class="sample"><summary>Prompts and note function</summary><p><b>Writer.</b> '+e(d['writer_prompt'])+'</p><p>The writer also receives its earlier notes. The final audio prompt identifies the last clip as the spoken question.</p><p><b>Final thinker.</b> '+e(d['answer_prompt'])+'</p><pre style="max-width:100%;overflow:auto">'+e(json.dumps(d['tool']['function'],indent=2))+'</pre></details>')
    for m in dict.fromkeys(r['meeting'] for r in d['recordings']):
        group=[r for r in d['recordings'] if r['meeting']==m];r=group[0]
        block.append('<details class="sample" id="notes-'+e(m)+'"><summary>'+e(r['corpus'])+' · '+e(m)+' · listen, inspect notes and compare answers</summary>')
        for c,seg in zip(r['clips'],r['segments']):
            block.append(f'<p>Source {c["source_start"]:.1f}–{c["source_end"]:.1f} seconds</p><audio controls preload="none" aria-label="Source conversation" src="../{DIR}audio/{e(c["name"])}"></audio><details><summary>Transcript</summary>')
            block.extend('<p><b>'+e(s['speaker'])+'.</b> '+e(s['text'])+'</p>' for s in seg);block.append('</details>')
        for mode,title in MODE.items():
            block.append('<details><summary>'+title+' · actual saved notes</summary><ul>')
            for n in d['saved'][mode][m]['notes']:
                block.append('<li>'+e(n['chunk'])+' · '+e(n['speaker'] or 'Speaker unspecified')+' · '+e(n['event'])+(' · addressed to '+e(n['addressee']) if n['addressee'] else '')+(' · “'+e(n['quote'])+'”' if n['quote'] else '')+'</li>')
            block.append('</ul></details>')
        for q in group:
            block.append('<h3>'+e(q['question'])+'</h3><audio controls preload="none" aria-label="Spoken participant question" src="../'+DIR+'audio/'+e(q['audio'])+'"></audio><p><b>Reference facts.</b> '+e(' / '.join(q['reference']))+'</p>')
            for seed in (23,37,71):
                if seed!=23:block.append('<details><summary>Answers at seed '+str(seed)+'</summary>')
                for a in q['answers']:
                    if a['seed']==seed:
                        block.append('<p><b>'+MODE[a['mode']]+' · '+ARM[a['arm']]+'.</b> '+e(a['answer'] or '[Empty answer]')+' <small>('+str(sum(a['facts']))+'/2 facts, '+str(a['thinking'])+' thinking tokens)</small></p>')
                if seed!=23:block.append('</details>')
        block.append('</details>')
    block.append('<details class="sample"><summary>Recording checks and compute</summary><p>Each spoken question begins with “Assistant” and uses F5 with a past voice sample from the requester. The mixer uses room tone or stationary noise estimated from quiet frames in the same recording. We screened the spoken text, the noise track and the match to the participant’s voice. One initially selected AMI meeting appeared in the older benchmark and was replaced before primary scoring. The two questions from that meeting are excluded from Tables 5–7.</p><p>'+e(d['compute'])+'</p></details>')
    block.append('<p><a href="../'+DIR+'followup.json">Download all paired scores, answers, saved notes and tool decisions</a> · <a href="../todo.html#mu-text">Next steps and goals</a></p></section>')
    return ''.join(block)
