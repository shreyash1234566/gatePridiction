"""Build the compact server context packs for the AI Whiteboard Tutor (P3).

Reads learning/out/lessons_full.json and writes:

    focus-flow/src/data/tutor/lesson_packs.json   200 topics, keyed by micro-topic id
    focus-flow/src/data/tutor/pilot_topics.json   the 5 P3 pilot topics

The pack is the "permission slip" the API sends to the model: big idea, why it
matters, prerequisite terms, the ordered reasoning steps (propositions), glossary,
formula, pitfalls, worked example, quick check and the linked GATE PYQs.
Deterministic; no LLM; no learner data. Re-run after lessons change:

    python -X utf8 learning/build_tutor_packs.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LESSONS = ROOT / "learning" / "out" / "lessons_full.json"
SITE = ROOT / "focus-flow" / "src" / "data" / "tutor"
PILOT_RANKS = (1, 3, 4, 20, 24)

KEEP = [
    "id", "slug", "rank", "title", "subject", "topic", "skillGroup", "labKind",
    "learnDifficulty", "bigIdea", "whyItMatters", "prereqs", "steps", "terms",
    "formula", "traps", "workedExample", "quickCheck", "pyqs",
]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    lessons = json.loads(LESSONS.read_text(encoding="utf-8"))
    assert len(lessons) == 200, f"expected 200 lessons, got {len(lessons)}"
    lessons.sort(key=lambda x: x["rank"])

    packs: dict[str, dict] = {}
    for l in lessons:
        pack = {k: l.get(k) for k in KEEP}
        # Keep PYQ objects lean (year/type/marks/text/answer keys matter to checks).
        pack["pyqs"] = [
            {k: p.get(k) for k in ("year", "type", "marks", "text", "choices", "answer") if k in p}
            for p in (l.get("pyqs") or [])
        ]
        packs[l["id"]] = pack

    SITE.mkdir(parents=True, exist_ok=True)
    out = SITE / "lesson_packs.json"
    out.write_text(json.dumps(packs, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    pilots = [
        {"id": l["id"], "rank": l["rank"], "title": l["title"], "topic": l["topic"], "subject": l["subject"]}
        for l in lessons
        if l["rank"] in PILOT_RANKS
    ]
    (SITE / "pilot_topics.json").write_text(json.dumps(pilots, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"packs: {len(packs)} topics, {out.stat().st_size / 1e6:.2f} MB")
    print("pilots:")
    for p in pilots:
        print(f"  #{p['rank']} {p['id']} {p['title']}")
    for p in pilots:
        pack = packs[p["id"]]
        print(f"  pack #{p['rank']}: steps={len(pack['steps'])} prereqs={len(pack['prereqs'])} "
              f"terms={len(pack['terms'])} traps={len(pack['traps'])} pyqs={len(pack['pyqs'])}")


if __name__ == "__main__":
    main()
