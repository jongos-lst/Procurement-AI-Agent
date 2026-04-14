export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
}

export interface ComparisonContext {
  comparison_title?: string;
  category?: string;
  use_case?: string;
  budget_range?: string;
  priorities?: string[];
  team_size?: number;
  timeline?: string;
  environment?: string;
  current_solution?: string;
  decision_criteria?: string;
  vendor_names?: string[];
}

export interface VendorProfile {
  id: string;
  name: string;
  vendor: string;
  category: string;
  price?: number;
  specs: Record<string, string>;
  pros: string[];
  cons: string[];
  source: string;
  source_url?: string;
  raw_intel?: string;
  review_summary?: string;
  confidence_score?: number;
  sources_count?: number;
}

export interface ScoringCriterion {
  name: string;
  weight: number;
  description: string;
}

export interface VendorScore {
  vendor_id: string;
  vendor_name: string;
  criterion_scores: Record<string, number>;
  criterion_justifications?: Record<string, string>;
  weighted_total: number;
  rank: number;
  strengths: string[];
  weaknesses: string[];
}

export interface ScoringResult {
  criteria: ScoringCriterion[];
  vendor_scores: VendorScore[];
  winner_id: string;
  winner_name: string;
  summary: string;
  assumptions: string[];
}

export type Phase = 'define' | 'intelligence' | 'scoring' | 'review' | 'generation' | 'complete';

export interface ComparisonState {
  phase: Phase;
  comparisonContext?: ComparisonContext;
  vendors?: VendorProfile[];
  scoringResult?: ScoringResult;
  criteria?: ScoringCriterion[];
  comparisonApproved: boolean;
  pptxPath?: string;
}

export interface ProgressEntry {
  vendor?: string;
  status: 'scraping' | 'cached' | 'done' | 'error' | 'computing';
  message: string;
  category: 'scraping' | 'scoring';
  timestamp: number;
}

export interface SSEEvent {
  type: 'token' | 'state_update' | 'done' | 'error' | 'progress';
  content?: string;
  phase?: Phase;
  comparison_context?: ComparisonContext;
  vendors?: VendorProfile[];
  scoring_result?: ScoringResult;
  criteria?: ScoringCriterion[];
  comparison_approved?: boolean;
  pptx_path?: string;
  // Progress event fields
  vendor?: string;
  status?: string;
  message?: string;
  category?: 'scraping' | 'scoring';
}
