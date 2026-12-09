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
    return '<figure><figcaption>Figure 3. Reduction in held-out WER with eight-second blocks, in percentage points.</figcaption>'+rows+'<p class="small">The dot is the observed reduction. Bars show 95% intervals from 2,000 paired resamples of whole meetings, calls or Duplex-MPE scenarios. ConEC has seven held-out calls.</p></figure>'
def samples():
    result=''
    demo_systems = [('Streaming','ctc-stream_sort'),('Aligned sentences','sentence_aligned')]
    for v in load('examples.json'):
        source=v['source_start'];end=source+v['end']-v['start']
        where=f'{source:.2f}–{end:.2f} s'; href=ASSET+v['slug']+'.wav'
        content=''
        for name,lines in [('Reference',v['reference']),*[(s,v['hypotheses'][n]) for s,n in demo_systems]]:
            turns=''.join(f'<p><b>{escape(turn["speaker"])}</b> {escape(turn["text"])}</p>' for turn in lines)
            content+=f'<div><h4>{name}</h4>{turns}</div>'
        timing=''
        if v['slug']=='ami':
            want=['industrial','kate'];rr=v['reference_word_ends']
            timing='<p><strong>Word-end example.</strong> In seconds from the start of this clip, “industrial” ends at '+', '.join(f'{x:.2f}' for x in [rr[want[0]]-v['start']]+[v['word_ends'][n][want[0]]-v['start'] for _,n in demo_systems])+' (AMI annotation, streaming, aligned sentences). For “Kate” the three ends are '+', '.join(f'{x:.2f}' for x in [rr[want[1]]-v['start']]+[v['word_ends'][n][want[1]]-v['start'] for _,n in demo_systems])+'. You can hear the overlapping response in the recording.</p>'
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
        sections.append(f'<details><summary>{corpus} · 24 tested settings</summary>'+table(12+ci,corpus+' held-out results for each recognizer, processing schedule and speaker system.',['Recognizer','ASR schedule','Speaker labels','WER','cpWER','Label delay, 95th percentile'],body)+'</details>')
    return section('all-configs','Browse all tested systems','<p>With the same Parakeet TDT recognizer and eight-second speaker clustering, shortening the ASR blocks to two seconds raised WER to 36.4% on AMI, 21.0% on ConEC and 21.4% on Duplex-MPE. The speaker labels still arrived on the eight-second schedule. Using continuous clustering with two-second ASR blocks brought the 95th percentile delivery delay down to 2.4 seconds on each corpus.</p>'+''.join(sections))

def word_cut_section(data):
    index = {(r['corpus'],r['split'],r['arm']):r for r in data['rows']}
    rates, timing = [], []
    for corpus in CORPORA:
        for split,label in [('test','Held-out'),('all','Full benchmark')]:
            fixed = index[corpus,split,'fixed30']
            aligned = index[corpus,split,'outside_words']
            rates.append([corpus,label,num(fixed['histories']),f"{100*fixed['wer']:.2f}%",f"{100*aligned['wer']:.2f}%"])
        fixed = index[corpus,'test','fixed30']
        aligned = index[corpus,'test','outside_words']
        timing.append([corpus,f"{aligned['minus_fixed30_pp']:+.2f} ({aligned['minus_fixed30_lower95_pp']:+.2f} to {aligned['minus_fixed30_upper95_pp']:+.2f})",
                       f"{100*fixed['speaker_wer']:.2f}%",f"{100*aligned['speaker_wer']:.2f}%",
                       f"{fixed['wait_seconds']:.1f} s",f"{aligned['wait_seconds']:.1f} s"])
    rates_table = table(1,'Conversation word error rate (WER). Lower is better. The full benchmark includes the held-out recordings.',
                        ['Dataset','Split','Histories','Fixed 30 s','Aligned sentence boundaries'],rates)
    detail_table = table(2,'Held-out speaker-attributed word error rate (cpWER) and mean wait for an ASR block to close.',
                         ['Dataset','Sentence minus fixed WER, points (95% interval)','Fixed cpWER','Sentence cpWER','Fixed mean wait','Sentence mean wait'],timing)
    return section('word-boundaries','Fixed 30-second blocks vs. aligned sentence boundaries',
        '<p>Both systems transcribed the same recordings with Parakeet-TDT-0.6B-v2 and two seconds of preceding audio for context. The fixed system closed a block every 30 seconds. The sentence-based system used the reference transcript to identify sentence endings and word timestamps from all speakers to place the cut. It looked for an eligible ending after 25 seconds, with a fallback scheduled at 40 seconds. The recognizer received the resulting audio blocks.</p>'
        '<p>Table 1 counts word substitutions, deletions and insertions per reference word. Sentence-based blocks gave slightly lower held-out WER on AMI and Duplex-MPE. Fixed blocks gave lower WER on ConEC.</p>'
        +rates_table+
        '<details><summary>Sentence timing, speaker accuracy and examples</summary>'
        '<p>AMI supplies human word times. ConEC uses corpus timestamps supplemented by aligned Whisper words. Duplex-MPE uses turn recordings and scripts with estimated word times. If the proposed endpoint overlapped another word, the cut moved to the nearest available word edge or the audio carried over to the next block.</p>'
        '<p>Table 2 groups recognized words by speaker and matches speaker labels within each history to compute cpWER. Both systems used the same eight-second diarization. Mean wait measures how long a point in the recording waited for its block to close, before ASR processing. The paired 95% intervals resample whole meetings, calls or scenarios.</p>'
        +detail_table+
        '<p>In ConEC call 4330115 the fixed system heard “pre-fax income” and the sentence-based system heard “pre-tax income.” In Duplex-MPE scenario 0138 both recognized “the 45-minute circuit ones,” but the sentence-based system repeated “ones.”</p></details>'
        '<p><a href="../research/asr-comparison/word-cut-scores.csv" download>Download fixed and sentence-boundary scores by split</a> · <a href="../research/asr-comparison/word-cut-review.json">Counts, intervals and transcript excerpts</a></p>')


