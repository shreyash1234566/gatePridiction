#!/usr/bin/env python3
"""
GATE CS Closed-Form Era-Aware 4-Level Hierarchical Empirical-Bayes Forecaster (v3)
==================================================================================

Implements Steps 2, 3, and 4 of FIRST_PLAN.md with strict zero future leakage:
  - 4-Level Lossless Hierarchy: Subject -> Topic -> Skill Group (214) -> Atomic MT (529)
  - Exact Dual-Section Conservation: 10.0 GA Qs (15.0 marks) + 55.0 CS Qs (85.0 marks)
  - Minimal Subject Prior (M0_s = 0.5) & Era-Aware Active Exposure (active_window)
  - Child-Count-Proportional Structural Priors & Differential Decay (0.92..0.96)
  - Method-of-Moments Underdispersed Binomial(k_MoM) Appearance Probabilities
  - Conjugate Gamma 90% Credible Intervals
  - Hierarchical Empirical-Bayes Expected Marks Yield (exact 100.0 marks) & %MCQ/MSQ/NAT
  - Individual-Paper Zero-Leakage Walk-Forward Backtest + Bayes-Optimal Oracle Curve
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
from scipy import stats
from scipy.optimize import minimize_scalar
from sklearn.metrics import roc_auc_score


DROPPED_AFTER_2015_SUBJECTS = {
    "Information Systems and Software Engineering",
    "Web Technologies",
}
DROPPED_AFTER_2015_TOPICS = {
    ("Engineering Mathematics", "Numerical Methods (Historical CS)"),
    ("Algorithms", "Computational Complexity (Historical CS)"),
}
ADDED_IN_2021_TOPICS = {
    ("General Aptitude", "Spatial Aptitude"),
}


@dataclass(frozen=True)
class ModelConfig:
    m0_s: float = 0.5
    gamma_s: float = 0.92
    gamma_t: float = 0.94
    gamma_g: float = 0.95
    gamma_m: float = 0.96
    alpha_t: float = 10.0
    alpha_g: float = 6.0
    alpha_m: float = 3.0
    include_dropped_weight: float = 0.0


def is_active_in_year(
    mt: dict[str, Any], year: int, include_dropped_weight: float = 0.0
) -> bool:
    """Exact micro-topic syllabus era window (never drops active_2027 MTs in mixed topics)."""
    subj, topic, status = mt["subject"], mt["topic"], mt["syllabus_status"]
    if (subj, topic) in ADDED_IN_2021_TOPICS:
        return year >= 2021
    if status == "historical_pre2020":
        if subj in DROPPED_AFTER_2015_SUBJECTS or (subj, topic) in DROPPED_AFTER_2015_TOPICS:
            return year <= 2015
        return year <= 2020
    if status == "dropped_in_2027" and year >= 2027:
        return include_dropped_weight > 0.0
    return True


def load_data(
    root: Path, include_dropped_weight: float = 0.0
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    with (root / "Q.json").open("r", encoding="utf-8") as f:
        questions = json.load(f)
    with (root / "golden_taxonomy.json").open("r", encoding="utf-8") as f:
        golden = json.load(f)
    with (root / "taxonomy_metadata.json").open("r", encoding="utf-8") as f:
        meta = json.load(f)

    assert len(questions) == 1690, f"Expected 1690 questions, got {len(questions)}"
    meta_list = meta["micro_topics"]
    assert len(meta_list) == 529, f"Expected 529 micro_topics, got {len(meta_list)}"

    # Cross-check golden_taxonomy.json vs taxonomy_metadata.json
    golden_paths = set()
    for subj, topics in golden.items():
        for topic, payload in topics.items():
            for name in payload["micro_topics"]:
                golden_paths.add((subj, topic, name))
    assert len(golden) == 14, f"Expected 14 subjects, got {len(golden)}"
    assert len(golden_paths) == 529, f"Expected 529 golden paths, got {len(golden_paths)}"

    mt_info: dict[str, dict[str, Any]] = {}
    status_counts: dict[str, int] = defaultdict(int)
    skill_groups = set()
    for m in meta_list:
        cid = m["id"]
        path = (m["subject"], m["topic"], m["micro_topic"])
        assert path in golden_paths, f"Metadata path missing from golden_taxonomy: {path}"
        mt_info[cid] = {
            "id": cid,
            "subject": m["subject"],
            "topic": m["topic"],
            "skill_group": m["skill_group"],
            "micro_topic": m["micro_topic"],
            "syllabus_status": m["syllabus_status"],
            "official_syllabus_anchor": m.get("official_syllabus_anchor", ""),
            "section": "GA" if m["subject"] == "General Aptitude" else "CS",
        }
        status_counts[m["syllabus_status"]] += 1
        skill_groups.add(m["skill_group"])

    assert len(skill_groups) == 214, f"Expected 214 unique skill_group names, got {len(skill_groups)}"
    assert status_counts["active_2027"] == 496, status_counts
    assert status_counts["dropped_in_2027"] == 7, status_counts
    assert status_counts["historical_pre2020"] == 26, status_counts

    # Validate paper invariants & zero historical syllabus leaks
    by_paper: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
    for r in questions:
        cid = r.get("concept_id")
        assert cid in mt_info, f"Unknown concept_id {cid} in {r.get('paper_id')}"
        assert is_active_in_year(mt_info[cid], int(r["year"]), include_dropped_weight=1.0), (
            f"Syllabus leak: {r['paper_id']} year={r['year']} cid={cid}"
        )
        by_paper[(int(r["year"]), r["paper_id"])].append(r)

    assert len(by_paper) == 26, f"Expected 26 papers, got {len(by_paper)}"
    for (yr, pid), rows in by_paper.items():
        assert len(rows) == 65, f"{pid} ({yr}) has {len(rows)} questions, expected 65"
        ga_rows = [x for x in rows if x["source_section"] == "GA"]
        cs_rows = [x for x in rows if x["source_section"] == "CS"]
        assert len(ga_rows) == 10 and len(cs_rows) == 55, (
            f"{pid} has GA={len(ga_rows)}, CS={len(cs_rows)}"
        )
        assert abs(sum(float(x["marks"]) for x in ga_rows) - 15.0) < 1e-6, pid
        assert abs(sum(float(x["marks"]) for x in cs_rows) - 85.0) < 1e-6, pid
        assert abs(sum(float(x["marks"]) for x in rows) - 100.0) < 1e-6, pid

    return questions, mt_info


class GateCorpus:
    """Pre-indexed question bank for fast zero-leakage forecasting & backtesting."""

    def __init__(self, questions: list[dict[str, Any]], mt_info: dict[str, dict[str, Any]]):
        self.questions = questions
        self.mt_info = mt_info
        self.papers: dict[tuple[int, str], list[dict[str, Any]]] = defaultdict(list)
        for r in questions:
            self.papers[(int(r["year"]), r["paper_id"])].append(r)

        self.paper_keys = sorted(self.papers.keys())
        self.years = sorted({y for y, _ in self.paper_keys})
        self.papers_by_year: dict[int, list[tuple[int, str]]] = defaultdict(list)
        for y, pid in self.paper_keys:
            self.papers_by_year[y].append((y, pid))

        self.paper_counts: dict[tuple[int, str], dict[str, int]] = {}
        self.paper_marks: dict[tuple[int, str], dict[str, float]] = {}
        self.paper_qtypes: dict[tuple[int, str], dict[str, dict[str, int]]] = {}
        for pk in self.paper_keys:
            cnts: dict[str, int] = defaultdict(int)
            mks: dict[str, float] = defaultdict(float)
            qts: dict[str, dict[str, int]] = defaultdict(lambda: {"MCQ": 0, "MSQ": 0, "NAT": 0})
            for r in self.papers[pk]:
                cid = r["concept_id"]
                cnts[cid] += 1
                mks[cid] += float(r["marks"])
                qt = str(r.get("question_type", "MCQ")).upper()
                if qt in qts[cid]:
                    qts[cid][qt] += 1
            self.paper_counts[pk] = cnts
            self.paper_marks[pk] = mks
            self.paper_qtypes[pk] = qts

    def get_active_cids(self, year: int, include_dropped_weight: float = 0.0) -> list[str]:
        return sorted(
            cid
            for cid, info in self.mt_info.items()
            if is_active_in_year(info, year, include_dropped_weight)
        )

    def collect_discounted_stats(
        self, target_year: int, cfg: ModelConfig
    ) -> dict[str, Any]:
        active = self.get_active_cids(target_year, cfg.include_dropped_weight)
        active_set = set(active)

        c_s: dict[str, float] = defaultdict(float)
        e_s: dict[str, float] = defaultdict(float)
        c_t: dict[tuple[str, str], float] = defaultdict(float)
        e_t: dict[tuple[str, str], float] = defaultdict(float)
        c_g: dict[tuple[str, str, str], float] = defaultdict(float)
        e_g: dict[tuple[str, str, str], float] = defaultdict(float)
        c_m: dict[str, float] = defaultdict(float)
        e_m: dict[str, float] = defaultdict(float)

        # Marks & Question-Type accumulators (strictly y < target_year)
        mk_m: dict[str, float] = defaultdict(float)
        q_m: dict[str, float] = defaultdict(float)
        mk_t: dict[tuple[str, str], float] = defaultdict(float)
        q_t: dict[tuple[str, str], float] = defaultdict(float)
        mk_s: dict[str, float] = defaultdict(float)
        q_s: dict[str, float] = defaultdict(float)

        # Era-3 question types (or < target_year fallback for early backtest years)
        has_era3 = any(2021 <= y < target_year for y in self.years)
        qt_start_year = 2021 if has_era3 else 0
        qt_m: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(3, dtype=float))
        qt_t: dict[tuple[str, str], np.ndarray] = defaultdict(lambda: np.zeros(3, dtype=float))
        qt_s: dict[str, np.ndarray] = defaultdict(lambda: np.zeros(3, dtype=float))
        qt_cs_base = np.zeros(3, dtype=float)

        raw_hist_c: dict[str, int] = defaultdict(int)
        raw_hist_m: dict[str, float] = defaultdict(float)
        last_seen_yr: dict[str, int | None] = {c: None for c in active}

        subj_cids: dict[str, list[str]] = defaultdict(list)
        topic_cids: dict[tuple[str, str], list[str]] = defaultdict(list)
        sg_cids: dict[tuple[str, str, str], list[str]] = defaultdict(list)
        for cid in active:
            info = self.mt_info[cid]
            s, t, g = info["subject"], info["topic"], info["skill_group"]
            subj_cids[s].append(cid)
            topic_cids[(s, t)].append(cid)
            sg_cids[(s, t, g)].append(cid)

        for y in self.years:
            if y >= target_year:
                continue
            dt = target_year - y
            ws = cfg.gamma_s ** dt
            wt = cfg.gamma_t ** dt
            wg = cfg.gamma_g ** dt
            wm = cfg.gamma_m ** dt
            n_p = len(self.papers_by_year[y])

            for s, cids in subj_cids.items():
                if any(is_active_in_year(self.mt_info[c], y, 1.0) for c in cids):
                    e_s[s] += ws * n_p
            for st, cids in topic_cids.items():
                if any(is_active_in_year(self.mt_info[c], y, 1.0) for c in cids):
                    e_t[st] += wt * n_p
            for stg, cids in sg_cids.items():
                if any(is_active_in_year(self.mt_info[c], y, 1.0) for c in cids):
                    e_g[stg] += wg * n_p
            for cid in active:
                if is_active_in_year(self.mt_info[cid], y, 1.0):
                    e_m[cid] += wm * n_p

            for pk in self.papers_by_year[y]:
                pc = self.paper_counts[pk]
                pm = self.paper_marks[pk]
                pqt = self.paper_qtypes[pk]
                for cid, cnt in pc.items():
                    if cid not in active_set:
                        continue
                    info = self.mt_info[cid]
                    s, t, g = info["subject"], info["topic"], info["skill_group"]
                    c_s[s] += ws * cnt
                    c_t[(s, t)] += wt * cnt
                    c_g[(s, t, g)] += wg * cnt
                    c_m[cid] += wm * cnt

                    mk = pm[cid]
                    mk_m[cid] += wm * mk
                    q_m[cid] += wm * cnt
                    mk_t[(s, t)] += wt * mk
                    q_t[(s, t)] += wt * cnt
                    mk_s[s] += ws * mk
                    q_s[s] += ws * cnt

                    raw_hist_c[cid] += cnt
                    raw_hist_m[cid] += mk
                    if last_seen_yr[cid] is None or y > last_seen_yr[cid]:
                        last_seen_yr[cid] = y

                    if y >= qt_start_year:
                        vec = np.array(
                            [pqt[cid]["MCQ"], pqt[cid]["MSQ"], pqt[cid]["NAT"]], dtype=float
                        )
                        qt_m[cid] += vec
                        qt_t[(s, t)] += vec
                        qt_s[s] += vec
                        if s != "General Aptitude":
                            qt_cs_base += vec

        return {
            "active": active,
            "c_s": c_s, "e_s": e_s,
            "c_t": c_t, "e_t": e_t,
            "c_g": c_g, "e_g": e_g,
            "c_m": c_m, "e_m": e_m,
            "mk_m": mk_m, "q_m": q_m,
            "mk_t": mk_t, "q_t": q_t,
            "mk_s": mk_s, "q_s": q_s,
            "qt_m": qt_m, "qt_t": qt_t, "qt_s": qt_s, "qt_cs_base": qt_cs_base,
            "raw_hist_c": raw_hist_c, "raw_hist_m": raw_hist_m,
            "last_seen_yr": last_seen_yr,
        }

    def predict_rates(
        self, target_year: int, cfg: ModelConfig, levels: int = 4
    ) -> dict[str, Any]:
        st_data = self.collect_discounted_stats(target_year, cfg)
        active: list[str] = st_data["active"]

        def prior_w(cid: str) -> float:
            if (
                target_year >= 2027
                and self.mt_info[cid]["syllabus_status"] == "dropped_in_2027"
            ):
                return cfg.include_dropped_weight
            return 1.0

        s_to_t: dict[str, list[tuple[str, str]]] = defaultdict(list)
        t_to_g: dict[tuple[str, str], list[tuple[str, str, str]]] = defaultdict(list)
        g_to_m: dict[tuple[str, str, str], list[str]] = defaultdict(list)
        for cid in active:
            info = self.mt_info[cid]
            s, t, g = info["subject"], info["topic"], info["skill_group"]
            if (s, t) not in s_to_t[s]:
                s_to_t[s].append((s, t))
            if (s, t, g) not in t_to_g[(s, t)]:
                t_to_g[(s, t)].append((s, t, g))
            g_to_m[(s, t, g)].append(cid)

        c_s, e_s = st_data["c_s"], st_data["e_s"]
        c_t, e_t = st_data["c_t"], st_data["e_t"]
        c_g = st_data["c_g"]
        c_m, e_m = st_data["c_m"], st_data["e_m"]

        subjs = sorted(s_to_t.keys())
        cs_subjs = [s for s in subjs if s != "General Aptitude"]

        # Level 1: Dual-Section Subject Quotas (10.0 GA + 55.0 CS = 65.0)
        N_s: dict[str, float] = {"General Aptitude": 10.0}
        unif_cs = 55.0 / len(cs_subjs)
        raw_cs = {
            s: (c_s[s] + cfg.m0_s * unif_cs) / (e_s[s] + cfg.m0_s) for s in cs_subjs
        }
        tot_cs = sum(raw_cs.values())
        for s in cs_subjs:
            N_s[s] = 55.0 * raw_cs[s] / tot_cs

        lam: dict[str, float] = {}
        N_t: dict[tuple[str, str], float] = {}
        N_g: dict[tuple[str, str, str], float] = {}

        if levels == 1:
            ga_m = [c for c in active if self.mt_info[c]["subject"] == "General Aptitude"]
            cs_m = [c for c in active if self.mt_info[c]["subject"] != "General Aptitude"]
            for grp, quota in [(ga_m, 10.0), (cs_m, 55.0)]:
                w_tot = sum(prior_w(c) for c in grp)
                m0 = 3.0
                raw = {
                    c: (c_m[c] + m0 * (quota * prior_w(c) / w_tot)) / (e_m[c] + m0)
                    for c in grp
                }
                tot = sum(raw.values())
                for c in grp:
                    lam[c] = quota * raw[c] / tot
        elif levels == 2:
            for s, ts in s_to_t.items():
                ms = [m for st_p in ts for stg in t_to_g[st_p] for m in g_to_m[stg]]
                w_tot = sum(prior_w(m) for m in ms)
                m_flat = cfg.alpha_t / max(N_s[s], 1e-9)
                raw = {
                    m: (c_m[m] + m_flat * (N_s[s] * prior_w(m) / w_tot)) / (e_m[m] + m_flat)
                    for m in ms
                }
                tot = sum(raw.values())
                for m in ms:
                    lam[m] = N_s[s] * raw[m] / tot
        else:
            # Level 2: Era-Aware Topic given Subject (Child-Count Prior)
            for s, ts in s_to_t.items():
                w_t = {
                    st_p: sum(prior_w(m) for stg in t_to_g[st_p] for m in g_to_m[stg])
                    for st_p in ts
                }
                tw = sum(w_t.values())
                m_t = cfg.alpha_t / max(N_s[s], 1e-9)
                raw_t = {
                    st_p: (c_t[st_p] + m_t * (N_s[s] * w_t[st_p] / tw)) / (e_t[st_p] + m_t)
                    for st_p in ts
                }
                tot_t = sum(raw_t.values())
                for st_p in ts:
                    N_t[st_p] = N_s[s] * raw_t[st_p] / tot_t

            if levels == 3:
                for st_p, gs_list in t_to_g.items():
                    ms = [m for stg in gs_list for m in g_to_m[stg]]
                    w_tot = sum(prior_w(m) for m in ms)
                    tot_c = sum(c_m[m] for m in ms)
                    for m in ms:
                        lam[m] = N_t[st_p] * (c_m[m] + cfg.alpha_g * prior_w(m) / w_tot) / (
                            tot_c + cfg.alpha_g
                        )
            else:
                # Level 3: Skill Group given Topic (Child-Count Prior)
                for st_p, gs_list in t_to_g.items():
                    w_g = {stg: sum(prior_w(m) for m in g_to_m[stg]) for stg in gs_list}
                    tw = sum(w_g.values())
                    tot_c_g = sum(c_g[stg] for stg in gs_list)
                    for stg in gs_list:
                        N_g[stg] = N_t[st_p] * (c_g[stg] + cfg.alpha_g * w_g[stg] / tw) / (
                            tot_c_g + cfg.alpha_g
                        )

                # Level 4: Atomic Micro-Topic given Skill Group
                for stg, ms in g_to_m.items():
                    w_m = {m: prior_w(m) for m in ms}
                    tw = sum(w_m.values())
                    tot_c_m = sum(c_m[m] for m in ms)
                    for m in ms:
                        lam[m] = N_g[stg] * (c_m[m] + cfg.alpha_m * w_m[m] / tw) / (
                            tot_c_m + cfg.alpha_m
                        )

        # Strict conservation assertions
        ga_sum = sum(lam[m] for m in active if self.mt_info[m]["section"] == "GA")
        cs_sum = sum(lam[m] for m in active if self.mt_info[m]["section"] == "CS")
        assert abs(ga_sum - 10.0) < 1e-8, f"GA conservation failed: {ga_sum}"
        assert abs(cs_sum - 55.0) < 1e-8, f"CS conservation failed: {cs_sum}"
        assert abs((ga_sum + cs_sum) - 65.0) < 1e-8

        # Hierarchical EB Marks/Q & exact 15.0 GA + 85.0 CS = 100.00 marks normalization
        mk_s, q_s = st_data["mk_s"], st_data["q_s"]
        mk_t, q_t = st_data["mk_t"], st_data["q_t"]
        mk_m, q_m = st_data["mk_m"], st_data["q_m"]
        mu_marks: dict[str, float] = {}
        raw_em: dict[str, float] = {}
        for cid in active:
            info = self.mt_info[cid]
            s, t = info["subject"], info["topic"]
            base = 1.50 if s == "General Aptitude" else (85.0 / 55.0)
            mu_s = (mk_s[s] + 10.0 * base) / (q_s[s] + 10.0)
            mu_t = (mk_t[(s, t)] + 8.0 * mu_s) / (q_t[(s, t)] + 8.0)
            mu_m = (mk_m[cid] + 5.0 * mu_t) / (q_m[cid] + 5.0)
            mu_marks[cid] = mu_m
            raw_em[cid] = lam[cid] * mu_m

        ga_mk_sum = sum(raw_em[m] for m in active if self.mt_info[m]["section"] == "GA")
        cs_mk_sum = sum(raw_em[m] for m in active if self.mt_info[m]["section"] == "CS")
        exp_marks: dict[str, float] = {}
        for cid in active:
            if self.mt_info[cid]["section"] == "GA":
                exp_marks[cid] = raw_em[cid] * (15.0 / ga_mk_sum)
            else:
                exp_marks[cid] = raw_em[cid] * (85.0 / cs_mk_sum)

        assert abs(sum(exp_marks[m] for m in active if self.mt_info[m]["section"] == "GA") - 15.0) < 1e-8
        assert abs(sum(exp_marks[m] for m in active if self.mt_info[m]["section"] == "CS") - 85.0) < 1e-8
        assert abs(sum(exp_marks.values()) - 100.0) < 1e-8

        # Hierarchical EB Question-Type Profile (%MCQ, %MSQ, %NAT)
        qt_cs_tot = st_data["qt_cs_base"]
        if qt_cs_tot.sum() > 0:
            p_cs_base = qt_cs_tot / qt_cs_tot.sum()
        else:
            p_cs_base = np.array([0.50, 0.24, 0.26])

        qtype_probs: dict[str, dict[str, float]] = {}
        for cid in active:
            info = self.mt_info[cid]
            s, t = info["subject"], info["topic"]
            if s == "General Aptitude":
                p_vec = np.array([1.0, 0.0, 0.0])
            else:
                vs = st_data["qt_s"][s]
                p_s = (vs + 8.0 * p_cs_base) / (vs.sum() + 8.0)
                vt = st_data["qt_t"][(s, t)]
                p_t = (vt + 6.0 * p_s) / (vt.sum() + 6.0)
                vm = st_data["qt_m"][cid]
                p_vec = (vm + 4.0 * p_t) / (vm.sum() + 4.0)
                p_vec = p_vec / p_vec.sum()
            qtype_probs[cid] = {
                "MCQ": float(p_vec[0]),
                "MSQ": float(p_vec[1]),
                "NAT": float(p_vec[2]),
            }

        return {
            "active": active,
            "lam": lam,
            "N_s": N_s,
            "N_t": N_t,
            "N_g": N_g,
            "mu_marks": mu_marks,
            "exp_marks": exp_marks,
            "qtype_probs": qtype_probs,
            "stats": st_data,
        }


def prob_poisson(lam: float) -> float:
    return 1.0 - math.exp(-max(lam, 1e-12))


def prob_binom(lam: float, k: float) -> float:
    x = min(max(lam, 1e-12) / k, 0.999999)
    return 1.0 - (1.0 - x) ** k


def fit_k_mom(
    corpus: GateCorpus,
    target_year: int,
    cfg: ModelConfig,
    rate_cache: dict[int, dict[str, Any]],
) -> tuple[float, float, int]:
    """
    Solve for underdispersed Binomial parameter k_MoM strictly on historical CBT papers
    (2014 <= y < target_year) so expected unique MTs/paper matches observed unique MTs/paper.
    """
    hist_pks = [pk for pk in corpus.paper_keys if 2014 <= pk[0] < target_year]
    if not hist_pks:
        return 2.0, 61.5, 0
    obs_uniq = float(np.mean([len(corpus.paper_counts[pk]) for pk in hist_pks]))
    lam_lists = [list(rate_cache[pk[0]]["lam"].values()) for pk in hist_pks]

    def objective(k_val: float) -> float:
        pred_u = float(np.mean([sum(prob_binom(l, k_val) for l in ll) for ll in lam_lists]))
        return abs(pred_u - obs_uniq)

    res = minimize_scalar(objective, bounds=(1.05, 30.0), method="bounded", options={"xatol": 1e-4})
    return float(res.x), obs_uniq, len(hist_pks)


def compute_ece(all_y: np.ndarray, all_p: np.ndarray, n_bins: int = 10) -> float:
    qs = np.unique(np.quantile(all_p, np.linspace(0.0, 1.0, n_bins + 1)))
    ece = 0.0
    n = len(all_y)
    for i in range(len(qs) - 1):
        lo, hi = qs[i], qs[i + 1]
        mask = (all_p >= lo) & (all_p <= hi if i == len(qs) - 2 else all_p < hi)
        if mask.sum() > 0:
            ece += (mask.sum() / n) * abs(float(all_y[mask].mean() - all_p[mask].mean()))
    return float(ece)


def evaluate_paper_set(
    corpus: GateCorpus,
    pks: list[tuple[int, str]],
    pred_fn: Callable[[int], tuple[list[str], dict[str, float], dict[str, float], dict[str, float] | None]],
) -> dict[str, Any]:
    pois_list, bern_list, brier_list, auc_list = [], [], [], []
    all_y, all_p = [], []
    ks_eval = [20, 40, 50, 65, 100, 150, 160, 200]
    qcov = {k: [] for k in ks_eval}
    mcov = {k: [] for k in ks_eval}
    prec = {k: [] for k in ks_eval}
    rec = {k: [] for k in ks_eval}
    mcov_by_lam_100 = []
    per_paper = []

    for pk in pks:
        yr, pid = pk
        act, lam, probs, emarks = pred_fn(yr)
        pc = corpus.paper_counts[pk]
        pm = corpus.paper_marks[pk]

        yc = np.array([pc.get(m, 0) for m in act], dtype=float)
        ym = np.array([pm.get(m, 0.0) for m in act], dtype=float)
        yb = (yc >= 1).astype(float)
        la = np.clip(np.array([lam[m] for m in act], dtype=float), 1e-7, None)
        pa = np.clip(np.array([probs[m] for m in act], dtype=float), 1e-7, 1.0 - 1e-7)

        pois_nll = float(
            np.sum(la - yc * np.log(la) + np.array([math.lgamma(int(c) + 1) for c in yc]))
        )
        bern_nll = float(-np.sum(yb * np.log(pa) + (1.0 - yb) * np.log(1.0 - pa)))
        brier = float(np.mean((yb - pa) ** 2) * 1000.0)
        auc = float(roc_auc_score(yb, pa))

        pois_list.append(pois_nll)
        bern_list.append(bern_nll)
        brier_list.append(brier)
        auc_list.append(auc)
        all_y.append(yb)
        all_p.append(pa)

        ord_p = np.argsort(-pa)
        ord_m = (
            np.argsort(-np.array([emarks[m] for m in act], dtype=float))
            if emarks is not None
            else ord_p
        )
        tot_q = float(yc.sum())
        tot_u = float(yb.sum())
        tot_m = float(ym.sum())
        for k in ks_eval:
            tp = float(yb[ord_p[:k]].sum())
            prec[k].append(tp / k)
            rec[k].append(tp / tot_u)
            qcov[k].append(float(yc[ord_p[:k]].sum()) / tot_q)
            mcov[k].append(float(ym[ord_m[:k]].sum()) / tot_m)
        mcov_by_lam_100.append(float(ym[ord_p[:100]].sum()) / tot_m)

        per_paper.append(
            {
                "year": yr,
                "paper_id": pid,
                "actual_unique": int(tot_u),
                "pois_nll": round(pois_nll, 4),
                "bern_nll": round(bern_nll, 4),
                "brier_x1000": round(brier, 4),
                "auroc": round(auc, 4),
                "q_cov_65": round(100.0 * qcov[65][-1], 2),
                "q_cov_100": round(100.0 * qcov[100][-1], 2),
                "q_cov_150": round(100.0 * qcov[150][-1], 2),
                "marks_cov_100": round(100.0 * mcov[100][-1], 2),
                "marks_cov_150": round(100.0 * mcov[150][-1], 2),
            }
        )

    all_y_cat = np.concatenate(all_y)
    all_p_cat = np.concatenate(all_p)
    ece = compute_ece(all_y_cat, all_p_cat)

    return {
        "n_papers": len(pks),
        "pois_arr": np.array(pois_list),
        "bern_arr": np.array(bern_list),
        "brier_arr": np.array(brier_list),
        "auc_arr": np.array(auc_list),
        "pois_nll": float(np.mean(pois_list)),
        "bern_nll": float(np.mean(bern_list)),
        "brier_x1000": float(np.mean(brier_list)),
        "auroc": float(np.mean(auc_list)),
        "ece": float(ece),
        "q_cov": {k: float(100.0 * np.mean(qcov[k])) for k in ks_eval},
        "marks_cov": {k: float(100.0 * np.mean(mcov[k])) for k in ks_eval},
        "precision": {k: float(100.0 * np.mean(prec[k])) for k in ks_eval},
        "recall": {k: float(100.0 * np.mean(rec[k])) for k in ks_eval},
        "marks_cov_by_lambda_100": float(100.0 * np.mean(mcov_by_lam_100)),
        "per_paper": per_paper,
    }


def compute_oracle_curve(
    corpus: GateCorpus, ks: list[int], start_year: int = 2016
) -> dict[int, dict[str, float]]:
    """Bayes-optimal Oracle curve on the active_2027 (496-MT) modern CBT distribution."""
    active_2027 = corpus.get_active_cids(2027, 0.0)
    cbt_pks = [pk for pk in corpus.paper_keys if pk[0] >= start_year]
    # Empirical true rate across CBT active_2027 questions normalized to 65
    counts = np.zeros(len(active_2027), dtype=float)
    marks = np.zeros(len(active_2027), dtype=float)
    idx_map = {m: i for i, m in enumerate(active_2027)}
    for pk in cbt_pks:
        for cid, cnt in corpus.paper_counts[pk].items():
            if cid in idx_map:
                counts[idx_map[cid]] += cnt
                marks[idx_map[cid]] += corpus.paper_marks[pk][cid]
    p_true = counts / counts.sum()
    q_i = 1.0 - (1.0 - p_true) ** 65
    lam_i = 65.0 * p_true
    mu_i = np.where(counts > 0, marks / np.maximum(counts, 1.0), 1.5455)
    em_i = lam_i * mu_i
    em_i = 100.0 * em_i / em_i.sum()

    order = np.argsort(-q_i)
    order_m = np.argsort(-em_i)
    total_exp_uniq = float(q_i.sum())
    curve: dict[int, dict[str, float]] = {}
    for k in ks:
        tp = float(q_i[order[:k]].sum())
        curve[k] = {
            "expected_unique": total_exp_uniq,
            "precision": 100.0 * tp / k,
            "recall": 100.0 * tp / total_exp_uniq,
            "q_cov": 100.0 * float(lam_i[order[:k]].sum()) / 65.0,
            "marks_cov": float(em_i[order_m[:k]].sum()),
        }
    return curve


def evaluate_marks_mse(
    corpus: GateCorpus, pks: list[tuple[int, str]], rate_cache: dict[int, dict[str, Any]]
) -> dict[str, float]:
    """Compare per-question Marks/Q MSE: Section Constant vs Hierarchical EB Marks/Q."""
    const_mse_p, eb_mse_p = [], []
    for pk in pks:
        mu_eb = rate_cache[pk[0]]["mu_marks"]
        c_errs, e_errs = [], []
        for r in corpus.papers[pk]:
            cid = r["concept_id"]
            if cid not in mu_eb:
                continue
            y_mk = float(r["marks"])
            const_pred = 1.50 if r["source_section"] == "GA" else (85.0 / 55.0)
            c_errs.append((y_mk - const_pred) ** 2)
            e_errs.append((y_mk - mu_eb[cid]) ** 2)
        const_mse_p.append(float(np.mean(c_errs)))
        eb_mse_p.append(float(np.mean(e_errs)))
    c_arr = np.array(const_mse_p)
    e_arr = np.array(eb_mse_p)
    tp = float(stats.ttest_rel(e_arr, c_arr).pvalue)
    return {
        "const_mse": float(c_arr.mean()),
        "eb_mse": float(e_arr.mean()),
        "reduction_pct": float(100.0 * (c_arr.mean() - e_arr.mean()) / c_arr.mean()),
        "paired_t_p": tp,
    }


def run_backtest(corpus: GateCorpus, cfg: ModelConfig) -> dict[str, Any]:
    eval_years = [y for y in corpus.years if y >= 2014]
    caches = {
        lv: {y: corpus.predict_rates(y, cfg, levels=lv) for y in eval_years}
        for lv in (1, 2, 3, 4)
    }
    kmom_by_year: dict[int, tuple[float, float, int]] = {}
    for y in corpus.years:
        if y >= 2016:
            kmom_by_year[y] = fit_k_mom(corpus, y, cfg, caches[4])

    windows = {
        "13P_2018_2026": [pk for pk in corpus.paper_keys if pk[0] >= 2018],
        "17P_2016_2026": [pk for pk in corpus.paper_keys if pk[0] >= 2016],
    }

    results: dict[str, Any] = {
        "kmom_by_year": {
            str(y): {"k_mom": round(v[0], 4), "obs_uniq": round(v[1], 3), "n_cbt_hist": v[2]}
            for y, v in sorted(kmom_by_year.items())
        },
        "windows": {},
        "oracle_active2027": compute_oracle_curve(corpus, [20, 40, 50, 65, 100, 150, 160, 200]),
    }

    for wname, pks in windows.items():
        m1 = evaluate_paper_set(
            corpus, pks,
            lambda y: (caches[1][y]["active"], caches[1][y]["lam"],
                       {m: prob_poisson(caches[1][y]["lam"][m]) for m in caches[1][y]["active"]},
                       caches[1][y]["exp_marks"]),
        )
        m2 = evaluate_paper_set(
            corpus, pks,
            lambda y: (caches[2][y]["active"], caches[2][y]["lam"],
                       {m: prob_poisson(caches[2][y]["lam"][m]) for m in caches[2][y]["active"]},
                       caches[2][y]["exp_marks"]),
        )
        m3 = evaluate_paper_set(
            corpus, pks,
            lambda y: (caches[3][y]["active"], caches[3][y]["lam"],
                       {m: prob_poisson(caches[3][y]["lam"][m]) for m in caches[3][y]["active"]},
                       caches[3][y]["exp_marks"]),
        )
        m4_pois = evaluate_paper_set(
            corpus, pks,
            lambda y: (caches[4][y]["active"], caches[4][y]["lam"],
                       {m: prob_poisson(caches[4][y]["lam"][m]) for m in caches[4][y]["active"]},
                       caches[4][y]["exp_marks"]),
        )
        m4_mom = evaluate_paper_set(
            corpus, pks,
            lambda y: (caches[4][y]["active"], caches[4][y]["lam"],
                       {m: prob_binom(caches[4][y]["lam"][m], kmom_by_year[y][0])
                        for m in caches[4][y]["active"]},
                       caches[4][y]["exp_marks"]),
        )

        # Paired tests: champion (4L + MoM Binom) vs baselines
        sig_tests = {}
        for bname, bref in [
            ("1L_Flat_Poisson", m1),
            ("2L_S_MT_Poisson", m2),
            ("3L_S_T_MT_Poisson", m3),
            ("4L_Poisson", m4_pois),
        ]:
            sig_tests[bname] = {}
            for met_key, arr_key in [("pois_nll", "pois_arr"), ("bern_nll", "bern_arr"), ("brier", "brier_arr")]:
                va, vb = m4_mom[arr_key], bref[arr_key]
                wins = int(np.sum(va < vb))
                n = len(va)
                sp = float(stats.binomtest(wins, n, 0.5).pvalue) if n > 0 else 1.0
                tp = float(stats.ttest_rel(va, vb).pvalue) if np.any(va != vb) else 1.0
                sig_tests[bname][met_key] = {
                    "champion_wins": wins,
                    "n_papers": n,
                    "sign_p": round(sp, 5),
                    "paired_t_p": round(tp, 5),
                    "champ_mean": round(float(va.mean()), 4),
                    "base_mean": round(float(vb.mean()), 4),
                }

        marks_mse = evaluate_marks_mse(corpus, pks, caches[4])
        models_clean = {}
        for mk, mv in [
            ("1L_Flat_Poisson", m1),
            ("2L_S_MT_Poisson", m2),
            ("3L_S_T_MT_Poisson", m3),
            ("4L_Poisson", m4_pois),
            ("4L_MoM_Binom", m4_mom),
        ]:
            models_clean[mk] = {
                k: v for k, v in mv.items() if not k.endswith("_arr")
            }

        results["windows"][wname] = {
            "n_papers": len(pks),
            "models": models_clean,
            "significance_vs_4L_MoM_Binom": sig_tests,
            "marks_per_q_mse": marks_mse,
        }

    return results


def build_target_forecast(
    corpus: GateCorpus, target_year: int, cfg: ModelConfig
) -> dict[str, Any]:
    eval_years = [y for y in corpus.years if y >= 2014]
    rate_cache = {y: corpus.predict_rates(y, cfg, levels=4) for y in eval_years}
    k_mom, obs_uniq, n_cbt = fit_k_mom(corpus, target_year, cfg, rate_cache)

    pred = corpus.predict_rates(target_year, cfg, levels=4)
    active = pred["active"]
    lam = pred["lam"]
    N_g = pred["N_g"]
    exp_marks = pred["exp_marks"]
    mu_marks = pred["mu_marks"]
    qtype_probs = pred["qtype_probs"]
    st_data = pred["stats"]

    items: list[dict[str, Any]] = []
    for cid in active:
        info = corpus.mt_info[cid]
        stg = (info["subject"], info["topic"], info["skill_group"])
        l_m = float(lam[cid])
        p_my = prob_binom(l_m, k_mom)
        p_either = 1.0 - (1.0 - p_my) ** 2

        # Conjugate Gamma 90% Credible Interval centered at posterior mean lam[cid]
        prior_exp_m = cfg.alpha_m / max(N_g[stg], 0.05)
        beta_post = st_data["e_m"][cid] + prior_exp_m
        alpha_post = max(l_m * beta_post, 1e-6)
        ci_lo = float(stats.gamma.ppf(0.05, a=alpha_post, scale=1.0 / beta_post))
        ci_hi = float(stats.gamma.ppf(0.95, a=alpha_post, scale=1.0 / beta_post))

        qtp = qtype_probs[cid]
        hist_cnt = int(st_data["raw_hist_c"][cid])
        hist_mks = float(st_data["raw_hist_m"][cid])
        last_y = st_data["last_seen_yr"][cid]
        items.append(
            {
                "id": cid,
                "section": info["section"],
                "subject": info["subject"],
                "topic": info["topic"],
                "skill_group": info["skill_group"],
                "micro_topic": info["micro_topic"],
                "syllabus_status": info["syllabus_status"],
                "expected_questions": round(l_m, 6),
                "ci90_expected_questions": [round(ci_lo, 5), round(ci_hi, 5)],
                "p_my_shift": round(p_my, 6),
                "ci90_p_my_shift": [
                    round(prob_binom(ci_lo, k_mom), 5),
                    round(prob_binom(ci_hi, k_mom), 5),
                ],
                "p_either_shift": round(p_either, 6),
                "expected_marks": round(float(exp_marks[cid]), 5),
                "eb_marks_per_q": round(float(mu_marks[cid]), 4),
                "pct_mcq": round(100.0 * qtp["MCQ"], 1),
                "pct_msq": round(100.0 * qtp["MSQ"], 1),
                "pct_nat": round(100.0 * qtp["NAT"], 1),
                "hist_questions": hist_cnt,
                "hist_marks": round(hist_mks, 1),
                "last_seen_year": last_y,
                "years_since_seen": (target_year - last_y) if last_y is not None else None,
            }
        )

    # Sort primarily by Expected Marks Yield desc, tie-break P(my-shift) desc
    items.sort(key=lambda x: (-x["expected_marks"], -x["p_my_shift"], x["id"]))
    for rank, it in enumerate(items, 1):
        it["rank"] = rank
        if rank <= 40:
            it["study_tier"] = "Tier 1: High-Probability Core (Top 40)"
        elif rank <= 100:
            it["study_tier"] = "Tier 2: High-Yield Study Set (41-100)"
        elif rank <= 160:
            it["study_tier"] = "Tier 3: Full Coverage Watchlist (101-160)"
        else:
            it["study_tier"] = "Tier 4: Long-Tail Active Syllabus (161+)"

    # Build hierarchical roll-ups (Subject, Topic, Skill Group)
    def aggregate(group_key_fn: Callable[[dict[str, Any]], Any], label_fn: Callable[[Any], dict[str, str]]) -> list[dict[str, Any]]:
        buckets: dict[Any, list[dict[str, Any]]] = defaultdict(list)
        for it in items:
            buckets[group_key_fn(it)].append(it)
        rows = []
        for k, members in buckets.items():
            eq = sum(m["expected_questions"] for m in members)
            em = sum(m["expected_marks"] for m in members)
            p_none = 1.0
            for m in members:
                p_none *= max(1.0 - m["p_my_shift"], 0.0)
            p_ge1_my = 1.0 - p_none
            p_ge1_either = 1.0 - (1.0 - p_ge1_my) ** 2
            top_m = sorted(members, key=lambda x: -x["expected_marks"])[:3]
            row = label_fn(k)
            row.update(
                {
                    "n_micro_topics": len(members),
                    "expected_questions": round(eq, 4),
                    "expected_marks": round(em, 4),
                    "p_at_least_1_my_shift": round(p_ge1_my, 5),
                    "p_at_least_1_either_shift": round(p_ge1_either, 5),
                    "top_micro_topics": [
                        f"{x['micro_topic']} ({100*x['p_my_shift']:.1f}% | {x['expected_marks']:.2f}m)"
                        for x in top_m
                    ],
                }
            )
            rows.append(row)
        rows.sort(key=lambda r: (-r["expected_marks"], -r["expected_questions"]))
        return rows

    subjects_agg = aggregate(lambda x: (x["section"], x["subject"]), lambda k: {"section": k[0], "subject": k[1]})
    topics_agg = aggregate(lambda x: (x["section"], x["subject"], x["topic"]), lambda k: {"section": k[0], "subject": k[1], "topic": k[2]})
    sgs_agg = aggregate(
        lambda x: (x["section"], x["subject"], x["topic"], x["skill_group"]),
        lambda k: {"section": k[0], "subject": k[1], "topic": k[2], "skill_group": k[3]},
    )

    # Cumulative yield milestones
    cum_q, cum_m = 0.0, 0.0
    milestones = {}
    for it in items:
        cum_q += it["expected_questions"]
        cum_m += it["expected_marks"]
        if it["rank"] in (20, 40, 65, 100, 150, 160, 200, len(items)):
            milestones[str(it["rank"])] = {
                "expected_questions_covered": round(cum_q, 2),
                "expected_q_cov_pct": round(100.0 * cum_q / 65.0, 2),
                "expected_marks_covered": round(cum_m, 2),
            }

    return {
        "target_year": target_year,
        "model": "4L_EraAware_GammaDirichlet_EB_MoMBinom_v3",
        "config": {
            "m0_s": cfg.m0_s,
            "gamma": [cfg.gamma_s, cfg.gamma_t, cfg.gamma_g, cfg.gamma_m],
            "alpha": [cfg.alpha_t, cfg.alpha_g, cfg.alpha_m],
            "include_dropped_weight": cfg.include_dropped_weight,
            "k_mom_underdispersed": round(k_mom, 4),
            "cbt_obs_unique_mts_per_paper": round(obs_uniq, 3),
            "cbt_papers_used_for_k_mom": n_cbt,
        },
        "conservation_summary": {
            "total_active_micro_topics": len(items),
            "active_subjects": len(subjects_agg),
            "active_topics": len(topics_agg),
            "active_skill_groups": len(sgs_agg),
            "expected_unique_mts_per_paper": round(sum(x["p_my_shift"] for x in items), 2),
            "ga_expected_questions": round(sum(x["expected_questions"] for x in items if x["section"] == "GA"), 4),
            "cs_expected_questions": round(sum(x["expected_questions"] for x in items if x["section"] == "CS"), 4),
            "total_expected_questions": round(sum(x["expected_questions"] for x in items), 4),
            "ga_expected_marks": round(sum(x["expected_marks"] for x in items if x["section"] == "GA"), 4),
            "cs_expected_marks": round(sum(x["expected_marks"] for x in items if x["section"] == "CS"), 4),
            "total_expected_marks": round(sum(x["expected_marks"] for x in items), 4),
        },
        "cumulative_yield_milestones": milestones,
        "subjects": subjects_agg,
        "topics": topics_agg,
        "skill_groups": sgs_agg,
        "micro_topics": items,
    }


def write_outputs(
    out_dir: Path,
    forecast: dict[str, Any] | None,
    backtest: dict[str, Any] | None,
) -> None:
    if backtest is not None:
        with (out_dir / "gate2027_backtest_v3.json").open("w", encoding="utf-8") as f:
            json.dump(backtest, f, indent=2)

    if forecast is None:
        return

    with (out_dir / "gate2027_forecast_v3.json").open("w", encoding="utf-8") as f:
        json.dump(forecast, f, indent=2)

    csv_fields = [
        "rank", "study_tier", "section", "subject", "topic", "skill_group", "micro_topic", "id",
        "expected_marks", "expected_questions", "ci90_expected_questions",
        "p_my_shift", "ci90_p_my_shift", "p_either_shift", "eb_marks_per_q",
        "pct_mcq", "pct_msq", "pct_nat", "hist_questions", "hist_marks",
        "last_seen_year", "years_since_seen", "syllabus_status",
    ]
    with (out_dir / "gate2027_study_plan_v3.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        for row in forecast["micro_topics"]:
            out_row = {k: row[k] for k in csv_fields}
            out_row["p_my_shift"] = f"{100.0 * row['p_my_shift']:.2f}%"
            out_row["p_either_shift"] = f"{100.0 * row['p_either_shift']:.2f}%"
            out_row["ci90_expected_questions"] = f"[{row['ci90_expected_questions'][0]:.3f}, {row['ci90_expected_questions'][1]:.3f}]"
            out_row["ci90_p_my_shift"] = f"[{100.0*row['ci90_p_my_shift'][0]:.1f}%, {100.0*row['ci90_p_my_shift'][1]:.1f}%]"
            writer.writerow(out_row)

    # Human-readable Markdown Report
    ty = forecast["target_year"]
    cs = forecast["conservation_summary"]
    cfg = forecast["config"]
    lines: list[str] = [
        f"# GATE CS {ty} Atomic Micro-Topic Forecast & Study ROI Report (v3)",
        "",
        f"- **Model:** `{forecast['model']}`",
        f"- **Active Syllabus Universe:** `{cs['total_active_micro_topics']}` atomic micro-topics across `{cs['active_subjects']}` subjects, `{cs['active_topics']}` topics, and `{cs['active_skill_groups']}` skill groups",
        f"- **Exact Conservation Check:** `{cs['total_expected_questions']:.2f}` questions (`{cs['ga_expected_questions']:.2f}` GA + `{cs['cs_expected_questions']:.2f}` CS) | `{cs['total_expected_marks']:.2f}` marks (`{cs['ga_expected_marks']:.2f}` GA + `{cs['cs_expected_marks']:.2f}` CS)",
        f"- **Underdispersion Calibration:** `k_MoM = {cfg['k_mom_underdispersed']:.4f}` (calibrated on `{cfg['cbt_papers_used_for_k_mom']}` CBT papers, mean `{cfg['cbt_obs_unique_mts_per_paper']:.2f}` unique MTs/paper -> forecast `E[unique MTs] = {cs['expected_unique_mts_per_paper']:.2f}`)",
        "",
        "## 1. Cumulative Expected Yield by Study Budget",
        "",
        "| Top-K Atomic MTs Ranked by Expected Marks | Expected Qs Covered | Expected Q-Cov (%) | Expected Marks Covered (/ 100) |",
        "|---:|---:|---:|---:|",
    ]
    for k_str, ms in forecast["cumulative_yield_milestones"].items():
        lines.append(
            f"| Top **{k_str}** | {ms['expected_questions_covered']:.2f} / 65 | {ms['expected_q_cov_pct']:.2f}% | **{ms['expected_marks_covered']:.2f}** |"
        )

    lines += [
        "",
        "## 2. Subject Quota & Marks Forecast (`12` Active Subjects)",
        "",
        "| Section | Subject | Active MTs | Expected Qs | Expected Marks |",
        "|---|---|---:|---:|---:|",
    ]
    for s in forecast["subjects"]:
        lines.append(
            f"| {s['section']} | {s['subject']} | {s['n_micro_topics']} | {s['expected_questions']:.2f} | **{s['expected_marks']:.2f}** |"
        )

    lines += [
        "",
        "## 3. Tier 1 — High-Probability Core (Top 40 Atomic Micro-Topics by Expected Marks)",
        "",
        "| Rank | Subject | Atomic Micro-Topic | E[Marks] | E[Q] | P(My Shift) | P(Either Shift) | Profile (MCQ/MSQ/NAT) | Last Seen |",
        "|---:|---|---|---:|---:|---:|---:|---|---:|",
    ]
    for it in forecast["micro_topics"][:40]:
        prof = f"{it['pct_mcq']:.0f}/{it['pct_msq']:.0f}/{it['pct_nat']:.0f}"
        ls = str(it["last_seen_year"]) if it["last_seen_year"] is not None else "Never"
        lines.append(
            f"| {it['rank']} | {it['subject']} | {it['micro_topic']} | **{it['expected_marks']:.2f}** | {it['expected_questions']:.3f} | **{100*it['p_my_shift']:.1f}%** | {100*it['p_either_shift']:.1f}% | {prof} | {ls} |"
        )

    lines += [
        "",
        "## 4. Top 30 Skill Groups (214 Roll-Up Layer)",
        "",
        "| Rank | Subject | Skill Group | Active MTs | E[Qs] | E[Marks] | P(>=1 My Shift) | Leading Atomic MTs |",
        "|---:|---|---|---:|---:|---:|---:|---|",
    ]
    for idx, sg in enumerate(forecast["skill_groups"][:30], 1):
        top_str = "; ".join(sg["top_micro_topics"][:2])
        lines.append(
            f"| {idx} | {sg['subject']} | {sg['skill_group']} | {sg['n_micro_topics']} | {sg['expected_questions']:.2f} | **{sg['expected_marks']:.2f}** | {100*sg['p_at_least_1_my_shift']:.1f}% | {top_str} |"
        )

    if backtest is not None:
        lines += [
            "",
            "## 5. Zero-Leakage Individual-Paper Walk-Forward Backtest",
            "",
        ]
        for wname, wdata in backtest["windows"].items():
            lines += [
                f"### Window: `{wname}` ({wdata['n_papers']} Individual 65-Q Test Papers)",
                "",
                "| Model | Pois NLL | Bern NLL | Brier x 1000 | AUROC | ECE | Q-Cov@65 | Q-Cov@100 | Marks@100 | Marks@150 |",
                "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            ]
            for mname, mvals in wdata["models"].items():
                lines.append(
                    f"| `{mname}` | {mvals['pois_nll']:.3f} | {mvals['bern_nll']:.3f} | {mvals['brier_x1000']:.3f} | {mvals['auroc']:.4f} | {mvals['ece']:.4f} | {mvals['q_cov'][65]:.2f}% | {mvals['q_cov'][100]:.2f}% | {mvals['marks_cov'][100]:.2f}% | {mvals['marks_cov'][150]:.2f}% |"
                )
            mse = wdata["marks_per_q_mse"]
            lines += [
                "",
                f"- **Hierarchical EB Marks/Q MSE:** `{mse['const_mse']:.4f}` (constant) -> `{mse['eb_mse']:.4f}` (`-{mse['reduction_pct']:.1f}%`, paired $t$-test $p = {mse['paired_t_p']:.4f}$); `Marks-Cov@100` lifts from `{wdata['models']['4L_MoM_Binom']['marks_cov_by_lambda_100']:.2f}` (rank by rate) to `{wdata['models']['4L_MoM_Binom']['marks_cov'][100]:.2f}` (rank by expected marks).",
                "",
            ]

    with (out_dir / f"GATE_{ty}_FORECAST_REPORT_V3.md").open("w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def print_summary(forecast: dict[str, Any] | None, backtest: dict[str, Any] | None) -> None:
    if backtest is not None:
        print("\n=== ZERO-LEAKAGE WALK-FORWARD BACKTEST SUMMARY ===")
        for wname, wdata in backtest["windows"].items():
            print(f"\n[{wname} | {wdata['n_papers']} individual 65-Q papers]")
            for mname, mv in wdata["models"].items():
                print(
                    f"  {mname:20s} | Pois={mv['pois_nll']:7.3f} | Bern={mv['bern_nll']:7.3f} | "
                    f"Br*1k={mv['brier_x1000']:6.3f} | AUC={mv['auroc']:.4f} | ECE={mv['ece']:.4f} | "
                    f"Q65={mv['q_cov'][65]:5.2f}% Q100={mv['q_cov'][100]:5.2f}% Q150={mv['q_cov'][150]:5.2f}% | "
                    f"M100={mv['marks_cov'][100]:5.2f} M150={mv['marks_cov'][150]:5.2f}"
                )
            mse = wdata["marks_per_q_mse"]
            print(
                f"  Marks/Q MSE: const={mse['const_mse']:.4f} -> EB={mse['eb_mse']:.4f} "
                f"(-{mse['reduction_pct']:.2f}%, t p={mse['paired_t_p']:.4e})"
            )
            for bname, tests in wdata["significance_vs_4L_MoM_Binom"].items():
                bt = tests["bern_nll"]
                print(
                    f"  Sig [Bern] 4L_MoM_Binom vs {bname:18s}: wins={bt['champion_wins']:2d}/{bt['n_papers']} "
                    f"(sign p={bt['sign_p']:.4f}, t p={bt['paired_t_p']:.4f})"
                )

    if forecast is not None:
        cs = forecast["conservation_summary"]
        cfg = forecast["config"]
        print(f"\n=== GATE CS {forecast['target_year']} FORECAST SUMMARY ===")
        print(
            f"  Active universe: {cs['total_active_micro_topics']} MTs | "
            f"{cs['active_subjects']} subjects | {cs['active_topics']} topics | {cs['active_skill_groups']} skill groups"
        )
        print(
            f"  Conservation   : {cs['total_expected_questions']:.2f} Qs ({cs['ga_expected_questions']:.2f} GA + {cs['cs_expected_questions']:.2f} CS) | "
            f"{cs['total_expected_marks']:.2f} Marks ({cs['ga_expected_marks']:.2f} GA + {cs['cs_expected_marks']:.2f} CS)"
        )
        print(
            f"  MoM Calibration: k_MoM={cfg['k_mom_underdispersed']:.4f} -> E[unique MTs]={cs['expected_unique_mts_per_paper']:.2f}"
        )
        print("  Cumulative Yield:")
        for k_str in ("40", "65", "100", "150", "200"):
            if k_str in forecast["cumulative_yield_milestones"]:
                ms = forecast["cumulative_yield_milestones"][k_str]
                print(
                    f"    Top {int(k_str):3d}: {ms['expected_questions_covered']:5.2f} Qs ({ms['expected_q_cov_pct']:5.2f}%) | {ms['expected_marks_covered']:5.2f} Marks"
                )
        print("  Top 10 Atomic Micro-Topics by Expected Marks:")
        for it in forecast["micro_topics"][:10]:
            print(
                f"    #{it['rank']:2d} {it['expected_marks']:4.2f}m | P={100*it['p_my_shift']:4.1f}% (Either={100*it['p_either_shift']:4.1f}%) | "
                f"{it['subject']} > {it['micro_topic']}"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="GATE CS v3 Closed-Form Hierarchical EB Forecaster")
    parser.add_argument("--root", type=Path, default=Path("."), help="Project directory containing Q.json")
    parser.add_argument("--out-dir", type=Path, default=Path("."), help="Directory for output files")
    parser.add_argument("--target-year", type=int, default=2027, help="Target GATE year to forecast")
    parser.add_argument("--include-dropped-weight", type=float, default=0.0, help="Prior weight in [0,1] for 7 dropped_in_2027 MTs")
    parser.add_argument("--backtest-only", action="store_true", help="Run walk-forward backtest only")
    parser.add_argument("--forecast-only", action="store_true", help="Generate target forecast only")
    args = parser.parse_args()

    cfg = ModelConfig(include_dropped_weight=args.include_dropped_weight)
    questions, mt_info = load_data(args.root, include_dropped_weight=args.include_dropped_weight)
    corpus = GateCorpus(questions, mt_info)

    backtest = None if args.forecast_only else run_backtest(corpus, cfg)
    forecast = None if args.backtest_only else build_target_forecast(corpus, args.target_year, cfg)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    write_outputs(args.out_dir, forecast, backtest)
    print_summary(forecast, backtest)


if __name__ == "__main__":
    main()
