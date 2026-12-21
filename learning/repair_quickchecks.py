"""Repair flawed quick-checks (self-correcting explanations / wrong answer index).

Flags quick-checks whose explanation contains self-correction language, "none match",
or names an option letter that disagrees with answer_index. Regenerates only those
quick-checks with a focused Groq call, then writes them back into lessons_raw.jsonl.
"""
import json, re, sys, time, threading, random
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_lessons as G

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'learning' / 'out'

lessons = json.load(open(OUT / 'lessons_full.json', encoding='utf-8'))

BAD = re.compile(r'none (of the|match)|none match|no option|not (listed|among|in the options)|no match|'
                 r'not in the choices|none of these|\bwait[,:]|\bcorrection\b|\bactually\b|'
                 r'does not match|not match(ing)? (any|the) option|i think|not sure', re.I)
LETTER = re.compile(r'option\s*[:\-]?\s*[\(\[]?([A-D])[\)\]]?', re.I)
# any other mention of an option letter ("Options A, C are wrong", "B is false", "D is true", "(B) is correct")
OPT_LETTER = re.compile(r'(?<![A-Za-z])[\(\[]?[A-D][\)\]]?\s+(is|are|and|matches?|gives?|wrong|incorrect|correct|fails?|true|false)\b')
ALLNONE = re.compile(r'\b(all|none) of the above\b', re.I)
ORDINAL = re.compile(r'\b(first|second|third|fourth|last)\s+(option|choice)\b', re.I)

flagged = []
for x in lessons:
    qc = x['quickCheck']
    ex = qc.get('explanation', '')
    bad = BAD.search(ex)
    letters = [ord(m.upper()) - 65 for m in LETTER.findall(ex)]
    mismatch = bool(letters) and qc['answer_index'] not in letters and len(set(letters)) == 1
    letter_style = bool(LETTER.search(ex)) or bool(OPT_LETTER.search(ex))
    ordinal = bool(ORDINAL.search(ex))
    allnone = any(ALLNONE.search(o) for o in qc.get('options', []))
    if bad or mismatch or letter_style or allnone or ordinal:
        flagged.append(x['slug'])

print('flagged quick-checks:', len(flagged))
for s in flagged:
    print('  -', s)

if not flagged:
    sys.exit(0)

raw = {}
for line in open(OUT / 'lessons_raw.jsonl', encoding='utf-8'):
    r = json.loads(line)
    raw[r['slug']] = r

REPAIR_SYS = """You are a meticulous GATE Computer Science examiner writing ONE multiple-choice check question for a short beginner micro-lesson.
The lesson summary is provided. Return only a JSON object:
{"question": "<= 35 words", "options": ["plain text", "plain text", "plain text", "plain text"],
 "answer_index": 0, "explanation": "<= 45 words"}
Rules:
- Exactly 4 options, plain text only (NO "A)" / "B." prefixes). Exactly one is unambiguously correct.
- The answer must be computable/decidable from the lesson alone. Verify all arithmetic twice.
- explanation must justify the correct answer (and why a tempting wrong one fails), and must NEVER refer to option letters ("A", "B", "option C") or say "none of the options".
- No "all of the above" / "both (a) and (b)" options. Vary the answer position; do not always use index 0.
- Do not repeat the lesson's existing question verbatim; make a fresh, small, clean check."""


def user_prompt(x, qc):
    return f"""TOPIC: {x['subject']} > {x['topic']} > {x['title']}
BIG IDEA: {x['bigIdea']}
PREREQUISITES: {'; '.join(p['term'] + ': ' + p['plain'] for p in x['prereqs'])}
STEPS:
{chr(10).join('- ' + s['title'] + ': ' + s['body'] for s in x['steps'])}
KEY TERMS: {'; '.join(t['term'] + ': ' + t['meaning'] for t in x['terms'])}
FORMULA: {x.get('formula') or 'none'}
EXAM LENS: {x['examLens']}

PREVIOUS (flawed) QUESTION: {qc.get('question')}
OPTIONS: {qc.get('options')}
ANSWER INDEX: {qc.get('answer_index')}
EXPLANATION: {qc.get('explanation')}

Write one clean replacement check question now."""