CONDITIONS = [('fixed30','Fixed 30 s'),('pause','VAD silence'),('sentence_aligned','Aligned sentences')]


def live_block_section(aligned, inputs):
    baselines = load('qa-input-baselines.json')['by_corpus']
    data = load('live-block-scores.json')
    base = {r['corpus']:r for r in data['results'] if r['split']=='test'}
    third = {r['corpus']:r for r in aligned['scores'] if r['split']=='test'}
    rows = []
    for corpus in CORPORA:
        a = baselines[corpus]
        assert a['requests']==base[corpus]['requests']==third[corpus]['requests']
        corpus_rows = [[corpus,'Audio only',f"{num(a['fully_supported'])}/{num(a['requests'])} ({pct(a['accuracy'])})",
                        '—','—',f"{a['mean_history_audio_s']:,.1f} s",num(a['awaiting_review'])]]
        metric_values = [(a['fully_supported'], None, None)]
        for arm,label in [('streaming','Streaming ASR'),('fixed8','Fixed 8 s'),*CONDITIONS]:
            if arm=='fixed8':
                stats = inputs['by_corpus'][corpus]['fixed8']
                assert stats['requests']==a['requests']
                asr = stats['history_counts']
            elif arm=='streaming':
                stats = a['streaming']
                asr = stats['history_counts']
            else:
                rec = third[corpus] if arm=='sentence_aligned' else base[corpus]
                stats = rec['arms'][arm]
                asr = aligned['history_counts'][corpus][arm]
            wer = asr['errors'] / asr['words']
            speaker_wer = asr['speaker_errors'] / asr['words']
            supported = stats.get('fully_supported')
            metric_values.append((supported, wer, speaker_wer))
            answer_cell = (f"{num(supported)}/{num(a['requests'])} ({pct(stats['accuracy'])})"
                           if supported is not None else 'Full-set grading pending')
            if supported is None:
                archived = inputs['by_corpus'][corpus]
                n = archived['matched_requests']
                paired = archived['scores']['omni-instruct']
                fixed_correct = paired['tdt8_diart-block/mixed-spoken']['fully_supported']
                audio_correct = paired['full-audio']['fully_supported']
                answer_cell += (f'<details><summary>Paired subset ({n})</summary><p>Fixed 8 s scored {fixed_correct}/{n} ({pct(fixed_correct/n)}). '
                                f'Audio only scored {audio_correct}/{n} ({pct(audio_correct/n)}).</p></details>')
            corpus_rows.append([corpus,label,answer_cell,
                                f"{wer:.2%}",f"{speaker_wer:.2%}",f"{stats['mean_tail_s']:.1f} s",num(stats['awaiting_review']) if supported is not None else 'Pending'])
        for column, values in enumerate(zip(*metric_values), start=2):
            distinct = sorted({v for v in values if v is not None}, reverse=(column == 2))
            markup = dict(zip(distinct, ('strong', 'u')))
            for row, value in zip(corpus_rows, values):
                if value in markup:
                    tag = markup[value]
                    row[column] = f'<{tag}>{row[column]}</{tag}>'
        rows.extend(corpus_rows)
    mpe = baselines['Duplex-MPE']
    def difference(arm):
        change = mpe['asr_minus_audio_only'][arm]
        lo,hi = change['ci95_pp']
        return f"{change['change_pp']:+.1f} points (95% interval {lo:+.1f} to {hi:+.1f})"
    scores = table(3,'Held-out results by dataset. Bold marks the best value and underlining marks the next distinct value. Higher answer accuracy and lower word error rates rank first. Ties share a rank.',
                   ['Dataset','Conversation input','Fully supported answers','WER','Speaker-attributed WER','Mean conversation audio heard','Unresolved automatic grades'],rows)
    return section('live-blocks','Does transcribing the conversation help Omni answer?',
        '<p><strong>Qwen3-Omni-30B-A3B-Instruct</strong> receives the same spoken request in each setting. With <strong>audio only</strong>, it heard the entire conversation followed by the request. With <strong>streaming or block-based ASR</strong>, it received three inputs in order.</p>'
        '<ol><li>The speaker-labelled ASR transcript available when the request began.</li><li>The original conversation audio from the end of that transcript to the start of the request.</li><li>The spoken request itself.</li></ol>'
        '<p>Streaming ASR used FastConformer CTC with Sortformer 2.1 for speaker labels. Fixed 8 s and fixed 30 s close a block on the clock. VAD silence and aligned sentences use the cut rules described above. All four use Parakeet TDT and eight-second speaker clustering. The streaming comparison therefore changes the recognizer, the speaker-labelling system and when the transcript becomes available.</p>'
        '<p>Table 3 reports the percentage of held-out requests whose answers covered every required fact. A separate text model, <strong>Qwen3-30B-A3B-Instruct-2507</strong>, judged Omni’s written reply. Each request counts once. Partial, incorrect and unresolved grades contribute zero to the percentage. The rightmost column counts unresolved grades.</p>'
        +'<div id="table-3">'+scores+'</div>'+
        '<details id="table-3-scoring"><summary>How the automatic judge scores an answer</summary>'
        '<p>All six settings use the same answer key for each question. The 81 AMI and 35 ConEC questions had reviewed lists of required facts. For the 3,800 Duplex-MPE questions, the judge made the lists from the question and reference answer before seeing Omni’s reply.</p>'
        '<p>The judge reads the question, required facts and final reply as text. It marks each fact as covered, missing or wrong. Paraphrases count. For each covered fact, the judge quotes words from the reply and the scoring script verifies the quote. For an unambiguous numeric PIN, the script checks the digits directly. If a reply covers every fact but adds a claim, the judge checks the claim against the reference answer and source transcript. A confirmed contradiction reduces the grade to partial credit. If the judge reports that the source leaves the extra claim uncertain, the reply keeps full credit for the requested facts.</p>'
        '<p>A missing quote or an ambiguous speaker identity can leave the automatic grade unresolved. For example, in the AMI audio-only row, 65 answers earned full credit, five were partial, ten were incorrect and one was unresolved. The rate is 65 out of 81, or 80.2%.</p></details>'
        '<p class="small">WER and speaker-attributed WER (cpWER) use the complete conversation histories, including the last audio segment transcribed for evaluation. Dashes indicate audio-only input. The mean conversation audio duration excludes the spoken request.</p>'
        f'<p><strong>Does transcription help?</strong> On Duplex-MPE, the accuracy difference from audio only was {difference("streaming")} for streaming ASR and {difference("sentence_aligned")} for aligned sentences. Streaming left Omni {mpe["streaming"]["mean_tail_s"]:.1f} seconds of conversation to hear on average. These intervals resample the same 1,900 scenarios across settings.</p>'
        +eight_second_finding(inputs,third['Duplex-MPE']['arms']['sentence_aligned']['mean_tail_s'])+
        '<p>On Duplex-MPE, aligned sentences gained 75 fully supported answers over fixed 30-second blocks (+1.97 percentage points, paired 95% interval +0.50 to +3.39) and 79 over VAD silence (+2.08 points, +0.68 to +3.50). Compared with 30-second blocks, Omni heard 2.76 more seconds of conversation on average (+2.34 to +3.18). On AMI the aligned condition gained six answers and lost six. On ConEC it gained three and lost three.</p>'
        '<figure><figcaption>Figure 1. Change from fixed 30-second blocks in answer accuracy and remaining conversation audio.</figcaption>'
        '<picture><source media="(max-width:680px)" srcset="../research/asr-comparison/qa-block-differences-mobile.svg"><img src="../research/asr-comparison/qa-block-differences.svg" class="asr-qa-plot" alt="Aligned sentences improved Duplex-MPE accuracy by about two points and added about three seconds of audio. The corresponding accuracy changes on AMI and ConEC were zero."></picture>'
        '<p class="small">Zero is the fixed-block result. Points to the right mean more fully supported answers in the first panel and more conversation heard as audio in the second. Bars are paired 95% intervals from 2,000 resamples of meetings, calls or scenarios.</p></figure>'
        '<p class="small">The 30-second, VAD and sentence rows use ASR output from the QA replay. Compared with the earlier aligned ASR run in Tables 1 and 2, the replay had three additional word errors across 89,600 AMI reference words and two fewer speaker-attributed errors across 299,722 Duplex-MPE reference words.</p>'
        '<p><a href="../research/asr-comparison/qa-input-baselines.json">Audio-only and streaming scores, with paired intervals for every ASR setting against audio only</a> · <a href="../research/asr-comparison/sentence-qa-results.json">Aligned scores, counts and paired intervals for all splits</a> · <a href="../research/asr-comparison/live-block-scores.json">Fixed and VAD scores, sample inputs and earlier reviewed answers</a></p>')


