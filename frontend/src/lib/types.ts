// 与后端 API 对齐的类型定义
export interface Profile {
  display_name: string;
  job_role: string;
  technical_domains: string[];
  english_level: string;
  primary_goal: string;
  daily_goal_minutes: number | null;
  timezone: string;
  onboarding_completed: boolean;
  daily_ai_token_budget: number;
}

export interface User {
  id: string;
  email: string;
  role: string;
  status: string;
  created_at: string;
}

export interface AuthPayload {
  access_token: string;
  token_type: string;
  user: User;
  profile: Profile;
}

export interface Project {
  id: string;
  name: string;
  description: string;
  domain: string;
  tech_stack: string[];
  learning_goal: string | null;
  custom_context: string;
  status: string;
  ai_summary_version: number;
  has_ai_summary: boolean;
  created_at: string;
  updated_at: string;
  ai_summary?: AnalysisSummary | null;
  document_count?: number;
  lesson_count?: number;
}

export interface Evidence {
  document_id: string;
  source_type: string;
  locator: Record<string, number | string>;
  quote: string;
  verified: boolean | null;
}

export interface SourceItem {
  name: string;
  description_zh: string;
  evidence: Evidence[];
}

export interface AnalysisSummary {
  schema: string;
  generated_by: string;
  generated_at: string;
  edited_by?: string;
  citation_stats: { total: number; verified: number; unverified: number };
  data: {
    project_title: string;
    project_type: string;
    project_summary_zh: string;
    project_summary_en: string;
    technologies: SourceItem[];
    topics: SourceItem[];
    tasks: SourceItem[];
    challenges: SourceItem[];
    solutions: SourceItem[];
    outcomes: SourceItem[];
    recommended_learning_topics: string[];
    unknowns: string[];
    conflicts: string[];
  };
}

export interface DocumentItem {
  id: string;
  project_id: string;
  original_filename: string;
  mime_type: string;
  file_extension: string;
  file_size_bytes: number;
  status: string;
  error_code: string | null;
  error_message: string | null;
  page_count: number | null;
  extracted_char_count: number | null;
  parser_version: string | null;
  processed_at: string | null;
  created_at: string;
}

export interface Job {
  id: string;
  job_type: string;
  status: string;
  progress: number;
  message?: string;
  error_code: string | null;
  error_message: string | null;
  result_ref: Record<string, unknown> | null;
}

export interface LessonSummary {
  id: string;
  title: string;
  order_index: number;
  estimated_minutes: number;
  status: string;
}

export interface Plan {
  id: string;
  project_id: string;
  title: string;
  learning_goal: string;
  english_level: string;
  estimated_minutes: number;
  status: string;
  created_at: string;
  generation_config?: Record<string, unknown> | null;
  lessons?: LessonSummary[];
}

export interface Exercise {
  id: string;
  lesson_id: string | null;
  exercise_type: string;
  prompt: string;
  content_json: {
    options?: string[];
    correct_index?: number;
    accepted_answers?: string[];
    min_sentences?: number;
    max_sentences?: number;
  } | null;
  rubric_json: Record<string, unknown> | null;
  order_index: number;
}

export interface VocabItem {
  term: string;
  item_type: string;
  definition_zh: string;
  definition_en: string;
  example_en: string;
  example_zh: string;
  collocations: string[];
  is_general_supplement?: boolean;
}

export interface LessonContent {
  vocabulary: VocabItem[];
  expressions: { expression: string; meaning_zh: string; example_en: string; example_zh: string }[];
  grammar_notes: { title: string; explanation_zh: string; examples_en: string[] }[];
  examples: { sentence_en: string; sentence_zh: string; note_zh: string }[];
  reading: Record<string, unknown> | null;
  output_task: { title: string; instruction_zh: string; min_sentences: number; max_sentences: number } | null;
}

export interface Lesson {
  id: string;
  learning_plan_id: string;
  title: string;
  order_index: number;
  objective: string;
  estimated_minutes: number;
  status: string;
  content_json: LessonContent | null;
  source_references: Evidence[];
  exercises: Exercise[];
}

export interface RecordItem {
  id: string;
  exercise_id: string | null;
  exercise_type?: string;
  answer_text: string;
  score_json: Record<string, { score: number | null; status: string }> | null;
  feedback_json: Record<string, unknown> | null;
  response_correct: boolean | null;
  model_name: string | null;
  prompt_version: string | null;
  submitted_at: string;
}

export interface DashboardSummary {
  stats: { projects: number; documents_completed: number; plans: number; lessons_completed: number; practice_count: number };
  resume_task: { lesson_id: string; plan_title: string; lesson_title: string; estimated_minutes: number } | null;
  recommended_task: { lesson_id: string; plan_title: string; lesson_title: string; estimated_minutes: number } | null;
  recent_records: RecordItem[];
  recent_documents: { id: string; project_id: string; original_filename: string; status: string; created_at: string }[];
}

export const ENGLISH_LEVELS = [
  { value: "beginner", label: "Beginner（基础）" },
  { value: "elementary", label: "Elementary（初级）" },
  { value: "intermediate", label: "Intermediate（中级）" },
  { value: "upper_intermediate", label: "Upper-intermediate（中高级）" },
  { value: "advanced", label: "Advanced（高级）" },
];

export const LEARNING_GOALS = [
  { value: "project_presentation", label: "项目介绍" },
  { value: "technical_reading", label: "技术文档阅读" },
  { value: "technical_meeting", label: "技术会议讨论" },
  { value: "work_writing", label: "邮件与周报写作" },
  { value: "technical_interview", label: "英文技术面试" },
  { value: "general_work_communication", label: "日常职场沟通" },
];

export const DOMAINS = ["AI", "Backend", "DevOps", "Cloud Native", "Data", "Product", "Other"];

export const STATUS_ZH: Record<string, string> = {
  uploaded: "已上传",
  queued: "排队中",
  processing: "解析中",
  analyzing: "AI 分析中",
  completed: "已完成",
  failed: "失败",
  deleting: "删除中",
  deleted: "已删除",
  not_started: "未开始",
  in_progress: "进行中",
  active: "进行中",
  archived: "已归档",
  running: "处理中",
};
