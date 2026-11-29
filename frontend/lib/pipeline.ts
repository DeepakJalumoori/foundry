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
  onRunCreated?: (runId: string, candidateId: string) => void;
  signal?: AbortSignal;
}

export async function extractResumeProfilePipeline(
  input: {
    resumeFile?: File;
    candidateId?: string;
    existingRunId?: string;
  },
  callbacks: PipelineCallbacks = {},
): Promise<{
  runId: string;
  candidateId: string;
  candidateProfile: CandidateProfileResponse;
}> {
  const { onStageChange, onRunCreated, signal } = callbacks;

  let runId = input.existingRunId;
  let candidateId = input.candidateId;

  if (!runId || !candidateId) {
    onStageChange?.("upload");
    const run = await createRun(
      { resumeFile: input.resumeFile, candidateId: input.candidateId },
      signal,
    );
    runId = run.run_id;
    candidateId = run.candidate.id;
    onRunCreated?.(runId, candidateId);
  }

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

  return { runId, candidateId, candidateProfile };
}

export async function hydrateMatchingRun(
  params: {
    runId: string;
    candidateId: string;
    discoveryRunId: string;
    matchingRunId: string;
    candidateProfile: CandidateProfileResponse;
    discoveryWarnings?: string[];
    matchingWarnings?: string[];
    companyDetailsMap?: Map<string, CompanyDetailResponse>;
    fundingMap?: Map<string, FundingEventResponse[]>;
    hiringMap?: Map<string, CompanyHiringSignalsResponse>;
    foundersMap?: Map<string, CompanyFounderItem[]>;
  },
  signal?: AbortSignal,
): Promise<PipelineResult> {
  const resultsList = await getMatchingRunResults(params.matchingRunId, 50, 0, signal);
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
        params.companyDetailsMap?.get(summary.company_id) ??
        (await getCompanyDetail(summary.company_id, signal));
      const funding =
        params.fundingMap?.get(summary.company_id) ??
        (await getCompanyFunding(summary.company_id, signal)).items;
      const hiringSignals =
        params.hiringMap?.get(summary.company_id) ??
        (await getCompanyHiringSignals(summary.company_id, signal));
      const founders =
        params.foundersMap?.get(summary.company_id) ??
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
    runId: params.runId,
    candidateId: params.candidateId,
    discoveryRunId: params.discoveryRunId,
    matchingRunId: params.matchingRunId,
    candidateProfile: params.candidateProfile,
    discoveryWarnings: params.discoveryWarnings ?? [],
    matchingWarnings: params.matchingWarnings ?? [],
    matches,
  };
}

export async function runDiscoveryAndMatchingPipeline(
  params: {
    runId: string;
    candidateId: string;
    candidateProfile: CandidateProfileResponse;
    fundingWindowDays?: 7 | 30 | 90 | 180;
    dataMode?: "real" | "demo";
  },
  callbacks: PipelineCallbacks = {},
): Promise<PipelineResult> {
  const { onStageChange, signal } = callbacks;
  const { runId, candidateId, candidateProfile } = params;

  onStageChange?.("discovery");
  const extractedSkills =
    candidateProfile.profile?.skills.map((s) => s.name).filter(Boolean) ?? [];
  const discovery = await startDiscovery(
    {
      candidate_id: candidateId,
      technologies: extractedSkills.slice(0, 10),
      funding_window_days: params.fundingWindowDays ?? 30,
      data_mode: params.dataMode,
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

  return hydrateMatchingRun(
    {
      runId,
      candidateId,
      discoveryRunId: discovery.run_id,
      matchingRunId: matchingRun.run_id,
      candidateProfile,
      discoveryWarnings: discovery.warnings ?? [],
      matchingWarnings: matchingRun.warnings ?? [],
      companyDetailsMap,
      fundingMap,
      hiringMap,
      foundersMap,
    },
    signal,
  );
}

export async function runFoundryPipeline(
  input: {
    resumeFile?: File;
    candidateId?: string;
    fundingWindowDays?: 7 | 30 | 90 | 180;
    dataMode?: "real" | "demo";
  },
  callbacks: PipelineCallbacks = {},
): Promise<PipelineResult> {
  const extracted = await extractResumeProfilePipeline(
    { resumeFile: input.resumeFile, candidateId: input.candidateId },
    callbacks,
  );
  return runDiscoveryAndMatchingPipeline(
    {
      runId: extracted.runId,
      candidateId: extracted.candidateId,
      candidateProfile: extracted.candidateProfile,
      fundingWindowDays: input.fundingWindowDays,
      dataMode: input.dataMode,
    },
    callbacks,
  );
}