def eight_second_finding(inputs,aligned_tail):
    fixed8=inputs['by_corpus']['Duplex-MPE']['fixed8']
    if 'versus_aligned' in fixed8:
        vs_aligned=fixed8['versus_aligned']
        lo,hi=vs_aligned['ci95_pp']
        ami = inputs['by_corpus']['AMI']['fixed8']['versus_audio_only']
        ami_lo, ami_hi = ami['ci95_pp']
        return (f'<p>On AMI, fixed eight-second blocks improved answer accuracy over audio only by {ami["change_pp"]:.1f} percentage points (paired 95% interval {ami_lo:+.1f} to {ami_hi:+.1f}). On ConEC, eight-second blocks, VAD silence and audio only each gave 29 fully supported answers to 35 requests.</p>'
                f'<p>On Duplex-MPE the fixed eight-second result was {vs_aligned["change_pp"]:+.1f} percentage points relative to aligned sentences (paired 95% interval {lo:+.1f} to {hi:+.1f}). Omni heard an average of {fixed8["mean_tail_s"]:.1f} seconds of conversation after the eight-second transcript and {aligned_tail:.1f} seconds after the aligned transcript.</p>')
    return '<p>The eight-second rows give WER, speaker-attributed WER and mean audio duration for all 3,916 held-out requests. Open “Paired subset” in those rows for eight-second and audio-only answer accuracy on the same earlier requests. Full-set answer grading is in progress.</p>'


def text_input_findings(data):
    rec=data['by_corpus']['Duplex-MPE']
    if 'paired' not in rec:
        asr='tdt8_diart-block/complete-asr-question'
        score=rec['scores']
        n=rec['matched_requests']
        return (f'<p>On the same {n} Duplex-MPE requests, Qwen Instruct gave {score["text-instruct"][asr]["fully_supported"]} fully supported answers from complete ASR text and Omni Instruct gave {score["omni-instruct"][asr]["fully_supported"]}. With Thinking, Qwen gave {score["text-thinking"][asr]["fully_supported"]} and Omni gave {score["omni-thinking"][asr]["fully_supported"]}. The ordering of the two model families changed with the checkpoint.</p>')
    tests=rec['paired']
    reference='reference-text'
    asr='tdt8_diart-block/complete-asr-question'
    def points(key):
        return f"{tests[key]['change_pp']:+.1f}"
    ref_text=points('Omni minus text/thinking/'+reference)
    ref_lo,ref_hi=tests['Omni minus text/thinking/'+reference]['ci95_pp']
    return (f'<p><strong>Does the backbone matter when both read the same words?</strong> On the 400 Duplex-MPE requests, Omni minus text accuracy with reference transcripts was {points("Omni minus text/instruct/"+reference)} percentage points for Instruct and {ref_text} for Thinking (Thinking paired 95% interval {ref_lo:+.1f} to {ref_hi:+.1f}). With complete ASR transcripts the corresponding differences were {points("Omni minus text/instruct/"+asr)} and {points("Omni minus text/thinking/"+asr)} points.</p>'
            f'<p><strong>What does the input change?</strong> For Omni Thinking on the same scenarios, reference text scored {points("omni-thinking/"+reference+" minus full-audio")} points relative to audio only. Complete ASR text scored {points("omni-thinking/"+asr+" minus full-audio")} points relative to audio only. Intervals resample pairs of requests from the same scenario together. AMI and ConEC cover 25 meetings and seven calls.</p>')


