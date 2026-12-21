"""Independent cross-family verification of every quick-check answer key.

Generator = openai/gpt-oss-120b (OpenAI). Verifier = qwen/qwen3.8-27b (Alibaba).
A disagreement is not automatically a fix — it is written to
out/quickcheck_verification.json for manual adjudication.
"""
import json, sys, time, threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_lessons as G

sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'learning' / 'out'

lessons = json.load(open(OUT / 'lessons_full.json', encoding='utf-8'))

SYS = ("You are an independent, meticulous GATE Computer Science examiner. "
       "Solve the multiple-choice question yourself from scratch. Then decide whether the marked option is the correct answer. "
       "Check arithmetic carefully and consider whether the question is ambiguous. "
       "Reply ONLY with JSON: {\"is_correct\": true, \"correct_index\": 0, \"issue\": \"\"}. "
       "`correct_index` is 0-3 (the option YOU believe is right). `issue` is a short reason if is_correct is false or ambiguous, else empty.")


def user_prompt(x):
    qc = x['quickCheck']
    opts = '\n'.join(f'{chr(65+i)}. {o}' for i, o in enumerate(qc['options']))
    return (f"TOPIC: {x['subject']} > {x['topic']} > {x['title']}\n"
            f"QUESTION: {qc['question']}\nOPTIONS:\n{opts}\n\n"
            f"MARKED ANSWER: option {chr(65+qc['answer_index'])} (index {qc['answer_index']}): {qc['options'][qc['answer_index']]}\n"
            f"Is the marked answer correct? Reply with JSON only.")


env = G.load_env()
keys = [env[f'GROQ_API_KEY_{i}'] for i in range(1, 6) if env.get(f'GROQ_API_KEY_{i}')]
lock = threading.Lock()
queue = list(range(len(lessons)))
results = {}
errors = []


def validate(o):
    if not isinstance(o, dict):
        return ['not dict']
    e = []
    if not isinstance(o.get('is_correct'), bool):
        e.append('is_correct bool')
    ci = o.get('correct_index')
    if not isinstance(ci, int) or ci not in (0, 1, 2, 3):
        e.append('correct_index')
    return e


def worker(wid):
    key = keys[wid % len(keys)]
    pacer = G.KeyPacer()
    while True:
        with lock:
            if not queue:
                return
            idx = queue.pop(0)
        x = lessons[idx]
        msgs = [{'role': 'system', 'content': SYS}, {'role': 'user', 'content': user_prompt(x)}]
        got = False
        for attempt in range(4):
            pacer.wait_for(1600)
            try:
                d = G.call_groq(key, 'qwen/qwen3.8-27b', msgs, max_tokens=900, reasoning_effort=None)
                pacer.record((d.get('usage') or {}).get('total_tokens') or 0)
                txt = d['choices'][0]['message']['content']
                o = json.loads(txt)
                errs = validate(o)
                if errs:
                    print(f'[{wid}] bad verifier output {x["slug"]}: {errs}', flush=True)
                    continue
                with lock:
                    results[x['slug']] = o
                    if not o['is_correct']:
                        print(f'DISAGREE {x["slug"]}: marked {x["quickCheck"]["answer_index"]} -> verifier {o["correct_index"]} | {o.get("issue","")[:80]}', flush=True)
                got = True
                break
            except G.RateLimited as e:
                time.sleep(e.retry_after)
            except G.ApiError as e:
                print(f'[{wid}] api error {e.code}: {str(e)[:120]}', flush=True)
                time.sleep(3)
            except Exception as e:
                print(f'[{wid}] err {type(e).__name__}: {str(e)[:120]}', flush=True)
                time.sleep(2)
        if not got:
            with lock:
                errors.append(x['slug'])
                print(f'[{wid}] could not verify {x["slug"]}', flush=True)


threads = [threading.Thread(target=worker, args=(i,)) for i in range(min(5, len(keys)))]
for t in threads:
    t.start()
for t in threads:
    t.join()

json.dump({'results': results, 'errors': errors}, open(OUT / 'quickcheck_verification.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

agree = sum(1 for s, o in results.items() if o['is_correct'])
disagree = [(s, o) for s, o in results.items() if not o['is_correct']]
print(f'\nverified={len(results)} agree={agree} disagree={len(disagree)} errors={len(errors)}')
for s, o in disagree:
    x = next(z for z in lessons if z['slug'] == s)
    print('-', s, '| marked', x['quickCheck']['answer_index'], '| verifier', o['correct_index'], '|', str(o.get('issue', ''))[:140])
