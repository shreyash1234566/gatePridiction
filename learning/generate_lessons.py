"""Generate a compact, beginner-first micro-lesson for each of the 200 @200 topics.

Provider: Groq OpenAI-compatible chat completions (free tier), using the keys in ../.env.
Resumable: every successful lesson is appended to out/lessons_raw.jsonl and skipped on re-run.

Usage:
  python learning/generate_lessons.py --workers 5
  python learning/generate_lessons.py --limit 3 --only recursion-base-case-recursive-case-and-call-stack-tracing
"""
import argparse, json, os, re, sys, threading, time, random, urllib.request, urllib.error
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'learning' / 'out'
OUT.mkdir(parents=True, exist_ok=True)

sys.stdout.reconfigure(encoding='utf-8')

LAB_KINDS = ['recursion', 'pipeline', 'cache', 'probability', 'graph', 'logic', 'os', 'automata', 'generic']

SYSTEM = """You are an expert GATE Computer Science teacher. You write short, crystal-clear micro-lessons for a total beginner who has no teacher and limited time.

STYLE RULES (strict):
1. Simple English. Short sentences. Talk like a patient tutor, not an encyclopedia.
2. Start from ZERO: assume the reader only knows basic school maths and simple programming.
3. CHAIN OF LEARNING: every technical term you use must be explained in plain words the first time it appears. If a definition itself uses a term a beginner may not know, explain that term too (put it in prereqs). Never define a word using itself or another unexplained jargon word.
4. Concrete first, abstract second: start with a tiny worked example or real-life analogy, then state the rule.
5. Accuracy is paramount. Only state standard, correct GATE CS facts. If unsure, leave it out. Do NOT invent statistics, theorem names or formulas.
6. Be concise but complete: no filler, no "in this lesson we will". Every sentence must teach something.
7. Prefer small numbers in examples (2x2 matrices, 4-element arrays, 3-bit addresses).
8. No markdown formatting inside strings. Write formulas in plain text like "Speedup = T_old / T_new".
9. The quick_check must be solvable from the lesson alone, its answer must be correct and unambiguous, and explain why the wrong answers are wrong.

Return ONLY a valid JSON object, no prose, matching EXACTLY this schema:
{
 "big_idea": "2-3 sentences, <=55 words: what this topic is really about in plain words",
 "why_it_matters": "1-2 sentences, <=40 words: where it is used / why GATE asks it",
 "prereqs": [ {"term": "short name", "plain": "<=30 words plain explanation"} ],
   // 4-6 items ordered from easiest to hardest. These are the stepping-stones a beginner must know first.
 "steps": [ {"title": "short title", "body": "30-75 words"} ],
   // 5-7 steps that build from the simplest idea to GATE exam level. Each step may use only ideas introduced earlier (prereqs, earlier steps, terms). Explain WHY, not just WHAT.
 "terms": [ {"term": "term", "meaning": "<=22 words plain definition"} ],
   // 3-6 key vocabulary words the reader will meet in this topic
 "formula": "the single most important formula/rule/method in plain text, or null",
 "traps": ["<=20 words common mistake", "..."],   // 2-4 items
 "exam_lens": "<=45 words: exactly how GATE asks this topic, typical depth and tricky angle",
 "difficulty_why": "<=25 words: what makes this topic easy or hard to learn",
 "memory_hook": "<=22 words: a memorable analogy or mnemonic",
 "worked_example": {"question": "a short concrete question", "solution_steps": ["<=35 words each", "..."], "answer": "final answer"},
   // 2-4 solution steps; SHOULD be based on one of the supplied real GATE PYQs if one is self-contained
 "quick_check": {"question": "one short new question", "options": ["A text", "B text", "C text", "D text"], "answer_index": 0, "explanation": "<=45 words"},
 "lab_kind": "one of: recursion, pipeline, cache, probability, graph, logic, os, automata, generic"
}"""


def load_env():
    env = {}
    for line in open(ROOT / '.env', encoding='utf-8'):
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def build_user_prompt(p):
    pyq_lines = []
    for q in p['pyqs']:
        ch = ' | '.join(q['choices']) if q.get('choices') else ''
        pyq_lines.append(
            f"- [{q['year']} {q['type']} {q['marks']}m] {q['text']}"
            + (f" OPTIONS: {ch}" if ch else '')
            + f" (answer: {q['answer']})"
        )
    yrs = ', '.join(str(y) for y in p['years'])
    return f"""TOPIC PACKET
Subject: {p['subject']}
Topic: {p['topic']}
Skill group: {p['skill_group']}
Micro-topic: {p['micro_topic']}

GATE 2027 forecast (for calibration only): rank #{p['rank']} of 496; expected marks {p['expected_marks']}; probability it appears in one shift {p['p_my_shift']}%.
Question mix in past GATE papers: MCQ {p['pct_mcq']}%, MSQ {p['pct_msq']}%, NAT {p['pct_nat']}%. Total past questions: {p['hist_questions']} (years {yrs}).

REAL GATE PAST QUESTIONS for this exact micro-topic (use them to judge the depth and typical question style; you may use one as the worked_example if it is self-contained):
{chr(10).join(pyq_lines)}

Write the micro-lesson now as a single JSON object."""


