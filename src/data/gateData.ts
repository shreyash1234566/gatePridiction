// GATE 2027 Comprehensive Website Data
// Type definitions and exports for TypeScript

export interface Question {
  id: number;
  year: number;
  paper_id: string;
  subject: string;
  topic: string;
  micro_topic: string;
  question_text: string;
  question_type: "MCQ" | "NAT" | "MSQ" | string;
  choices?: string[];
  answer: string;
  marks: number;
  negative_marks: number;
  solution_text?: string;
  has_diagram?: boolean;
}

export interface Prediction {
  subject: string;
  topic: string;
  predicted_count: number;
  expected_marks?: number;
  confidence: number;
  raw_confidence: number;
  p_either_shift?: number;
  uncertainty: number;
  trend: "Rising" | "Stable" | "Declining";
  historical_avg: number;
  recent_avg: number;
  last_seen: number;
  appearances: number;
  is_core: string;
  n_micro_topics?: number;
  top_micro_topics?: string[];
}

export interface MicroTopicPrediction {
  id?: string;
  rank?: number;
  study_tier?: string;
  in_top_200?: boolean;
  section?: string;
  subject: string;
  topic: string;
  skill_group?: string;
  micro_topic: string;
  predicted_count: number;
  expected_marks?: number;
  eb_marks_per_q?: number;
  confidence: number;
  p_my_shift?: number;
  p_either_shift?: number;
  ci90_p_my_shift?: [number, number];
  pct_mcq?: number;
  pct_msq?: number;
  pct_nat?: number;
  trend: "Rising" | "Stable" | "Declining" | "Emerging";
  historical_avg: number;
  recent_avg: number;
  last_seen: number;
  appearances: number;
  hist_questions?: number;
  hist_marks?: number;
}

export interface SubjectSummary {
  section: string;
  subject: string;
  n_micro_topics: number;
  expected_questions: number;
  expected_marks: number;
  p_at_least_1_my_shift: number;
  p_at_least_1_either_shift: number;
  top200_count: number;
  top200_expected_marks: number;
  top200_expected_questions: number;
  top_micro_topics: string[];
}

export interface CumulativeYieldMilestone {
  expected_questions_covered: number;
  expected_q_cov_pct: number;
  expected_marks_covered: number;
}

export interface V4ValidationMetrics {
  walk_forward_window: string;
  recent_window: string;
  pois_nll_17p: number;
  bern_nll_17p: number;
  brier_x1000_17p: number;
  auroc_17p: number;
  ece_pct_17p: number;
  top200_q_cov_17p: number;
  top200_marks_cov_17p: number;
  top200_q_cov_recent_6p: number;
  top200_marks_cov_recent_6p: number;
  bern_nll_wins_vs_v3: number;
  bern_nll_n_papers: number;
  bern_nll_p_value: number;
  topic_top60_q_cov_pct: number;
  topic_top60_marks: number;
}

export interface TrendData {
  [year: string]: number;
}

export interface SubjectTrends {
  [topic: string]: TrendData;
}

export interface GateDataMeta {
  generated_at: string;
  version: string;
  model_version?: string;
  model_name?: string;
  description: string;
  total_questions: number;
  total_papers?: number;
  years_covered: number[];
  subjects: string[];
  target_year: number;
  cumulative_yield_milestones?: { [k: string]: CumulativeYieldMilestone };
  v4_metrics?: V4ValidationMetrics;
}

export interface SubjectQuestions {
  [topic: string]: Question[];
}

export interface TrendTopicData {
  subject: string;
  topic: string;
  total_appearances: number;
  unique_years: number[];
  year_counts: { [year: string]: number };
  first_seen: number;
  last_seen: number;
  avg_per_year: number;
  trend_direction: string;
  question_ids: number[];
}

export interface MicroTopicTrendData extends TrendTopicData {
  micro_topic: string;
}

