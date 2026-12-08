"""Render the speech comparison from the reproducible, public metric and example files."""
import csv
from html import escape
import json
from pathlib import Path
from site_navigation import experiment_subtabs, project_tabs

SITE=Path(__file__).resolve().parents[1]
BASE=SITE/'research/asr-comparison'
ASSET='../research/asr-comparison/'
NAMES=['ctc-stream_sort','tdt8_diart-block'];LABELS=['Streaming','8 s blocks']
CORPORA=['AMI','ConEC','Duplex-MPE']
def load(name):return json.loads((BASE/name).read_text())
def pct(x):return f'{100*x:.1f}%'
def num(x):return f'{x:,}'
def table(n,title,cols,rows):
    head=''.join(f'<th scope="col">{x}</th>' for x in cols)
    body=''.join('<tr>'+''.join(f'<th scope="row">{x}</th>' if i==0 else f'<td>{x}</td>' for i,x in enumerate(row))+'</tr>' for row in rows)
    return f'<div class="scroll" role="region" aria-label="{escape(title)}" tabindex="0"><table><caption>Table {n}. {title}</caption><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
def section(key,title,body):return f'<section id="{key}"><h2>{title}</h2>{body}</section>'
def chart(gaps):
    rows=''
    for c in CORPORA:
        v=gaps[c];lo,hi=v['ci95'];p=v['point']
        rows+=f'<div class="cirow"><strong>{c}</strong><svg viewBox="0 0 260 20" role="img" aria-label="{c}, {p:.1f} points, interval {lo:.1f} to {hi:.1f}"><path d="M1 10H256" class="axis"/><path d="M{2+23*lo:.1f} 10H{2+23*hi:.1f} M{2+23*lo:.1f} 5v10 M{2+23*hi:.1f} 5v10" class="interval"/><circle cx="{2+23*p:.1f}" cy="10" r="4.8"/></svg><span>{p:.1f} ({lo:.1f}–{hi:.1f})</span></div>'
    return '<figure><figcaption>Figure 1. Reduction in held-out WER with eight-second blocks, in percentage points.</figcaption>'+rows+'<p class="small">The dot is the observed reduction. Bars show 95% intervals from 2,000 paired resamples of whole meetings, calls or Duplex-MPE scenarios. ConEC has seven held-out calls.</p></figure>'
def samples():
    result=''
    for i,v in enumerate(load('examples.json')):
        source=v['source_start'];end=source+v['end']-v['start']
        where=f'{source:.2f}–{end:.2f} s'; href=ASSET+v['slug']+'.wav'
        content=''
        for name,lines in [('Reference',v['reference']),*[(s,v['hypotheses'][n]) for s,n in zip(LABELS,NAMES)]]:
            turns=''.join(f'<p><b>{escape(turn["speaker"])}</b> {escape(turn["text"])}</p>' for turn in lines)
            content+=f'<div><h4>{name}</h4>{turns}</div>'
        timing=''
        if v['slug']=='ami':
            want=['industrial','kate'];rr=v['reference_word_ends']
            timing='<p><strong>Word-end example.</strong> In seconds from the start of this clip, “industrial” ends at '+', '.join(f'{x:.2f}' for x in [rr[want[0]]-v['start']]+[v['word_ends'][n][want[0]]-v['start'] for n in NAMES])+' (AMI annotation, streaming, blocks). For “Kate” the three ends are '+', '.join(f'{x:.2f}' for x in [rr[want[1]]-v['start']]+[v['word_ends'][n][want[1]]-v['start'] for n in NAMES])+'. You can hear the overlapping response in the recording.</p>'
        result+=f'<article class="example" id="clip-{v["slug"]}"><p class="small">{v["corpus"]} · {escape(v["recording"])} · {where}</p><h3>{v["title"]}</h3><p>{escape(v["detail"])}</p><audio aria-label="{escape(v["title"])}" controls preload="none" src="{href}"></audio><div class="transcripts">{content}</div>{timing}</article>'
    return result
def whisper_panel(v):
    a,b=v['native'],v['forced']
    return f'<details><summary>Does a separate word aligner help?</summary><p>We kept Whisper large-v3’s recognized words and their order fixed and changed how their times were estimated. On the same {a["n"]:,} correctly recognized AMI tokens from eight-second blocks, a wav2vec 2.0 CTC forced aligner reduced the median word-end error from {1000*a["median"]:.0f} to {1000*b["median"]:.0f} ms. The share within 100 ms rose from {pct(a["within100"]/a["n"])} to {pct(b["within100"]/b["n"])}. The 95th percentile fell from {a["p95"]:.2f} to {b["p95"]:.2f} seconds. When alignment failed, {v["fallback_words"]:,} of {v["output_words"]:,} emitted words retained their original times.</p></details>'

