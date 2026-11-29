import assert from "node:assert/strict";
import test from "node:test";
import {
  ApiRequestError,
  approveOutreachDraft,
  archiveOutreachDraft,
  generateOutreachDraft,
  reviewOutreachDraft,
  updateOutreachDraft,
} from "../lib/api";
import { runFoundryPipeline } from "../lib/pipeline";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

test("runFoundryPipeline executes full PDF -> profile -> discovery -> research -> matching sequence", async () => {
  const calls: Array<{ url: string; method: string; body?: unknown }> = [];
  const originalFetch = globalThis.fetch;

  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    calls.push({ url, method, body: init?.body });

    if (url.endsWith("/api/runs") && method === "POST") {
      assert.ok(init?.body instanceof FormData);
      return jsonResponse(
        {
          run_id: "run-123",
          status: "pending",
          candidate: {
            id: "cand-123",
            input_source: "resume_pdf",
            linkedin_url: null,
            resume_filename: "alex.pdf",
            resume_size_bytes: 1024,
            created_at: "2026-11-28T00:00:00Z",
          },
          profile_extraction_status: null,
          created_at: "2026-11-28T00:00:00Z",
          started_at: null,
          completed_at: null,
          error: null,
        },
        201,
      );
    }

    if (url.endsWith("/api/runs/run-123/process") && method === "POST") {
      return jsonResponse({
        run_id: "run-123",
        candidate_id: "cand-123",
        status: "completed",
        extraction_status: "extracted",
        profile_id: "prof-123",
        warnings: [],
        started_at: "2026-11-28T00:00:00Z",
        completed_at: "2026-11-28T00:00:01Z",
        error: null,
      });
    }

    if (url.endsWith("/api/candidates/cand-123/profile")) {
      return jsonResponse({
        profile_id: "prof-123",
        candidate_id: "cand-123",
        research_run_id: "run-123",
        extraction_status: "extracted",
        source_type: "resume_pdf",
        data_origin: "demo",
        provider_name: "DemoLLMProvider",
        model_name: null,
        page_count: 1,
        warnings: [],
        profile: {
          basic_info: {
            full_name: "Alex Rivera",
            headline: "Backend Engineer",
            location: null,
            current_role: null,
            years_of_experience: 4,
          },
          skills: [
            {
              name: "Python",
              category: "programming_languages",
              proficiency: null,
              evidence_snippet: "Python",
              page_number: 1,
              evidence_status: "explicitly_stated",
            },
          ],
          work_experience: [],
          education: [],
          projects: [],
          additional_info: {
            summary: null,
            interests: [],
            relevant_domains: [],
            languages: [],
          },
        },
        error_code: null,
        error_message: null,
        created_at: "2026-11-28T00:00:00Z",
        updated_at: "2026-11-28T00:00:00Z",
      });
    }

    if (url.endsWith("/api/discovery") && method === "POST") {
      return jsonResponse(
        {
          run_id: "disc-123",
          candidate_id: "cand-123",
          status: "completed",
          discovered_count: 1,
          company_ids: ["comp-1"],
          warnings: [],
          error_code: null,
          error_message: null,
          created_at: "2026-11-28T00:00:00Z",
          started_at: null,
          completed_at: null,
        },
        201,
      );
    }

    if (url.endsWith("/api/companies/comp-1")) {
      return jsonResponse({
        id: "comp-1",
        name: "Kestrel Data Systems",
        official_website: "https://kestreldata.example",
        normalized_domain: "kestreldata.example",
        description: "Embedded analytical query engine.",
        industry: "Data Infrastructure",
        product_or_service: "Query engine",
        headquarters: "San Francisco",
        founded_year: 2023,
        stage: "seed",
        employee_range: "11-50",
        tech_stack: ["Python"],
        business_model: "B2B",
        research_status: "completed",
        opportunity_type: "active",
        data_origin: "demo",
        last_researched_at: "2026-11-28T00:00:00Z",
        evidence: [],
        latest_research: null,
      });
    }

    if (url.endsWith("/api/companies/comp-1/funding")) {
      return jsonResponse({ company_id: "comp-1", items: [] });
    }
    if (url.endsWith("/api/companies/comp-1/hiring-signals")) {
      return jsonResponse({
        company_id: "comp-1",
        opportunity_type: "active",
        signals: [],
        job_opportunities: [],
      });
    }
    if (url.endsWith("/api/companies/comp-1/founders")) {
      return jsonResponse({
        company_id: "comp-1",
        items: [
          {
            id: "founder-1",
            company_id: "comp-1",
            full_name: "Elena Rostova",
            role_title: "Co-founder & CEO",
            public_profile_url: null,
            biography: null,
            verification_status: "verified",
            conflict_notes: null,
            data_origin: "demo",
          },
        ],
      });
    }

    if (url.endsWith("/api/matching-runs") && method === "POST") {
      return jsonResponse(
        {
          run_id: "match-run-123",
          candidate_id: "cand-123",
          discovery_run_id: "disc-123",
          company_ids: ["comp-1"],
          status: "completed",
          scoring_version: "fit_v1",
          ranking_version: "rank_v2",
          warnings: [],
          error_code: null,
          error_message: null,
          requires_review: false,
          result_count: 1,
          created_at: "2026-11-28T00:00:00Z",
          started_at: null,
          completed_at: null,
        },
        201,
      );
    }

    if (url.includes("/api/matching-runs/match-run-123/results")) {
      return jsonResponse({
        matching_run_id: "match-run-123",
        items: [
          {
            match_id: "match-1",
            matching_run_id: "match-run-123",
            company_id: "comp-1",
            company_name: "Kestrel Data Systems",
            fit_score: 62.5,
            fit_coverage: 80,
            opportunity_type: "active",
            evidence_strength: "strong",
            ranking_position: 1,
            ranking_score: 75,
            explanation: "Strong Python fit.",
            requires_review: false,
            data_origin: "demo",
          },
        ],
        total: 1,
        limit: 50,
        offset: 0,
      });
    }

    if (url.endsWith("/api/matches/match-1")) {
      return jsonResponse({
        match_id: "match-1",
        matching_run_id: "match-run-123",
        company_id: "comp-1",
        company_snapshot: {},
        ranking_position: 1,
        ranking_version: "rank_v2",
        ranking_explanation: "Ranked #1",
        fit_score: 62.5,
        fit_coverage: 80,
        scoring_version: "fit_v1",
        dimension_breakdown: [],
        opportunity_assessment: {
          opportunity_type: "active",
          evidence_strength: "strong",
          observed_facts: ["Active Backend Engineer posting"],
          supporting_evidence_ids: [],
          classification_reason: "Confirmed active job posting.",
          uncertainties: [],
          missing_evidence: [],
          requires_review: false,
        },
        explanation: "Strong Python fit.",
        requires_review: false,
        data_origin: "demo",
        created_at: "2026-11-28T00:00:00Z",
      });
    }

    if (url.includes("/api/matches/match-1/evidence")) {
      return jsonResponse({
        match_id: "match-1",
        matching_run_id: "match-run-123",
        company_id: "comp-1",
        items: [],
        total: 0,
        limit: 20,
        offset: 0,
      });
    }

    throw new Error(`Unexpected fetch: ${method} ${url}`);
  }) as typeof fetch;

  try {
    const stages: string[] = [];
    const file = new File(["%PDF-1.4 test"], "alex.pdf", {
      type: "application/pdf",
    });
    const result = await runFoundryPipeline(
      { resumeFile: file },
      { onStageChange: (stage) => stages.push(stage) },
    );

    assert.deepEqual(stages, [
      "upload",
      "extraction",
      "discovery",
      "research",
      "matching",
    ]);
    assert.equal(result.candidateId, "cand-123");
    assert.equal(result.matchingRunId, "match-run-123");
    assert.equal(result.matches.length, 1);
    assert.equal(result.matches[0].company.name, "Kestrel Data Systems");
    assert.equal(result.matches[0].founders[0].full_name, "Elena Rostova");
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("runFoundryPipeline surfaces empty discovery results without fabricated fallback", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url.endsWith("/api/runs") && method === "POST") {
      return jsonResponse(
        {
          run_id: "run-empty",
          status: "pending",
          candidate: {
            id: "cand-empty",
            input_source: "resume_pdf",
            linkedin_url: null,
            resume_filename: "alex.pdf",
            resume_size_bytes: 100,
            created_at: "2026-11-28T00:00:00Z",
          },
          profile_extraction_status: null,
          created_at: "2026-11-28T00:00:00Z",
          started_at: null,
          completed_at: null,
          error: null,
        },
        201,
      );
    }
    if (url.endsWith("/api/runs/run-empty/process")) {
      return jsonResponse({
        run_id: "run-empty",
        candidate_id: "cand-empty",
        status: "completed",
        extraction_status: "extracted",
        profile_id: "prof-empty",
        warnings: [],
        started_at: null,
        completed_at: null,
        error: null,
      });
    }
    if (url.endsWith("/api/candidates/cand-empty/profile")) {
      return jsonResponse({
        profile_id: "prof-empty",
        candidate_id: "cand-empty",
        research_run_id: "run-empty",
        extraction_status: "extracted",
        source_type: "resume_pdf",
        data_origin: "demo",
        provider_name: "DemoLLMProvider",
        model_name: null,
        page_count: 1,
        warnings: [],
        profile: null,
        error_code: null,
        error_message: null,
        created_at: "2026-11-28T00:00:00Z",
        updated_at: "2026-11-28T00:00:00Z",
      });
    }
    if (url.endsWith("/api/discovery")) {
      return jsonResponse(
        {
          run_id: "disc-empty",
          candidate_id: "cand-empty",
          status: "completed_with_warnings",
          discovered_count: 0,
          company_ids: [],
          warnings: ["No startups matched"],
          error_code: null,
          error_message: null,
          created_at: "2026-11-28T00:00:00Z",
          started_at: null,
          completed_at: null,
        },
        201,
      );
    }
    throw new Error(`Unexpected fetch: ${url}`);
  }) as typeof fetch;

  try {
    await assert.rejects(
      () =>
        runFoundryPipeline({
          resumeFile: new File(["%PDF-1.4"], "alex.pdf", {
            type: "application/pdf",
          }),
        }),
      (err: unknown) =>
        err instanceof ApiRequestError && err.code === "EMPTY_DISCOVERY_RESULTS",
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("runFoundryPipeline surfaces backend unavailable error", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async () => {
    throw new TypeError("Failed to fetch");
  }) as typeof fetch;

  try {
    await assert.rejects(
      () =>
        runFoundryPipeline({
          resumeFile: new File(["%PDF-1.4"], "alex.pdf", {
            type: "application/pdf",
          }),
        }),
      (err: unknown) =>
        err instanceof ApiRequestError && err.code === "BACKEND_UNAVAILABLE",
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test("outreach draft edit sends both subject and body with expected_version and persists version", async () => {
  const originalFetch = globalThis.fetch;
  let capturedPatchBody: Record<string, unknown> | null = null;

  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? "GET";
    if (url.endsWith("/api/outreach-drafts") && method === "POST") {
      return jsonResponse({ id: "draft-1", version: 1, status: "draft" }, 201);
    }
    if (url.endsWith("/api/outreach-drafts/draft-1") && method === "PATCH") {
      capturedPatchBody = JSON.parse(String(init?.body)) as Record<
        string,
        unknown
      >;
      return jsonResponse({
        id: "draft-1",
        version: 2,
        status: "draft",
        subject: capturedPatchBody.subject,
        body: capturedPatchBody.body,
      });
    }
    if (url.endsWith("/api/outreach-drafts/draft-1/review")) {
      return jsonResponse({ id: "draft-1", version: 3, status: "reviewed" });
    }
    if (url.endsWith("/api/outreach-drafts/draft-1/approve")) {
      return jsonResponse({ id: "draft-1", version: 4, status: "approved" });
    }
    if (url.endsWith("/api/outreach-drafts/draft-1/archive")) {
      return jsonResponse({ id: "draft-1", version: 5, status: "archived" });
    }
    throw new Error(`Unexpected fetch: ${method} ${url}`);
  }) as typeof fetch;

  try {
    const created = await generateOutreachDraft({
      candidate_id: "cand-1",
      matching_run_id: "match-run-1",
      match_result_id: "match-1",
      company_id: "comp-1",
      founder_id: "founder-1",
      outreach_intent: "job_interest",
    });
    assert.equal(created.version, 1);

    const updated = await updateOutreachDraft("draft-1", {
      expected_version: 1,
      subject: "Updated Subject",
      body: "Updated multi-line\nemail body text.",
    });
    assert.deepEqual(capturedPatchBody, {
      expected_version: 1,
      subject: "Updated Subject",
      body: "Updated multi-line\nemail body text.",
    });
    assert.equal(updated.version, 2);
    assert.equal(updated.body, "Updated multi-line\nemail body text.");

    const reviewed = await reviewOutreachDraft("draft-1");
    assert.equal(reviewed.status, "reviewed");
    const approved = await approveOutreachDraft("draft-1");
    assert.equal(approved.status, "approved");
    const archived = await archiveOutreachDraft("draft-1");
    assert.equal(archived.status, "archived");
  } finally {
    globalThis.fetch = originalFetch;
  }
});
