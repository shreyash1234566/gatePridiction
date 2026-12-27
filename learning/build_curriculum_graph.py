"""Build the Curriculum Knowledge Graph (Graph A of AI_WHITEBOARD_TUTOR_PLAN.md).

Deterministic — no LLM. Reads the finished lessons + question bank and writes:

    learning/out/curriculum_graph.json
    learning/out/curriculum_graph.stats.json
    focus-flow/src/data/tutor/curriculum_graph.json   (site copy)

Node types: subject, topic, skill_group, micro_topic, step, term, pitfall, pyq
Edges: contains (hierarchy), has_step, next (step chain), requires (prereq term,
ordered by lesson.prereqs index), defines (glossary term), has_pitfall,
tested_by (PYQ -> micro_topic).

The graph records objective propositions only. It never stores learner ability
(see LearnHarness's graph design, docs/architecture.md "Knowledge graph and imports").
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "learning" / "out"
SITE = ROOT / "focus-flow" / "src" / "data" / "tutor"
SITE.mkdir(parents=True, exist_ok=True)

sys.stdout.reconfigure(encoding="utf-8")


def slug(s: str) -> str:
    x = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return re.sub(r"-+", "-", x) or "x"


def norm_term(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).strip().lower())


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


def main() -> None:
    lessons = json.load(open(OUT / "lessons_full.json", encoding="utf-8"))
    q = json.load(open(ROOT / "Q.json", encoding="utf-8"))
    recs = q if isinstance(q, list) else q["questions"]

    assert len(lessons) == 200, f"expected 200 lessons, got {len(lessons)}"
    titles = {l["title"] for l in lessons}
    title_to_id = {l["title"]: l["id"] for l in lessons}

    nodes: list[dict] = []
    edges: list[dict] = []
    node_ids: set[str] = set()

    def add_node(n: dict) -> None:
        if n["id"] in node_ids:
            return
        node_ids.add(n["id"])
        nodes.append(n)

    def add_edge(s: str, t: str, rel: str, **meta) -> None:
        assert s in node_ids, f"edge source missing: {s} ({rel})"
        assert t in node_ids, f"edge target missing: {t} ({rel})"
        e = {"s": s, "t": t, "rel": rel}
        if meta:
            e.update({k: v for k, v in meta.items() if v is not None})
        edges.append(e)

    # ---------------- hierarchy nodes ----------------
    subjects = sorted({l["subject"] for l in lessons})
    topics = sorted({(l["subject"], l["topic"]) for l in lessons})
    groups = sorted({(l["subject"], l["topic"], l.get("skillGroup", "")) for l in lessons if l.get("skillGroup")})

    subj_id = {s: f"subject:{slug(s)}" for s in subjects}
    topic_id = {(s, t): f"topic:{slug(s)}::{slug(t)}" for s, t in topics}
    group_id = {(s, t, g): f"skill_group:{slug(s)}::{slug(t)}::{slug(g)}" for s, t, g in groups}

    for s in subjects:
        add_node({"id": subj_id[s], "type": "subject", "label": s, "source": "lessons_full.json"})
    for s, t in topics:
        add_node({"id": topic_id[(s, t)], "type": "topic", "label": t, "subject": s})
        add_edge(subj_id[s], topic_id[(s, t)], "contains")
    for s, t, g in groups:
        add_node({"id": group_id[(s, t, g)], "type": "skill_group", "label": g, "subject": s, "topic": t})
        add_edge(topic_id[(s, t)], group_id[(s, t, g)], "contains")

    # ---------------- terms (merge prereq terms + glossary terms by normalized text) ----------------
    term_label: dict[str, str] = {}
    for l in lessons:
        for p in l.get("prereqs", []):
            k = norm_term(p["term"])
            term_label.setdefault(k, p["term"].strip())
        for t in l.get("terms", []):
            k = norm_term(t["term"])
            term_label.setdefault(k, t["term"].strip())
    term_id = {k: f"term:{slug(k)}" for k in term_label}
    # ensure canonical ids unique even if two different normalized strings slug alike
    used_tid: Counter = Counter(term_id.values())
    for k, tid in list(term_id.items()):
        if used_tid[tid] > 1:
            term_id[k] = f"{tid}:{sha(k)}"
    for k, label in term_label.items():
        add_node({"id": term_id[k], "type": "term", "label": label, "norm": k})

    # ---------------- micro topics + steps + pitfalls ----------------
    pyq_counter = 0
    for l in lessons:
        mt = l["id"]
        add_node(
            {
                "id": mt,
                "type": "micro_topic",
                "label": l["title"],
                "rank": l["rank"],
                "subject": l["subject"],
                "topic": l["topic"],
                "skillGroup": l.get("skillGroup", ""),
                "learnDifficulty": l.get("learnDifficulty"),
                "examDifficulty": l.get("examDifficulty"),
                "provisional": l.get("provisional"),
                "provenance": f"lessons_full.json#rank={l['rank']}",
            }
        )
        add_edge(group_id[(l["subject"], l["topic"], l.get("skillGroup", ""))], mt, "contains")

        step_ids = []
        for i, s in enumerate(l.get("steps", [])):
            sid = f"step:{mt}:{i}"
            step_ids.append(sid)
            add_node(
                {
                    "id": sid,
                    "type": "step",
                    "label": s["title"],
                    "text": s["body"],
                    "idx": i,
                    "microTopic": mt,
                    "provenance": f"lessons_full.json#rank={l['rank']}.steps[{i}]",
                }
            )
            add_edge(mt, sid, "has_step", i=i)
        for i in range(len(step_ids) - 1):
            add_edge(step_ids[i], step_ids[i + 1], "next")

        for i, p in enumerate(l.get("prereqs", [])):
            add_edge(mt, term_id[norm_term(p["term"])], "requires", i=i)
        for t in l.get("terms", []):
            add_edge(mt, term_id[norm_term(t["term"])], "defines")
        for i, trap in enumerate(l.get("traps", [])):
            pid = f"pitfall:{mt}:{i}"
            add_node(
                {
                    "id": pid,
                    "type": "pitfall",
                    "label": trap,
                    "microTopic": mt,
                    "provenance": f"lessons_full.json#rank={l['rank']}.traps[{i}]",
                }
            )
            add_edge(mt, pid, "has_pitfall", i=i)

    # ---------------- PYQs (all top-200 questions from Q.json) ----------------
    # Only a minority of records carry `question_number` (and a few repeat it), so
    # the stable id is the record's per-paper ordinal in Q.json order.
    paper_seen: dict[str, int] = defaultdict(int)
    for rec in recs:
        if rec.get("micro_topic") not in titles:
            continue
        paper_seen[rec.get("paper_id")] += 1
        pid = f"pyq:{rec.get('paper_id')}:{paper_seen[rec.get('paper_id')]}"
        add_node(
            {
                "id": pid,
                "type": "pyq",
                "label": f"GATE {rec.get('year')} · {rec.get('question_type')} · {rec.get('marks')}M",
                "year": rec.get("year"),
                "qtype": rec.get("question_type"),
                "marks": rec.get("marks"),
                "answer": rec.get("answer"),
                "paperId": rec.get("paper_id"),
                "text": str(rec.get("question_text", ""))[:400],
            }
        )
        add_edge(pid, title_to_id[rec["micro_topic"]], "tested_by")
        pyq_counter += 1

    # ---------------- asserts / counts ----------------
    types = Counter(n["type"] for n in nodes)
    rels = Counter(e["rel"] for e in edges)
    assert types["micro_topic"] == 200, types
    assert types["step"] == 1056, types
    assert types["pitfall"] == 464, types
    assert types["pyq"] == 1288, types
    assert rels["requires"] == 985, rels
    assert rels["defines"] == 794, rels
    assert rels["has_step"] == 1056, rels
    assert rels["tested_by"] == 1288, rels
    assert len(node_ids) == len(nodes), "duplicate node ids"
    # every edge endpoint exists
    idset = {n["id"] for n in nodes}
    for e in edges:
        assert e["s"] in idset and e["t"] in idset, e
    # no orphan micro topics: every MT has at least one step and at least one term/pitfall/pyq edge
    outdeg = Counter(e["s"] for e in edges)
    without = [n["id"] for n in nodes if n["type"] == "micro_topic" and outdeg[n["id"]] == 0]
    assert not without, without

    stats = {
        "nodes": len(nodes),
        "edges": len(edges),
        "by_type": dict(sorted(types.items())),
        "by_relation": dict(sorted(rels.items())),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    graph = {
        "v": 1,
        "name": "GATE CS 2027 @200 Curriculum Knowledge Graph",
        "generated_at": stats["generated_at"],
        "source": "lessons_full.json (200 lessons) + Q.json (1,288 top-200 PYQs)",
        "counts": {"nodes": len(nodes), "edges": len(edges), "by_type": stats["by_type"], "by_relation": stats["by_relation"]},
        "nodes": nodes,
        "edges": edges,
    }
    json.dump(graph, open(OUT / "curriculum_graph.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(stats, open(OUT / "curriculum_graph.stats.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    (SITE / "curriculum_graph.json").write_text(json.dumps(graph, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    print(f"\nwrote {OUT / 'curriculum_graph.json'} ({((OUT / 'curriculum_graph.json').stat().st_size / 1e6):.2f} MB) -> site copy")


if __name__ == "__main__":
    main()
