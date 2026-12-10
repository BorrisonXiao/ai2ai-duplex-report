"""Transcripts, reference answers and the added cards for the complete question audio library."""
import json
from html import escape as e
from pathlib import Path

import question_turn_review_view as turn_view
from build_question_overview import clock

ROOT = Path(__file__).resolve().parents[1]
ANSWERS = ROOT / 'research/question-audio-complete/reference-answers.json'
DATASET = ROOT / 'research/question-dataset'
SOURCE = {'AMI': 'AMI', 'ConEC': 'Earnings calls'}
KIND = {'Semantic': 'Semantic question', 'Controlled sound': 'Controlled sound question', 'Natural laughter': 'Natural laughter question'}
GROUP = {'Balanced set': 'Balanced evaluation set', 'AMI reserve': 'AMI reserve', 'Natural laughter': 'Natural laughter examples'}

STYLE = (
    '.speech-lines,.evidence-lines{list-style:none;margin:.4rem 0 .8rem;padding:0}.speech-lines li,.evidence-lines li{margin:.36rem 0;line-height:1.4}'
    '.clip-clock,.minor{font-variant-numeric:tabular-nums;color:var(--muted);font-weight:400}.clip-clock{font-size:.89em;margin-right:.35rem}'
    '.request-line,.reference-answer{border-left:3px solid var(--accent);padding:.45rem .7rem}.reference-answer{margin:.8rem 0}.reference-answer ul{margin:.3rem 0 0}'
    '.listen-card h4{margin:1rem 0 .3rem}.listen-card .player{margin:.7rem 0}.catalog-filters input{font:inherit;padding:.6rem;min-width:15rem;max-width:100%}'
)


def read_answers():
    return json.loads(ANSWERS.read_text())['cases']


def slug(case):
    return case.replace(':', '--')


def reference(versions):
    """Reference answer under the question; controlled questions have one per sound placement."""
    if len(versions) == 1:
        return '<p class="reference-answer"><strong>Reference answer:</strong> ' + e(versions[0]['reference']) + '</p>'
    items = ''.join('<li>Sound placement ' + str(v['version']) + ': ' + e(v['reference']) + '</li>' for v in versions)
    return '<div class="reference-answer"><strong>Reference answers</strong><ul>' + items + '</ul></div>'


def evidence(versions):
    out = '<details><summary>Source passages for the reference answer</summary>'
    for v in versions:
        if len(versions) > 1:
            out += '<p><strong>Sound placement ' + str(v['version']) + '</strong></p>'
        out += '<ul class="evidence-lines">' + ''.join('<li><b>' + e(x['speaker']) + '</b> ' + e(x['text']) + '</li>' for x in v['evidence']) + '</ul>'
    return out + '</details>'


def transcript(row):
    note = '<p class="minor">Times on the left are measured from the start of the player. Speaker labels come from the corpus. Overlapping remarks can share a time.</p>'
    out = '<details><summary>Speaker-labelled transcript of the clip</summary>' + note + turn_view.transcript(row)
    if row.get('name_reference'):
        out += '<p><a href="../' + e(row['name_reference'], quote=True) + '">Hear the name in the original call</a></p>'
    return out + '</details>'


def reading(row, versions):
    """Transcript and source-passage details placed before the audio checks on every card."""
    return transcript(row) + evidence(versions)


def players(case, row):
    """One inserted-question player per sound placement, each with its own replay button."""
    out = ''
    for t in row['tracks']:
        name = 'Recording excerpt with inserted question'
        if len(row['tracks']) > 1:
            name += ' · sound placement ' + str(t['edited_part'])
        label = name + ' ' + case
        url = '../' + t['file'] + '?v=' + t['sha256'][:10]
        out += ('<div class="player"><p><strong>' + e(name) + '</strong></p><audio controls preload="none" aria-label="' + e(label, quote=True)
                + '"><source src="' + e(url) + '" type="audio/flac"></audio><p><button class="jump-question" data-start="' + str(t['request_at'])
                + '">Play from the question</button></p></div>')
    return out