def text_input_example(example):
    def quote(value):
        return '“'+escape(value)+'”'
    labeled=[]
    for heading,turn in [('Reference transcript',example['ref_turn']),('Eight-second ASR transcript',example['asr_turn'])]:
        speaker,start,end,line=turn
        labeled.append(f'<p><b>{heading}</b> · {escape(speaker)}, {start:.1f}–{end:.1f} s · {quote(line)}</p>')
    answers=''.join(f'<li><b>{label}</b> · {quote(example["answers"][model])}</li>' for model,label in
                    [('text-instruct','Qwen Instruct'),('omni-instruct','Omni Instruct'),('text-thinking','Qwen Thinking'),('omni-thinking','Omni Thinking')])
    return ('<details id="text-pin-example"><summary>A pairing code in the ASR transcript and four models’ answers</summary>'
            +'<p><b>Duplex-MPE scenario 0548.</b> The requested code was 4829. The recognizer inserted another “4” before it.</p>'
            +''.join(labeled)+f'<p><b>Spoken question, transcribed by ASR</b> · {quote(example["asr_question"])}</p>'
            +'<p>All four models received that question and the same complete ASR transcript as text.</p><ul>'+answers+'</ul></details>')


def text_input_section(data):
    models = ('text-instruct','omni-instruct','text-thinking','omni-thinking')
    headers = ['Dataset (requests)','Conversation and request','Qwen Instruct','Omni Instruct','Qwen Thinking','Omni Thinking']
    prefix = 'tdt8_diart-block/'
    def build_rows(conditions):
        rows = []
        for corpus in CORPORA:
            rec = data['by_corpus'][corpus]
            n = rec['matched_requests']
            for arm,label in conditions:
                scores = []
                for m in models:
                    marks = rec['scores'][m].get(arm)
                    if marks is None:
                        scores.append('—' if arm=='full-audio' else 'Pending')
                    else:
                        scores.append(pct(marks.get('fully_supported',0)/n))
                rows.append([f'{corpus} ({num(n)})',label,*scores])
        return rows
    main = build_rows([('reference-text','Reference text'),(prefix+'complete-asr-question','Complete ASR text'),('full-audio','Audio only')])
    controls = build_rows([(prefix+'ready-reference-question','Available ASR + reference question'),
                           (prefix+'ready-asr-question','Available ASR + ASR question')])
    n=data['matched_requests']
    if data.get('coverage')=='archived common grades':
        scope=('The earlier run has complete archived grades for the same 381 requests across the scored settings (65 AMI, 23 ConEC and 293 Duplex-MPE). A request enters this comparison when both its original grading files exist. The new Omni reference-text runs and expanded comparison on 516 held-out requests are in progress.')
        download='Full-credit counts and unresolved grades by dataset and model'
    else:
        scope=('Each model answered the same 516 held-out requests, including all 81 AMI and 35 ConEC requests and both requests from 200 previously selected Duplex-MPE scenarios.')
        download='Full-credit counts, unresolved grades and paired intervals by dataset and model'
    return section('text-only-inputs','How do text and Omni models answer from the same transcripts?',
        f'<p>We compared the Instruct and Thinking versions of <strong>Qwen3-30B-A3B-2507</strong> and <strong>Qwen3-Omni-30B-A3B</strong>. {scope} Table 4 uses the same full-credit rule as Table 3.</p>'
        '<ul><li><b>Reference text.</b> The model reads the complete speaker-labelled reference transcript and written reference question.</li>'
        '<li><b>Complete ASR text.</b> All four read the same complete speaker-labelled eight-second ASR transcript and the ASR transcription of the spoken question. This setting waits for transcription to finish.</li>'
        '<li><b>Audio only.</b> Both Omni models hear the full conversation and spoken question. The text models accept only text.</li></ul>'
        '<p>Both transcript rows supply timestamps and zero audio. Reference transcripts identify speakers using the dataset labels. ASR assigns anonymous speaker numbers. Moving from reference to ASR can change the words, the speaker identities and the question itself.</p>'
        +table(4,f'Fully supported answers on the same {n} requests. Compare models across a row and inputs down each model column.',headers,main)
        +text_input_findings(data)+text_input_example(data['example'])+
        '<details id="text-question-controls"><summary>What changes when ASR also transcribes the question?</summary>'
        '<p>Table 5 holds the conversation text fixed at the last speaker-labelled words available when the request began. Both rows omit the unfinished conversation audio. Only the question changes, from the written reference to the eight-second recognizer’s transcription.</p>'
        +table(5,'Fully supported answers with the same available conversation transcript and two sources of question text.',headers,controls)
        +f'</details><p><a href="../research/asr-comparison/qa-text-audio.json">{download}</a></p>')