export interface GateData {
  meta: GateDataMeta;
  predictions_2027: {
    meta: {
      version: string;
      model?: string;
      generated_at: string;
      total_analyzed: number;
      total_questions?: number;
      total_papers?: number;
      years_covered?: string;
      active_subjects?: number;
      active_topics?: number;
      active_skill_groups?: number;
      active_micro_topics?: number;
      top200_expected_questions?: number;
      top200_expected_q_cov_pct?: number;
      top200_expected_marks?: number;
      top200_actual_2024_2026_marks?: number;
      ece_pct?: number;
      bern_nll_p_value?: number;
      features: number;
      models: number;
      metrics: {
        MAE: number;
        RMSE: number;
        R2: number;
        Mean_Prediction: number;
      };
      cumulative_yield_milestones?: { [k: string]: CumulativeYieldMilestone };
      v4_validation?: V4ValidationMetrics;
    };
    subject_distribution: { [subject: string]: number };
    predictions: Prediction[];
    micro_topic_predictions: MicroTopicPrediction[];
    subject_summary?: SubjectSummary[];
    subject_totals?: { [subject: string]: number };
    validation?: V4ValidationMetrics;
  };
  subject_summary?: SubjectSummary[];
  trends: {
    by_topic: TrendTopicData[];
    by_micro_topic: MicroTopicTrendData[];
  };
  questions: {
    all: Question[];
    by_subject: {
      [subject: string]: Question[] | SubjectQuestions;
    };
  };
}

// Import the raw data
import { GATE_DATA as RAW_DATA } from './rawData';

// Cast and export with proper typing
export const GATE_DATA = RAW_DATA as unknown as GateData;

// Helper function to get all questions as flat array
export const getAllQuestions = (): Question[] => {
  return GATE_DATA.questions.all;
};

// Helper to get questions by subject
export const getQuestionsBySubject = (subject: string): Question[] => {
  const subjectData = GATE_DATA.questions.by_subject[subject];
  if (!subjectData) return [];
  
  // by_subject contains flat arrays of questions, not nested by topic
  if (Array.isArray(subjectData)) {
    return subjectData as Question[];
  }
  
  // Fallback: if it's nested by topic (legacy format)
  const questions: Question[] = [];
  Object.values(subjectData).forEach((topicQuestions) => {
    if (Array.isArray(topicQuestions)) {
      questions.push(...topicQuestions);
    }
  });
  
  return questions;
};

// Helper to get questions by subject and topic
export const getQuestionsByTopic = (subject: string, topic: string): Question[] => {
  const subjectData = GATE_DATA.questions.by_subject[subject];
  if (!subjectData) return [];
  
  // by_subject contains flat arrays - filter by topic
  if (Array.isArray(subjectData)) {
    return subjectData.filter(q => q.topic === topic);
  }
  
  // Fallback: nested by topic (legacy format)
  return subjectData[topic] || [];
};

// Helper to get questions by micro-topic
export const getQuestionsByMicroTopic = (subject: string, topic: string, microTopic: string): Question[] => {
  const questions = getQuestionsByTopic(subject, topic);
  return questions.filter(q => q.micro_topic === microTopic);
};

// Helper to get unique topics for a subject
export const getTopicsForSubject = (subject: string): string[] => {
  const subjectData = GATE_DATA.questions.by_subject[subject];
  if (!subjectData) return [];
  
  // by_subject contains flat arrays - extract unique topics
  if (Array.isArray(subjectData)) {
    return [...new Set(subjectData.map(q => q.topic))];
  }
  
  // Fallback: nested by topic (legacy format)
  return Object.keys(subjectData);
};

// Helper to get unique micro-topics for a topic
export const getMicroTopicsForTopic = (subject: string, topic: string): string[] => {
  const questions = getQuestionsByTopic(subject, topic);
  return [...new Set(questions.map(q => q.micro_topic))].filter(Boolean);
};


// Helper to get predictions sorted by confidence
export const getSortedPredictions = (sortBy: 'confidence' | 'trend' = 'confidence'): Prediction[] => {
  const predictions = [...GATE_DATA.predictions_2027.predictions];
  
  if (sortBy === 'confidence') {
    return predictions.sort((a, b) => b.confidence - a.confidence);
  }
  
  return predictions.sort((a, b) => {
    const trendOrder = { Rising: 0, Stable: 1, Declining: 2 };
    return trendOrder[a.trend] - trendOrder[b.trend];
  });
};

// Get core topics (marked as essential)
export const getCorePredictions = (): Prediction[] => {
  return GATE_DATA.predictions_2027.predictions.filter(p => p.is_core === "✓");
};

// Get predictions by subject
export const getPredictionsBySubject = (subject: string): Prediction[] => {
  return GATE_DATA.predictions_2027.predictions.filter(p => p.subject === subject);
};

