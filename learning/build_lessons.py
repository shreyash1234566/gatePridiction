"""Compile raw Groq lessons + the research difficulty model into the site-ready corpus.

Difficulty model: learning/research/04_difficulty_and_study_time.md
  - item demand d_q (Bloom/DoK heuristic, cue families + floors + bonuses)
  - D = mean demand, C = concept load, s2 = 2-mark share, F = format/stakes, V = unpredictability
  - LD_raw = 100*(0.70 D + 0.20 C + 0.10 s2)
  - ED_raw = 100*(0.55 D + 0.30 F + 0.15 V)
  - subject empirical-Bayes pooling kappa=2, then percentile within the 200 -> 1..5 quintile
  - exam-ready minutes B = clip(5*round((20 + 0.6*P_LD + 0.4*P_ED)/5), 30, 120)
  - split 50% first pass / 25% retrieval / 25% PYQ
"""
import json, re, sys, math, shutil, hashlib, random
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'learning' / 'out'
SITE = ROOT / 'focus-flow' / 'src' / 'data' / 'learn'
SITE.mkdir(parents=True, exist_ok=True)

Q = json.load(open(ROOT / 'Q.json', encoding='utf-8'))
RECS = Q if isinstance(Q, list) else Q['questions']
PACKETS = json.load(open(OUT / 'topic_packets.json', encoding='utf-8'))
RAW = {}
for line in open(OUT / 'lessons_raw.jsonl', encoding='utf-8'):
    try:
        r = json.loads(line)
        RAW[r['slug']] = r
    except Exception:
        pass
FORECAST = {m['micro_topic']: m for m in json.load(
    open(ROOT / 'elite_predictions_2027.json', encoding='utf-8'))['micro_topic_predictions']}

LABS = ['recursion', 'pipeline', 'cache', 'probability', 'graph', 'logic', 'os', 'automata', 'generic']
STOP = set('a an the of and or in on for to with by from is are be as at that this these those its their which what when where how does do not if then than into such other'.split())

# ---- cue families (highest priority first) ----
CREATE_RE = re.compile(r'\b(design|construct|propose|synthesi[sz]e|give an? algorithm|write an? algorithm|give a recurrence)\b', re.I)
ANALYSE_RE = re.compile(
    r'\b(prove|derive|compare|why|minimum|maximum|optimal|undecidable|regular|context[- ]free|'
    r'recursion|recursive|call[- ]stack|which of the following statements|'
    r'statements? (is|are) (true|correct)|which (is|are) true|true or false)\b', re.I)
APPLY_RE = re.compile(
    r'\b(compute|find|determine|trace|output|number of|value|probability|matrix|eigen|'
    r'calculate|evaluate|count|sum|how many|what is|which is)\b', re.I)
REMEMBER_RE = re.compile(r'\b(define|state|list|identify|match|called|role|full form|stands for)\b', re.I)
FORMAL_RE = re.compile(r'[=<>≤≥→∈∑∫λ∀∃]|f\(x\)|O\(|log_?2|\bO\(n')
CODE_RE = re.compile(r'\b(int|void|char|float|struct|return|for\s*\(|while\s*\(|if\s*\(|#include|printf|malloc)\b', re.I)
MULTI_RE = re.compile(r'which of the following statements|statements? (is|are) (true|correct)|which (is|are) true|true or false|\b(I|II|III) (and|only)\b', re.I)


def item_demand(q):
    txt = str(q.get('question_text') or '')
    low = txt.lower()
    if CREATE_RE.search(low):
        b = 0.70
    elif ANALYSE_RE.search(low):
        b = 0.55
    elif APPLY_RE.search(low):
        b = 0.35
    elif REMEMBER_RE.search(low):
        b = 0.10
    else:
        b = 0.20
    is_code = bool(CODE_RE.search(txt))
    is_formal = bool(FORMAL_RE.search(txt))
    is_multi = bool(MULTI_RE.search(low)) or q.get('question_type') == 'MSQ'
    is_msq = q.get('question_type') == 'MSQ'
    if is_code or is_formal:
        b = max(b, 0.35)
    if is_multi:
        b = max(b, 0.55)
    d = b + 0.08 * (int(is_code) + int(is_msq) + int(is_formal or is_multi)) \
          + 0.05 * (int(q.get('question_type') == 'NAT') + int(str(q.get('marks')) == '2') + int(len(txt) > 300))
    return min(1.0, d)


def chunks(label):
    base = label
    f = len([x for x in re.split(r'[;,/&]|\band\b', base) if x.strip()])
    w = len([t for t in re.findall(r"[A-Za-z0-9]+", base.lower()) if t not in STOP])
    C = min(1.0, max(0.0, (f - 1) / 4.0 + w / 40.0))
    return f, w, C


