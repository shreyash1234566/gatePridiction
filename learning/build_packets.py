"""Build the compact "topic packet" used to generate a micro-lesson for each @200 topic.

Reads Q.json + elite_predictions_2027.json and writes learning/out/topic_packets.json.
Each packet = the topic's identity, forecast stats and a small selection of real PYQs.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
Q = json.load(open(ROOT / 'Q.json', encoding='utf-8'))
RECS = Q if isinstance(Q, list) else Q['questions']
PRED = json.load(open(ROOT / 'elite_predictions_2027.json', encoding='utf-8'))
MTS = PRED['micro_topic_predictions']


def slug(s: str) -> str:
    x = re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')
    return re.sub(r'-+', '-', x)


def clean_text(s, n=700):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return s[:n].rstrip()


PLACEHOLDER_RE = re.compile(r'^\s*(Option\s*[A-D]|\(?[A-D]\)?)\s*$', re.I)


def usable_pyq(r):
    """A PYQ is usable inside a self-contained lesson only if it can be answered
    from its text alone: it has a real answer key, real choices (not placeholder
    letters) and does not require a figure the app cannot show."""
    if not str(r.get('answer') or '').strip():
        return False
    if (r.get('source_image_path') or '').strip():
        return False
    ch = [str(c).strip() for c in (r.get('choices') or [])]
    if ch:
        if all(PLACEHOLDER_RE.match(c) for c in ch):
            return False
        if any(len(c) < 2 for c in ch):
            return False
    return True


def pick_pyqs(qs):
    """Pick up to 4 usable representative PYQs: shortest text first, mix of types."""
    out, seen = [], set()
    by_type = {}
    for r in qs:
        by_type.setdefault(r.get('question_type', 'MCQ'), []).append(r)
    for t, lst in by_type.items():
        lst = sorted(lst, key=lambda r: len(str(r.get('question_text', ''))))
        for r in lst[:2]:
            if r.get('question_number') not in seen:
                seen.add(r.get('question_number'))
                out.append(r)
    out.sort(key=lambda r: (int(r.get('year', 0)), str(r.get('question_number', ''))))
    return out[:4]


def build():
    packets = []
    slug_seen = {}
    for x in MTS:
        if not x.get('in_top_200'):
            continue
        mt = x['micro_topic']
        qs = [r for r in RECS if r['micro_topic'] == mt]
        base_slug = slug(mt)
        if base_slug in slug_seen:
            base_slug = base_slug + '-' + str(x['rank'])
        slug_seen[base_slug] = True
        pyqs = []
        usable_qs = [r for r in qs if usable_pyq(r)]
        for r in pick_pyqs(usable_qs):
            pyqs.append({
                'year': r.get('year'), 'type': r.get('question_type'), 'marks': r.get('marks'),
                'text': clean_text(r.get('question_text'), 900),
                'choices': [clean_text(c, 320) for c in (r.get('choices') or [])][:4] if r.get('choices') else [],
                'answer': r.get('answer'),
            })
        packets.append({
            'rank': x['rank'], 'slug': base_slug, 'id': x.get('id', ''),
            'micro_topic': mt, 'subject': x['subject'], 'topic': x['topic'],
            'skill_group': x.get('skill_group', ''),
            'tier': x.get('study_tier', ''),
            'expected_marks': x.get('expected_marks'), 'p_my_shift': x.get('p_my_shift'),
            'pct_mcq': x.get('pct_mcq'), 'pct_msq': x.get('pct_msq'), 'pct_nat': x.get('pct_nat'),
            'hist_questions': x.get('hist_questions'), 'last_seen': x.get('last_seen'),
            'trend': x.get('trend'), 'years': sorted({int(r['year']) for r in qs if r.get('year')}),
            'n_pyq': len(qs), 'pyqs': pyqs,
        })
    out = ROOT / 'learning' / 'out' / 'topic_packets.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    json.dump(packets, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('packets:', len(packets), '->', out)
    assert len(packets) == 200, len(packets)
    assert len({p['slug'] for p in packets}) == 200, 'slug collision'
    return packets


if __name__ == '__main__':
    build()
