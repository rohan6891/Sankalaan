export interface ArticleTypeSummary {
  id: string;
  label: string;
  description: string;
}

/** Mirrors backend app/journals/models.py → JournalSummary */
export interface JournalSummary {
  id: string;
  name: string;
  publisher: string;
  description: string;
  version: string;
  source_url: string | null;
  default_article_type: string;
  article_types: ArticleTypeSummary[];
  document_class: string;
  columns: number;
  font_size_pt: number;
  citation_style: string;
}

export interface SectionPlan {
  heading: string;
  level: number;
  content_summary: string;
  estimated_paragraphs: number;
}

export interface FormattingPlan {
  document_title: string;
  authors: string[];
  affiliations: string[];
  target_document_class: string;
  required_packages: string[];
  font_config: string;
  geometry: string;
  bibliography_style: string;
  sections: SectionPlan[];
  formatting_notes: string;
  constraint_warnings: string[];
}

export interface CompilationResult {
  success: boolean;
  pdf_key: string | null;
  tex_key: string | null;
  log_output: string;
  error_summary: string | null;
  page_count: number | null;
}

export interface SessionState {
  session_id: string;
  journal_id: string;
  article_type: string;
  title: string | null;
  state: "initialized" | "planning" | "compiling" | "completed" | "error";
  current_latex: string | null;
  current_pdf_key: string | null;
  formatting_plans: FormattingPlan[];
  compilation_history: CompilationResult[];
  created_at: string;
  updated_at: string;
}