env = G.load_env()
keys = [env[f'GROQ_API_KEY_{i}'] for i in range(1, 6) if env.get(f'GROQ_API_KEY_{i}')]
lock = threading.Lock()
queue = list(flagged)
repairs = {}


def validate_qc(o):
    e = []
    if not isinstance(o, dict):
        return ['not dict']
    if not isinstance(o.get('question'), str) or len(o['question'].split()) < 4:
        e.append('question')
    opts = o.get('options')
    if not isinstance(opts, list) or len(opts) != 4:
        e.append('options')
    else:
        for p in opts:
            if not isinstance(p, str) or not p.strip() or len(p) > 120:
                e.append('bad option')
    ai = o.get('answer_index')
    if not isinstance(ai, int) or ai not in (0, 1, 2, 3):
        e.append('answer_index')
    ex = o.get('explanation')
    if not isinstance(ex, str) or len(ex.split()) < 5:
        e.append('explanation')
    elif re.search(r'\boption\s+[A-D]\b|\bchoice\s+[A-D]\b', ex, re.I):
        e.append('explanation references option letter')
    return e


def worker(wid):
    key = keys[wid % len(keys)]
    pacer = G.KeyPacer()
    while True:
        with lock:
            if not queue:
                return
            slug = queue.pop(0)
        x = next(z for z in lessons if z['slug'] == slug)
        msgs = [{'role': 'system', 'content': REPAIR_SYS}, {'role': 'user', 'content': user_prompt(x, x['quickCheck'])}]
        for attempt in range(4):
            pacer.wait_for(2200)
            try:
                d = G.call_groq(key, 'openai/gpt-oss-120b', msgs)
                pacer.record((d.get('usage') or {}).get('total_tokens') or 0)
                o = json.loads(d['choices'][0]['message']['content'])
                errs = validate_qc(o)
                if errs:
                    print(f'[{wid}] {slug}: retry {errs}', flush=True)
                    msgs.append({'role': 'assistant', 'content': json.dumps(o)[:3000]})
                    msgs.append({'role': 'user', 'content': 'Failed validation: ' + '; '.join(errs) + '. Return corrected JSON only.'})
                    continue
                with lock:
                    repairs[slug] = {'question': o['question'].strip(), 'options': [q.strip() for q in o['options']],
                                     'answer_index': o['answer_index'], 'explanation': o['explanation'].strip()}
                    print(f'[{wid}] repaired {slug}', flush=True)
                break
            except G.RateLimited as ex:
                time.sleep(ex.retry_after)
            except G.ApiError as ex:
                print(f'[{wid}] api {ex.code}', flush=True)
                time.sleep(3)
            except Exception as ex:
                print(f'[{wid}] err {type(ex).__name__}: {str(ex)[:100]}', flush=True)
                time.sleep(2)
        else:
            print(f'[{wid}] GAVE UP {slug}', flush=True)


threads = [threading.Thread(target=worker, args=(i,)) for i in range(min(5, len(keys)))]
for t in threads:
    t.start()
for t in threads:
    t.join()

print('repaired:', len(repairs), 'of', len(flagged))
json.dump(repairs, open(OUT / 'quickcheck_repairs.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# write back into raw jsonl
if repairs:
    lines = []
    for line in open(OUT / 'lessons_raw.jsonl', encoding='utf-8'):
        r = json.loads(line)
        if r['slug'] in repairs:
            r['lesson']['quick_check'] = repairs[r['slug']]
            r['quickcheck_repaired'] = True
        lines.append(json.dumps(r, ensure_ascii=False))
    open(OUT / 'lessons_raw.jsonl', 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('raw jsonl updated')