def all_settings(rows):
    families=[('ctc','FastConformer CTC'),('parakeet','Parakeet CTC'),('tdt','Parakeet TDT'),('whisper','Whisper large-v3'),('aligned','Whisper + forced alignment')]
    speakers={'sort':'Sortformer','diart':'Continuous clustering','diart-block':'8 s clustering'}
    sections=[]
    for ci,corpus in enumerate(CORPORA):
        body=[]
        for row in rows:
            if row['split']!='test' or row['corpus']!=corpus:continue
            recognizer,sp=row['pipeline'].split('_')
            model=next(label for k,label in families if recognizer.startswith(k))
            step='Streaming' if '-stream' in recognizer else recognizer[-1]+' s blocks'
            body.append([model,step,speakers[sp],pct(float(row['wer'])),pct(float(row['speaker_wer'])),f'{float(row["delay95"]):.2f} s'])
        assert len(body)==24
        sections.append(f'<details><summary>{corpus} · 24 tested settings</summary>'+table(6+ci,corpus+' held-out results for each recognizer, processing schedule and speaker system.',['Recognizer','ASR schedule','Speaker labels','WER','cpWER','Label delay, 95th percentile'],body)+'</details>')
    return section('all-configs','Browse all tested systems','<p>With the same Parakeet TDT recognizer and eight-second speaker clustering, shortening the ASR blocks to two seconds raised WER to 36.4% on AMI, 21.0% on ConEC and 21.4% on Duplex-MPE. The speaker labels still arrived on the eight-second schedule. Using continuous clustering with two-second ASR blocks brought the 95th percentile delivery delay down to 2.4 seconds on each corpus.</p>'+''.join(sections))

