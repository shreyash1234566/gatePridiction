import json, sys, re
from collections import Counter
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(r'E:\GATE PRIDICTION')
L = json.load(open(ROOT / 'learning/out/lessons_full.json', encoding='utf-8'))
MAN = json.load(open(ROOT / 'learning/out/lessons_manifest.json', encoding='utf-8'))
P = json.load(open(ROOT / 'learning/out/topic_packets.json', encoding='utf-8'))

print('lessons:', len(L), '| manifest:', len(MAN), '| packets:', len(P))
ids = [x['id'] for x in L]; slugs = [x['slug'] for x in L]
print('unique ids:', len(set(ids)), '| unique slugs:', len(set(slugs)))
print('ids match forecast top200 ids:', set(ids) == {m['id'] for m in json.load(open(ROOT/'elite_predictions_2027.json',encoding='utf-8'))['micro_topic_predictions'] if m.get('in_top_200')})
print('ranks 1..200:', sorted(x['rank'] for x in L) == list(range(1, 201)))

errs = []
for x in L:
    if not x['title'] or len(x['bigIdea'].split()) < 5: errs.append((x['slug'], 'bigIdea'))
    if not (3 <= len(x['prereqs']) <= 7): errs.append((x['slug'], 'prereqs n=%d' % len(x['prereqs'])))
    if not (4 <= len(x['steps']) <= 8): errs.append((x['slug'], 'steps n=%d' % len(x['steps'])))
    if not (2 <= len(x['terms']) <= 7): errs.append((x['slug'], 'terms n=%d' % len(x['terms'])))
    if not (2 <= len(x['traps']) <= 5): errs.append((x['slug'], 'traps n=%d' % len(x['traps'])))
    qc = x['quickCheck']
    if not (isinstance(qc.get('options'), list) and len(qc['options']) == 4): errs.append((x['slug'], 'qc options'))
    if not (isinstance(qc.get('answer_index'), int) and 0 <= qc['answer_index'] <= 3): errs.append((x['slug'], 'qc ans'))
    if not x['workedExample'].get('solution_steps'): errs.append((x['slug'], 'worked steps'))
    if not x.get('formula') and False: pass
print('schema errors:', len(errs), errs[:10])

# content stats
words_steps = [sum(len(s['body'].split()) for s in x['steps']) for x in L]
print('step-body words: min %d median %d max %d mean %.0f' % (min(words_steps), sorted(words_steps)[100], max(words_steps), sum(words_steps)/len(words_steps)))
prereq_words = [sum(len(p['plain'].split()) for p in x['prereqs']) for x in L]
print('prereq plain words: mean %.0f max %d' % (sum(prereq_words)/len(prereq_words), max(prereq_words)))
print('formula present:', sum(1 for x in L if x.get('formula')), '/', len(L))
print('quick check answer distribution:', Counter(x['quickCheck']['answer_index'] for x in L))
print('quick check with "all of the above":', sum(1 for x in L if any('all of the above' in o.lower() for o in x['quickCheck']['options'])))

# duplicates of quick check question across topics
qs = [x['quickCheck']['question'].strip().lower()[:80] for x in L]
print('duplicate quick-check stems:', len(qs) - len(set(qs)))

# difficulty sanity: print easiest / hardest
def show(name, key, rev=False, n=6):
    print('\n' + name)
    for x in sorted(L, key=lambda z: z[key], reverse=rev)[:n]:
        print('  %s %2d L%d E%d %3dmin | %s' % (('#'+str(x['rank'])).ljust(4), x['examDifficulty'], x['learnDifficulty'], x['examDifficulty'], x['examReadyMinutes'], x['title'][:80]))
show('Hardest (learn) topics:', 'learnDifficulty', True)
show('Easiest (learn) topics:', 'learnDifficulty')
show('Topics needing most minutes:', 'examReadyMinutes', True)

# check subject mix
print('\nsubjects:', dict(Counter(x['subject'] for x in L)))
print('tiers:', dict(Counter(x['tier'].split(':')[0] for x in L)))

# suspicious content: fewer than 4 prereqs, placeholder text
bad = [x['slug'] for x in L if any(k in json.dumps(x).lower() for k in ['lorem ipsum', 'as an ai', 'placeholder', 'todo'])]
print('placeholder-ish:', bad)
