import {
  ApiRequestError,
  createMatchingRun,
  createRun,
  getCandidateProfile,
  getCompanyDetail,
  getCompanyFounders,
  getCompanyFunding,
  getCompanyHiringSignals,
  getMatchDetail,
  getMatchEvidence,
  getMatchingRunResults,
  processRun,
  startDiscovery,
  type CandidateProfileResponse,
  type CompanyDetailResponse,
  type CompanyFounderItem,
  type CompanyHiringSignalsResponse,
  type FundingEventResponse,
  type MatchDetailResponse,
  type MatchEvidenceItemResponse,
  type MatchResultSummary,
} from "./api";

export type PipelineStageKey =
  | "upload"
  | "extraction"
  | "discovery"
  | "research"
  | "matching";

export interface PipelineCompanyMatch {
  summary: MatchResultSummary;
  detail: MatchDetailResponse;
  evidence: MatchEvidenceItemResponse[];
  company: CompanyDetailResponse;
  funding: FundingEventResponse[];
  hiringSignals: CompanyHiringSignalsResponse;
  founders: CompanyFounderItem[];
}

export interface PipelineResult {
  runId: string;
  candidateId: string;
  discoveryRunId: string;
  matchingRunId: string;
  candidateProfile: CandidateProfileResponse;
  discoveryWarnings: string[];
  matchingWarnings: string[];
  matches: PipelineCompanyMatch[];
}

export interface PipelineCallbacks {
  onStageChange?: (stage: PipelineStageKey) => void;
  signal?: AbortSignal;
}

export async function runFoundryPipeline(
  input: {
    linkedinUrl?: string;
    resumeFile?: File;
    fundingWindowDays?: 7 | 30 | 90 | 180;
    dataMode?: "real" | "demo";
  },
  callbacks: PipelineCallbacks = {},
): Promise<PipelineResult> {
  const { onStageChange, signal } = callbacks;

  // Stage 1: Upload & create candidate run
  onStageChange?.("upload");
  const run = await createRun(input, signal);
  const runId = run.run_id;
  const candidateId = run.candidate.id;

  // Stage 2: Extract candidate profile
  onStageChange?.("extraction");
  const processed = await processRun(runId, signal);
  if (processed.status === "failed") {
    throw new ApiRequestError(
      422,
      processed.error?.code ?? "PROFILE_EXTRACTION_FAILED",
      processed.error?.message ?? "Candidate profile extraction failed.",
    );
  }
  const candidateProfile = await getCandidateProfile(candidateId, signal);

  // Stage 3: Startup discovery
  onStageChange?.("discovery");
  const extractedSkills =
    candidateProfile.profile?.skills.map((s) => s.name).filter(Boolean) ?? [];
  const discovery = await startDiscovery(
    {
      candidate_id: candidateId,
      technologies: extractedSkills.slice(0, 10),
      funding_window_days: input.fundingWindowDays ?? 30,
      data_mode: input.dataMode,
    },
    signal,
  );
  if (discovery.status === "failed") {
    throw new ApiRequestError(
      502,
      discovery.error_code ?? "DISCOVERY_FAILED",
      discovery.error_message ?? "Startup discovery failed.",
    );
  }
  if (!discovery.company_ids || discovery.company_ids.length === 0) {
    throw new ApiRequestError(
      404,
      "EMPTY_DISCOVERY_RESULTS",
      "No startups were discovered for this candidate profile.",
    );
  }

  // Stage 4: Retrieve company research, funding, hiring signals, and founders
  onStageChange?.("research");
  const companyDetailsMap = new Map<string, CompanyDetailResponse>();
  const fundingMap = new Map<string, FundingEventResponse[]>();
  const hiringMap = new Map<string, CompanyHiringSignalsResponse>();
  const foundersMap = new Map<string, CompanyFounderItem[]>();

  await Promise.all(
    discovery.company_ids.map(async (companyId) => {
      const [company, funding, hiringSignals, founders] = await Promise.all([
        getCompanyDetail(companyId, signal),
        getCompanyFunding(companyId, signal),
        getCompanyHiringSignals(companyId, signal),
        getCompanyFounders(companyId, signal),
      ]);
      companyDetailsMap.set(companyId, company);
      fundingMap.set(companyId, funding.items);
      hiringMap.set(companyId, hiringSignals);
      foundersMap.set(companyId, founders.items);
    }),
  );

  // Stage 5: Matching & evidence retrieval
  onStageChange?.("matching");
  const matchingRun = await createMatchingRun(
    {
      candidate_id: candidateId,
      discovery_run_id: discovery.run_id,
    },
    signal,
  );
  if (matchingRun.status === "failed") {
    throw new ApiRequestError(
      502,
      matchingRun.error_code ?? "MATCHING_FAILED",
      matchingRun.error_message ?? "Candidate-company matching failed.",
    );
  }

  const resultsList = await getMatchingRunResults(matchingRun.run_id, 50, 0);
  if (!resultsList.items || resultsList.items.length === 0) {
    throw new ApiRequestError(
      404,
      "EMPTY_MATCH_RESULTS",
      "Matching completed but returned no company match results.",
    );
  }

  const matches: PipelineCompanyMatch[] = await Promise.all(
    resultsList.items.map(async (summary) => {
      const [detail, evidenceRes] = await Promise.all([
        getMatchDetail(summary.match_id, signal),
        getMatchEvidence(summary.match_id, 20, 0, signal),
      ]);
      const company =
        companyDetailsMap.get(summary.company_id) ??
        (await getCompanyDetail(summary.company_id, signal));
      const funding =
        fundingMap.get(summary.company_id) ??
        (await getCompanyFunding(summary.company_id, signal)).items;
      const hiringSignals =
        hiringMap.get(summary.company_id) ??
        (await getCompanyHiringSignals(summary.company_id, signal));
      const founders =
        foundersMap.get(summary.company_id) ??
        (await getCompanyFounders(summary.company_id, signal)).items;

      return {
        summary,
        detail,
        evidence: evidenceRes.items,
        company,
        funding,
        hiringSignals,
        founders,
      };
    }),
  );

  return {
    runId,
    candidateId,
    discoveryRunId: discovery.run_id,
    matchingRunId: matchingRun.run_id,
    candidateProfile,
    discoveryWarnings: discovery.warnings ?? [],
    matchingWarnings: matchingRun.warnings ?? [],
    matches,
  };
}