def infer_lab(p):
    """Map each of the 200 topics to the one interactive lab that genuinely fits it.

    Deliberately conservative: a widget that does not teach the exact skill is worse
    than no widget, so unmatched topics get only the ConceptBoard.
    Every 3D/2D lab below is a parameter-playground the student can manipulate.
    """
    t = p['micro_topic'].lower()
    if t.startswith('recursion:'):
        return 'recursion'
    # Only the two topics the pipeline cycle-diagram lab actually teaches.
    if 'pipeline speedup' in t or 'instruction pipelining' in t:
        return 'pipeline'
    # Address-split lab only where the lesson is about tag/index/offset / set mapping.
    if any(k in t for k in ('cache block', 'direct mapped cache', 'set-associative cache')):
        return 'cache'
    # Bayes grid only for probability topics (not counting / permutations).
    if ('permutations' not in t) and any(k in t for k in ('probability', 'bayes', 'sample space', 'independent and dependent events')):
        return 'probability'
    if t.startswith('depth-first search') or t.startswith('breadth-first search'):
        return 'graph'
    if any(k in t for k in ('logic gates', 'boolean algebra', 'boolean function',
                             'canonical forms', 'propositional logic')):
        return 'logic'
    if 'number base conversion' in t:
        return 'numberbase'
    # The page-replacement lab offers FIFO and LRU; the LRU lesson is the exact match.
    if 'lru page replacement' in t:
        return 'os'
    if 'deterministic finite automata' in t:
        return 'automata'
    return 'generic'


DIFF_LABEL = {1: 'Light', 2: 'Moderate', 3: 'Substantial', 4: 'Hard', 5: 'Very hard'}

# ---------- pass 1: per-topic features ----------
rows = []
missing = []
for p in PACKETS:
    r = RAW.get(p['slug'])
    if not r:
        missing.append(p['slug'])
        continue
    L = dict(r['lesson'])
    f = FORECAST.get(p['micro_topic'], {})
    qs = [x for x in RECS if x['micro_topic'] == p['micro_topic']]
    demands = [item_demand(x) for x in qs] or [0.2]
    D = sum(demands) / len(demands)
    n = len(qs)
    s2 = sum(int(str(x.get('marks')) == '2') for x in qs) / max(n, 1)
    hist_marks = f.get('hist_marks')
    if hist_marks is not None and n:
        s2 = max(0.0, min(1.0, hist_marks / n - 1.0))
    m = (p.get('pct_msq') or 0) / 100.0
    t = (p.get('pct_nat') or 0) / 100.0
    F = min(1.0, max(0.0, (0.45 * s2 + 0.30 * m + 0.25 * t) / 0.75))
    age = max(0, 2027 - (p.get('last_seen') or 2027))
    V = min(1.0, 0.40 * (1 if (p.get('trend') or 'Stable') != 'Stable' else 0)
            + 0.20 * min(age, 10) / 10.0
            + 0.40 * (1 - math.log(1 + n) / math.log(22)))
    _, w, C = chunks(p['micro_topic'])
    LD_raw = 100 * (0.70 * D + 0.20 * C + 0.10 * s2)
    ED_raw = 100 * (0.55 * D + 0.30 * F + 0.15 * V)
    rows.append({
        'packet': p, 'lesson': L, 'D': D, 'C': C, 'F': F, 'V': V, 's2': s2, 'n': n,
        'LD_raw': LD_raw, 'ED_raw': ED_raw, 'labKind': infer_lab(p),
    })

print('loaded lessons:', len(rows), 'missing:', len(missing), missing[:5])

# ---------- subject EB pooling kappa=2 ----------
by_subject = {}
for r in rows:
    by_subject.setdefault(r['packet']['subject'], []).append(r)
for subj, rs in by_subject.items():
    muLD = sum(x['LD_raw'] for x in rs) / len(rs)
    muED = sum(x['ED_raw'] for x in rs) / len(rs)
    for x in rs:
        k = 2
        x['LD'] = (x['n'] * x['LD_raw'] + k * muLD) / (x['n'] + k)
        x['ED'] = (x['n'] * x['ED_raw'] + k * muED) / (x['n'] + k)

# ---------- percentile within the 200 ----------
def percentile(vals, v):
    lt = sum(1 for z in vals if z < v)
    eq = sum(1 for z in vals if z == v)
    return round(100 * (lt + 0.5 * eq) / len(vals))

