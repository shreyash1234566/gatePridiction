import { useState, useMemo, Fragment } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  GATE_DATA,
  getAllMicroTopicPredictions,
  getAllSubjects,
  subjectIcons,
  MicroTopicPrediction,
  getQuestionsByMicroTopic,
  getV4Validation,
} from "@/data/gateData";
import {
  Microscope,
  TrendingUp,
  TrendingDown,
  Minus,
  Sparkles,
  Search,
  Filter,
  ArrowUpDown,
  Eye,
  ChevronDown,
  ChevronRight,
  BarChart3,
  Clock,
  Flame,
  AlertTriangle,
  Info,
  Zap,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Link } from "react-router-dom";

const formatShortSubject = (subj: string): string => {
  if (subj === "Computer Organization and Architecture") return "COA";
  if (subj === "Programming and Data Structures") return "Prog & DS";
  if (subj === "Theory of Computation") return "TOC";
  if (subj === "Engineering Mathematics") return "Engg Math";
  if (subj === "Discrete Mathematics") return "Discrete Math";
  if (subj === "General Aptitude") return "GA";
  return subj.replace("Computer ", "").replace("Operating ", "Op ");
};

/**
 * Dedicated Micro-Topics Analysis Page (v4 Atomic Micro-Topics)
 * Shows granular v4 predictions (496 active atomic micro-topics, @200 Study Target)
 */