def word_cut_section(data):
    index={(r['corpus'],r['split'],r['arm']):r for r in data['rows']}
    names=('fixed8','fixed30','sentence','outside_words')
    rates=[]; timing=[]
    for c in CORPORA:
        for split,label in [('test','Held-out'),('all','Full benchmark')]:
            group=[index[c,split,arm] for arm in names]
            rates.append([c,label,num(group[0]['histories']),*[f"{100*r['wer']:.2f}%" for r in group]])
        fixed=index[c,'test','fixed30']; edge=index[c,'test','outside_words']
        timing.append([c,f"{edge['minus_fixed30_pp']:+.2f} ({edge['minus_fixed30_lower95_pp']:+.2f} to {edge['minus_fixed30_upper95_pp']:+.2f})",
                       f"{100*fixed['speaker_wer']:.2f}%",f"{100*edge['speaker_wer']:.2f}%",
                       f"{fixed['wait_seconds']:.1f} s",f"{edge['wait_seconds']:.1f} s"])
    first=table(9,'Conversation WER by cut rule. Full benchmark includes development and held-out recordings. Lower is better.',
                ['Corpus','Split','Histories','Fixed 8 s','Fixed 30 s','At transcript update','Outside aligned words'],rates)
    second=table(10,'Held-out accuracy and wait. WER differences are percentage points. Parentheses give paired 95% intervals.',
                 ['Corpus','Outside words minus fixed 30 s','Fixed 30 s cpWER','Outside words cpWER','Fixed 30 s mean wait','Outside words mean wait'],timing)
    stats=data['audit']['rows']
    coverage=', '.join(f"{c} {num(stats[c+' all']['retained'])}" for c in CORPORA)
    audit=data['audit']['unique_turn_alignments']
    conec_edge=index['ConEC','test','outside_words'];conec_fixed=index['ConEC','test','fixed30']
    added_errors=conec_edge['errors']-conec_fixed['errors'];added_insertions=conec_edge['insert']-conec_fixed['insert']
    co=stats['ConEC all']; mpe=stats['Duplex-MPE all']
    sensitivity={r['arm']:r for r in data['mpe_sensitivity']['rows'] if r['split']=='test'}
    omitted_example=('One 188.72-second turn in Duplex-MPE scenario 1808 had a short script with no supported word match. '
                     'The rule kept the entire uncertain interval together and merged three scheduled cuts in each of its two histories. '
                     'Both histories count in the main result. Excluding that scenario gives held-out WER of '
                     f"{100*sensitivity['fixed30']['wer']:.2f}% with fixed 30-second blocks and {100*sensitivity['outside_words']['wer']:.2f}% with cuts outside aligned words.")
    moved=', '.join(f"{num(stats[c+' all']['moved'])} on {c}" for c in CORPORA)
    methods=f"""<p>The cut check covered every interior boundary in the full benchmark ({coverage}). Moving to the nearest eligible word edge changed {moved}. Every retained cut fell outside the word intervals used for that corpus.</p>
<ul><li><strong>AMI.</strong> Human word timestamps from all speakers include overlapping talk. One speaker can finish a sentence while another is still speaking.</li>
<li><strong>ConEC.</strong> We combined the corpus timestamps with words recognized by Whisper large-v3 and aligned with wav2vec 2.0, using Whisper times where the aligner failed. Of the reference tokens in the scored histories, {num(co['source_timed'])} had original times and {num(co['asr_aligned'])} could be matched within their timing bounds. We protected the whole plausible interval for the remaining {num(co['protected_bracket'])}.</li>
<li><strong>Duplex-MPE.</strong> Most cuts already land at a recorded turn edge or in the gap between turns. For the {num(sum(audit.values()))} distinct turn recordings containing a proposed cut, we aligned the script directly to its audio with wav2vec 2.0 and also protected words found by Whisper. The direct alignment passed the character and confidence checks on {num(audit.get('aligned',0))} turns. On the other {num(audit.get('protect turn',0))}, we matched consecutive script words to the independently timed Whisper transcript and protected the gaps around unmatched words. Across scored uses of these turns that gave {num(mpe['fallback_matched_tokens'])} matched tokens and {num(mpe['fallback_bracketed_tokens'])} tokens protected by timing bounds.</li></ul>
<p>{omitted_example}</p><p>ConEC and Duplex-MPE use estimated word times. Agreement with those alignments measures whether the cut rule was followed. Independent listening would be needed to establish the actual rate of acoustic word splits.</p>"""
    return section('word-boundaries','What happens when blocks end between words?',
        '<p>All four conditions use Parakeet-TDT-0.6B-v2, two seconds of preceding audio and the same conversation histories. The two sentence-based conditions select the first eligible sentence update at or after 25 seconds, with a scheduled cut at 40 seconds if none arrives. One cuts the waveform when the transcript update arrives. The other uses the sentence endpoint and moves any cut inside a word to the nearest available edge across all speakers. The earlier edge wins a tie. If neither edge is available by the decision time, the audio carries over into the next block. The recognizer receives only audio.</p>'
        +first+'<p>In AMI EN2006b a sentence ended at 237.43 s. When the transcript update arrived at 238.00 s, the same speaker was saying “pointed.” Cutting at the delayed update produced “I put pointed you to.” Cutting at the word edge produced “I pointed you to.” The scheduler still waits until 238.00 s before sending the block to ASR.</p>'
        +second+f'<p>The AMI interval includes zero. Duplex-MPE retained a small WER advantage across the paired resamples, while fixed blocks did better on ConEC. Extra insertions accounted for {added_insertions} of the {added_errors} additional ConEC errors. Speaker-attributed WER was lower with the corrected cuts on all three corpora, and the mean wait was longer on all three.</p>'+'<p>A negative WER difference favors cutting outside aligned words. The intervals resample whole meetings, calls or scenarios 2,000 times. Both cpWER columns use the same saved eight-second speaker clustering. Mean wait is the time from a uniformly sampled instant of scored audio until its block can be sent to ASR, including the simulated delay in learning the endpoint. ASR runtime is excluded. This experiment uses offline reference alignments.</p>'
        +'<details><summary>Two held-out transcript examples</summary><p>In ConEC call 4330115, around 410.27 s, the reference says “pretax income.” Fixed 30-second blocks produced “pre-fax income.” The corrected system produced “pre-tax income” and repeated “the” later in the phrase.</p><p>In Duplex-MPE scenario 0138, around 56.73 s, a speaker says “the 45-minute circuit ones.” The fixed 30-second run transcribed that phrase once. The corrected run repeated “ones.” The download below contains both excerpts from each system.</p></details>'
        +'<details><summary>Which words and boundaries were checked?</summary>'+methods+'</details>'
        +'<p><a href="../research/asr-comparison/word-cut-scores.csv" download>Download word errors, speaker errors and wait by split</a> · <a href="../research/asr-comparison/word-cut-review.json">Cut counts and paired intervals</a></p>')