def grade_review(review):
    index={r['tag']:r for r in review['cases']}
    grades={'fully_supported':'full credit','incorrect':'incorrect','partial':'partial credit','needs_review':'awaiting review'}
    def example(tag):
        r=index[tag]
        items=''
        for arm,name in CONDITIONS:
            c=r['conditions'][arm]
            items+=f'<p><b>{name}</b> ({grades[c["label"]]}) · {escape(c["answer"])}</p>'
        source=''
        if 'clip' in r:
            c=r['clip']
            cut=r['conditions']['fixed30']['audio_from_s']-c['start']
            source=(f'<p><b>Source turn</b> · {c["start"]:.2f}–{c["end"]:.2f} s. The fixed-block transcript ends {cut:.2f} s into this clip.</p>'
                    f'<audio controls preload="none" aria-label="Source turn giving the pairing PIN" src="{ASSET}{c["file"]}"></audio><p>{escape(c["transcript"])}</p>')
        return (f'<details class="review-case" id="review-{r["tag"]}"><summary>{escape(r["corpus"])} · {escape(r["review_title"])}</summary>'
                f'<p><b>Request</b> · {escape(r["question"])}</p><p><b>Reference</b> · {escape(r["reference"])}</p>{items}{source}<p><b>Source check</b> · {escape(r["review"])}</p></details>')
    featured=['duplex_mpe_1713_explicit','duplex_mpe_1236_implicit','duplex_mpe_0523_explicit','duplex_mpe_1727_implicit','9e5745230711f476','7afc3f1e1e64a6c4']
    return section('answer-review','Why did individual grades change?',
        '<p>Across the 3,800 held-out Duplex-MPE requests, aligned boundaries gained full credit on 371 questions and lost it on 296 against fixed blocks. Gains occurred with both longer and shorter audio inputs.</p>'
        '<ul>'+''.join(f'<li><strong>{label}</strong> · {num(t["cases"])} requests, {t["gains"]} gains and {t["losses"]} losses (net +{t["net"]}).</li>'
                 for key,label in [('longer','Longer final audio'),('shorter','Shorter final audio'),('same','Same final audio duration')] for t in [review['tails'][key]])+'</ul>'
        '<p>We checked 12 grade changes against the source turns, the actual ASR text and the audio start time in both conditions. The sample included six gains and six losses, with equal coverage of longer, shorter and equal audio duration and of requests that named Aria or addressed it through context.</p>'
        '<p>In these 12, we found no required number that moved entirely from text to audio or from audio to text. One transcript did change an expense from “18.50” to “$18.50” in a conversation about pounds. Four replies repeated the request while the other condition answered. In one case both answers gave the correct total, but the scorer required the individual charges. The sample describes these cases. Its counts cannot estimate how often each explanation occurs across the benchmark.</p>'
        '<p>We also selected two Duplex-MPE cases to inspect a spoken identifier and a scoring error, and three AMI/ConEC cases to check speaker labels and numerical answers. The table retains the original automatic grades. Open an example to compare all three answers with the source.</p>'
        +''.join(example(k) for k in featured)+
        '<details id="remaining-reviews"><summary>Eleven more reviewed questions</summary>'+''.join(example(k) for k in index if k not in featured)+'</details>'
        '<p><a href="../research/asr-comparison/sentence-qa-review.json">All 17 reviews, model answers, grading reasons and ASR inputs or excerpts</a></p>')


def correlation_section(data):
    corpora = data['by_corpus']
    rows = []
    for corpus in CORPORA:
        rec = corpora[corpus]
        for method,label in [('across_questions','Both schedules'),('within_question_changes','Change on the same question')]:
            cells = []
            for metric in ('wer_qa','cpwer_qa','wer_cpwer'):
                stat = rec[method][metric]
                lo,hi = stat['ci95']
                cells.append(f"{stat['rho']:.3f} ({lo:.3f} to {hi:.3f})")
            rows.append([corpus,label,*cells])
    stats = table(6,'Spearman rank correlations with paired 95% intervals. The last column compares the two transcript error rates.',
                  ['Dataset','Comparison','WER with QA','Speaker-attributed WER with QA','WER with speaker-attributed WER'],rows)
    mpe = corpora['Duplex-MPE']
    bins = mpe['error_bands']['wer']['points']
    lexical = mpe['across_questions']['wer_qa']['rho']
    attributed = mpe['across_questions']['cpwer_qa']['rho']
    change = mpe['within_question_changes']
    return section('qa-correlation','Do transcript errors track answer accuracy?',
        '<p>We matched both transcript error rates to Omni’s answer on each of 3,916 held-out requests. These were 81 AMI, 35 ConEC and 3,800 Duplex-MPE requests. Each request contributed one answer with fixed 30-second blocks and one with aligned sentence boundaries. WER measures word errors. Speaker-attributed WER (cpWER) also accounts for which speaker said the words. Both scores cover the conversation up to the request, including the final stretch that Omni heard as audio.</p>'
        '<figure><figcaption>Figure 2. Fully supported answers by transcript error rate for fixed 30 s and aligned sentences.</figcaption>'
        '<picture><source media="(max-width:680px)" srcset="../research/asr-comparison/fixed-and-sentence-qa-mobile.svg">'
        '<img src="../research/asr-comparison/fixed-and-sentence-qa.svg" class="asr-qa-plot" alt="Accuracy generally declines across the three WER groups for AMI and Duplex-MPE. ConEC has wide intervals. The speaker-attributed WER pattern is weaker on Duplex-MPE."></picture>'
        '<p class="small">For each line, we sorted answers by the corresponding error rate and formed three roughly equal groups, keeping ties together. Each point shows the group’s mean error rate and percentage of fully supported answers. Bars show 95% intervals from 2,000 resamples of whole meetings, calls or scenarios. Each resample keeps both schedules together and uses the original group boundaries.</p></figure>'
        f'<p>On Duplex-MPE, QA accuracy fell from <strong>{bins[0]["accuracy"]:.1%} to {bins[-1]["accuracy"]:.1%}</strong> between the lowest and highest WER groups. Across individual answers, the rank correlations with correctness were {lexical:.2f} for WER and {attributed:.2f} for cpWER. WER and cpWER rose together in all three datasets (rank correlations 0.46 to 0.93). The ConEC estimates come from seven held-out calls.</p>'
        f'<p><strong>What changed on the same question?</strong> Switching from fixed blocks to aligned sentences sometimes changed both the transcript and the answer. On Duplex-MPE, the correlation between those changes was {change["wer_qa"]["rho"]:.3f} for WER and {change["cpwer_qa"]["rho"]:.3f} for cpWER. A lower whole-history error rate gave little indication of which answer would improve.</p>'
        '<details><summary>Correlations for all three metrics and how to read them</summary>'
        '<p>Table 6 uses individual answer grades, with 1 for fully supported and 0 for every other grade, including unresolved cases. A negative error–QA correlation means higher transcript error tends to accompany lower answer accuracy. Zero indicates little association in rank order. A positive correlation between the error rates means they tend to rise together.</p>'
        +stats+
        '<p>“Both schedules” pools the two observations per question within each corpus. “Change on the same question” uses the aligned-sentence value minus the fixed-block value for each metric. The calculations use the individual observations underlying Figure 2. Intervals resample conversations and exclude draws where a metric is constant and its correlation is undefined.</p></details>'
        '<p><a href="../research/asr-comparison/three-condition-qa-asr.csv" download>Per-question word counts, errors, QA grades and remaining audio (CSV)</a> · '
        '<a href="../research/asr-comparison/sentence-qa-results.json">Values for each plotted point and correlation</a> · <a href="../research/asr-comparison/qa-asr-accuracy.svg">Earlier fixed and VAD silence figure</a> · <a href="../research/asr-comparison/qa-asr-correlations.json">Fixed and VAD silence correlations</a></p>')


