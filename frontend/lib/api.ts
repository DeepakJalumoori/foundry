export type OutreachIntent = "job_interest" | "exploratory" | "general_interest";
export type OutreachDraftStatus = "draft" | "reviewed" | "approved" | "archived";
export type VerificationStatus = "verified" | "unverified" | "requires_review";
export type DataOrigin = "real" | "demo";
export type RunStatus = "pending" | "processing" | "completed" | "failed";
export type ProfileExtractionStatus =
  | "extracted"
  | "extracted_with_warnings"
  | "requires_manual_review"
  | "failed";
export type CompanyStage =
  | "pre_seed"
  | "seed"
  | "series_a"
  | "series_b"
  | "series_c"
  | "other"
  | "unknown";
export type CompanyOpportunityType = "active" | "hidden" | "unknown";
export type FundingState =
  | "confirmed"
  | "reported"
  | "unverified"
  | "rumor"
  | "fundraising_intent";
export type ContactVerificationStatus =
  | "published_on_official_source"
  | "provider_verified"
  | "unverified"
  | "not_found";

export interface SourceRegistryItem {
  source_id: string;
  source_name: string;
  category: string;
  base_url: string;
  access_method: string;
  auth_required: boolean;
  is_configured: boolean;
  is_enabled: boolean;
  rate_limit_note: string | null;
  terms_note: string | null;
  last_success_at: string | null;
  last_error: string | null;
  health_status: string;
}

export interface SourceRegistryListResponse {
  data_mode: string;
  items: SourceRegistryItem[];
}

export interface RunResponse {
  run_id: string;
  status: RunStatus;
  candidate: {
    id: string;
    input_source: "linkedin_url" | "resume_pdf";
    linkedin_url: string | null;
    resume_filename: string | null;
    resume_size_bytes: number | null;
    created_at: string;
  };
  profile_extraction_status: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  error: { code: string | null; message: string | null } | null;
}

export interface ProcessRunResponse {
  run_id: string;
  candidate_id: string;
  status: RunStatus;
  extraction_status: ProfileExtractionStatus | null;
  profile_id: string | null;
  warnings: string[];
  started_at: string | null;
  completed_at: string | null;
  error: { code: string | null; message: string | null } | null;
}

export interface StructuredCandidateProfile {
  basic_info: {
    full_name: string | null;
    headline: string | null;
    location: string | null;
    current_role: string | null;
    years_of_experience: number | null;
  };
  skills: Array<{
    name: string;
    category: string;
    proficiency: string | null;
    evidence_snippet: string | null;
    page_number: number | null;
    evidence_status: string;
  }>;
  work_experience: Array<{
    organization: string;
    job_title: string;
    start_date: string | null;
    end_date: string | null;
    is_current: boolean;
    description: string | null;
    technologies: string[];
    evidence_snippet: string | null;
    page_number: number | null;
    evidence_status: string;
  }>;
  education: Array<{
    institution: string;
    degree: string | null;
    field_of_study: string | null;
    start_date: string | null;
    end_date: string | null;
    evidence_snippet: string | null;
    page_number: number | null;
    evidence_status: string;
  }>;
  projects: Array<{
    name: string;
    description: string | null;
    technologies: string[];
    evidence_snippet: string | null;
    page_number: number | null;
    evidence_status: string;
  }>;
  additional_info: {
    summary: string | null;
    interests: string[];
    relevant_domains: string[];
    languages: string[];
  };
}