def live_block_section():
    data = load('live-block-scores.json')
    rates = {(r['corpus'],r['arm']):r['wer'] for r in data['asr'] if r['split']=='test'}
    rows = []
    for rec in data['results']:
        if rec['split'] != 'test':
            continue
        for arm,label in [('fixed30','Fixed 30 s'),('pause','Pause-based')]:
            stats = rec['arms'][arm]
            rows.append([rec['corpus'],label,f"{num(stats['fully_supported'])}/{num(rec['requests'])} ({pct(stats['accuracy'])})",
                         num(stats['awaiting_review']),f"{100*rates[rec['corpus'],arm]:.2f}%",f"{stats['mean_tail_s']:.1f} s"])
    scores = table(11,'Held-out answers, conversation word error rate and mean duration of audio awaiting a speaker-labelled transcript when the request began.',
                   ['Dataset','ASR blocks','Fully supported answers','Answers awaiting review','WER','Audio awaiting transcript'],rows)
    examples=[]
    for e in data['examples']:
        turns = ''.join(f'<p><strong>{label}</strong> {escape(e["answers"][arm])}</p>' for arm,label in
                        [('fixed30','Fixed 30 s.'),('pause','Pause-based.')])
        examples.append(f'<article><h4>{escape(e["corpus"])} · {escape(e["question"])}</h4>{turns}<p><strong>Reference.</strong> {escape(e["reference"])}</p><p>{escape(e["review"])}</p></article>')
    return section('live-blocks','Does waiting for a pause help the thinker answer?',
        '<p>On 3,800 held-out Duplex-MPE requests, waiting for a pause reduced word errors and left 2.4 fewer seconds of conversation audio to process at request time. Answer accuracy stayed near 50% in both conditions. Across the three datasets, neither schedule consistently produced better answers.</p>'
        '<p>We tested both schedules on the same 4,143 requests, including development cases. Both ran Parakeet-TDT-0.6B-v2 with two seconds of left context and the same eight-second speaker diarization. One closed each ASR block after 30 seconds. The other started looking for a pause after 26 seconds, cut halfway through 384 ms of quiet detected by Silero VAD, and closed the block at 40 seconds if speech continued. The replay counted the time needed to hear the pause and process the block.</p>'
        '<p>At the start of the request, Qwen3-Omni-30B-A3B-Instruct received the transcript and speaker labels available at that moment, the remaining conversation audio and the recorded request. Table 11 counts an answer as fully supported when the automatic scorer credits every required fact without a material error. All requests count in the denominator, including answers awaiting review.</p>'
        +scores+
        '<p>Pause-based blocks gained full credit on 343 Duplex-MPE requests and lost it on 347. The paired change in accuracy was −0.1 percentage points (95% interval −1.6 to +1.3). The corresponding changes were −4.9 points on AMI (−12.1 to +1.7) and +5.7 on ConEC (0.0 to +15.0). The intervals resample whole meetings, calls or scenarios to keep related questions together.</p>'
        '<p>A check against the reference answers found genuine changes in arithmetic answers on Duplex-MPE and inconsistent scoring of similar answers on AMI and ConEC. The small differences on AMI and ConEC warrant a closer look at individual grades.</p>'
        '<details><summary>Four questions with both answers and the reference</summary>'+''.join(examples)+'</details>'
        '<p><a href="../research/asr-comparison/live-block-scores.json">Full, development and held-out counts, paired intervals and reviewed examples</a></p>')