def boundary_study():
    return section('three-cuts','How the four block settings choose a cut',
        '<ol><li><strong>Fixed 8 s.</strong> Send the recognizer a block every eight seconds, with up to two preceding seconds for context.</li><li><strong>Fixed 30 s.</strong> Send the recognizer a block every 30 seconds.</li>'
        '<li><strong>VAD silence.</strong> After 26 seconds, look for 12 consecutive 32 ms frames that Silero voice activity detection (VAD) classifies as quiet. Place the cut in the middle of those 384 ms. If speech continues, close the block at about 40 seconds.</li>'
        '<li><strong>Aligned sentence boundaries.</strong> After 25 seconds on the decision clock, look for a reference sentence ending of at least four words. Use the aligned word times of all speakers to avoid splitting a word. At 40 seconds, schedule a fallback. If no safe word edge is available by the decision time, carry the audio into the next block.</li></ol>'
        '<p>For example, around the fourth minute of AMI meeting EN2006b, VAD silence cut at 236.256 s after hearing audio through 236.448 s. The aligned sentence ended at 237.430 s and became eligible at 238.000 s. The fixed clock cut at 240.000 s. For aligned sentences, the reference transcript guides the timing. Omni reads words produced by ASR.</p>'
        '<p><strong>Evaluation.</strong> The run covers 4,143 spoken requests across AMI (100), ConEC (43) and Duplex-MPE (4,000). The main comparison uses the same 3,916 held-out requests in every condition. The four block settings use the same recognizer, speaker-labelling system, Omni checkpoint, recorded questions and answer keys. A completed block enters the text input only after both its ASR output and its speaker labels are available. Omni hears the remaining conversation as audio. The aligned condition uses reference annotations to choose the cuts, so its timing excludes the cost of predicting a sentence end in a live system.</p>'
        '<p>All 4,143 requests have a saved answer and grade for fixed 30 s, VAD silence and aligned sentences. Table 3 also gives the audio-only, streaming ASR and eight-second baselines on the same 3,916 held-out requests. Two aligned inputs matched fixed-block inputs exactly and reused their answers. <a href="#live-blocks">All six input settings</a></p>')


def boundary_literature():
    return section('chunking-research','What has prior work measured?',
        '<ul><li><strong>Long-form ASR.</strong> Huang and colleagues trained a streaming recognizer to detect segment endings from speech and the words decoded so far. On YouTube audio they reported 8.5% lower relative WER and 250 ms shorter median segment-end delay than their VAD baseline. A later study trained a streaming model with sentence endings supplied by a punctuated-text teacher. Against pause-based supervision, relative WER fell 3.2% and median delay fell 60 ms. These papers measure transcription and delay. <a href="https://www.isca-archive.org/interspeech_2022/huang22_interspeech.html">E2E Segmenter</a> · <a href="https://www.isca-archive.org/interspeech_2023/huang23b_interspeech.html">Semantic Segmentation for Long-form ASR</a></li>'
        '<li><strong>Long meeting QA.</strong> Tang and colleagues used VAD clips, word alignment and speaker diarization to build a searchable meeting record, including on AMI. Their results evaluate the combined retrieval and answering system, so they leave open how much the choice of ASR cuts contributes. <a href="https://aclanthology.org/2026.findings-acl.1038/">Graph-based Retrieval for Long-form Audio Meeting Understanding</a></li>'
        '<li><strong>Streaming reasoning and duplex speech.</strong> Song and colleagues let a model choose whether to think on a fixed half-second listening clock. On six synthetic spoken reasoning tasks, accuracy rose from 67.6% to 70.3% and final thinking length fell 14%. FD-VAD estimated whether a speaker was likely to continue after a pause. A person can finish a sentence and keep the floor. <a href="https://arxiv.org/abs/2605.27190">Learning When to Think While Listening</a> · <a href="https://arxiv.org/abs/2609.35791">FD-VAD</a> (preprints)</li></ul>'
        '<p><strong>Proposed live test.</strong> Use stable words and punctuation from an incremental recognizer to predict an ending. For example, if someone says “The total was … about fifty,” the system can keep listening through the hesitation. Choose the decision threshold on development recordings, keep the same target block length, and count the time spent confirming the ending and running the models. Compare held-out answer accuracy, WER, speaker-attributed WER and seconds of audio still awaiting text at each request.</p>')