const MicroTopics = () => {
  const [selectedSubject, setSelectedSubject] = useState<string | undefined>();
  const [selectedTrend, setSelectedTrend] = useState<string | undefined>();
  const [tierScope, setTierScope] = useState<"all" | "top200" | "tier1" | "top100">("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [sortBy, setSortBy] = useState<"rank" | "confidence" | "predicted" | "recency" | "appearances">("rank");
  const [expandedRows, setExpandedRows] = useState<Set<string>>(new Set());
  const [viewMode, setViewMode] = useState<"table" | "cards">("table");
  const [confidenceFilter, setConfidenceFilter] = useState<"all" | "high" | "medium" | "low">("all");

  const subjects = getAllSubjects();
  const allMicroPredictions = useMemo(() => getAllMicroTopicPredictions(), []);
  const v4Val = useMemo(() => getV4Validation(), []);
  const milestones = GATE_DATA.meta.cumulative_yield_milestones || GATE_DATA.predictions_2027.meta.cumulative_yield_milestones;

  // Advanced filtering
  const filteredPredictions = useMemo(() => {
    let filtered = [...allMicroPredictions];

    if (tierScope === "tier1") {
      filtered = filtered.filter((m, idx) => (m.rank ?? idx + 1) <= 40);
    } else if (tierScope === "top100") {
      filtered = filtered.filter((m, idx) => (m.rank ?? idx + 1) <= 100);
    } else if (tierScope === "top200") {
      filtered = filtered.filter((m, idx) => m.in_top_200 || (m.rank ?? idx + 1) <= 200);
    }

    if (selectedSubject) {
      filtered = filtered.filter((m) => m.subject === selectedSubject);
    }

    if (selectedTrend) {
      filtered = filtered.filter((m) => m.trend === selectedTrend);
    }

    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      filtered = filtered.filter(
        (m) =>
          m.micro_topic.toLowerCase().includes(q) ||
          m.topic.toLowerCase().includes(q) ||
          m.subject.toLowerCase().includes(q) ||
          (m.skill_group || "").toLowerCase().includes(q)
      );
    }

    if (confidenceFilter !== "all") {
      filtered = filtered.filter((m) => {
        if (confidenceFilter === "high") return m.confidence >= 40;
        if (confidenceFilter === "medium") return m.confidence >= 20 && m.confidence < 40;
        return m.confidence < 20;
      });
    }

    // Sort
    filtered.sort((a, b) => {
      switch (sortBy) {
        case "rank":
          return (a.rank ?? 9999) - (b.rank ?? 9999) || (b.expected_marks ?? 0) - (a.expected_marks ?? 0);
        case "predicted":
          return b.predicted_count - a.predicted_count;
        case "recency":
          return b.last_seen - a.last_seen;
        case "appearances":
          return b.appearances - a.appearances;
        default:
          return b.confidence - a.confidence;
      }
    });

    return filtered;
  }, [allMicroPredictions, tierScope, selectedSubject, selectedTrend, searchQuery, sortBy, confidenceFilter]);

  // Analytics
  const analytics = useMemo(() => {
    const all = allMicroPredictions;
    const bySubject: Record<string, MicroTopicPrediction[]> = {};
    const byTrend: Record<string, number> = { Rising: 0, Stable: 0, Declining: 0, Emerging: 0 };

    let top200Marks = 0;
    let recentlySeen = 0;

    all.forEach((m, idx) => {
      if (!bySubject[m.subject]) bySubject[m.subject] = [];
      bySubject[m.subject].push(m);
      byTrend[m.trend] = (byTrend[m.trend] || 0) + 1;
      if (m.in_top_200 || (m.rank ?? idx + 1) <= 200) {
        top200Marks += m.expected_marks ?? m.predicted_count * 1.54;
      }
      if (m.last_seen >= 2024) recentlySeen++;
    });

    // Top micro-topics per subject sorted by v4 rank / expected marks
    const topBySubject: Record<string, MicroTopicPrediction[]> = {};
    for (const [subj, micros] of Object.entries(bySubject)) {
      topBySubject[subj] = [...micros]
        .sort((a, b) => (a.rank ?? 9999) - (b.rank ?? 9999) || (b.expected_marks ?? 0) - (a.expected_marks ?? 0))
        .slice(0, 3);
    }

    return {
      total: all.length,
      bySubject,
      byTrend,
      top200Marks: milestones?.["200"]?.expected_marks_covered ?? Number(top200Marks.toFixed(2)),
      top200QCov: milestones?.["200"]?.expected_q_cov_pct ?? 71.1,
      recentlySeen,
      topBySubject,
    };
  }, [allMicroPredictions, milestones]);

  const toggleExpand = (key: string) => {
    setExpandedRows((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  };

  const getTrendIcon = (trend: string) => {
    switch (trend) {
      case "Rising":
        return <TrendingUp className="h-3.5 w-3.5 text-green-500" />;
      case "Declining":
        return <TrendingDown className="h-3.5 w-3.5 text-orange-500" />;
      case "Emerging":
        return <Sparkles className="h-3.5 w-3.5 text-blue-500" />;
      default:
        return <Minus className="h-3.5 w-3.5 text-gray-400" />;
    }
  };

  const getTrendColor = (trend: string) => {
    switch (trend) {
      case "Rising": return "bg-green-50 text-green-700 border-green-200";
      case "Declining": return "bg-orange-50 text-orange-700 border-orange-200";
      case "Emerging": return "bg-blue-50 text-blue-700 border-blue-200";
      default: return "bg-gray-50 text-gray-700 border-gray-200";
    }
  };

  const getConfidenceColor = (conf: number) => {
    if (conf >= 70) return "text-green-600";
    if (conf >= 50) return "text-blue-600";
    if (conf >= 30) return "text-yellow-600";
    return "text-gray-500";
  };

  const getConfidenceBarColor = (conf: number) => {
    if (conf >= 70) return "[&>div]:bg-green-500";
    if (conf >= 50) return "[&>div]:bg-blue-500";
    if (conf >= 30) return "[&>div]:bg-yellow-500";
    return "[&>div]:bg-gray-400";
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto animate-fade-in">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2.5">
            <Microscope className="h-6 w-6 text-purple-600" />
            v4 Atomic Micro-Topic Analysis
          </h1>
          <p className="text-muted-foreground text-sm mt-1">
            496 exact syllabus micro-topics powered by Multi-Resolution BMA + Pitman-Yor + Semantic Credibility
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant={viewMode === "table" ? "default" : "outline"}
            size="sm"
            onClick={() => setViewMode("table")}
            className="gap-1.5"
          >
            <BarChart3 className="h-3.5 w-3.5" /> Table
          </Button>
          <Button
            variant={viewMode === "cards" ? "default" : "outline"}
            size="sm"
            onClick={() => setViewMode("cards")}
            className="gap-1.5"
          >
            <Eye className="h-3.5 w-3.5" /> Cards
          </Button>
        </div>
      </div>

      {/* Method info banner */}
      <Card className="bg-gradient-to-r from-purple-50 to-indigo-50 border-purple-200/50">
        <CardContent className="pt-5 pb-4">
          <div className="flex items-start gap-3">
            <Info className="h-5 w-5 text-purple-600 mt-0.5 flex-shrink-0" />
            <div>
              <p className="text-sm font-medium text-purple-900">
                v4 Multi-Resolution BMA + Pitman-Yor + Semantic Credibility + Split-MoM
              </p>
              <p className="text-xs text-purple-700/80 mt-1 leading-relaxed">
                {analytics.total} atomic micro-topics across {Object.keys(analytics.bySubject).length} subjects &amp; 201 skill groups •
                Top 200 (@200 Target): {analytics.top200QCov.toFixed(1)}% Qs / {analytics.top200Marks.toFixed(2)} Expected Marks
                ({v4Val ? `${v4Val.top200_marks_cov_recent_6p.toFixed(1)}` : "74.0"} actual avg on 2024–2026) •
                Zero-leakage ECE: {v4Val ? `${v4Val.ece_pct_17p.toFixed(2)}%` : "0.70%"} •
                Bernoulli NLL vs v3: p = {v4Val ? v4Val.bern_nll_p_value.toFixed(4) : "0.0021"}
              </p>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Summary stats */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <Card className="border-t-4 border-t-purple-500">
          <CardContent className="pt-5 pb-4">
            <div className="flex items-center gap-3">
              <Microscope className="h-5 w-5 text-purple-500" />
              <div>
                <p className="text-2xl font-bold font-mono">{analytics.total}</p>
                <p className="text-[10px] text-muted-foreground uppercase tracking-wider font-bold">Atomic MTs</p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border-t-4 border-t-indigo-500">
          <CardContent className="pt-5 pb-4">
            <div className="flex items-center gap-3">
              <Zap className="h-5 w-5 text-indigo-500" />
              <div>
                <p className="text-2xl font-bold font-mono">{analytics.top200Marks.toFixed(1)}M</p>
                <p className="text-[10px] text-muted-foreground uppercase tracking-wider font-bold">@200 Expected Marks</p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border-t-4 border-t-green-500">
          <CardContent className="pt-5 pb-4">
            <div className="flex items-center gap-3">
              <TrendingUp className="h-5 w-5 text-green-500" />
              <div>
                <p className="text-2xl font-bold font-mono">{analytics.byTrend.Rising || 0}</p>
                <p className="text-[10px] text-muted-foreground uppercase tracking-wider font-bold">Rising (2024–26)</p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border-t-4 border-t-amber-500">
          <CardContent className="pt-5 pb-4">
            <div className="flex items-center gap-3">
              <Clock className="h-5 w-5 text-amber-500" />
              <div>
                <p className="text-2xl font-bold font-mono">{analytics.recentlySeen}</p>
                <p className="text-[10px] text-muted-foreground uppercase tracking-wider font-bold">Seen 2024–2026</p>
              </div>
            </div>
          </CardContent>
        </Card>

        <Card className="border-t-4 border-t-emerald-500">
          <CardContent className="pt-5 pb-4">
            <div className="flex items-center gap-3">
              <BarChart3 className="h-5 w-5 text-emerald-500" />
              <div>
                <p className="text-2xl font-bold font-mono">{v4Val ? `${v4Val.ece_pct_17p.toFixed(2)}%` : "0.70%"}</p>
                <p className="text-[10px] text-muted-foreground uppercase tracking-wider font-bold">Calibration ECE</p>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Top predictions by subject (horizontal scroll cards) */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm flex items-center gap-2">
            <Flame className="h-4 w-4 text-orange-500" />
            Hottest Micro-Topics by Subject
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
            {subjects.map((subj) => {
              const tops = analytics.topBySubject[subj] || [];
              if (tops.length === 0) return null;
              return (
                <div key={subj} className="border rounded-lg p-3 bg-card hover:shadow-sm transition-shadow">
                  <div className="flex items-center gap-2 mb-2.5">
                    <span className="text-base">{subjectIcons[subj]}</span>
                    <span className="text-xs font-bold truncate">{formatShortSubject(subj)}</span>
                  </div>
                  <div className="space-y-1.5">
                    {tops.map((m, i) => (
                      <div key={i} className="flex items-center justify-between gap-2">
                        <span className="text-[11px] text-muted-foreground truncate flex-1" title={m.micro_topic}>
                          #{m.rank ?? i + 1} {m.micro_topic.length > 26 ? m.micro_topic.substring(0, 26) + "…" : m.micro_topic}
                        </span>
                        <div className="flex items-center gap-1.5 flex-shrink-0">
                          {getTrendIcon(m.trend)}
                          <span className={cn("text-[11px] font-mono font-bold", getConfidenceColor(m.confidence))}>
                            {(m.expected_marks ?? m.predicted_count).toFixed(2)}m
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {/* Filters */}
      <Card>
        <CardHeader className="pb-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <CardTitle className="text-sm flex items-center gap-2">
              <Filter className="h-4 w-4" />
              Filters &amp; Search
            </CardTitle>
            <div className="flex flex-wrap gap-1.5">
              {[
                { key: "all", label: `All (${analytics.total})` },
                { key: "top200", label: "🎯 @200 Target (Top 200)" },
                { key: "tier1", label: "🔥 Tier 1 (Top 40)" },
                { key: "top100", label: "⚡ Top 100" },
              ].map((pill) => (
                <Button
                  key={pill.key}
                  variant={tierScope === pill.key ? "default" : "outline"}
                  size="sm"
                  onClick={() => setTierScope(pill.key as typeof tierScope)}
                  className="h-7 text-xs"
                >
                  {pill.label}
                </Button>
              ))}
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-3">
            <div className="flex-1 min-w-[200px]">
              <label className="text-xs text-muted-foreground mb-1.5 block">Search</label>
              <div className="relative">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
                <Input
                  placeholder="Search micro-topics, skill groups, topics, subjects..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-9 h-9"
                />
              </div>
            </div>
            <div className="w-48">
              <label className="text-xs text-muted-foreground mb-1.5 block">Subject</label>
              <Select
                value={selectedSubject || "all"}
                onValueChange={(v) => setSelectedSubject(v === "all" ? undefined : v)}
              >
                <SelectTrigger className="h-9">
                  <SelectValue placeholder="All Subjects" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Subjects</SelectItem>
                  {subjects.map((subject) => (
                    <SelectItem key={subject} value={subject}>
                      {subjectIcons[subject]} {formatShortSubject(subject)}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="w-32">
              <label className="text-xs text-muted-foreground mb-1.5 block">Trend</label>
              <Select
                value={selectedTrend || "all"}
                onValueChange={(v) => setSelectedTrend(v === "all" ? undefined : v)}
              >
                <SelectTrigger className="h-9">
                  <SelectValue placeholder="All" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Trends</SelectItem>
                  <SelectItem value="Rising">📈 Rising</SelectItem>
                  <SelectItem value="Stable">➡️ Stable</SelectItem>
                  <SelectItem value="Declining">📉 Declining</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="w-36">
              <label className="text-xs text-muted-foreground mb-1.5 block">Shift Prob</label>
              <Select
                value={confidenceFilter}
                onValueChange={(v) => setConfidenceFilter(v as any)}
              >
                <SelectTrigger className="h-9">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Probabilities</SelectItem>
                  <SelectItem value="high">🟢 High (40%+)</SelectItem>
                  <SelectItem value="medium">🔵 Medium (20-40%)</SelectItem>
                  <SelectItem value="low">🟡 Long-Tail (&lt;20%)</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div className="flex items-end">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  const sorts: Array<typeof sortBy> = ["rank", "confidence", "predicted", "recency", "appearances"];
                  const idx = sorts.indexOf(sortBy);
                  setSortBy(sorts[(idx + 1) % sorts.length]);
                }}
                className="gap-1.5 h-9"
              >
                <ArrowUpDown className="h-3.5 w-3.5" />
                {sortBy === "rank" && "v4 Rank / E[Marks]"}
                {sortBy === "confidence" && "Shift Prob %"}
                {sortBy === "predicted" && "Expected Qs"}
                {sortBy === "recency" && "Last Seen"}
                {sortBy === "appearances" && "Appearances"}
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Results count */}
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted-foreground">
          Showing <span className="font-bold text-foreground">{filteredPredictions.length}</span> of {analytics.total} atomic micro-topics
        </p>
        {(selectedSubject || selectedTrend || searchQuery || confidenceFilter !== "all" || tierScope !== "all") && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setTierScope("all");
              setSelectedSubject(undefined);
              setSelectedTrend(undefined);
              setSearchQuery("");
              setConfidenceFilter("all");
            }}
            className="text-xs text-muted-foreground"
          >
            Clear all filters
          </Button>
        )}
      </div>

      {/* Main content */}
      {viewMode === "table" ? (
        <Card>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow className="bg-muted/30">
                    <TableHead className="w-[70px]">Rank</TableHead>
                    <TableHead className="w-[260px]">Atomic Micro-Topic</TableHead>
                    <TableHead className="w-[150px]">Skill Group / Topic</TableHead>
                    <TableHead className="w-[110px]">Subject</TableHead>
                    <TableHead className="text-center w-[85px]">E[Marks]</TableHead>
                    <TableHead className="text-center w-[125px]">Shift Prob %</TableHead>
                    <TableHead className="text-center w-[75px]">Either %</TableHead>
                    <TableHead className="text-center w-[80px]">Trend</TableHead>
                    <TableHead className="text-center w-[65px]">Last</TableHead>
                    <TableHead className="text-right w-[85px]">Practice</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredPredictions.map((micro, index) => {
                    const rowKey = `${micro.subject}::${micro.topic}::${micro.micro_topic}`;
                    const isExpanded = expandedRows.has(rowKey);
                    const rank = micro.rank ?? index + 1;
                    const inTop200 = micro.in_top_200 ?? rank <= 200;
                    const relatedQuestions = isExpanded
                      ? getQuestionsByMicroTopic(micro.subject, micro.topic, micro.micro_topic)
                      : [];
                    const practiceUrl = `/practice?subject=${encodeURIComponent(micro.subject)}&topic=${encodeURIComponent(micro.topic)}&microTopic=${encodeURIComponent(micro.micro_topic)}`;

                    return (
                      <Fragment key={rowKey}>
                        <TableRow
                          className={cn(
                            "cursor-pointer hover:bg-muted/50 transition-colors",
                            rank <= 40 && "bg-purple-50/40",
                            inTop200 && rank > 40 && "bg-indigo-50/20",
                            micro.trend === "Rising" && "border-l-2 border-l-green-400"
                          )}
                          onClick={() => toggleExpand(rowKey)}
                        >
                          <TableCell className="font-mono text-xs font-bold whitespace-nowrap">
                            <span className={cn("px-1.5 py-0.5 rounded", rank <= 40 ? "bg-purple-100 text-purple-800" : inTop200 ? "bg-indigo-100 text-indigo-800" : "bg-muted text-muted-foreground")}>
                              #{rank}
                            </span>
                          </TableCell>
                          <TableCell>
                            <div className="flex items-center gap-2">
                              {isExpanded ? (
                                <ChevronDown className="h-3.5 w-3.5 text-muted-foreground flex-shrink-0" />
                              ) : (
                                <ChevronRight className="h-3.5 w-3.5 text-muted-foreground flex-shrink-0" />
                              )}
                              <div className="min-w-0">
                                <p className="text-sm font-medium truncate max-w-[235px]" title={micro.micro_topic}>
                                  {micro.micro_topic}
                                </p>
                                {inTop200 && (
                                  <span className="text-[10px] font-semibold text-indigo-600">@200 Study Target</span>
                                )}
                              </div>
                            </div>
                          </TableCell>
                          <TableCell>
                            <div className="min-w-0 max-w-[145px]">
                              <p className="text-xs font-medium truncate" title={micro.skill_group || micro.topic}>
                                {micro.skill_group || micro.topic}
                              </p>
                              <p className="text-[10px] text-muted-foreground truncate" title={micro.topic}>
                                {micro.topic}
                              </p>
                            </div>
                          </TableCell>
                          <TableCell>
                            <Badge variant="outline" className="text-[10px] whitespace-nowrap">
                              {subjectIcons[micro.subject]} {formatShortSubject(micro.subject)}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-center">
                            <span className="text-xs font-mono font-bold text-purple-700">
                              {(micro.expected_marks ?? micro.predicted_count).toFixed(2)}m
                            </span>
                          </TableCell>
                          <TableCell>
                            <div className="flex items-center gap-2 justify-center">
                              <Progress
                                value={Math.min(100, micro.p_my_shift ?? micro.confidence)}
                                className={cn("h-2 w-12", getConfidenceBarColor(micro.p_my_shift ?? micro.confidence))}
                              />
                              <span className={cn("text-xs font-bold font-mono w-10", getConfidenceColor(micro.p_my_shift ?? micro.confidence))}>
                                {(micro.p_my_shift ?? micro.confidence).toFixed(1)}%
                              </span>
                            </div>
                          </TableCell>
                          <TableCell className="text-center text-xs font-mono text-muted-foreground">
                            {micro.p_either_shift !== undefined ? `${micro.p_either_shift.toFixed(1)}%` : "—"}
                          </TableCell>
                          <TableCell className="text-center">
                            <Badge variant="outline" className={cn("gap-1 text-[10px]", getTrendColor(micro.trend))}>
                              {getTrendIcon(micro.trend)}
                              {micro.trend}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-center text-xs text-muted-foreground font-mono">
                            {micro.last_seen || "—"}
                          </TableCell>
                          <TableCell className="text-right">
                            <Link
                              to={practiceUrl}
                              onClick={(e) => e.stopPropagation()}
                            >
                              <Button variant="ghost" size="sm" className="h-7 text-xs">
                                Practice
                              </Button>
                            </Link>
                          </TableCell>
                        </TableRow>

                        {/* Expanded detail row */}
                        {isExpanded && (
                          <TableRow className="bg-muted/20">
                            <TableCell colSpan={10} className="p-4">
                              <div className="grid md:grid-cols-3 gap-4">
                                {/* Stats */}
                                <div className="space-y-2">
                                  <h4 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">Historical Statistics</h4>
                                  <div className="grid grid-cols-2 gap-2 text-xs">
                                    <div className="bg-card p-2 rounded border">
                                      <span className="text-muted-foreground">Total PYQs (2011–26)</span>
                                      <p className="font-bold font-mono">{micro.hist_questions ?? relatedQuestions.length} Qs ({micro.hist_marks ?? 0}M)</p>
                                    </div>
                                    <div className="bg-card p-2 rounded border">
                                      <span className="text-muted-foreground">Recent Avg (2024–26)</span>
                                      <p className="font-bold font-mono">{micro.recent_avg.toFixed(2)} q/paper</p>
                                    </div>
                                    <div className="bg-card p-2 rounded border">
                                      <span className="text-muted-foreground">Question Profile</span>
                                      <p className="font-bold font-mono text-[11px]">
                                        MCQ {micro.pct_mcq ?? 0}% • MSQ {micro.pct_msq ?? 0}% • NAT {micro.pct_nat ?? 0}%
                                      </p>
                                    </div>
                                    <div className="bg-card p-2 rounded border">
                                      <span className="text-muted-foreground">Appearances / Last</span>
                                      <p className="font-bold font-mono">{micro.appearances} yrs • {micro.last_seen || "Never"}</p>
                                    </div>
                                  </div>
                                </div>

                                {/* Prediction breakdown */}
                                <div className="space-y-2">
                                  <h4 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">v4 Prediction Detail</h4>
                                  <div className="bg-card p-3 rounded border space-y-2">
                                    <div className="flex justify-between text-xs">
                                      <span className="text-muted-foreground">Expected Questions / Marks</span>
                                      <span className="font-bold text-purple-600 font-mono">
                                        {micro.predicted_count.toFixed(3)}q • {(micro.expected_marks ?? 0).toFixed(3)}m
                                      </span>
                                    </div>
                                    <div className="flex justify-between text-xs">
                                      <span className="text-muted-foreground">My-Shift Prob (90% CI)</span>
                                      <span className={cn("font-bold font-mono", getConfidenceColor(micro.confidence))}>
                                        {micro.confidence.toFixed(1)}%
                                        {micro.ci90_p_my_shift && ` [${micro.ci90_p_my_shift[0]}–${micro.ci90_p_my_shift[1]}%]`}
                                      </span>
                                    </div>
                                    <div className="flex justify-between text-xs">
                                      <span className="text-muted-foreground">Either-Shift Prob (2 Sets)</span>
                                      <span className="font-bold font-mono text-indigo-600">
                                        {micro.p_either_shift !== undefined ? `${micro.p_either_shift.toFixed(1)}%` : "—"}
                                      </span>
                                    </div>
                                    <div className="flex justify-between text-xs">
                                      <span className="text-muted-foreground">Study Tier</span>
                                      <span className="font-medium text-[11px]">{micro.study_tier || "Active 2027"}</span>
                                    </div>
                                  </div>
                                </div>

                                {/* Related questions */}
                                <div className="space-y-2">
                                  <div className="flex items-center justify-between">
                                    <h4 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                                      Matched PYQs ({relatedQuestions.length})
                                    </h4>
                                    <Link to={practiceUrl}>
                                      <Button size="sm" variant="outline" className="h-6 text-[11px]">
                                        Drill All {relatedQuestions.length} →
                                      </Button>
                                    </Link>
                                  </div>
                                  {relatedQuestions.length > 0 ? (
                                    <div className="space-y-1 max-h-[120px] overflow-y-auto">
                                      {relatedQuestions.slice(0, 5).map((q, i) => (
                                        <div key={i} className="bg-card p-2 rounded border text-xs">
                                          <div className="flex items-center justify-between gap-2">
                                            <Badge variant="outline" className="text-[10px]">
                                              {q.year}
                                            </Badge>
                                            <span className="text-muted-foreground">{q.marks}M • {q.question_type}</span>
                                          </div>
                                          <p className="text-muted-foreground mt-1 line-clamp-1">
                                            {q.question_text.substring(0, 80)}{q.question_text.length > 80 ? "…" : ""}
                                          </p>
                                        </div>
                                      ))}
                                      {relatedQuestions.length > 5 && (
                                        <p className="text-[10px] text-muted-foreground text-center">
                                          +{relatedQuestions.length - 5} more questions
                                        </p>
                                      )}
                                    </div>
                                  ) : (
                                    <div className="bg-card p-3 rounded border text-xs text-muted-foreground text-center">
                                      <AlertTriangle className="h-4 w-4 mx-auto mb-1 text-yellow-500" />
                                      0 historical PYQs (prior-smoothed zero-count MT)
                                    </div>
                                  )}
                                </div>
                              </div>
                            </TableCell>
                          </TableRow>
                        )}
                      </Fragment>
                    );
                  })}
                </TableBody>
              </Table>
            </div>
          </CardContent>
        </Card>
      ) : (
        /* Card view */
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {filteredPredictions.slice(0, 90).map((micro, index) => {
            const rank = micro.rank ?? index + 1;
            const inTop200 = micro.in_top_200 ?? rank <= 200;
            const practiceUrl = `/practice?subject=${encodeURIComponent(micro.subject)}&topic=${encodeURIComponent(micro.topic)}&microTopic=${encodeURIComponent(micro.micro_topic)}`;
            return (
              <Card
                key={`${micro.subject}::${micro.topic}::${micro.micro_topic}-${index}`}
                className={cn(
                  "hover:shadow-md transition-all duration-200 group",
                  inTop200 && "border-l-4 border-l-indigo-500",
                  micro.trend === "Rising" && !inTop200 && "border-l-4 border-l-green-400"
                )}
              >
                <CardContent className="pt-4 pb-3">
                  <div className="flex items-start justify-between gap-2 mb-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5 mb-1">
                        <Badge variant="secondary" className="text-[10px] font-mono">#{rank}</Badge>
                        {inTop200 && <Badge className="text-[10px] bg-indigo-600">@200</Badge>}
                      </div>
                      <h3 className="text-sm font-bold truncate" title={micro.micro_topic}>
                        {micro.micro_topic}
                      </h3>
                      <p className="text-[11px] text-muted-foreground truncate mt-0.5">
                        {subjectIcons[micro.subject]} {micro.topic}
                      </p>
                    </div>
                    <Badge variant="outline" className={cn("text-[10px] flex-shrink-0", getTrendColor(micro.trend))}>
                      {getTrendIcon(micro.trend)} {micro.trend}
                    </Badge>
                  </div>

                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-muted-foreground">Shift Prob / E[Marks]</span>
                      <span className={cn("font-bold font-mono", getConfidenceColor(micro.confidence))}>
                        {micro.confidence.toFixed(1)}% • {(micro.expected_marks ?? 0).toFixed(2)}m
                      </span>
                    </div>
                    <Progress
                      value={micro.confidence}
                      className={cn("h-1.5", getConfidenceBarColor(micro.confidence))}
                    />

                    <div className="grid grid-cols-3 gap-2 pt-1">
                      <div className="text-center">
                        <p className="text-[10px] text-muted-foreground">E[Q]</p>
                        <p className="text-xs font-bold font-mono">{micro.predicted_count.toFixed(2)}q</p>
                      </div>
                      <div className="text-center">
                        <p className="text-[10px] text-muted-foreground">Either %</p>
                        <p className="text-xs font-bold font-mono">{micro.p_either_shift !== undefined ? `${micro.p_either_shift.toFixed(0)}%` : "—"}</p>
                      </div>
                      <div className="text-center">
                        <p className="text-[10px] text-muted-foreground">Last</p>
                        <p className="text-xs font-bold font-mono">{micro.last_seen || "—"}</p>
                      </div>
                    </div>
                  </div>

                  <div className="mt-3 pt-2 border-t flex justify-between items-center">
                    <span className="text-[10px] text-muted-foreground">
                      {micro.hist_questions ?? 0} PYQs • {micro.appearances} yrs
                    </span>
                    <Link to={practiceUrl}>
                      <Button variant="ghost" size="sm" className="h-6 text-[10px] group-hover:text-primary">
                        Practice →
                      </Button>
                    </Link>
                  </div>
                </CardContent>
              </Card>
            );
          })}
          {filteredPredictions.length > 90 && (
            <Card className="flex items-center justify-center bg-muted/30 border-dashed">
              <CardContent className="text-center py-6">
                <p className="text-sm text-muted-foreground">
                  +{filteredPredictions.length - 90} more micro-topics
                </p>
                <p className="text-xs text-muted-foreground mt-1">
                  Use table view to see all
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {filteredPredictions.length === 0 && (
        <Card>
          <CardContent className="py-12 text-center">
            <Microscope className="h-10 w-10 mx-auto text-muted-foreground mb-3" />
            <p className="text-muted-foreground">No micro-topics match your current filters.</p>
            <Button
              variant="outline"
              className="mt-3"
              onClick={() => {
                setTierScope("all");
                setSelectedSubject(undefined);
                setSelectedTrend(undefined);
                setSearchQuery("");
                setConfidenceFilter("all");
              }}
            >
              Clear Filters
            </Button>
          </CardContent>
        </Card>
      )}
    </div>
  );
};

export default MicroTopics;