def main():
    data=load('review.json');primary=data['primary']
    cut_data=load('word-cut-review.json')
    with (BASE/'pipeline-scores.csv').open() as f:csv_rows=list(csv.DictReader(f))
    def item(c,n,split='test'):return next(v for v in csv_rows if (v['corpus'],v['pipeline'],v['split'])==(c,n,split))
    wer=[];alignment=[];der=[];delays=[]
    for c in CORPORA:
        for n,label in zip(NAMES,LABELS):
            v=primary[c][n];m=item(c,n);a=v['attribution'];q=v['request']
            wer.append([c,label,pct(float(m['wer'])),pct(float(m['speaker_wer'])),pct(1-a['correct']/a['matched']),pct(q['errors']/q['words'])])
            t=v['timing_both']
            if t:alignment.append([c,label,num(t['n']),f'{t["median"]*1000:.0f} ms',f'{t["p95"]*1000:.0f} ms',pct(t['within100']/t['n']),pct(t['within250']/t['n'])])
            if c=='AMI':
                k=v['counts'];der.append([label,*[pct(k[col]/k['ref']) for col in ('miss','false_alarm','confusion')],pct(float(m['der']))])
            tail=v['latency'];delays.append([c,label,f'{float(m["delay95"]):.2f} s',f'{tail["median"]:.2f} s',f'{tail["p95"]:.2f} s'])
    hero='''<header class="hero"><p class="eyebrow">Speech processing · December 8, 2026</p><h1>Streaming and block-wise speech recognition</h1><ul>
<li>Waiting for a pause left 2.4 fewer seconds of audio awaiting transcription on Duplex-MPE, with nearly identical answer accuracy. <a href="#live-blocks">Request-time results on all three datasets</a></li>
<li>{word_cut_finding} <a href="#word-boundaries">Sentence cuts on all three datasets</a></li>
<li>Eight-second blocks reduced word errors on all three held-out datasets. <a href="#recognition">Word recognition</a></li>
<li>Streaming had lower diarization error on AMI, while blocks assigned the right speaker to a larger share of correctly recognized words on all three datasets. <a href="#speakers">Speaker attribution</a></li>
<li>On the same AMI words, the median word-end error was 210 ms with streaming and 70 ms with blocks. <a href="#alignment">Word timing</a></li>
<li>Streaming usually left about one second of audio awaiting a final transcript when the request began. Eight-second blocks left four to five seconds. <a href="#delay">Transcript availability</a></li></ul>
<nav class="jump" aria-label="Speech report sections"><a href="#examples">Listen to four examples</a><a href="#systems">Systems and coverage</a><a href="#controls">Matched systems</a><a href="#all-configs">All 24 settings</a></nav></header>'''
    final_cuts={r['corpus']:r for r in cut_data['rows'] if r['split']=='test' and r['arm']=='outside_words'}
    assert final_cuts['AMI']['minus_fixed30_pp']<0 and final_cuts['Duplex-MPE']['minus_fixed30_pp']<0<final_cuts['ConEC']['minus_fixed30_pp']
    finding='Cuts outside aligned words gave slightly lower held-out WER on AMI and Duplex-MPE. Fixed 30-second blocks scored better on ConEC.'
    hero=hero.replace('{word_cut_finding}',finding)
    design=section('systems','What the two systems heard','''<p>Both systems processed the same single-channel recording, in order, up to the user request. Table 1 scores the final transcript of the conversation and, separately, the spoken request. We selected one system per family on development data before comparing the held-out recordings.</p>
<div class="pair"><div><h3>Streaming</h3><p>NVIDIA FastConformer with a CTC decoder carries its encoder state between updates. Streaming Sortformer 2.1 assigns speech to up to four anonymous speaker channels. It updates every 480 ms with up to 560 ms of future audio, charged to the delay.</p></div>
<div><h3>Eight-second blocks</h3><p>Parakeet-TDT-0.6B-v2 recognizes each eight-second block with up to two preceding seconds for context. Sortformer estimates who is active, TitaNet extracts voice embeddings, and diart matches speakers across blocks, with up to 20 clusters.</p></div></div>
<p>Held-out coverage was 81 AMI requests from 25 meetings, 35 ConEC requests from seven earnings calls, and 3,800 Duplex-MPE requests from 1,900 paired scenarios. History scores use the longest prefix for each identical source-path sequence. That gives 25 AMI, eight ConEC and 2,593 Duplex-MPE histories. An excerpt and a longer recording from the same call can both contribute. Duplex-MPE excludes its common opening instruction from the word scores.</p>''')
    recognition=section('recognition','How many words were wrong?', '''<p><strong>Word error rate (WER)</strong> counts substitutions, deletions and insertions per reference word. <strong>Speaker-attributed WER (cpWER)</strong> first groups the words by speaker, then matches speaker labels to minimize total word errors in each history. The third measure checks the speaker on correctly recognized words only. All error rates are lower when the system performs better.</p>'''+table(1,'Held-out errors by dataset and system. History scores pool words across recordings. The last column scores the spoken request separately.',
    ['Dataset','System','History WER','History cpWER','Speaker error on matched words','Request WER'],wer)+chart(data['paired_wer_reduction'])+'''<p><strong>AMI.</strong> Omissions drove most of the improvement. Blocks missed 17,400 reference words, compared with 22,234 for streaming, out of 89,600. Blocks also inserted more words (1,969 versus 748).</p>
<p><strong>ConEC.</strong> Blocks made 805 substitutions and streaming made 2,248, out of 22,517 reference words. ConEC also showed the largest difference in speaker attribution. Four of the eight evaluated histories had more than four reference speakers. <a href="#clip-call">Hear two speakers receive one streaming label</a>.</p>
<p><strong>Duplex-MPE.</strong> Blocks reduced substitutions from 23,490 to 16,042 out of 299,722 words, although deletions rose from 3,905 to 5,356. The scorer lowercases text and splits punctuation. Digits and spoken number words can count as errors even when they convey the same value. <a href="#clip-digits">Hear the pairing code</a>.</p>
<details><summary>Why the ConEC scores differ from the original run</summary><p>Where source timestamps were missing, several reference words inherited the same time span. Sorting on time and then on text could scramble their order. For example, “Thanks, Ken” could become “Ken, Thanks.” We kept the same reference words, restored their order from the original call transcript and rescored every saved ConEC system. Streaming WER changed from 24.5% to 19.6% and block WER from 17.0% to 10.9%. Repeating selection on development data chose the same two systems. The tables and downloads on this page use the corrected order.</p></details>''')
    speakers=section('speakers','Who spoke, and for how long?', '''<p><strong>Diarization error rate (DER)</strong> divides missed speaker time, false alarms and time assigned to the wrong speaker by total reference speaker time. AMI supplies transcriber-marked segments. We compared activity on an 80 ms grid, included overlapping speech, allowed no tolerance around boundaries, and matched anonymous speakers once per history.</p>'''+table(2,'AMI held-out diarization errors, as percentages of reference speaker time.',['System','Missed speaker time','False alarm','Wrong speaker','DER'],der)+'''<p>Both systems missed about 29% of annotated speaker time. Most of the 2.9-point DER difference came from assigning active time to the wrong person. Table 1 scores words. A system can miss speech activity or confuse a speaker in one passage and still assign a larger share of the words it recognizes correctly.</p>
<p>ConEC’s automatic word timestamps and Duplex-MPE’s turn clips do not supply verified, continuous speech-activity boundaries for this evaluation. For both, Table 1 reports which speaker got each matched word. We map labels once per history to maximize correct matches. In this matched-word check, Unknown counts as an error. The standard cpWER calculation treats Unknown as an output stream when finding the optimal assignment. On ConEC, 27.2% of streaming matches and 7.2% of block matches had the wrong or unknown speaker.</p>
<p><strong>Changing only the speaker labels.</strong> Keeping the streaming FastConformer words fixed and adding TitaNet and online diart clustering reduced cpWER on ConEC (62.0% to 44.4%) and Duplex-MPE (29.8% to 25.9%). AMI went the other way (44.7% to 48.3%). On ConEC, the 95th percentile time to deliver a labelled word rose from 1.20 to 2.45 seconds. This comparison isolates speaker handling from transcription.</p>''')
    alignment_sec=section('alignment','How close were the word timestamps?', '''<p>Table 3 compares the <strong>same reference word occurrences recognized correctly by both systems</strong>. For each word we took the absolute difference between the predicted and reference end, in milliseconds. A lower error and a higher share within tolerance are better.</p>'''+table(3,'Agreement on word ends. AMI uses corpus annotations. ConEC uses available original automatic timestamps.',['Dataset','System','Shared words','Median error','95th percentile','Within 100 ms','Within 250 ms'],alignment)+'''<p><strong>AMI.</strong> Blocks reduced the typical word-end error by 140 ms. The 95th percentile changed by only 20 ms. A repeated word or overlapping talk can make the exact word match ambiguous. The audio example lets you compare two reported word ends with the recording. <a href="#clip-ami">Listen to “industrial” and “Kate”</a>.</p>
<p><strong>ConEC.</strong> Of 22,517 reference tokens, 16,523 had original automatic word times in these histories. We excluded filled-in times and evaluated 14,954 shared matches. The figures measure agreement with that automatic alignment. Independent acoustic boundary accuracy remains open.</p>
<p><strong>Duplex-MPE.</strong> It supplies a recording for each turn and its scripted text. A coarser check asks whether a recognized word’s midpoint falls inside its source turn. Streaming placed 263,841 of 272,327 matched words inside the correct turn (96.9%). Blocks placed 275,907 of 278,324 there (99.1%). The available references do not locate individual word ends within each turn.</p>'''+whisper_panel(data['whisper_ami_timing']))
    ami_stream=primary['AMI'][NAMES[0]]['latency'];ami_block=primary['AMI'][NAMES[1]]['latency']
    ami_delay=float(item('AMI',NAMES[0])['delay95'])
    delay=section('delay','How long until the transcript was usable?', '''<p>A word can have an accurate timestamp and still arrive too late for an immediate answer. The replay gives ASR and diarization independent workers. Each update becomes available after its required audio arrives and its measured processing time elapses.</p>'''+table(4,'Word delivery and unfinished audio. The first measure uses held-out histories. The last two summarize all requests at their onset.',
    ['Dataset','System','Word-end to labelled text, 95th percentile','Audio awaiting final text, median','Audio awaiting final text, 95th percentile'],delays)+f'''<p><strong>How to read Table 4.</strong> Each timing value is in seconds; a smaller value means the labelled transcript is available sooner.</p>
<ul><li><strong>Dataset</strong> identifies the conversations: AMI meetings, ConEC earnings calls or Duplex-MPE conversation scenarios.</li>
<li><strong>System</strong> identifies the speech-processing setup. Streaming processes small updates as audio arrives; eight-second blocks wait for a larger block before processing.</li>
<li><strong>Word-end to labelled text, 95th percentile</strong> measures the delay from a word’s estimated end until its text and speaker label are available. About 95% of emitted words arrive within this time; the slowest 5% take longer. For AMI streaming, the value is {ami_delay:.2f} seconds. This measure includes incorrect words and labels, including Unknown; words the system did not emit are not counted.</li>
<li><strong>Audio awaiting final text, median</strong> measures the unfinished tail of the earlier recording when a spoken request begins. For half of the requests, this tail is no longer than the median shown.</li>
<li><strong>Audio awaiting final text, 95th percentile</strong> measures the same tail: about 95% of requests have a tail no longer than this value.</li></ul>
<p>For example, suppose a request begins 100 seconds into an AMI recording. For a request with the median streaming tail of {ami_stream['median']:.2f} seconds, the final transcript reaches about {100-ami_stream['median']:.2f} seconds. For a request with the median eight-second-block tail of {ami_block['median']:.2f} seconds, it reaches about {100-ami_block['median']:.2f} seconds. These are separate median examples, not necessarily the same request.</p>
<p>The unfinished tail can include silence or text that has not yet been committed. Its duration is not necessarily how much longer the system must wait. Word delivery pools output words from held-out histories; the unfinished-tail columns include both development and held-out requests.</p>
<p>The streaming system met the two-second development target for word delivery on every corpus. The block system accumulated audio before decoding. In both systems the 95th percentile count of earlier ASR updates still unfinished at the next update was zero on each corpus.</p>''')
    examples=section('examples','Listen to the same audio and compare transcripts','''<p>Each player contains original conversation audio. The reference and both system outputs underneath cover that clip. Speaker numbers belong to the system that produced them. “Unknown” means no speaker was assigned. AMI reference lines can overlap in time.</p>'''+samples())
    control=[]
    for c in CORPORA:
        vals=[item(c,n) for n in [data['matched']['streaming'],data['matched']['block']]]
        control.append([c,*[pct(float(v[k])) for k in ['wer','speaker_wer'] for v in vals]])
    controls=section('controls','What changes when the models are held fixed?', '''<p>The main comparison changes the recognizer, speaker handling and processing schedule together. In Table 5, both conditions use Parakeet-CTC-1.1B and the same continuous diart speaker output. One uses 0.96-second recognition steps with 0.32 seconds of look-ahead. The other uses eight-second blocks. The streaming recognizer receives up to 1.92 seconds of preceding context and the block recognizer up to two seconds.</p>'''+table(5,'Held-out errors with the recognizer and diarizer held fixed.',['Dataset','Streaming WER','Block WER','Streaming cpWER','Block cpWER'],control)+'''<p>Longer blocks reduce WER in all three datasets under this control as well. The largest difference is on Duplex-MPE. These are two tested window settings for this checkpoint.</p>
<details><summary>All 24 settings, splits and underlying counts</summary><p>The study compared four streaming and 20 block-wise combinations, including two- and eight-second blocks, Whisper with native or forced alignment, and alternative speaker clustering. The CSV gives one row per setting, corpus and split (development, held-out, and combined). WER, cpWER and DER are fractions. Empty entries mean a metric was unavailable. The original timing summary rounds absolute word-end differences up to 50 ms bins; Table 3 uses raw timestamps.</p>
<p><a href="../research/asr-comparison/pipeline-scores.csv" download>All pipeline scores (CSV)</a> · <a href="../research/asr-comparison/review.json">Counts, paired intervals and timing definitions</a> · <a href="../research/asr-comparison/examples.json">Example transcripts and source times</a> · <a href="../proposals/streaming-transcripts.html#speech">Experiment plan</a></p></details>
<p class="small">Audio excerpts are cropped from the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> (CC BY 4.0), <a href="https://github.com/revdotcom/speech-datasets/tree/main/earnings21">Earnings-21</a> (CC BY-SA 4.0, excerpt under the same license) with <a href="https://github.com/huangruizhe/ConEC">ConEC transcripts</a>, and <a href="https://huggingface.co/datasets/ChengqianMa/Duplex-MPE">Duplex-MPE</a> (CC BY 4.0). Times for the two meeting corpora refer to the source recording. Duplex-MPE times refer to the replay including its opening instruction.</p>''')
    next_steps=section('next','Next checks','<ul><li>Review the AMI and ConEC questions where the two schedules received different grades to check how often the answer itself changed.</li><li>Review the AMI intervals counted as missed speech, especially brief replies and overlap, to see how much of the error comes from the annotated segment boundaries.</li><li>Check speaker handovers on longer ConEC calls to see which label changes are worth the additional delay before using the transcript to answer a question.</li></ul>')
    style='''<style>main.asr{max-width:960px;padding-bottom:4rem}.asr .hero{padding:2rem 0 .5rem}.asr h1{font-size:clamp(2rem,5vw,3.25rem);max-width:24ch;line-height:1.09}.asr h2{font-size:clamp(1.5rem,3vw,2rem);line-height:1.2}.asr section{margin-top:2rem}.asr p,.asr li{max-width:90ch}.asr li{margin:.4rem 0}.jump{display:flex;gap:.4rem 1.1rem;flex-wrap:wrap}.asr .scroll{overflow-x:auto;max-width:100%;margin:.8rem 0 1rem}.asr table{width:100%;border-collapse:collapse;font-size:.92rem}.asr th,.asr td{padding:.55rem .65rem;border-bottom:1px solid var(--border);text-align:left;vertical-align:top}.asr th{line-height:1.35}.asr td{font-variant-numeric:tabular-nums}.asr caption,.asr figcaption{font-weight:700;text-align:left;margin:.4rem 0}.asr details,.asr figure,.example,.pair>div{border:1px solid var(--border);background:var(--surface);padding:1rem;border-radius:10px}.asr figure{margin:1rem 0}.asr summary{font-weight:650;cursor:pointer;color:var(--accent)}.asr .pair,.transcripts{display:grid;gap:1rem}.pair{grid-template-columns:repeat(2,minmax(0,1fr))}.asr .pair h3,.asr .example h3{margin:.1rem 0}.asr .small{font-size:.88rem;color:var(--muted)}.asr .cirow{display:grid;grid-template-columns:7rem minmax(100px,270px) auto;align-items:center;gap:.5rem}.cirow svg{width:100%;stroke:var(--accent);fill:var(--accent)}.cirow .axis{stroke:var(--border)}.cirow .interval{stroke-width:2.2}.asr audio{display:block;width:min(100%,470px);margin:.7rem 0}.example{margin:1rem 0}.transcripts{grid-template-columns:repeat(3,minmax(0,1fr));line-height:1.45}.transcripts h4{margin:.5rem 0}.transcripts p{margin:.35rem 0}.transcripts b{background:var(--surface-2);padding:0 .24rem;border-radius:.2rem;font-size:.85em}.asr .example .small{margin:0}.asr .eyebrow{color:var(--accent)}@media(max-width:680px){.asr .pair,.transcripts{grid-template-columns:1fr;gap:.3rem}.asr .cirow{grid-template-columns:5.5rem minmax(55px,1fr) auto;font-size:.82rem}.asr table{min-width:560px}.asr .scroll{border:1px solid var(--border)}.asr figcaption{font-size:.93rem}}</style>'''
    html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><meta name="description" content="Hear and compare streaming and block-wise ASR, speaker attribution and word timing on three speech benchmarks."><title>Streaming and block-wise ASR · AI2AI Duplex</title><link rel="stylesheet" href="../assets/site.css?v=6c662ba91a97">'+style+'</head><body><a class="skip-link" href="#main">Skip to results</a><header class="site-nav"><div class="nav-inner"><a class="brand" href="../index.html">AI2AI Duplex</a>'+project_tabs('experiments','../')+'</div></header><div class="container">'+experiment_subtabs('asr-comparison')+'</div><main class="asr container" id="main">'+hero+design+recognition+speakers+alignment_sec+delay+examples+controls+all_settings(csv_rows)+word_cut_section(cut_data)+live_block_section()+next_steps+'</main></body></html>\n'
    (SITE/'experiments/asr-comparison.html').write_text(html)
if __name__=='__main__':main()