def main():
    data=load('review.json');primary=data['primary']
    inputs=load('qa-text-audio.json')
    cut_data=load('word-cut-review.json')
    aligned=load('sentence-qa-results.json')
    review=load('sentence-qa-review.json')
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
    hero='''<header class="hero"><p class="eyebrow">Speech processing · December 2026</p><h1>ASR chunking and spoken question answering</h1><ul>
<li>On Duplex-MPE, Omni scored 53.3% with audio only, 52.4% with aligned sentence blocks and 44.2% with streaming ASR. <a href="#live-blocks">Compare all six input settings in Table 3</a></li>
<li>Compare four Qwen models using the same speaker-labelled ASR text and written questions. <a href="#text-only-inputs">Compare text and Omni with identical inputs</a></li>
<li>On Duplex-MPE, gains occurred with both longer and shorter audio, and some grades changed even when both answers gave the correct total. <a href="#answer-review">Reviewed answers and source inputs</a></li>
<li>Whole-history word error gave little indication of which answer would improve on the same request. <a href="#qa-correlation">WER, speaker-attributed WER and QA</a></li></ul>
<nav class="jump" aria-label="Speech report sections"><a href="#text-only-inputs">Text vs. audio inputs</a><a href="#three-cuts">ASR cut rules</a><a href="#word-boundaries">Word errors by cut</a><a href="#chunking-research">Research on choosing cuts</a><a href="#systems">Streaming and block-wise ASR</a><a href="#examples">Listen to four examples</a><a href="#controls">Matched systems</a><a href="#all-configs">All 24 settings</a></nav></header>'''
    design=section('systems','Streaming and fixed eight-second ASR','''<p>Both systems processed the same single-channel recording, in order, up to the user request. Table 7 scores the final transcript of the conversation and, separately, the spoken request. We selected one system per family on development data before comparing the held-out recordings.</p>
<div class="pair"><div><h3>Streaming</h3><p>NVIDIA FastConformer with a CTC decoder carries its encoder state between updates. Streaming Sortformer 2.1 assigns speech to up to four anonymous speaker channels. It updates every 480 ms with up to 560 ms of future audio, charged to the delay.</p></div>
<div><h3>Eight-second blocks</h3><p>Parakeet-TDT-0.6B-v2 recognizes each eight-second block with up to two preceding seconds for context. Sortformer estimates who is active, TitaNet extracts voice embeddings, and diart matches speakers across blocks, with up to 20 clusters.</p></div></div>
<p>Held-out coverage was 81 AMI requests from 25 meetings, 35 ConEC requests from seven earnings calls, and 3,800 Duplex-MPE requests from 1,900 paired scenarios. History scores use the longest prefix for each identical source-path sequence. That gives 25 AMI, eight ConEC and 2,593 Duplex-MPE histories. An excerpt and a longer recording from the same call can both contribute. Duplex-MPE excludes its common opening instruction from the word scores.</p>''')
    recognition=section('recognition','Word errors, speakers and timing',
        '<p>Fixed eight-second blocks gave lower word error rates than streaming on all three datasets. On AMI they also gave more accurate word-end times (median error 70 vs. 210 ms), while streaming produced speaker-labelled text sooner. The tables below give the speech measurements behind these comparisons.</p>'
        '<details><summary>Word errors in the conversation and the spoken request</summary>'
        '<p>WER counts substitutions, insertions and deletions per reference word. Speaker-attributed WER (cpWER) also accounts for who spoke. The speaker-error column checks only correctly recognized words. ConEC uses the original call transcript to order words with tied timestamps.</p>'
        +table(7,'Held-out recognition and speaker errors for streaming and fixed eight-second blocks.',
               ['Dataset','System','History WER','History cpWER','Speaker error on matched words','Request WER'],wer)
        +chart(data['paired_wer_reduction'])+'</details>'
        '<details id="speakers"><summary>Speaker activity and diarization error on AMI</summary>'
        '<p>Diarization error rate (DER) counts missed speaker time, false alarms and time assigned to the wrong speaker, relative to total annotated speaker time. AMI was scored on an 80 ms grid including overlaps, with no boundary tolerance. ConEC and Duplex-MPE lack verified continuous speech-activity boundaries for this measure.</p>'
        +table(8,'AMI held-out errors as a percentage of reference speaker time.',
               ['System','Missed speaker time','False alarm','Wrong speaker','DER'],der)+'</details>'
        '<details id="alignment"><summary>Word-end timing and forced alignment</summary>'
        '<p>For words recognized correctly by both systems, we measured absolute word-end error against AMI’s human annotations or ConEC’s available automatic timestamps. Duplex-MPE provides turn-level timing. There, 96.9% of matched streaming words and 99.1% of matched eight-second words fell in the correct turn.</p>'
        +table(9,'Word-end timing on shared correctly recognized words.',['Dataset','System','Shared words','Median error','95th percentile','Within 100 ms','Within 250 ms'],alignment)
        +whisper_panel(data['whisper_ami_timing'])+'</details>'
        '<details id="delay"><summary>When the transcript became available</summary>'
        '<p>Word delivery delay runs from the estimated word end until both its text and speaker label are ready. The final two columns measure how much conversation audio still lacks a completed transcript when the question starts. They include silence.</p>'
        +table(10,'Word delivery on held-out histories and unfinished audio across all requests.',
               ['Dataset','System','Word delivery delay, 95th percentile','Unfinished audio, median','Unfinished audio, 95th percentile'],delays)+'</details>')
    examples=section('examples','Listen to the same audio and compare transcripts','''<p>Each excerpt comes from the original recording. Compare the reference with streaming ASR and ASR using aligned sentence boundaries. Recognized words come from the saved ASR outputs for the same time span. Speaker numbers belong to the system that produced them. “Unknown” means no speaker was assigned. AMI reference lines can overlap in time.</p>'''+samples())
    control=[]
    for c in CORPORA:
        vals=[item(c,n) for n in [data['matched']['streaming'],data['matched']['block']]]
        control.append([c,*[pct(float(v[k])) for k in ['wer','speaker_wer'] for v in vals]])
    controls=section('controls','What changes when the models are held fixed?', '''<p>The streaming and eight-second comparison changes the recognizer, speaker handling and processing schedule together. In Table 11, both conditions use Parakeet-CTC-1.1B and the same continuous diart speaker output. One uses 0.96-second recognition steps with 0.32 seconds of look-ahead. The other uses eight-second blocks. The streaming recognizer receives up to 1.92 seconds of preceding context and the block recognizer up to two seconds.</p>'''+table(11,'Held-out errors with the recognizer and diarizer held fixed.',['Dataset','Streaming WER','Block WER','Streaming cpWER','Block cpWER'],control)+'''<p>Longer blocks reduce WER in all three datasets under this control as well. The largest difference is on Duplex-MPE. These are two tested window settings for this checkpoint.</p>
<details><summary>All 24 settings, splits and underlying counts</summary><p>The study compared four streaming and 20 block-wise combinations, including two- and eight-second blocks, Whisper with native or forced alignment, and alternative speaker clustering. The CSV gives one row per setting, corpus and split (development, held-out, and combined). WER, cpWER and DER are fractions. Empty entries mean a metric was unavailable. The original timing summary rounds absolute word-end differences up to 50 ms bins; Table 9 uses raw timestamps.</p>
<p><a href="../research/asr-comparison/pipeline-scores.csv" download>All pipeline scores (CSV)</a> · <a href="../research/asr-comparison/review.json">Counts, paired intervals and timing definitions</a> · <a href="../research/asr-comparison/examples.json">Example transcripts and source times</a> · <a href="../proposals/streaming-transcripts.html#speech">Experiment plan</a></p></details>
<p class="small">Audio excerpts are cropped from the <a href="https://groups.inf.ed.ac.uk/ami/corpus/">AMI Meeting Corpus</a> (CC BY 4.0), <a href="https://github.com/revdotcom/speech-datasets/tree/main/earnings21">Earnings-21</a> (CC BY-SA 4.0, excerpt under the same license) with <a href="https://github.com/huangruizhe/ConEC">ConEC transcripts</a>, and <a href="https://huggingface.co/datasets/ChengqianMa/Duplex-MPE">Duplex-MPE</a> (CC BY 4.0). Times for the two meeting corpora refer to the source recording. Duplex-MPE times refer to the replay including its opening instruction.</p>''')
    next_steps=section('next','Next checks','<ul><li>On development recordings, compare a live sentence-end predictor with the same duration targets and measure the delay from confirming each cut.</li><li>Test a shared text–audio split on the same requests to separate changes in the transcript from changes in the amount of audio. Check scorer consistency on totals and speaker identities before interpreting smaller differences.</li><li>Review the AMI intervals counted as missed speech, especially brief replies and overlap, to see how much of the error comes from the annotated segment boundaries.</li><li>Check speaker handovers on longer ConEC calls to see which label changes are worth the additional delay before using the transcript to answer a question.</li></ul>')
    style='''<style>main.asr{max-width:960px;padding-bottom:4rem}.asr .hero{padding:2rem 0 .5rem}.asr h1{font-size:clamp(2rem,5vw,3.25rem);max-width:24ch;line-height:1.09}.asr h2{font-size:clamp(1.5rem,3vw,2rem);line-height:1.2}.asr section{margin-top:2rem}.asr p,.asr li{max-width:90ch}.asr li{margin:.4rem 0}.jump{display:flex;gap:.4rem 1.1rem;flex-wrap:wrap}.asr .scroll{overflow-x:auto;max-width:100%;margin:.8rem 0 1rem}.asr table{width:100%;border-collapse:collapse;font-size:.92rem}.asr th,.asr td{padding:.55rem .65rem;border-bottom:1px solid var(--border);text-align:left;vertical-align:top}.asr th{line-height:1.35}.asr td{font-variant-numeric:tabular-nums}.asr caption,.asr figcaption{font-weight:700;text-align:left;margin:.4rem 0}.asr details,.asr figure,.example,.pair>div{border:1px solid var(--border);background:var(--surface);padding:1rem;border-radius:10px}.asr figure{margin:1rem 0}.asr .review-case{margin:.6rem 0}.asr summary{font-weight:650;cursor:pointer;color:var(--accent)}.asr .pair,.transcripts{display:grid;gap:1rem}.pair{grid-template-columns:repeat(2,minmax(0,1fr))}.asr .pair h3,.asr .example h3{margin:.1rem 0}.asr .small{font-size:.88rem;color:var(--muted)}.asr .cirow{display:grid;grid-template-columns:7rem minmax(100px,270px) auto;align-items:center;gap:.5rem}.cirow svg{width:100%;stroke:var(--accent);fill:var(--accent)}.cirow .axis{stroke:var(--border)}.cirow .interval{stroke-width:2.2}.asr audio{display:block;width:min(100%,470px);margin:.7rem 0}.example{margin:1rem 0}.transcripts{grid-template-columns:repeat(3,minmax(0,1fr));line-height:1.45}.transcripts h4{margin:.5rem 0}.transcripts p{margin:.35rem 0}.transcripts b{background:var(--surface-2);padding:0 .24rem;border-radius:.2rem;font-size:.85em}.asr .example .small{margin:0}.asr .eyebrow{color:var(--accent)}@media(max-width:680px){.asr .pair,.transcripts{grid-template-columns:1fr;gap:.3rem}.asr .cirow{grid-template-columns:5.5rem minmax(55px,1fr) auto;font-size:.82rem}.asr table{min-width:560px}.asr .scroll{border:1px solid var(--border)}.asr figcaption{font-size:.93rem}}.asr .asr-qa-plot{display:block;width:100%;height:auto;max-width:960px;margin:.5rem auto;background:white} @media(max-width:680px){.asr .asr-qa-plot{aspect-ratio:390/780;max-width:400px}}</style>'''
    html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><meta name="description" content="Compare fixed blocks and aligned sentence boundaries for ASR, and see which audio and transcript the Omni model received for question answering."><title>ASR chunking and spoken question answering · AI2AI Duplex</title><link rel="stylesheet" href="../assets/site.css?v=6c662ba91a97">'+style+'</head><body><a class="skip-link" href="#main">Skip to results</a><header class="site-nav"><div class="nav-inner"><a class="brand" href="../index.html">AI2AI Duplex</a>'+project_tabs('experiments','../')+'</div></header><div class="container">'+experiment_subtabs('asr-comparison')+'</div><main class="asr container" id="main">'+hero+boundary_study()+word_cut_section(cut_data)+live_block_section(aligned, inputs)+text_input_section(inputs)+grade_review(review)+correlation_section(aligned)+boundary_literature()+design+recognition+examples+controls+all_settings(csv_rows)+next_steps+'</main></body></html>\n'
    (SITE/'experiments/asr-comparison.html').write_text(html)
if __name__=='__main__':main()
