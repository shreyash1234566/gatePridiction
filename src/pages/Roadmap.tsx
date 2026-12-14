import React, { useState, useEffect, useMemo } from "react";
import { Link } from "react-router-dom";
import {
  Map as MapIcon,
  Clock,
  CalendarDays,
  TrendingUp,
  Target,
  BookOpen,
  CheckCircle2,
  Brain,
  Zap,
  Search,
  Filter,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
  Flame,
  Award,
  ArrowRight,
  Shield,
} from "lucide-react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Slider } from "@/components/ui/slider";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Progress } from "@/components/ui/progress";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import {
  GATE_DATA,
  MicroTopicPrediction,
  getTop200MicroTopics,
  getSubjectSummaries,
  getAllSubjects,
  getQuestionsByMicroTopic,
  getV4Validation,
  subjectIcons,
} from "@/data/gateData";
import {
  useAdaptiveSchedule,
  getDateForStudyDay,
  TOTAL_STUDY_DAYS,
  ROADMAP_EXAM_DATE,
} from "@/hooks/useAdaptiveSchedule";
import { cn } from "@/lib/utils";

const getMtKey = (m: MicroTopicPrediction, fallbackIdx: number): string =>
  m.id || `${m.subject}::${m.topic}::${m.micro_topic}::${m.rank ?? fallbackIdx + 1}`;

const getAssignedDayForRank = (rank: number): number => {
  if (rank <= 40) return Math.ceil(rank / 4); // Days 1..10 (4 MTs/day)
  return 10 + Math.ceil((rank - 40) / 5); // Days 11..42 (5 MTs/day)
};

interface PhaseInfo {
  id: number;
  title: string;
  dates: string;
  dayRange: string;
  band: string;
  mtRange: string;
  pace: string;
  marksMilestone: string;
  color: string;
  badgeClass: string;
  focus: string;
  rule: string;
}

const PHASES: PhaseInfo[] = [
  {
    id: 1,
    title: "Tier 1 Core Lock",
    dates: "Dec 14 – Dec 23, 2026",
    dayRange: "Days 1–10",
    band: "Ranks #1–#40",
    mtRange: "40 Atomic MTs",
    pace: "4 MTs / day",
    marksMilestone: "27.08 Expected Marks (26.4% Q-Cov)",
    color: "border-t-emerald-500",
    badgeClass: "bg-emerald-500/15 text-emerald-700 border-emerald-500/30",
    focus: "Highest-probability GATE CS & GA staples (Recursion, Logical Puzzles, Pipeline Speedup, Cache Sizing, Regular Expressions, Kruskal, Probability, Conflict Serializability).",
    rule: "Solve EVERY historical PYQ for each of the #1–#40 micro-topics before moving on.",
  },
  {
    id: 2,
    title: "Tier 2 High-Yield Push",
    dates: "Dec 24, 2026 – Jan 4, 2027",
    dayRange: "Days 11–22",
    band: "Ranks #41–#100",
    mtRange: "+60 Atomic MTs (Cum 100)",
    pace: "5 MTs / day",
    marksMilestone: "48.86 Cumulative Marks (47.9% Q-Cov)",
    color: "border-t-blue-500",
    badgeClass: "bg-blue-500/15 text-blue-700 border-blue-500/30",
    focus: "Locking the Top 100 frontier (~50 marks before GA mastery bonus). Core OS Sync, CPU Scheduling, COA Pipelining, DBMS B+ Trees & BCNF, TOC DFA/CFG, Graph Theory & Linear Algebra.",
    rule: "Complete daily 15-min GA timed drill alongside 5 MTs/day to stabilize 13+/15 GA.",
  },
  {
    id: 3,
    title: "Tier 3 Coverage Expansion",
    dates: "Jan 5 – Jan 14, 2027",
    dayRange: "Days 23–32",
    band: "Ranks #101–#150",
    mtRange: "+50 Atomic MTs (Cum 150)",
    pace: "5 MTs / day",
    marksMilestone: "61.68 Cumulative Marks (60.8% Q-Cov)",
    color: "border-t-purple-500",
    badgeClass: "bg-purple-500/15 text-purple-700 border-purple-500/30",
    focus: "Breaking the 60+ raw marks barrier across Compiler Parsing/SDT, CN IPv4/TCP/Sliding Window, Digital Logic K-Maps/Counters, and Matrix Algebra.",
    rule: "Track every NAT rounding mistake & MSQ partial trap in your Mistake Log.",
  },
  {
    id: 4,
    title: "Tier 4A @200 Completion",
    dates: "Jan 15 – Jan 24, 2027",
    dayRange: "Days 33–42",
    band: "Ranks #151–#200",
    mtRange: "+50 Atomic MTs (ALL 200 DONE)",
    pace: "5 MTs / day",
    marksMilestone: "71.83 Expected Marks (74.0 avg on 2024–26)",
    color: "border-t-indigo-500",
    badgeClass: "bg-indigo-500/15 text-indigo-700 border-indigo-500/30",
    focus: "Completing the @200 saturation frontier: 200 exact atomic MTs capturing 71.1% Q-Cov (max-Q) and 71.83 Expected Marks (94%–102.5% of the 25-paper oracle ceiling).",
    rule: "Do NOT chase random #201–#496 long-tail topics yet — finishing #1–#200 cleanly wins first!",
  },
  {
    id: 5,
    title: "@200 Full Mocks & Weak-MT Blitz",
    dates: "Jan 25 – Feb 1, 2027",
    dayRange: "Days 43–50",
    band: "Unchecked / Weak @200",
    mtRange: "4 Full 65-Q Timed Mocks",
    pace: "Mock + Error Audit every 2 days",
    marksMilestone: "Target 62–72+ Mock Score",
    color: "border-t-rose-500",
    badgeClass: "bg-rose-500/15 text-rose-700 border-rose-500/30",
    focus: "Alternate full 3-hour 65-Q mocks (2024–2026 sets or simulated papers) with surgical re-drills of any unchecked or missed @200 atomic MTs.",
    rule: "Re-solve every unchecked @200 MT highlighted in your Today queue.",
  },
  {
    id: 6,
    title: "Formula Taper & Exam Execution",
    dates: "Feb 2 – Feb 6, 2027 (Exam Feb 7)",
    dayRange: "Days 51–55",
    band: "Top #1–#100 Formula Recall",
    mtRange: "20 MTs/day Rapid Formula Scan",
    pace: "Light Recall + Rest",
    marksMilestone: "Exam Readiness Peak",
    color: "border-t-amber-500",
    badgeClass: "bg-amber-500/15 text-amber-800 border-amber-500/30",
    focus: "Zero new topics. Rapid recall of #1–#100 formulas, corner cases, IEEE 754 / Cache / Pipelining / Asymptotic tables, and 8h sleep discipline.",
    rule: "Exam Order: GA first (20m, target 13+/15) -> NATs (0 neg marking) -> 2M MCQs -> 1M MCQs.",
  },
];