ld_vals = [x['LD'] for x in rows]
ed_vals = [x['ED'] for x in rows]
for x in rows:
    x['PLD'] = percentile(ld_vals, x['LD'])
    x['PED'] = percentile(ed_vals, x['ED'])
    x['L'] = min(5, 1 + x['PLD'] // 20)
    x['E'] = min(5, 1 + x['PED'] // 20)
    x['B'] = int(max(30, min(120, 5 * round((20 + 0.60 * x['PLD'] + 0.40 * x['PED']) / 5))))
    fp = int(5 * round(0.50 * x['B'] / 5))
    ret = int(5 * round(0.25 * x['B'] / 5))
    x['split'] = {'firstPass': fp, 'retrieval': ret, 'pyq': x['B'] - fp - ret}

# ---------- compile ----------
lessons = []
for x in rows:
    p, L = x['packet'], x['lesson']
    if x['L'] - x['E'] >= 2:
        note = 'Slow to learn, predictable once drilled.'
    elif x['L'] - x['E'] <= -2:
        note = 'Quick to learn, risky under time.'
    else:
        note = 'Learn time and exam difficulty are aligned.'
    enriched = {
        'id': p.get('id') or '', 'slug': p['slug'], 'rank': p['rank'],
        'title': p['micro_topic'], 'subject': p['subject'], 'topic': p['topic'],
        'skillGroup': p['skill_group'], 'tier': p['tier'],
        'section': 'GA' if p['subject'] == 'General Aptitude' else 'CS',
        'expectedMarks': p['expected_marks'], 'pMyShift': p['p_my_shift'],
        'pctMcq': p['pct_mcq'], 'pctMsq': p['pct_msq'], 'pctNat': p['pct_nat'],
        'histQuestions': p['hist_questions'], 'lastSeen': p['last_seen'],
        'trend': p['trend'], 'years': p['years'], 'nPyq': p['n_pyq'],
        'learnDifficulty': x['L'], 'learnLabel': DIFF_LABEL[x['L']], 'learnPercentile': x['PLD'],
        'examDifficulty': x['E'], 'examLabel': DIFF_LABEL[x['E']], 'examPercentile': x['PED'],
        'difficultyNote': note,
        'examReadyMinutes': x['B'], 'timeSplit': x['split'],
        'demand': round(x['D'], 3), 'conceptLoad': round(x['C'], 3),
        'provisional': x['n'] < 4,
        'labKind': x['labKind'],
        # content
        'bigIdea': L['big_idea'], 'whyItMatters': L['why_it_matters'],
        'prereqs': L['prereqs'], 'steps': L['steps'], 'terms': L['terms'],
        'formula': L.get('formula'), 'traps': L['traps'], 'examLens': L['exam_lens'],
        'difficultyWhy': L['difficulty_why'], 'memoryHook': L['memory_hook'],
        'workedExample': L['worked_example'], 'quickCheck': L['quick_check'],
        'pyqs': p['pyqs'],
    }
    # Deterministic option shuffle (seeded by slug) so the correct answer is not
    # biased toward one position. Safe because explanations never name option
    # letters or ordinal positions (enforced by repair_quickchecks + tests).
    qc = enriched['quickCheck']
    if isinstance(qc.get('options'), list) and len(qc['options']) == 4 and isinstance(qc.get('answer_index'), int):
        seed = int(hashlib.sha256(('balance:' + p['slug']).encode()).hexdigest()[:12], 16)
        order = [0, 1, 2, 3]
        random.Random(seed).shuffle(order)
        enriched['quickCheck'] = {
            **qc,
            'options': [qc['options'][i] for i in order],
            'answer_index': order.index(qc['answer_index']),
        }
    lessons.append(enriched)

lessons.sort(key=lambda z: z['rank'])

manifest = [{
    'id': z['id'], 'slug': z['slug'], 'rank': z['rank'], 'title': z['title'],
    'subject': z['subject'], 'topic': z['topic'], 'tier': z['tier'], 'section': z['section'],
    'learnDifficulty': z['learnDifficulty'], 'examDifficulty': z['examDifficulty'],
    'minutes': z['examReadyMinutes'], 'expectedMarks': z['expectedMarks'],
    'labKind': z['labKind'], 'hook': z['bigIdea'][:150],
} for z in lessons]

json.dump(lessons, open(OUT / 'lessons_full.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump(manifest, open(OUT / 'lessons_manifest.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
shutil.copy(OUT / 'lessons_full.json', SITE / 'lessons_full.json')
shutil.copy(OUT / 'lessons_manifest.json', SITE / 'lessons_manifest.json')

from collections import Counter
print('learn difficulty:', dict(sorted(Counter(z['learnDifficulty'] for z in lessons).items())))
print('exam difficulty :', dict(sorted(Counter(z['examDifficulty'] for z in lessons).items())))
print('labs:', dict(Counter(z['labKind'] for z in lessons)))
print('total exam-ready minutes:', sum(z['examReadyMinutes'] for z in lessons),
      '= %.1f h' % (sum(z['examReadyMinutes'] for z in lessons) / 60))
print('size full:', (OUT / 'lessons_full.json').stat().st_size,
      '| manifest:', (OUT / 'lessons_manifest.json').stat().st_size)
for z in lessons[:3]:
    print(' sample:', z['rank'], z['title'][:45], 'L', z['learnDifficulty'], 'E', z['examDifficulty'], z['examReadyMinutes'], 'min')
if missing:
    sys.exit(2)