class RateLimited(Exception):
    def __init__(self, retry_after=15.0):
        super().__init__('rate limited')
        self.retry_after = retry_after


class ApiError(Exception):
    def __init__(self, code, body):
        super().__init__(f'{code}: {body[:300]}')
        self.code = code


def call_groq(key, model, messages, max_tokens=5000, timeout=150, reasoning_effort='low'):
    payload = {
        'model': model,
        'messages': messages,
        'temperature': 0.35,
        'max_completion_tokens': max_tokens,
        'response_format': {'type': 'json_object'},
    }
    if reasoning_effort:
        payload['reasoning_effort'] = reasoning_effort
    body = json.dumps(payload).encode()
    req = urllib.request.Request('https://api.groq.com/openai/v1/chat/completions', data=body,
        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                 'User-Agent': 'curl/8.5.0', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        txt = e.read().decode('utf-8', 'replace')[:1500]
        if e.code == 429:
            ra = e.headers.get('retry-after') if e.headers else None
            try:
                wait = float(ra) if ra else 15.0
            except Exception:
                wait = 15.0
            raise RateLimited(min(max(wait, 3.0), 60.0))
        raise ApiError(e.code, txt)


class KeyPacer:
    """Per-key token bucket mirror of Groq's 8000 tokens/minute rolling window."""
    LIMIT = 7600
    WINDOW = 62.0

    def __init__(self):
        self.events = []
        self.lock = threading.Lock()

    def wait_for(self, est):
        while True:
            with self.lock:
                now = time.time()
                self.events = [(t, n) for t, n in self.events if now - t < self.WINDOW]
                used = sum(n for _, n in self.events)
                if used + est <= self.LIMIT or not self.events:
                    return
                sleep = min(e[0] + self.WINDOW - now for e in self.events) + 0.6
            time.sleep(max(0.3, min(sleep, 30)))

    def record(self, tokens):
        with self.lock:
            self.events.append((time.time(), tokens))


def validate(obj, p):
    errs = []
    if not isinstance(obj, dict):
        return ['top-level must be an object']
    for k in ('big_idea', 'why_it_matters', 'exam_lens', 'difficulty_why', 'memory_hook'):
        if not isinstance(obj.get(k), str) or len(obj[k].split()) < 3:
            errs.append(f'{k} missing/too short')
    for k in ('prereqs', 'steps', 'terms', 'traps'):
        if not isinstance(obj.get(k), list) or len(obj[k]) < 2:
            errs.append(f'{k} must be a list with >=2 items')
    pr = obj.get('prereqs', [])
    if isinstance(pr, list):
        if not (3 <= len(pr) <= 7):
            errs.append('prereqs must have 3-7 items')
        for x in pr:
            if not isinstance(x, dict) or not x.get('term') or not x.get('plain'):
                errs.append('each prereq needs term and plain'); break
    st = obj.get('steps', [])
    if isinstance(st, list):
        if not (4 <= len(st) <= 8):
            errs.append('steps must have 4-7 items')
        for x in st:
            if not isinstance(x, dict) or not x.get('title') or not x.get('body'):
                errs.append('each step needs title and body'); break
    tr = obj.get('traps', [])
    if isinstance(tr, list):
        if not (2 <= len(tr) <= 5):
            errs.append('traps must have 2-5 items')
        for x in tr:
            if not isinstance(x, str) or len(x.split()) < 4:
                errs.append('each trap must be a short sentence'); break
    for k in ('formula', 'memory_hook', 'difficulty_why', 'exam_lens'):
        pass
    wc = obj.get('worked_example')
    if not isinstance(wc, dict) or not wc.get('question') or not wc.get('answer') \
            or not isinstance(wc.get('solution_steps'), list) or len(wc['solution_steps']) < 2:
        errs.append('worked_example needs question, >=2 solution_steps, answer')
    qc = obj.get('quick_check')
    if not isinstance(qc, dict):
        errs.append('quick_check missing')
    else:
        opts = qc.get('options')
        if not isinstance(opts, list) or len(opts) != 4 or any(not isinstance(o, str) or not o.strip() for o in opts):
            errs.append('quick_check.options must be 4 non-empty strings')
        if not isinstance(qc.get('answer_index'), int) or not (0 <= qc.get('answer_index', -1) <= 3):
            errs.append('quick_check.answer_index must be int 0-3')
        if not qc.get('question') or not qc.get('explanation'):
            errs.append('quick_check needs question and explanation')
    # lab_kind is a soft hint: the frontend/data layer will coerce unknown values to "generic"
    return errs


def word_budget_note(p):
    return p['micro_topic']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=5)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--only', default='')
    ap.add_argument('--model', default='openai/gpt-oss-120b')
    ap.add_argument('--retries', type=int, default=3)
    args = ap.parse_args()

    env = load_env()
    keys = [env[f'GROQ_API_KEY_{i}'] for i in range(1, 6) if env.get(f'GROQ_API_KEY_{i}')]
    packets = json.load(open(OUT / 'topic_packets.json', encoding='utf-8'))
    raw_path = OUT / 'lessons_raw.jsonl'
    done = set()
    if raw_path.exists():
        for line in open(raw_path, encoding='utf-8'):
            try:
                done.add(json.loads(line)['slug'])
            except Exception:
                pass
    todo = [p for p in packets if p['slug'] not in done]
    if args.only:
        todo = [p for p in todo if p['slug'] == args.only]
    if args.limit:
        todo = todo[:args.limit]
    print(f'keys={len(keys)} model={args.model} done={len(done)} todo={len(todo)}', flush=True)
    if not todo:
        return

    lock = threading.Lock()
    queue = list(todo)
    stats = {'ok': 0, 'fail': 0, 'tokens': 0, 'calls': 0}
    stop = threading.Event()
    fail_path = OUT / 'lessons_failed.jsonl'

    def worker(wid):
        key = keys[wid % len(keys)]
        pacer = KeyPacer()
        while not stop.is_set():
            with lock:
                if not queue:
                    return
                p = queue.pop(0)
            if p['slug'] in done:
                continue
            user = build_user_prompt(p)
            messages = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': user}]
            val_left = args.retries
            net_left = 8
            got = False
            while not stop.is_set() and net_left > 0 and not got:
                pacer.wait_for(2500)   # ~prompt 1200 + low-effort completion ~800-1200
                try:
                    d = call_groq(key, args.model, messages)
                    usage = d.get('usage', {}) or {}
                    tok = usage.get('total_tokens') or 0
                    pacer.record(tok)
                    with lock:
                        stats['calls'] += 1
                        stats['tokens'] += tok
                    txt = d['choices'][0]['message']['content']
                    try:
                        obj = json.loads(txt)
                    except Exception:
                        obj = None
                    errs = validate(obj, p) if obj is not None else ['output was not valid JSON']
                    if errs:
                        val_left -= 1
                        with lock:
                            with open(fail_path, 'a', encoding='utf-8') as f:
                                f.write(json.dumps({'slug': p['slug'], 'errs': errs, 'raw': txt[:4000]}, ensure_ascii=False) + '\n')
                        print(f'[{wid}] {p["slug"]}: validation {errs[:2]}', flush=True)
                        if val_left <= 0:
                            break
                        messages.append({'role': 'assistant', 'content': txt[:8000]})
                        messages.append({'role': 'user', 'content': 'Your JSON failed validation: ' + '; '.join(errs) + '. Fix these and re-output the COMPLETE corrected JSON object only. Every key is required.'})
                        continue
                    rec = {'slug': p['slug'], 'id': p.get('id'), 'rank': p['rank'], 'micro_topic': p['micro_topic'],
                           'model': args.model, 'generated_at': datetime.now(timezone.utc).isoformat(),
                           'usage': {'prompt': usage.get('prompt_tokens'), 'completion': usage.get('completion_tokens')},
                           'lesson': obj}
                    with lock:
                        with open(raw_path, 'a', encoding='utf-8') as f:
                            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
                            f.flush(); os.fsync(f.fileno())
                        done.add(p['slug'])
                        stats['ok'] += 1
                        if stats['ok'] % 5 == 0:
                            print(f'  progress ok={stats["ok"]} fail={stats["fail"]} calls={stats["calls"]} tokens={stats["tokens"]} at {datetime.now().strftime("%H:%M:%S")}', flush=True)
                    got = True
                except RateLimited as e:
                    print(f'[{wid}] 429 sleep {e.retry_after:.0f}s', flush=True)
                    time.sleep(e.retry_after)
                    continue  # rate-limit retries never consume validation attempts
                except ApiError as e:
                    net_left -= 1
                    print(f'[{wid}] API error {e.code} {str(e)[:150]}', flush=True)
                    time.sleep(3)
                except Exception as e:
                    net_left -= 1
                    print(f'[{wid}] error on {p["slug"]}: {type(e).__name__}: {str(e)[:150]}', flush=True)
                    time.sleep(2)
            if not got:
                with lock:
                    stats['fail'] += 1
                    print(f'[{wid}] GAVE UP {p["slug"]}', flush=True)

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(min(args.workers, len(keys)))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print('DONE', stats, 'total done=', len(done), flush=True)


if __name__ == '__main__':
    main()