const WEEKLY_SPRINTS = [
  { week: "Week 1", dates: "Dec 14 – Dec 20, 2026", days: "Days 1–7", ranks: "#1 – #28", goal: "Lock 28 Tier-1 MTs (~20.1 Expected Marks) + establish daily GA habit." },
  { week: "Week 2", dates: "Dec 21 – Dec 27, 2026", days: "Days 8–14", ranks: "#29 – #60", goal: "Finish Tier 1 (#40 = 27.08m) & surge into Tier 2 core OS/DS/Algo." },
  { week: "Week 3", dates: "Dec 28, 2026 – Jan 3, 2027", days: "Days 15–21", ranks: "#61 – #95", goal: "Cross 45+ Expected Marks; heavy Databases, TOC, COA & GA drill." },
  { week: "Week 4", dates: "Jan 4 – Jan 10, 2027", days: "Days 22–28", ranks: "#96 – #130", goal: "Pass @100 milestone (48.86m / 47.9% Q-Cov) & lock Discrete Math + CN." },
  { week: "Week 5", dates: "Jan 11 – Jan 17, 2027", days: "Days 29–35", ranks: "#131 – #165", goal: "Pass @150 milestone (61.68m / 60.8% Q-Cov); Compiler Design & Digital Logic." },
  { week: "Week 6", dates: "Jan 18 – Jan 24, 2027", days: "Days 36–42", ranks: "#166 – #200", goal: "COMPLETE ALL @200 (71.83 Expected Marks / 74.0 avg on 2024–26)!" },
  { week: "Week 7", dates: "Jan 25 – Jan 31, 2027", days: "Days 43–49", ranks: "Mocks 1–4 + Weak @200", goal: "Full-length timed 65-Q papers & unchecked @200 MT remediation." },
  { week: "Week 8", dates: "Feb 1 – Feb 7, 2027", days: "Days 50–55 + EXAM", ranks: "Top #1–#100 Taper", goal: "Final weak-spot check, rapid formula recall #1–#100, Exam on Feb 7!" },
];

const MILESTONE_CHECKPOINTS = [
  { id: "v4_m1", date: "Dec 14, 2026", title: "Day 1 Launch — Tier 1 Begins (#1–#4)", desc: "Start with Rank #1 Recursion, #2 Logical Puzzles, #3 Pipeline Speedup, #4 Cache Sizing.", target: "3.92 Expected Marks on Day 1" },
  { id: "v4_m2", date: "Dec 23, 2026", title: "Phase 1 Complete — Top 40 Mastered", desc: "All #1–#40 atomic micro-topics & PYQs solved.", target: "27.08 Expected Marks (26.4% Q-Cov)" },
  { id: "v4_m3", date: "Jan 4, 2027", title: "Phase 2 Complete — @100 Checkpoint", desc: "Top 100 atomic micro-topics mastered + GA scoring 12+/15.", target: "48.86 Expected Marks (47.9% Q-Cov)" },
  { id: "v4_m4", date: "Jan 14, 2027", title: "Phase 3 Complete — @150 Checkpoint", desc: "150 micro-topics mastered across all 12 active subjects.", target: "61.68 Expected Marks (60.8% Q-Cov)" },
  { id: "v4_m5", date: "Jan 24, 2027", title: "Phase 4 Complete — FULL @200 LOCKED", desc: "All 200 highest-ROI atomic micro-topics completed on schedule.", target: "71.83 Expected Marks (74.0 avg 2024–26)" },
  { id: "v4_m6", date: "Feb 1, 2027", title: "Phase 5 Complete — Mock & Error Audit", desc: "4 full 3-hour papers complete, unchecked @200 gaps closed.", target: "62–72+ Mock Score Stability" },
  { id: "v4_m7", date: "Feb 7, 2027", title: "GATE CS 2027 EXAM DAY", desc: "Execute GA -> NATs -> 2-Mark -> 1-Mark sequence cleanly.", target: "70+ Marks Execution" },
];

const getPhaseObj = (day: number): PhaseInfo => {
  if (day <= 10) return PHASES[0];
  if (day <= 22) return PHASES[1];
  if (day <= 32) return PHASES[2];
  if (day <= 42) return PHASES[3];
  if (day <= 50) return PHASES[4];
  return PHASES[5];
};

const formatShortSubject = (subj: string): string => {
  if (subj === "Computer Organization and Architecture") return "COA";
  if (subj === "Programming and Data Structures") return "Prog & DS";
  if (subj === "Theory of Computation") return "TOC";
  if (subj === "Engineering Mathematics") return "Engg Math";
  if (subj === "Discrete Mathematics") return "Discrete Math";
  if (subj === "General Aptitude") return "GA";
  return subj;
};