// Get subject statistics
export const getSubjectStats = () => {
  const stats: { [subject: string]: { total: number; topics: number } } = {};
  
  Object.entries(GATE_DATA.questions.by_subject).forEach(([subject, data]) => {
    // by_subject contains flat arrays of questions
    if (Array.isArray(data)) {
      const uniqueTopics = new Set(data.map(q => q.topic));
      stats[subject] = { total: data.length, topics: uniqueTopics.size };
    } else {
      // Fallback: nested by topic (legacy format)
      const topicCount = Object.keys(data).length;
      const totalQuestions = Object.values(data).reduce((sum, questions) => sum + questions.length, 0);
      stats[subject] = { total: totalQuestions, topics: topicCount };
    }
  });
  
  return stats;
};

// Get subject icon mapping (exact 12 v4 subjects + legacy aliases)
export const subjectIcons: { [key: string]: string } = {
  "Engineering Mathematics": "📐",
  "Discrete Mathematics": "🔢",
  "Digital Logic": "🔌",
  "Computer Organization and Architecture": "🖥️",
  "Computer Organization": "🖥️",
  "Programming and Data Structures": "💻",
  "Programming": "💻",
  "Data Structures": "🏗️",
  "Algorithms": "⚙️",
  "Theory of Computation": "🧮",
  "Compiler Design": "🔧",
  "Operating Systems": "🖧",
  "Databases": "🗃️",
  "Computer Networks": "🌐",
  "General Aptitude": "🧠",
};

// Subject color mapping for charts (Okabe-Ito color-blind friendly)
export const subjectColors: { [key: string]: string } = {
  "Engineering Mathematics": "hsl(38, 70%, 55%)",
  "Discrete Mathematics": "hsl(12, 75%, 55%)",
  "Digital Logic": "hsl(200, 70%, 50%)",
  "Computer Organization and Architecture": "hsl(142, 50%, 45%)",
  "Computer Organization": "hsl(142, 50%, 45%)",
  "Programming and Data Structures": "hsl(280, 60%, 60%)",
  "Programming": "hsl(280, 60%, 60%)",
  "Data Structures": "hsl(24, 70%, 55%)",
  "Algorithms": "hsl(340, 65%, 55%)",
  "Theory of Computation": "hsl(180, 50%, 45%)",
  "Compiler Design": "hsl(60, 60%, 50%)",
  "Operating Systems": "hsl(220, 60%, 55%)",
  "Databases": "hsl(300, 50%, 55%)",
  "Computer Networks": "hsl(160, 55%, 45%)",
  "General Aptitude": "hsl(0, 0%, 60%)",
};

// Get years covered
export const getYearsCovered = (): number[] => {
  return GATE_DATA.meta.years_covered;
};

// Get all subjects
export const getAllSubjects = (): string[] => {
  return GATE_DATA.meta.subjects;
};

// Get micro-topic predictions for a specific topic
export const getMicroTopicPredictions = (subject: string, topic: string): MicroTopicPrediction[] => {
  const micros = GATE_DATA.predictions_2027.micro_topic_predictions || [];
  return micros
    .filter(m => m.subject === subject && m.topic === topic)
    .sort((a, b) => (a.rank ?? 9999) - (b.rank ?? 9999) || b.predicted_count - a.predicted_count);
};

// Get all micro-topic predictions sorted by v4 rank (or confidence fallback)
export const getAllMicroTopicPredictions = (): MicroTopicPrediction[] => {
  return [...(GATE_DATA.predictions_2027.micro_topic_predictions || [])]
    .sort((a, b) => (a.rank ?? 9999) - (b.rank ?? 9999) || b.confidence - a.confidence);
};

// Get Top 200 v4 atomic micro-topics sorted strictly by rank (1..200)
export const getTop200MicroTopics = (): MicroTopicPrediction[] => {
  return [...(GATE_DATA.predictions_2027.micro_topic_predictions || [])]
    .sort((a, b) => (a.rank ?? 9999) - (b.rank ?? 9999))
    .slice(0, 200);
};

// Get 12-subject v4 summaries including @200 count & expected marks
export const getSubjectSummaries = (): SubjectSummary[] => {
  return GATE_DATA.subject_summary || GATE_DATA.predictions_2027.subject_summary || [];
};

// Get verified v4 walk-forward validation metrics
export const getV4Validation = (): V4ValidationMetrics | undefined => {
  return GATE_DATA.meta.v4_metrics || GATE_DATA.predictions_2027.validation;
};