export interface CandidateProfileResponse {
  profile_id: string;
  candidate_id: string;
  research_run_id: string | null;
  extraction_status: ProfileExtractionStatus;
  source_type: "resume_pdf" | "linkedin_url";
  data_origin: DataOrigin;
  provider_name: string;
  model_name: string | null;
  page_count: number | null;
  warnings: string[];
  profile: StructuredCandidateProfile | null;
  error_code: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface SourceEvidenceResponse {
  id: string;
  source_url: string;
  source_title: string;
  source_domain: string;
  source_type: string;
  publication_date: string | null;
  retrieved_at: string;
  excerpt: string | null;
  source_provider?: string | null;
  verification_status: VerificationStatus;
  data_origin: DataOrigin;
}

export interface DiscoveryRunResponse {
  run_id: string;
  candidate_id: string;
  status: "pending" | "processing" | "completed" | "completed_with_warnings" | "failed";
  discovered_count: number;
  company_ids: string[];
  warnings: string[];
  error_code: string | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface CompanyDetailResponse {
  id: string;
  name: string;
  official_website: string | null;
  normalized_domain: string | null;
  company_contact_email?: string | null;
  description: string | null;
  industry: string | null;
  product_or_service: string | null;
  headquarters: string | null;
  founded_year: number | null;
  stage: CompanyStage;
  employee_range: string | null;
  tech_stack: string[];
  business_model: string | null;
  research_status: string;
  opportunity_type: CompanyOpportunityType;
  data_origin: DataOrigin;
  last_researched_at: string | null;
  evidence: SourceEvidenceResponse[];
  latest_research: {
    id: string;
    summary: string | null;
    status: string;
    data_origin: DataOrigin;
    warnings: string[];
    researched_at: string;
    evidence: SourceEvidenceResponse[];
  } | null;
}

export interface FundingEventResponse {
  id: string;
  company_id: string;
  round_type: CompanyStage;
  funding_state?: FundingState;
  amount: number | null;
  currency: string | null;
  announced_date: string | null;
  publication_date?: string | null;
  retrieved_at: string;
  investors: string[];
  lead_investor: string | null;
  original_claim: string | null;
  normalized_summary: string | null;
  is_recent: boolean | null;
  verification_status: VerificationStatus;
  data_origin: DataOrigin;
  evidence: SourceEvidenceResponse[];
}

export interface CompanyFundingResponse {
  company_id: string;
  items: FundingEventResponse[];
}

export interface HiringSignalResponse {
  id: string;
  company_id: string;
  signal_type: string;
  opportunity_category: "active" | "hidden";
  title: string;
  description: string | null;
  role_titles: string[];
  job_posting_url: string | null;
  publication_date: string | null;
  retrieved_at: string;
  observed_fact: string;
  classification_reason: string;
  conclusion_type: "verified" | "inferred";
  uncertainties: string | null;
  verification_status: VerificationStatus;
  confidence: number | null;
  data_origin: DataOrigin;
  evidence: SourceEvidenceResponse[];
}

export interface JobOpportunityResponse {
  id: string;
  company_id: string;
  title: string;
  job_url: string;
  location: string | null;
  employment_type: string | null;
  posting_date: string | null;
  last_verified_at: string;
  verification_status: VerificationStatus;
  is_active: boolean;
  data_origin: DataOrigin;
  evidence: SourceEvidenceResponse[];
}

export interface CompanyHiringSignalsResponse {
  company_id: string;
  opportunity_type: CompanyOpportunityType;
  signals: HiringSignalResponse[];
  job_opportunities: JobOpportunityResponse[];
}

export interface MatchingRunResponse {
  run_id: string;
  candidate_id: string;
  discovery_run_id: string | null;
  company_ids: string[];
  status: "pending" | "processing" | "completed" | "completed_with_warnings" | "failed";
  scoring_version: string;
  ranking_version: string;
  warnings: string[];
  error_code: string | null;
  error_message: string | null;
  requires_review: boolean;
  result_count: number;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface DimensionScore {
  dimension: string;
  raw_score: number | null;
  max_score: number;
  weight: number;
  weighted_contribution: number;
  assessable: boolean;
  supporting_evidence_ids: string[];
  explanation: string;
}

export interface OpportunityAssessment {
  opportunity_type: "active" | "hidden" | "insufficient_evidence";
  evidence_strength: "strong" | "moderate" | "weak" | "insufficient";
  observed_facts: string[];
  supporting_evidence_ids: string[];
  classification_reason: string;
  uncertainties: string[];
  missing_evidence: string[];
  requires_review: boolean;
}

export interface MatchDetailResponse {
  match_id: string;
  matching_run_id: string;
  company_id: string;
  company_snapshot: Record<string, unknown>;
  ranking_position: number;
  ranking_version: string;
  ranking_explanation: string;
  fit_score: number;
  fit_coverage: number;
  scoring_version: string;
  dimension_breakdown: DimensionScore[];
  opportunity_assessment: OpportunityAssessment;
  explanation: string;
  requires_review: boolean;
  data_origin: DataOrigin;
  created_at: string;
}

export interface MatchEvidenceItemResponse {
  retrieval_record_id: string;
  evidence_document_id: string | null;
  source_evidence_id: string | null;
  company_id: string;
  query_text: string;
  rank_order: number;
  bm25_score: number | null;
  entity_type: string;
  document_title: string;
  content: string;
  source_url: string | null;
  source_title: string | null;
  publication_date: string | null;
  retrieved_at: string | null;
  verification_status: string;
  data_origin: string;
}

export interface MatchEvidenceListResponse {
  match_id: string;
  matching_run_id: string;
  company_id: string;
  items: MatchEvidenceItemResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface ApiErrorPayload {
  code?: string;
  detail?: string;
}

export class ApiRequestError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.code = code;
  }
}

export interface FounderSummary {
  founder_id: string;
  full_name: string;
  role_title: string | null;
  public_profile_url: string | null;
  email: string | null;
  verification_status: VerificationStatus;
  data_origin: DataOrigin;
  conflict_notes: string | null;
}

export interface CompanyFounderItem {
  id: string;
  company_id: string;
  full_name: string;
  role_title: string | null;
  public_profile_url: string | null;
  public_email?: string | null;
  biography: string | null;
  verification_status: VerificationStatus;
  contact_verification_status?: ContactVerificationStatus;
  conflict_notes: string | null;
  data_origin: DataOrigin;
}

export interface CompanyFoundersResponse {
  company_id: string;
  items: CompanyFounderItem[];
}

export interface MatchResultSummary {
  match_id: string;
  matching_run_id: string;
  company_id: string;
  company_name: string;
  company_stage: string;
  company_industry: string | null;
  ranking_position: number;
  ranking_version: string;
  ranking_explanation: string;
  ranking_factors: Record<string, unknown>;
  fit_score: number;
  fit_coverage: number;
  scoring_version: string;
  opportunity_type: "active" | "hidden" | "insufficient_evidence";
  evidence_strength: "strong" | "moderate" | "weak" | "insufficient";
  explanation: string;
  requires_review: boolean;
  data_origin: DataOrigin;
  created_at: string;
}

export interface MatchResultsListResponse {
  matching_run_id: string;
  items: MatchResultSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface OutreachStrategy {
  why_company_relevant: string;
  why_founder_appropriate: string;
  relevant_candidate_strengths: string[];
  company_facts_for_personalization: string[];
  opportunity_assessment_summary: string;
  candidate_ask: string;
  verified_facts: string[];
  candidate_provided_facts: string[];
  inferences: string[];
  claims_requiring_review: string[];
  missing_information: string[];
}

export interface OutreachDraft {
  id: string;
  candidate_id: string;
  matching_run_id: string;
  match_result_id: string;
  company_id: string;
  company_name: string;
  founder_id: string;
  founder: FounderSummary;
  outreach_intent: OutreachIntent;
  status: OutreachDraftStatus;
  subject: string;
  body: string;
  original_subject: string;
  original_body: string;
  personalization_rationale: string;
  strategy: OutreachStrategy;
  structured_sections: Record<string, string>;
  candidate_strengths_used: string[];
  company_facts_used: string[];
  unsupported_claims: string[];
  review_warnings: string[];
  requires_review: boolean;
  generation_provider: string;
  generation_model: string | null;
  data_origin: DataOrigin;
  version: number;
  evidence_count: number;
  created_at: string;
  updated_at: string;
  reviewed_at: string | null;
  approved_at: string | null;
  archived_at: string | null;
}

export interface OutreachDraftListResponse {
  items: OutreachDraft[];
  total: number;
  limit: number;
  offset: number;
}

export interface OutreachDraftEvidenceItem {
  id: string;
  outreach_draft_id: string;
  source_evidence_id: string | null;
  company_id: string | null;
  claim_category: string;
  claim_text: string;
  verification_status: VerificationStatus;
  support_status: "supported" | "partially_supported" | "unsupported";
  requires_review: boolean;
  source_url: string | null;
  source_title: string | null;
  excerpt: string | null;
  publication_date: string | null;
  created_at: string;
}

export interface OutreachDraftEvidenceListResponse {
  outreach_draft_id: string;
  items: OutreachDraftEvidenceItem[];
}

export interface OutreachDraftVersionItem {
  id: string;
  outreach_draft_id: string;
  version: number;
  subject: string;
  body: string;
  change_type: "generated" | "edited" | "status_change";
  status_at_version: OutreachDraftStatus;
  created_at: string;
}

export interface OutreachDraftVersionListResponse {
  outreach_draft_id: string;
  current_version: number;
  items: OutreachDraftVersionItem[];
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ||
  "http://localhost:8000/api";

async function parseErrorResponse(response: Response): Promise<ApiRequestError> {
  let payload: ApiErrorPayload = {};
  try {
    payload = (await response.json()) as ApiErrorPayload;
  } catch {
    payload = {};
  }
  return new ApiRequestError(
    response.status,
    payload.code ?? "API_ERROR",
    payload.detail ?? `Request failed with status ${response.status}`,
  );
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiRequestError(
      0,
      "BACKEND_UNAVAILABLE",
      "Unable to reach the Foundry backend API. Ensure the backend server is running.",
    );
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  return (await response.json()) as T;
}

export async function createRun(
  input: { resumeFile?: File; candidateId?: string },
  signal?: AbortSignal,
): Promise<RunResponse> {
  const formData = new FormData();
  if (input.resumeFile) {
    formData.append("resume_file", input.resumeFile);
  }
  if (input.candidateId) {
    formData.append("candidate_id", input.candidateId);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/runs`, {
      method: "POST",
      body: formData,
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new ApiRequestError(
      0,
      "BACKEND_UNAVAILABLE",
      "Unable to reach the Foundry backend API. Ensure the backend server is running.",
    );
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  return (await response.json()) as RunResponse;
}

export function processRun(
  runId: string,
  signal?: AbortSignal,
): Promise<ProcessRunResponse> {
  return requestJson<ProcessRunResponse>(
    `/runs/${encodeURIComponent(runId)}/process`,
    { method: "POST", signal },
  );
}

export function getCandidateProfile(
  candidateId: string,
  signal?: AbortSignal,
): Promise<CandidateProfileResponse> {
  return requestJson<CandidateProfileResponse>(
    `/candidates/${encodeURIComponent(candidateId)}/profile`,
    { signal },
  );
}

export function startDiscovery(
  payload: {
    candidate_id: string;
    technologies?: string[];
    funding_window_days?: 7 | 30 | 90 | 180;
    data_mode?: "real" | "demo";
  },
  signal?: AbortSignal,
): Promise<DiscoveryRunResponse> {
  return requestJson<DiscoveryRunResponse>("/discovery", {
    method: "POST",
    body: JSON.stringify(payload),
    signal,
  });
}

export function getSourcesStatus(
  signal?: AbortSignal,
): Promise<SourceRegistryListResponse> {
  return requestJson<SourceRegistryListResponse>("/sources", { signal });
}

export function getCompanyDetail(
  companyId: string,
  signal?: AbortSignal,
): Promise<CompanyDetailResponse> {
  return requestJson<CompanyDetailResponse>(
    `/companies/${encodeURIComponent(companyId)}`,
    { signal },
  );
}

export function getCompanyFunding(
  companyId: string,
  signal?: AbortSignal,
): Promise<CompanyFundingResponse> {
  return requestJson<CompanyFundingResponse>(
    `/companies/${encodeURIComponent(companyId)}/funding`,
    { signal },
  );
}

export function getCompanyHiringSignals(
  companyId: string,
  signal?: AbortSignal,
): Promise<CompanyHiringSignalsResponse> {
  return requestJson<CompanyHiringSignalsResponse>(
    `/companies/${encodeURIComponent(companyId)}/hiring-signals`,
    { signal },
  );
}

export function createMatchingRun(
  payload: { candidate_id: string; discovery_run_id: string },
  signal?: AbortSignal,
): Promise<MatchingRunResponse> {
  return requestJson<MatchingRunResponse>("/matching-runs", {
    method: "POST",
    body: JSON.stringify(payload),
    signal,
  });
}

export function getMatchDetail(
  matchId: string,
  signal?: AbortSignal,
): Promise<MatchDetailResponse> {
  return requestJson<MatchDetailResponse>(
    `/matches/${encodeURIComponent(matchId)}`,
    { signal },
  );
}

export function getMatchEvidence(
  matchId: string,
  limit = 20,
  offset = 0,
  signal?: AbortSignal,
): Promise<MatchEvidenceListResponse> {
  return requestJson<MatchEvidenceListResponse>(
    `/matches/${encodeURIComponent(matchId)}/evidence?limit=${limit}&offset=${offset}`,
    { signal },
  );
}

export function getMatchingRunResults(
  runId: string,
  limit = 20,
  offset = 0,
  signal?: AbortSignal,
): Promise<MatchResultsListResponse> {
  return requestJson<MatchResultsListResponse>(
    `/matching-runs/${encodeURIComponent(runId)}/results?limit=${limit}&offset=${offset}`,
    { signal },
  );
}

export function getCompanyFounders(
  companyId: string,
  signal?: AbortSignal,
): Promise<CompanyFoundersResponse> {
  return requestJson<CompanyFoundersResponse>(
    `/companies/${encodeURIComponent(companyId)}/founders`,
    { signal },
  );
}

export function generateOutreachDraft(payload: {
  candidate_id: string;
  matching_run_id: string;
  match_result_id: string;
  company_id: string;
  founder_id: string;
  outreach_intent: OutreachIntent;
}): Promise<OutreachDraft> {
  return requestJson<OutreachDraft>("/outreach-drafts", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listOutreachDrafts(
  filters?: {
    candidate_id?: string;
    company_id?: string;
    matching_run_id?: string;
    status?: OutreachDraftStatus;
    limit?: number;
    offset?: number;
  },
  signal?: AbortSignal,
): Promise<OutreachDraftListResponse> {
  const params = new URLSearchParams();
  if (filters?.candidate_id) params.set("candidate_id", filters.candidate_id);
  if (filters?.company_id) params.set("company_id", filters.company_id);
  if (filters?.matching_run_id) {
    params.set("matching_run_id", filters.matching_run_id);
  }
  if (filters?.status) params.set("status", filters.status);
  if (filters?.limit !== undefined) params.set("limit", String(filters.limit));
  if (filters?.offset !== undefined) params.set("offset", String(filters.offset));
  const qs = params.toString();
  return requestJson<OutreachDraftListResponse>(
    `/outreach-drafts${qs ? `?${qs}` : ""}`,
    { signal },
  );
}

export function getOutreachDraft(draftId: string): Promise<OutreachDraft> {
  return requestJson<OutreachDraft>(
    `/outreach-drafts/${encodeURIComponent(draftId)}`,
  );
}

export function updateOutreachDraft(
  draftId: string,
  payload: { expected_version: number; subject?: string; body?: string },
): Promise<OutreachDraft> {
  return requestJson<OutreachDraft>(
    `/outreach-drafts/${encodeURIComponent(draftId)}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    },
  );
}

export function reviewOutreachDraft(draftId: string): Promise<OutreachDraft> {
  return requestJson<OutreachDraft>(
    `/outreach-drafts/${encodeURIComponent(draftId)}/review`,
    { method: "POST" },
  );
}

export function approveOutreachDraft(draftId: string): Promise<OutreachDraft> {
  return requestJson<OutreachDraft>(
    `/outreach-drafts/${encodeURIComponent(draftId)}/approve`,
    { method: "POST" },
  );
}

export function archiveOutreachDraft(draftId: string): Promise<OutreachDraft> {
  return requestJson<OutreachDraft>(
    `/outreach-drafts/${encodeURIComponent(draftId)}/archive`,
    { method: "POST" },
  );
}

export function getOutreachDraftEvidence(
  draftId: string,
): Promise<OutreachDraftEvidenceListResponse> {
  return requestJson<OutreachDraftEvidenceListResponse>(
    `/outreach-drafts/${encodeURIComponent(draftId)}/evidence`,
  );
}

export function getOutreachDraftVersions(
  draftId: string,
): Promise<OutreachDraftVersionListResponse> {
  return requestJson<OutreachDraftVersionListResponse>(
    `/outreach-drafts/${encodeURIComponent(draftId)}/versions`,
  );
}

export function regenerateOutreachDraft(
  draftId: string,
): Promise<OutreachDraft> {
  return requestJson<OutreachDraft>(
    `/outreach-drafts/${encodeURIComponent(draftId)}/regenerate`,
    { method: "POST" },
  );
}

export function updateCandidateProfile(
  candidateId: string,
  profile: NonNullable<CandidateProfileResponse["profile"]>,
  signal?: AbortSignal,
): Promise<CandidateProfileResponse> {
  return requestJson<CandidateProfileResponse>(
    `/candidates/${encodeURIComponent(candidateId)}/profile`,
    {
      method: "PUT",
      body: JSON.stringify({ profile }),
      signal,
    },
  );
}

export interface WorkspaceSnapshotResponse {
  candidate: RunResponse["candidate"] | null;
  latest_run: RunResponse | null;
  profile: CandidateProfileResponse | null;
  discovery_runs: DiscoveryRunResponse[];
  latest_discovery_run: DiscoveryRunResponse | null;
  matching_runs: MatchingRunResponse[];
  latest_matching_run: MatchingRunResponse | null;
  latest_matches: MatchResultSummary[];
  outreach_drafts: OutreachDraft[];
  configured_ai_provider: string;
  configured_data_mode: string;
  demo_mode: boolean;
}

export function getWorkspaceSnapshot(
  signal?: AbortSignal,
): Promise<WorkspaceSnapshotResponse> {
  return requestJson<WorkspaceSnapshotResponse>("/workspace", { signal });
}

const FRIENDLY_ERROR_MESSAGES: Record<string, string> = {
  BACKEND_UNAVAILABLE:
    "Unable to connect to Foundry right now. Please check that the service is running and try again.",
  LLM_PROVIDER_ERROR:
    "The AI service had a temporary issue processing your request. Your uploaded file is saved—please try again in a moment.",
  LLM_RATE_LIMITED:
    "The AI service is temporarily busy. Wait a few seconds and try again.",
  LLM_TIMEOUT:
    "The request timed out before finishing. Your progress is saved—please try again.",
  LLM_AUTH_ERROR:
    "The AI service rejected the configured API key. Please check your API key configuration.",
  GEMINI_API_KEY_MISSING:
    "The AI service is not configured yet. Add an API key to enable AI extraction and drafting.",
  RESUME_REQUIRES_OCR_OR_REVIEW:
    "This PDF appears to be scanned or image-only. Please upload a text-selectable PDF resume.",
  REAL_DISCOVERY_UNAVAILABLE:
    "Live startup discovery sources could not be reached right now. Check your network connection or try again shortly.",
  EMPTY_DISCOVERY_RESULTS:
    "No matching startups were found for the current filters. Try widening the funding window or updating your skills.",
};

export function humanizeApiError(code: string, detail: string): string {
  return FRIENDLY_ERROR_MESSAGES[code] ?? detail;
}