export default function Roadmap() {
  const {
    currentDay,
    setCurrentDay,
    resetToDayOne,
    streak,
    lowEnergyMode,
    toggleLowEnergyMode,
    completeDay,
    masteredMtIds,
    toggleMasteredMt,
    markDayMicroTopics,
  } = useAdaptiveSchedule(6, 10);

  const top200 = useMemo(() => getTop200MicroTopics(), []);
  const subjectSummaries = useMemo(() => getSubjectSummaries(), []);
  const allSubjects = useMemo(() => getAllSubjects(), []);
  const v4Val = useMemo(() => getV4Validation(), []);

  // Live countdown to Feb 7, 2027
  const [daysUntilExam, setDaysUntilExam] = useState(55);
  useEffect(() => {
    const today = new Date();
    const exam = new Date(`${ROADMAP_EXAM_DATE}T09:00:00`);
    const diff = Math.max(0, Math.ceil((exam.getTime() - today.getTime()) / (1000 * 60 * 60 * 24)));
    setDaysUntilExam(diff);
  }, []);

  // Customizable daily study time sliders (minutes)
  const [minsWarmup, setMinsWarmup] = useState<number>(() => parseInt(localStorage.getItem("gate2027_v4_mins_w") || "20", 10));
  const [minsCore, setMinsCore] = useState<number>(() => parseInt(localStorage.getItem("gate2027_v4_mins_c") || "120", 10));
  const [minsGa, setMinsGa] = useState<number>(() => parseInt(localStorage.getItem("gate2027_v4_mins_g") || "25", 10));
  const [minsPyq, setMinsPyq] = useState<number>(() => parseInt(localStorage.getItem("gate2027_v4_mins_p") || "75", 10));
  const [minsFormula, setMinsFormula] = useState<number>(() => parseInt(localStorage.getItem("gate2027_v4_mins_f") || "30", 10));

  useEffect(() => {
    localStorage.setItem("gate2027_v4_mins_w", String(minsWarmup));
    localStorage.setItem("gate2027_v4_mins_c", String(minsCore));
    localStorage.setItem("gate2027_v4_mins_g", String(minsGa));
    localStorage.setItem("gate2027_v4_mins_p", String(minsPyq));
    localStorage.setItem("gate2027_v4_mins_f", String(minsFormula));
  }, [minsWarmup, minsCore, minsGa, minsPyq, minsFormula]);

  // Milestones checked state
  const [checkedMilestones, setCheckedMilestones] = useState<Record<string, boolean>>(() => {
    try {
      return JSON.parse(localStorage.getItem("gate2027_v4_milestones") || "{}");
    } catch {
      return {};
    }
  });
  const toggleMilestone = (id: string) => {
    setCheckedMilestones((prev) => {
      const next = { ...prev, [id]: !prev[id] };
      localStorage.setItem("gate2027_v4_milestones", JSON.stringify(next));
      return next;
    });
  };

  // Master List filters
  const [masterSearch, setMasterSearch] = useState("");
  const [masterBand, setMasterBand] = useState<"all" | "t1" | "t2" | "t3" | "t4">("all");
  const [masterSubject, setMasterSubject] = useState<string>("all");
  const [masterStatus, setMasterStatus] = useState<"all" | "remaining" | "mastered">("all");

  // Compute live @200 mastery stats
  const masteryStats = useMemo(() => {
    let masteredCount = 0;
    let lockedMarks = 0;
    let totalMarks = 0;
    let lockedQ = 0;
    let totalQ = 0;

    top200.forEach((m, idx) => {
      const key = getMtKey(m, idx);
      const em = m.expected_marks ?? 0;
      const eq = m.predicted_count ?? 0;
      totalMarks += em;
      totalQ += eq;
      if (masteredMtIds.has(key)) {
        masteredCount++;
        lockedMarks += em;
        lockedQ += eq;
      }
    });

    return {
      masteredCount,
      lockedMarks,
      totalMarks: GATE_DATA.meta.cumulative_yield_milestones?.["200"]?.expected_marks_covered ?? Number(totalMarks.toFixed(2)),
      lockedQ,
      totalQ: Number(totalQ.toFixed(2)),
      pct: (masteredCount / Math.max(1, top200.length)) * 100,
    };
  }, [top200, masteredMtIds]);

  // Today's assigned micro-topics for currentDay (1..55)
  const dayMicroTopics = useMemo(() => {
    if (currentDay <= 10) {
      return top200.slice((currentDay - 1) * 4, currentDay * 4);
    }
    if (currentDay <= 42) {
      const start = 40 + (currentDay - 11) * 5;
      return top200.slice(start, start + 5);
    }
    if (currentDay <= 50) {
      const unmastered = top200.filter((m, idx) => !masteredMtIds.has(getMtKey(m, idx)));
      if (unmastered.length > 0) {
        return unmastered.slice(0, 8);
      }
      const rotStart = ((currentDay - 43) * 8) % Math.max(1, top200.length - 8);
      return top200.slice(rotStart, rotStart + 8);
    }
    // Days 51..55: Rapid formula recall across Top 100 (20 MTs/day)
    const start = (currentDay - 51) * 20;
    return top200.slice(start, start + 20);
  }, [currentDay, top200, masteredMtIds]);

  const currentPhaseObj = getPhaseObj(currentDay);
  const scaleFactor = lowEnergyMode ? 0.5 : 1;
  const totalDailyMins = Math.round((minsWarmup + minsCore + minsGa + minsPyq + minsFormula) * scaleFactor);

  // Filtered @200 Master List
  const filteredMasterList = useMemo(() => {
    return top200
      .map((m, idx) => ({ m, idx, key: getMtKey(m, idx), rank: m.rank ?? idx + 1 }))
      .filter(({ m, key, rank }) => {
        if (masterBand === "t1" && rank > 40) return false;
        if (masterBand === "t2" && (rank <= 40 || rank > 100)) return false;
        if (masterBand === "t3" && (rank <= 100 || rank > 150)) return false;
        if (masterBand === "t4" && rank <= 150) return false;
        if (masterSubject !== "all" && m.subject !== masterSubject) return false;
        const isDone = masteredMtIds.has(key);
        if (masterStatus === "mastered" && !isDone) return false;
        if (masterStatus === "remaining" && isDone) return false;
        if (masterSearch.trim()) {
          const q = masterSearch.toLowerCase();
          if (
            !m.micro_topic.toLowerCase().includes(q) &&
            !m.topic.toLowerCase().includes(q) &&
            !m.subject.toLowerCase().includes(q) &&
            !(m.skill_group || "").toLowerCase().includes(q)
          ) {
            return false;
          }
        }
        return true;
      });
  }, [top200, masterBand, masterSubject, masterStatus, masterSearch, masteredMtIds]);

  const todayAllDone =
    dayMicroTopics.length > 0 &&
    dayMicroTopics.every((m, idx) => masteredMtIds.has(getMtKey(m, idx)));

  const handleCompleteToday = () => {
    if (currentDay <= 42) {
      const keys = dayMicroTopics.map((m, idx) => getMtKey(m, idx));
      markDayMicroTopics(keys, true);
    }
    completeDay();
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto animate-fade-in pb-10">
      {/* HERO / PROGRESS HEADER */}
      <Card className="border border-border bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950 text-slate-100 shadow-xl">
        <CardContent className="pt-6 pb-6">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge className="bg-indigo-600 hover:bg-indigo-600 text-white font-mono">
                  v4 @200 ROADMAP
                </Badge>
                <Badge variant="outline" className="text-emerald-300 border-emerald-500/40 bg-emerald-500/10">
                  Start: Today (Dec 14, 2026) → Exam: Feb 7, 2027
                </Badge>
                {streak > 0 && (
                  <Badge variant="outline" className="text-orange-300 border-orange-500/40 bg-orange-500/10 gap-1">
                    <Flame className="h-3 w-3" /> {streak} Day Streak
                  </Badge>
                )}
              </div>
              <h1 className="text-2xl md:text-3xl font-bold tracking-tight flex items-center gap-2.5">
                <MapIcon className="h-7 w-7 text-indigo-400" />
                GATE CS 2027 — Top 200 (@200) Mastery Plan
              </h1>
              <p className="text-sm text-slate-300 max-w-2xl">
                Study the exact <strong className="text-white">200 highest-ROI v4 atomic micro-topics</strong> in
                42 days (4–5 MTs/day), then lock 4 full mocks &amp; formula taper before Feb 7, 2027.
              </p>
            </div>

            {/* 4 Key KPI Tiles */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 flex-shrink-0">
              <div className="bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-center">
                <p className="text-2xl font-bold font-mono text-amber-400">{daysUntilExam}</p>
                <p className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">Days to Exam</p>
              </div>
              <div className="bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-center">
                <p className="text-2xl font-bold font-mono text-emerald-400">
                  {masteryStats.masteredCount}<span className="text-sm text-slate-400">/200</span>
                </p>
                <p className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">@200 Mastered</p>
              </div>
              <div className="bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-center">
                <p className="text-2xl font-bold font-mono text-indigo-300">
                  {masteryStats.lockedMarks.toFixed(1)}<span className="text-sm text-slate-400">/{masteryStats.totalMarks.toFixed(1)}</span>
                </p>
                <p className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">Marks Locked</p>
              </div>
              <div className="bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-center">
                <p className="text-2xl font-bold font-mono text-sky-300">
                  Day {currentDay}<span className="text-sm text-slate-400">/55</span>
                </p>
                <p className="text-[10px] uppercase tracking-wider text-slate-400 font-semibold">Active Session</p>
              </div>
            </div>
          </div>

          <div className="mt-5 space-y-1.5">
            <div className="flex justify-between text-xs text-slate-300">
              <span>@200 Saturation Progress ({masteryStats.pct.toFixed(1)}%)</span>
              <span className="font-mono">
                Target Frontier: 71.1% Q-Cov (max-Q) • {masteryStats.totalMarks.toFixed(2)} Expected Marks
                ({v4Val ? `${v4Val.top200_marks_cov_recent_6p.toFixed(1)}` : "74.0"} actual avg on 2024–26)
              </span>
            </div>
            <Progress value={masteryStats.pct} className="h-2 bg-white/10" indicatorClassName="bg-emerald-400" />
          </div>
        </CardContent>
      </Card>

      {/* MAIN TABS */}
      <Tabs defaultValue="today" className="space-y-6">
        <TabsList className="flex flex-wrap h-auto gap-1 bg-muted/60 p-1.5 rounded-xl">
          <TabsTrigger value="today" className="gap-1.5 text-xs md:text-sm">
            <Zap className="h-4 w-4 text-amber-500" /> TODAY&apos;S @200 SESSION
          </TabsTrigger>
          <TabsTrigger value="master" className="gap-1.5 text-xs md:text-sm">
            <Target className="h-4 w-4 text-indigo-500" /> @200 MASTER LIST ({masteryStats.masteredCount}/200)
          </TabsTrigger>
          <TabsTrigger value="phases" className="gap-1.5 text-xs md:text-sm">
            <Clock className="h-4 w-4 text-emerald-500" /> 6 PHASES
          </TabsTrigger>
          <TabsTrigger value="calendar" className="gap-1.5 text-xs md:text-sm">
            <CalendarDays className="h-4 w-4 text-blue-500" /> 8-WEEK SPRINT
          </TabsTrigger>
          <TabsTrigger value="roi" className="gap-1.5 text-xs md:text-sm">
            <TrendingUp className="h-4 w-4 text-purple-500" /> SUBJECT ROI MAP
          </TabsTrigger>
          <TabsTrigger value="strategy" className="gap-1.5 text-xs md:text-sm">
            <Award className="h-4 w-4 text-rose-500" /> MILESTONES &amp; STRATEGY
          </TabsTrigger>
        </TabsList>

        {/* ════════════════════════════════════════════════════════════════════════
            TAB 1: TODAY'S @200 SESSION (DEFAULT)
        ════════════════════════════════════════════════════════════════════════ */}
        <TabsContent value="today" className="space-y-6">
          {/* Day Controller Bar */}
          <Card>
            <CardContent className="pt-5 pb-5">
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="outline" className={currentPhaseObj.badgeClass}>
                      Phase {currentPhaseObj.id}: {currentPhaseObj.title}
                    </Badge>
                    <span className="text-xs font-mono text-muted-foreground">
                      {getDateForStudyDay(currentDay)}
                    </span>
                  </div>
                  <h2 className="text-xl font-bold">
                    Day {currentDay} of {TOTAL_STUDY_DAYS} —{" "}
                    {currentDay <= 10
                      ? `Tier 1 Queue (Ranks #${(currentDay - 1) * 4 + 1}–#${currentDay * 4})`
                      : currentDay <= 42
                      ? `Tier ${currentPhaseObj.id} Queue (Ranks #${40 + (currentDay - 11) * 5 + 1}–#${40 + (currentDay - 10) * 5})`
                      : currentDay <= 50
                      ? "Full Mock + Unchecked @200 Blitz"
                      : `Final Formula Taper #${(currentDay - 51) * 20 + 1}–#${(currentDay - 50) * 20}`}
                  </h2>
                  <p className="text-xs text-muted-foreground">{currentPhaseObj.rule}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setCurrentDay(currentDay - 1)}
                    disabled={currentDay <= 1}
                  >
                    <ChevronLeft className="h-4 w-4" /> Prev
                  </Button>
                  <Select value={String(currentDay)} onValueChange={(v) => setCurrentDay(parseInt(v, 10))}>
                    <SelectTrigger className="w-[155px] h-9">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {Array.from({ length: TOTAL_STUDY_DAYS }, (_, i) => i + 1).map((d) => (
                        <SelectItem key={d} value={String(d)}>
                          Day {d} • {getDateForStudyDay(d).replace(", 2026", "").replace(", 2027", "")}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setCurrentDay(currentDay + 1)}
                    disabled={currentDay >= TOTAL_STUDY_DAYS}
                  >
                    Next <ChevronRight className="h-4 w-4" />
                  </Button>
                  <Button variant="ghost" size="sm" onClick={resetToDayOne} title="Jump back to Day 1 (Dec 14, 2026)">
                    <RotateCcw className="h-3.5 w-3.5 mr-1" /> Day 1
                  </Button>
                </div>
              </div>

              {/* Action & Low Energy row */}
              <div className="mt-4 pt-4 border-t flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <Switch checked={lowEnergyMode} onCheckedChange={toggleLowEnergyMode} id="low-energy-toggle" />
                  <label htmlFor="low-energy-toggle" className="text-sm cursor-pointer">
                    <span className="font-medium">Low Energy Mode (50% duration)</span>
                    <span className="text-xs text-muted-foreground block">
                      Total planned focus today: <strong className="font-mono text-foreground">{totalDailyMins} mins</strong> ({(totalDailyMins / 60).toFixed(1)}h)
                    </span>
                  </label>
                </div>

                <Button onClick={handleCompleteToday} className="gap-2 bg-emerald-600 hover:bg-emerald-500 text-white">
                  <CheckCircle2 className="h-4 w-4" />
                  {todayAllDone && currentDay < TOTAL_STUDY_DAYS
                    ? "Session Complete — Advance Day"
                    : "Mark Session Done & Advance Day"}
                </Button>
              </div>
            </CardContent>
          </Card>

          {/* Today's Assigned v4 Micro-Topics */}
          <Card>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle className="text-lg flex items-center gap-2">
                    <Target className="h-5 w-5 text-indigo-600" />
                    Today&apos;s Assigned v4 Atomic Micro-Topics ({dayMicroTopics.length})
                  </CardTitle>
                  <CardDescription>
                    Check each micro-topic off once concept notes + PYQs are complete. All progress syncs with the @200 Master List.
                  </CardDescription>
                </div>
                <Badge variant="secondary" className="font-mono text-xs">
                  Day Worth:{" "}
                  {dayMicroTopics.reduce((acc, m) => acc + (m.expected_marks ?? 0), 0).toFixed(2)} Expected Marks
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {dayMicroTopics.map((m, idx) => {
                const rank = m.rank ?? idx + 1;
                const key = getMtKey(m, idx);
                const done = masteredMtIds.has(key);
                const pyqs = getQuestionsByMicroTopic(m.subject, m.topic, m.micro_topic);
                const practiceUrl = `/practice?subject=${encodeURIComponent(m.subject)}&topic=${encodeURIComponent(m.topic)}&microTopic=${encodeURIComponent(m.micro_topic)}`;

                return (
                  <div
                    key={key}
                    className={cn(
                      "flex flex-col md:flex-row md:items-center justify-between gap-3 p-4 rounded-xl border transition-all",
                      done ? "bg-emerald-50/60 border-emerald-300/60" : "bg-card hover:border-indigo-300/60"
                    )}
                  >
                    <div className="flex items-start gap-3 flex-1 min-w-0">
                      <Checkbox
                        checked={done}
                        onCheckedChange={() => toggleMasteredMt(key)}
                        className="mt-1"
                      />
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge className={cn("font-mono text-[10px]", rank <= 40 ? "bg-emerald-600" : rank <= 100 ? "bg-blue-600" : "bg-indigo-600")}>
                            Rank #{rank}
                          </Badge>
                          <Badge variant="outline" className="text-[10px]">
                            {subjectIcons[m.subject]} {formatShortSubject(m.subject)}
                          </Badge>
                          <span className="text-xs text-muted-foreground truncate">{m.topic}</span>
                        </div>
                        <p className={cn("font-semibold text-sm md:text-base", done && "line-through text-muted-foreground")}>
                          {m.micro_topic}
                        </p>
                        <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground font-mono">
                          <span className="text-indigo-700 font-bold">
                            E[Marks]: {(m.expected_marks ?? 0).toFixed(2)}m
                          </span>
                          <span>Shift Prob: {(m.p_my_shift ?? m.confidence).toFixed(1)}%</span>
                          {m.p_either_shift !== undefined && <span>Either: {m.p_either_shift.toFixed(1)}%</span>}
                          <span>
                            MCQ {m.pct_mcq ?? 0}% • MSQ {m.pct_msq ?? 0}% • NAT {m.pct_nat ?? 0}%
                          </span>
                          <span>PYQs: {pyqs.length}</span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 flex-shrink-0">
                      <Link to={practiceUrl}>
                        <Button size="sm" variant={pyqs.length > 0 ? "default" : "outline"} className="gap-1.5 text-xs">
                          <BookOpen className="h-3.5 w-3.5" />
                          Practice {pyqs.length > 0 ? `${pyqs.length} PYQs` : "Topic"}
                          <ArrowRight className="h-3.5 w-3.5" />
                        </Button>
                      </Link>
                    </div>
                  </div>
                );
              })}
            </CardContent>
          </Card>

          {/* 5 Daily Study Time Blocks + Sliders */}
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base flex items-center gap-2">
                <Clock className="h-4 w-4 text-primary" />
                Daily Time Blocks ({totalDailyMins} mins{lowEnergyMode ? " — Low Energy 50%" : ""})
              </CardTitle>
            </CardHeader>
            <CardContent className="grid md:grid-cols-5 gap-4">
              {[
                { label: "1. Warm-Up Recall", val: minsWarmup, set: setMinsWarmup, max: 60, desc: "Yesterday's @200 formulas from memory" },
                { label: "2. Core @200 Deep Work", val: minsCore, set: setMinsCore, max: 240, desc: "Study today's top-ranked atomic MTs" },
                { label: "3. Daily GA Lock", val: minsGa, set: setMinsGa, max: 60, desc: "Timed Verbal + Quant to hold 13+/15" },
                { label: "4. @200 PYQ Sprint", val: minsPyq, set: setMinsPyq, max: 180, desc: "Solve exact 2011–2026 matched PYQs" },
                { label: "5. Mistake & NAT Log", val: minsFormula, set: setMinsFormula, max: 90, desc: "Log errors & edge-case traps" },
              ].map((blk) => (
                <div key={blk.label} className="p-3 rounded-lg border bg-muted/20 space-y-2">
                  <div className="flex justify-between items-center text-xs font-semibold">
                    <span>{blk.label}</span>
                    <span className="font-mono text-primary">{Math.round(blk.val * scaleFactor)}m</span>
                  </div>
                  <p className="text-[11px] text-muted-foreground min-h-[32px]">{blk.desc}</p>
                  <Slider
                    value={[blk.val]}
                    min={10}
                    max={blk.max}
                    step={5}
                    onValueChange={([v]) => blk.set(v)}
                  />
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        {/* ════════════════════════════════════════════════════════════════════════
            TAB 2: @200 MASTER LIST
        ════════════════════════════════════════════════════════════════════════ */}
        <TabsContent value="master" className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <CardTitle className="text-lg flex items-center gap-2">
                    <Target className="h-5 w-5 text-indigo-600" />
                    Top 200 v4 Atomic Micro-Topics (@200 Saturation Frontier)
                  </CardTitle>
                  <CardDescription>
                    Ranked strictly by 2027 Expected Marks contribution. Checking items off tracks exact expected marks locked.
                  </CardDescription>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant="outline" className="font-mono">
                    {masteryStats.masteredCount}/200 Done
                  </Badge>
                  <Badge className="bg-emerald-600 font-mono">
                    {masteryStats.lockedMarks.toFixed(2)} / {masteryStats.totalMarks.toFixed(2)} Marks
                  </Badge>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* Filters */}
              <div className="flex flex-wrap gap-3 items-end">
                <div className="flex-1 min-w-[200px]">
                  <label className="text-xs text-muted-foreground mb-1 block">Search</label>
                  <div className="relative">
                    <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                    <Input
                      value={masterSearch}
                      onChange={(e) => setMasterSearch(e.target.value)}
                      placeholder="Filter rank, micro-topic, skill group..."
                      className="pl-9 h-9"
                    />
                  </div>
                </div>
                <div className="w-44">
                  <label className="text-xs text-muted-foreground mb-1 block">Tier Band</label>
                  <Select value={masterBand} onValueChange={(v) => setMasterBand(v as typeof masterBand)}>
                    <SelectTrigger className="h-9"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">All @200 (1–200)</SelectItem>
                      <SelectItem value="t1">Tier 1 (#1–#40)</SelectItem>
                      <SelectItem value="t2">Tier 2 (#41–#100)</SelectItem>
                      <SelectItem value="t3">Tier 3 (#101–#150)</SelectItem>
                      <SelectItem value="t4">Tier 4A (#151–#200)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div className="w-48">
                  <label className="text-xs text-muted-foreground mb-1 block">Subject</label>
                  <Select value={masterSubject} onValueChange={setMasterSubject}>
                    <SelectTrigger className="h-9"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">All 12 Subjects</SelectItem>
                      {allSubjects.map((s) => (
                        <SelectItem key={s} value={s}>{subjectIcons[s]} {formatShortSubject(s)}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="w-36">
                  <label className="text-xs text-muted-foreground mb-1 block">Status</label>
                  <Select value={masterStatus} onValueChange={(v) => setMasterStatus(v as typeof masterStatus)}>
                    <SelectTrigger className="h-9"><SelectValue /></SelectTrigger>
                    <SelectContent>
                      <SelectItem value="all">All</SelectItem>
                      <SelectItem value="remaining">Remaining</SelectItem>
                      <SelectItem value="mastered">Mastered</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>

              <p className="text-xs text-muted-foreground">
                Showing <strong>{filteredMasterList.length}</strong> of 200 @200 micro-topics
              </p>

              {/* Master Table/List */}
              <div className="space-y-2 max-h-[650px] overflow-y-auto pr-1">
                {filteredMasterList.map(({ m, key, rank }) => {
                  const done = masteredMtIds.has(key);
                  const assignedDay = getAssignedDayForRank(rank);
                  const practiceUrl = `/practice?subject=${encodeURIComponent(m.subject)}&topic=${encodeURIComponent(m.topic)}&microTopic=${encodeURIComponent(m.micro_topic)}`;

                  return (
                    <div
                      key={key}
                      className={cn(
                        "flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 rounded-lg border text-sm transition-colors",
                        done ? "bg-emerald-50/50 border-emerald-300/60" : "bg-card hover:bg-muted/30"
                      )}
                    >
                      <div className="flex items-start gap-3 min-w-0 flex-1">
                        <Checkbox checked={done} onCheckedChange={() => toggleMasteredMt(key)} className="mt-0.5" />
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-mono text-xs font-bold px-1.5 py-0.5 rounded bg-indigo-100 text-indigo-800">
                              #{rank}
                            </span>
                            <Badge variant="outline" className="text-[10px]">
                              Day {assignedDay} • {getDateForStudyDay(assignedDay).replace(", 2026", "").replace(", 2027", "")}
                            </Badge>
                            <span className="text-[11px] text-muted-foreground">
                              {subjectIcons[m.subject]} {formatShortSubject(m.subject)} › {m.topic}
                            </span>
                          </div>
                          <p className={cn("font-medium mt-1 truncate", done && "line-through text-muted-foreground")} title={m.micro_topic}>
                            {m.micro_topic}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-3 flex-shrink-0 pl-7 sm:pl-0">
                        <div className="text-right font-mono text-xs">
                          <span className="font-bold text-indigo-700">{(m.expected_marks ?? 0).toFixed(2)}m</span>
                          <span className="text-muted-foreground ml-1.5">({(m.p_my_shift ?? m.confidence).toFixed(1)}%)</span>
                        </div>
                        <Link to={practiceUrl}>
                          <Button variant="outline" size="sm" className="h-7 text-xs">
                            Practice
                          </Button>
                        </Link>
                      </div>
                    </div>
                  );
                })}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        {/* ════════════════════════════════════════════════════════════════════════
            TAB 3: 6 PHASES
        ════════════════════════════════════════════════════════════════════════ */}
        <TabsContent value="phases" className="space-y-4">
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
            {PHASES.map((p) => (
              <Card key={p.id} className={cn("border-t-4", p.color)}>
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between gap-2">
                    <Badge variant="outline" className={p.badgeClass}>Phase {p.id} • {p.dayRange}</Badge>
                    <span className="text-xs font-mono text-muted-foreground">{p.dates}</span>
                  </div>
                  <CardTitle className="text-lg pt-1">{p.title}</CardTitle>
                  <CardDescription className="font-mono text-xs">
                    {p.band} • {p.mtRange} • {p.pace}
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div className="p-2.5 rounded-lg bg-muted/40 font-mono text-xs font-semibold text-primary">
                    🎯 {p.marksMilestone}
                  </div>
                  <p className="text-xs text-muted-foreground leading-relaxed">{p.focus}</p>
                  <p className="text-xs border-l-2 border-primary/50 pl-2.5 italic text-foreground/80">
                    Rule: {p.rule}
                  </p>
                </CardContent>
              </Card>
            ))}
          </div>
        </TabsContent>

        {/* ════════════════════════════════════════════════════════════════════════
            TAB 4: 8-WEEK SPRINT CALENDAR (DEC 14 – FEB 7)
        ════════════════════════════════════════════════════════════════════════ */}
        <TabsContent value="calendar" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <CalendarDays className="h-5 w-5 text-blue-600" />
                8-Week Countdown Calendar (Dec 14, 2026 → Feb 7, 2027)
              </CardTitle>
              <CardDescription>
                Each week converts daily 4–5 micro-topic quotas into predictable marks milestones.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {WEEKLY_SPRINTS.map((w) => (
                <div key={w.week} className="p-4 rounded-xl border bg-card space-y-2">
                  <div className="flex items-center justify-between">
                    <Badge variant="secondary" className="font-mono">{w.week}</Badge>
                    <span className="text-[11px] font-mono text-muted-foreground">{w.days}</span>
                  </div>
                  <p className="text-xs font-semibold text-primary">{w.dates}</p>
                  <p className="text-sm font-bold">{w.ranks}</p>
                  <p className="text-xs text-muted-foreground leading-relaxed">{w.goal}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        {/* ════════════════════════════════════════════════════════════════════════
            TAB 5: 12-SUBJECT v4 ROI MAP
        ════════════════════════════════════════════════════════════════════════ */}
        <TabsContent value="roi" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <Brain className="h-5 w-5 text-purple-600" />
                12 Active Subjects — v4 Expected Weightage vs @200 Allocation
              </CardTitle>
              <CardDescription>
                Exact 2027 conservation weights (10 GA = 15.0 Marks + 55 CS = 85.0 Marks = 100.0 Marks) and how many @200 MTs live in each subject.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {subjectSummaries.map((s) => (
                <div key={s.subject} className="p-4 rounded-xl border bg-card space-y-2.5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-bold text-sm truncate" title={s.subject}>
                        {subjectIcons[s.subject]} {s.subject}
                      </p>
                      <p className="text-[11px] text-muted-foreground font-mono">
                        {s.section} • {s.n_micro_topics} active MTs
                      </p>
                    </div>
                    <Badge className="font-mono text-xs bg-indigo-600">
                      {s.expected_marks.toFixed(1)}M
                    </Badge>
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-center bg-muted/30 p-2 rounded-lg font-mono text-xs">
                    <div>
                      <p className="text-[10px] text-muted-foreground">Total E[Q]</p>
                      <p className="font-bold">{s.expected_questions.toFixed(1)}</p>
                    </div>
                    <div>
                      <p className="text-[10px] text-muted-foreground">@200 MTs</p>
                      <p className="font-bold text-indigo-700">{s.top200_count}</p>
                    </div>
                    <div>
                      <p className="text-[10px] text-muted-foreground">@200 Marks</p>
                      <p className="font-bold text-emerald-700">{s.top200_expected_marks.toFixed(1)}m</p>
                    </div>
                  </div>

                  <div className="space-y-1">
                    {s.top_micro_topics.slice(0, 2).map((tm, i) => (
                      <p key={i} className="text-[11px] text-muted-foreground truncate" title={tm}>
                        • {tm}
                      </p>
                    ))}
                  </div>

                  <Link to={`/practice?subject=${encodeURIComponent(s.subject)}`}>
                    <Button variant="outline" size="sm" className="w-full h-7 text-xs mt-1">
                      Practice {formatShortSubject(s.subject)} PYQs →
                    </Button>
                  </Link>
                </div>
              ))}
            </CardContent>
          </Card>
        </TabsContent>

        {/* ════════════════════════════════════════════════════════════════════════
            TAB 6: MILESTONES & v4 STRATEGY
        ════════════════════════════════════════════════════════════════════════ */}
        <TabsContent value="strategy" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg flex items-center gap-2">
                <Award className="h-5 w-5 text-rose-500" />
                Checkpoints (Dec 14, 2026 → Feb 7, 2027)
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {MILESTONE_CHECKPOINTS.map((m) => (
                <div
                  key={m.id}
                  className={cn(
                    "flex items-start gap-3 p-3.5 rounded-xl border",
                    checkedMilestones[m.id] ? "bg-emerald-50/50 border-emerald-300/60" : "bg-card"
                  )}
                >
                  <Checkbox
                    checked={!!checkedMilestones[m.id]}
                    onCheckedChange={() => toggleMilestone(m.id)}
                    className="mt-1"
                  />
                  <div className="flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className={cn("font-bold text-sm", checkedMilestones[m.id] && "line-through text-muted-foreground")}>
                        {m.title}
                      </p>
                      <Badge variant="outline" className="font-mono text-[10px]">
                        {m.date}
                      </Badge>
                    </div>
                    <p className="text-xs text-muted-foreground mt-1">{m.desc}</p>
                    <p className="text-xs font-mono font-semibold text-indigo-700 mt-1">{m.target}</p>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card className="border-primary/20 bg-primary/5">
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <Shield className="h-5 w-5 text-primary" />
                Why @200 Is the Mathematical Peak (v4 Walk-Forward Proof)
              </CardTitle>
            </CardHeader>
            <CardContent className="grid md:grid-cols-2 gap-4 text-xs text-muted-foreground leading-relaxed">
              <div className="space-y-2 bg-card p-4 rounded-xl border">
                <p className="font-bold text-foreground">Zero-Leakage v4 Empirical Performance</p>
                <p>
                  Across 17 zero-leakage expanding-window holdout papers (2016–2026), v4 achieves{" "}
                  <strong>ECE = {v4Val ? `${v4Val.ece_pct_17p.toFixed(2)}%` : "0.70%"}</strong> and beats v3 on{" "}
                  <strong>{v4Val?.bern_nll_wins_vs_v3 ?? 15}/{v4Val?.bern_nll_n_papers ?? 17} papers</strong> (paired t p ={" "}
                  {v4Val?.bern_nll_p_value?.toFixed(4) ?? "0.0021"}).
                </p>
                <p>
                  On the most recent 6 papers (2024–2026), studying just <strong>@200</strong> (40.3% of the 496-MT syllabus)
                  delivered an actual average of <strong>{v4Val?.top200_marks_cov_recent_6p?.toFixed(1) ?? "74.0"} / 100 marks</strong> —
                  reaching 94%–102.5% of the theoretical hindsight ceiling!
                </p>
              </div>
              <div className="space-y-2 bg-card p-4 rounded-xl border">
                <p className="font-bold text-foreground">Exam-Day Attempt Protocol (Feb 7, 2027)</p>
                <p>
                  1. <strong>GA First (Minutes 0–22):</strong> Secure 13–14 / 15 marks before fatigue hits.<br />
                  2. <strong>NATs (Zero Negative Marking):</strong> Attempt every calculable NAT on @200 topics (Recursion, Pipeline CPI, Cache sizing, IPv4).<br />
                  3. <strong>2-Mark MCQs &amp; MSQs:</strong> Verify all subset conditions cleanly; avoid blind guesses (-0.66 penalty).<br />
                  4. <strong>1-Mark Quick Pass:</strong> Sweep definitions (Lexical phases, Normalization, Boolean identities).
                </p>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
