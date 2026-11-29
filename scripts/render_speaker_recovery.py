"""Render the speaker recovery follow-up within the existing conversations report."""
from itertools import groupby
import json
from build_navigation import ROOT
from build_reviewed_benchmark import e, table

NAMES={'times':'Sound times','original':'Times + original quote','recovered':'Times + Qwen quote after speaker recovery','direct':'Times + nearest long quote after speaker recovery'}
SEEDS=('23','37','71')
def section(numbers):
    folder=ROOT/'research/speaker-recovery'
    data=json.loads((folder/'results.json').read_text());story=json.loads((folder/'findings.json').read_text())
    sections=['<section id="speaker-recovery"><h2>Can surrounding speech recover a missing quote?</h2><ul>']
    sections.extend('<li>'+e(s)+'</li>' for s in story['lead'])
    sections.append('</ul><p>We first checked the speaker assignments on the six earlier conversations. We then froze the rule and tested it on two more AMI meetings and two more ConEC earnings calls. Each question has two recordings with different speakers muffled. Each recording ends with the same participant asking the question, synthesized with the established F5 voice and background-noise recipe.</p>')
    sections.append('<details><summary>How a missing speaker label is recovered</summary><p>Sortformer first tries to label the speech inside the detected sound. If that fails for an interval of up to 4.25 seconds, we check 1.5 seconds on either side. Both sides must contain at least 0.75 seconds from the same local speaker, with speech within 0.65 seconds of each edge. Other speakers may occupy at most 0.16 seconds on either side. The check runs after the excerpt ends and before the spoken question.</p><p>With a speaker assigned, Qwen selects at most 12 consecutive words from Parakeet’s transcript. The final thinker receives the quote and timestamps. Speaker numbers stay internal to quote selection. The same audio, detector, prompts and Qwen3-Omni-30B-A3B-Thinking checkpoint are used across conditions. Each decoding run uses the same seed across conditions. Identical inputs share one model output and its measured time.</p><p>We added one diagnostic after the note writer exhausted its budget. When surrounding speech supplies a new speaker label, this version skips the writer and takes the longest eligible span, up to 12 words. Among spans of equal length it chooses the one whose midpoint is nearest the sound. All other notes are identical to the original method. We fixed this rule before generating answers.</p></details>')
    n=next(numbers)
    sections.append(f'<p>Table {n} counts the intervals where we could identify a speaker and save their words. The source check compared the speech on each side and the words in each added quote with the corpus speaker annotations.</p>')
    sections.append(table(n,'Coverage at edited intervals. Each recording contains one edited interval.', ['Recordings','Edited intervals','Speaker labels before / after','Qwen quotes before / after','Quotes with direct selection'],
        [[name,x['recordings'],f"{x['old_labels']} / {x['new_labels']}",f"{x['old_quotes']} / {x['new_quotes']}",x['old_quotes']+sum(bool(i['quote']) for i in data['direct_review'][k])] for k,name in [('development','Earlier conversations'),('test','New conversations')] for x in [data['coverage'][k]]]))
    sections.append('<p>'+e(story['development'])+'</p><p>'+e(story['controls'])+'</p>')
    n=next(numbers)
    sections.append(f'<section id="recovery-scores"><h3>Accuracy and time to first answer</h3><p>Table {n} shows the four new questions. A correct pair requires a fully supported answer for both sound placements. Codex scored each distinct answer against the source with the condition and run hidden. For the animal question the answer must name the animal and give the speaker’s reason.</p>')
    heads=['Notes supplied to the thinker','Run','Correct recordings / 8','Correct pairs / 4','Mean thinking tokens','Mean seconds to first answer']
    rows=[]
    for i,s in enumerate(SEEDS,1):
        for arm,name in NAMES.items():
            t=data['stats'][s][arm];rows.append([name,i,t['recordings'],t['pairs'],f"{t['thinking']:.1f}",f"{t['first']:.2f}"])
    sections.append(table(n,'Four questions per run. Thinking and latency are per recording after the request. Timing includes audio preprocessing.',heads,rows))
    sections.append('<p>'+e(story['comparison'])+'</p><p>'+e(story['cost'])+'</p></section>')
    sections.append('<section id="recovery-examples"><h3>Hear the recordings and compare the answers</h3><p>'+e(story['example'])+' <a href="../research/speaker-recovery/results.json">Download the checked results</a>.</p>')
    for m,group in groupby(data['cases'],key=lambda r:r['id']):
        records=list(group);r=records[0]
        sections.append('<details class="sample" id="recovery-'+e(m)+'"><summary>'+e(r['corpus']+' · '+m+' · '+story['titles'][m])+'</summary><p><b>Spoken question.</b> '+e(r['question'])+'</p>')
        for v in records:
            j=v['version'];sections.append('<section><h4>Muffling in excerpt '+str(j)+'</h4><audio aria-label="'+e(m+' sound in excerpt '+str(j))+'" controls preload="none" src="../'+e(v['audio'])+'"></audio>')
            sections.append('<p><b>Reference answer.</b> '+e(v['reference'])+' (speaker '+e(v['source_speaker'])+')</p>')
            for note in v['notes']:
                time=f"Excerpt {note['excerpt']}, {note['start']:.2f}–{note['end']:.2f} seconds"
                sections.append('<p>'+e(time)+'. '+('<b>Newly recovered quote.</b> '+e(note['enhanced'] or 'No quote saved.') if note['speaker_recovered'] else '<b>Quote with either method.</b> '+e(note['original'] or 'No quote saved.'))+'</p>')
                if note['speaker_recovered']:
                    sections.append('<p><b>Quote from direct selection.</b> '+e(note['direct'] or 'No quote saved.')+'</p>')
            sections.append('<details><summary>Automatic transcript of each excerpt</summary>')
            for idx,(bounds,transcript) in enumerate(zip(v['source_spans'],v['asr']),1):
                sections.append(f'<p><b>Excerpt {idx}, {bounds[0]:.2f}–{bounds[1]:.2f} seconds in the source.</b> '+e(transcript)+'</p>')
            sections.append('</details>')
            for idx,s in enumerate(SEEDS,1):
                sections.append(f'<details><summary>Run {idx} · four answers</summary><dl>')
                for arm,name in NAMES.items():
                    o=v['answers'][s][arm];sections.append('<dt>'+e(name)+' · '+{'full':'Fully supported','partial':'Partly supported','incorrect':'Incorrect'}[o['score']]+'</dt><dd>'+e(o['text'] or 'No final answer.')+'</dd>')
                sections.append('</dl></details>')
            sections.append('</section>')
        sections.append('</details>')
    sections.append('</section><p><a href="quote-challenge.html">Follow-up on 12 conversations with overlapping speech and technical terms</a></p></section>')
    return ''.join(sections)