def extra_card(case, ov, rec, row, versions):
    """Card for a dataset question that the original 105-question library did not include."""
    when = ' and '.join(clock(round(p['end'])) for p in row['parts'])
    later = bool(rec.get('separate_enrollment'))
    kind = KIND[ov['kind']] + (' · ' + ov['split'] if ov['split'] else '')
    voice = ' · <strong>Later voice enrollment; TTS only</strong>' if later else (' · Earlier voice conditioning' if 'separate_enrollment' in rec else '')
    body = ('<article class="catalog-question listen-card" id="' + e(slug(case)) + '" data-source="' + SOURCE[ov['corpus']] + '" data-meeting="' + e(row['meeting'])
            + '" data-kind="' + e(ov['kind']) + '" data-frozen="false" data-enrollment="' + str(later).lower() + '"><h3>' + e(row['meeting'] + ' · requester ' + row['requester'] + ' · ' + when)
            + '</h3><p class="question">' + e(row['question']) + '</p>' + reference(versions))
    body += '<p>' + e(GROUP[ov['group']] + ' · ' + kind) + voice + '</p>' + players(case, row) + reading(row, versions)
    body += '<details><summary>Question alone and automatic checks</summary><p><strong>Synthetic question alone</strong></p><audio controls preload="none" aria-label="Question alone ' + e(case, quote=True) + '"><source src="../' + e(rec['request']) + '" type="audio/wav"></audio>'
    body += '<p><strong>Parakeet transcript of the question:</strong> ' + e(rec['parakeet']) + '</p><p><strong>Whisper transcript of the question:</strong> ' + e(rec['whisper']) + '</p>'
    if rec.get('whisper_large'):
        body += '<p><strong>Whisper large transcript of the question:</strong> ' + e(rec['whisper_large']) + '</p>'
    note = row.get('speech_check_note') or rec.get('source_review')
    if note:
        body += '<p>' + e(note) + '</p>'
    body += ('<p>ECAPA similarity to a separate requester recording: ' + f"{rec['voice_similarity']:.3f}"
             + '. This speaker-embedding proxy guided the selection of the recording; human voice review is still required.</p>')
    if rec['voice_similarity'] < .3:
        body += '<p><strong>Voice review priority:</strong> low similarity to the separate requester recording. This is a screening flag, not a verified identity error.</p>'
    body += '<p><a href="' + e(turn_view.link(case)) + '">Review the source transcript and insertion</a></p></details></article>'
    return body


ANSWERS_SECTION = (
    '<section class="section" id="answers"><h2>Transcripts and reference answers</h2>'
    '<p><strong>Transcript.</strong> Each card’s transcript is the text of the clip you hear, ending with the inserted question. Speaker labels come from the corpus, and overlapping remarks can share a time. Paired, controlled-sound and laughter questions use two excerpts, which are listed separately.</p>'
    '<p><strong>Reference answer.</strong> This is the answer used to score model replies, followed by the source passages that support it. Those passages can come from earlier in the recording than the clip. The 139 single-placement questions use the answer keys from the December streaming evaluation. '
    'Each of the eight controlled-sound questions has two answers, one for each sound placement, from the November 28 reviewed benchmark. The keys come from the project’s own source review rather than from independent annotators. '
    '<a href="../research/question-audio-complete/reference-answers.json">Download the answers and source passages</a>.</p>'
    '<p><strong>Added questions.</strong> The revised-audio checks above cover the 105 original questions. Each added card lists its own Parakeet and Whisper transcripts. Five added questions use later same-speaker speech for voice enrollment, as their cards state. '
    'The four exchange questions in the <a href="post-question-replay.html">post-question replay</a> are a separate study and are not among these 147 cases.</p></section>'
)

PROSE = [
    ('<h1>Listen to all 105 questions</h1>', '<h1>Listen to all 147 AMI and ConEC questions</h1>'),
    ('Each question has a synthesized request beginning “Assistant,” in the requester’s voice, an insertion into a short recording excerpt, and a separate original-voice comparison.',
     'This page lists all 147 question–recording cases in the dataset: 102 on AMI meetings and 45 on earnings calls. Each card plays the conversation with a synthesized request beginning “Assistant,” inserted in the requester’s voice, and gives the speaker-labelled transcript and the reference answer.'),
    ('The acoustic revision now covers all 105 primary questions and six additional published voice versions. The library counts distinct questions;',
     'The 105 original questions keep their original-voice comparison and automatic checks, and the acoustic revision covers them and six additional published voice versions. The other 42 cases are 24 single-excerpt questions, eight paired-excerpt questions, eight controlled-sound questions with two sound placements each, and the two natural-laughter examples. The library counts question–recording cases;'),
    ('<section class="section" id="listen">', ANSWERS_SECTION + '<section class="section" id="listen">'),
]


def revise(body):
    for old, new in PROSE:
        assert body.count(old) == 1, old
        body = body.replace(old, new)
    return body
