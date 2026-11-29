"use client";

import { useState } from "react";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui";
import type { CandidateRunInput } from "@/components/agent/candidate-input-card";
import type { PipelineCompanyMatch, PipelineResult } from "@/lib/pipeline";

interface ResultsViewProps {
  input: CandidateRunInput;
  resumeFilename?: string | null;
  pipelineResult: PipelineResult;
  onResetSearch: () => void;
  onOpenOutreach?: () => void;
}

function opportunityBadgeVariant(
  opp: PipelineCompanyMatch["summary"]["opportunity_type"],
) {
  if (opp === "active") return "success" as const;
  if (opp === "hidden") return "warning" as const;
  return "neutral" as const;
}

function opportunityLabel(
  opp: PipelineCompanyMatch["summary"]["opportunity_type"],
): string {
  if (opp === "active") return "Active opportunity";
  if (opp === "hidden") return "Hidden opportunity";
  return "Insufficient evidence";
}

function verificationBadgeVariant(status: string) {
  if (status === "verified") return "success" as const;
  if (status === "unverified") return "warning" as const;
  return "neutral" as const;
}

function formatStage(stage: string): string {
  return stage.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function BackendMatchCard({ match }: { match: PipelineCompanyMatch }) {
  const { summary, detail, evidence, company, funding, hiringSignals, founders } =
    match;

  return (
    <Card variant="standard">
      <CardHeader className="border-b border-border pb-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="neutral">#{summary.ranking_position}</Badge>
              <CardTitle className="text-[20px]">{company.name}</CardTitle>
              <Badge variant={opportunityBadgeVariant(summary.opportunity_type)}>
                {opportunityLabel(summary.opportunity_type)}
              </Badge>
              <Badge variant="neutral">{formatStage(company.stage)}</Badge>
              <Badge variant={company.data_origin === "demo" ? "warning" : "success"}>
                {company.data_origin === "demo" ? "Sample data" : "Verified sources"}
              </Badge>
            </div>
            <CardDescription className="mt-1.5">
              {company.description ?? company.product_or_service ?? "No description available."}
            </CardDescription>
            {company.official_website && (
              <p className="mt-1 text-[12px] text-muted">
                Website:{" "}
                <a
                  href={company.official_website}
                  target="_blank"
                  rel="noreferrer"
                  className="underline hover:text-foreground"
                >
                  {company.official_website}
                </a>
                {company.industry ? ` · ${company.industry}` : ""}
                {company.headquarters ? ` · ${company.headquarters}` : ""}
              </p>
            )}
            {company.company_contact_email && (
              <p className="mt-1 text-[12px] text-muted">
                Company contact email:{" "}
                <span className="font-mono text-foreground">
                  {company.company_contact_email}
                </span>{" "}
                (general mailbox, separate from founder emails)
              </p>
            )}
          </div>
          <div className="rounded-[var(--radius-control)] border border-primary/20 bg-primary-soft px-3 py-2 text-right">
            <p className="text-[11px] font-medium text-muted">Match score</p>
            <p className="font-mono text-[18px] font-semibold text-primary">
              {Math.round(summary.fit_score)}/100
            </p>
            <p className="text-[11px] text-muted">
              Coverage {Math.round(summary.fit_coverage)}% · {summary.evidence_strength}
            </p>
          </div>
        </div>
      </CardHeader>

      <CardContent className="grid gap-5 pt-5">
        {/* Match explanation & Opportunity classification */}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-[var(--radius-control)] border border-border bg-surface-muted/40 p-3.5">
            <h3 className="text-[13px] font-semibold text-foreground">
              Match explanation
            </h3>
            <p className="mt-1 text-[13px] leading-relaxed text-muted">
              {detail.explanation}
            </p>
          </div>
          <div className="rounded-[var(--radius-control)] border border-border bg-surface-muted/40 p-3.5">
            <h3 className="text-[13px] font-semibold text-foreground">
              Opportunity assessment
            </h3>
            <p className="mt-1 text-[13px] leading-relaxed text-muted">
              {detail.opportunity_assessment.classification_reason}
            </p>
            {detail.opportunity_assessment.observed_facts.length > 0 && (
              <ul className="mt-2 list-disc pl-4 text-[12px] text-muted">
                {detail.opportunity_assessment.observed_facts.map((fact, idx) => (
                  <li key={idx}>{fact}</li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Deterministic scoring dimensions */}
        {detail.dimension_breakdown.length > 0 && (
          <div className="rounded-[var(--radius-control)] border border-border p-3.5">
            <h3 className="text-[13px] font-semibold text-foreground">
              Why this startup fits
            </h3>
            <div className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {detail.dimension_breakdown.map((dim) => (
                <div
                  key={dim.dimension}
                  className="rounded-[var(--radius-control)] border border-border/70 bg-surface-muted/30 p-2.5 text-[12px]"
                >
                  <div className="flex items-center justify-between font-medium text-foreground">
                    <span>{dim.dimension.replace(/_/g, " ")}</span>
                    <span className="font-mono">
                      {dim.assessable && dim.raw_score !== null
                        ? `${Math.round(dim.raw_score)}/100`
                        : "N/A"}
                    </span>
                  </div>
                  <p className="mt-1 text-muted">{dim.explanation}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Funding & Hiring signals */}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-[var(--radius-control)] border border-border p-3.5">
            <h3 className="text-[13px] font-semibold text-foreground">
              Funding evidence ({funding.length})
            </h3>
            {funding.length === 0 ? (
              <p className="mt-1 text-[13px] text-muted">
                No funding events recorded.
              </p>
            ) : (
              <ul className="mt-1 grid gap-2">
                {funding.map((f) => (
                  <li key={f.id} className="text-[13px]">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <p className="text-foreground">
                        {f.normalized_summary ??
                          f.original_claim ??
                          `${formatStage(f.round_type)} round`}
                      </p>
                      {f.funding_state && (
                        <Badge
                          variant={
                            f.funding_state === "confirmed"
                              ? "success"
                              : f.funding_state === "reported"
                                ? "primary"
                                : "warning"
                          }
                        >
                          {f.funding_state.replace(/_/g, " ")}
                        </Badge>
                      )}
                    </div>
                    {(f.announced_date || f.publication_date) && (
                      <p className="mt-0.5 text-[12px] text-muted">
                        {f.announced_date
                          ? `Announced: ${f.announced_date.slice(0, 10)}`
                          : `Published: ${f.publication_date?.slice(0, 10)}`}
                        {` · ${f.verification_status}`}
                      </p>
                    )}
                    {f.investors.length > 0 && (
                      <p className="mt-0.5 text-[12px] text-muted">
                        Investors: {f.investors.join(", ")}
                      </p>
                    )}
                    {f.evidence[0] && (
                      <p className="mt-0.5 text-[12px] text-muted">
                        Source:{" "}
                        <a
                          href={f.evidence[0].source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="underline hover:text-foreground"
                        >
                          {f.evidence[0].source_title}
                        </a>
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-[var(--radius-control)] border border-border p-3.5">
            <h3 className="text-[13px] font-semibold text-foreground">
              Hiring signals & openings
            </h3>
            {hiringSignals.job_opportunities.length === 0 &&
            hiringSignals.signals.length === 0 ? (
              <p className="mt-1 text-[13px] text-muted">
                No active job postings or hiring signals verified. Funding alone
                is never treated as proof of hiring.
              </p>
            ) : (
              <ul className="mt-1 grid gap-2">
                {hiringSignals.job_opportunities.map((job) => (
                  <li key={job.id} className="text-[13px]">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <p className="font-medium text-foreground">{job.title}</p>
                      <Badge variant={job.is_active ? "success" : "neutral"}>
                        {job.is_active ? "Active job" : "Expired / inactive"}
                      </Badge>
                    </div>
                    <p className="mt-0.5 text-[12px] text-muted">
                      <a
                        href={job.job_url}
                        target="_blank"
                        rel="noreferrer"
                        className="underline hover:text-foreground"
                      >
                        Job posting link
                      </a>
                      {job.location ? ` · ${job.location}` : ""}
                      {` · Last verified: ${job.last_verified_at.slice(0, 10)}`}
                    </p>
                  </li>
                ))}
                {hiringSignals.signals.map((sig) => (
                  <li key={sig.id} className="text-[13px]">
                    <p className="text-foreground">{sig.observed_fact}</p>
                    <p className="mt-0.5 text-[12px] text-muted">
                      {sig.classification_reason}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Founders */}
        <div className="rounded-[var(--radius-control)] border border-border p-3.5">
          <h3 className="text-[13px] font-semibold text-foreground">
            Founders ({founders.length})
          </h3>
          {founders.length === 0 ? (
            <p className="mt-1 text-[13px] text-muted">
              No founder records discovered for this company.
            </p>
          ) : (
            <div className="mt-2 grid gap-3 sm:grid-cols-2">
              {founders.map((f) => (
                <div
                  key={f.id}
                  className="rounded-[var(--radius-control)] border border-border/70 p-2.5 text-[13px]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-foreground">
                      {f.full_name}
                    </span>
                    <Badge variant={verificationBadgeVariant(f.verification_status)}>
                      {f.verification_status}
                    </Badge>
                  </div>
                  {f.role_title && (
                    <p className="text-[12px] text-muted">{f.role_title}</p>
                  )}
                  <p className="mt-1 text-[12px] text-muted">
                    Founder email:{" "}
                    {f.public_email ? (
                      <span className="font-mono text-foreground">{f.public_email}</span>
                    ) : (
                      "Founder email not found"
                    )}{" "}
                    ·{" "}
                    {(f.contact_verification_status ?? "not_found").replace(/_/g, " ")}
                  </p>
                  {f.public_profile_url && (
                    <p className="mt-0.5 text-[12px] text-muted">
                      <a
                        href={f.public_profile_url}
                        target="_blank"
                        rel="noreferrer"
                        className="underline hover:text-foreground"
                      >
                        Official source profile
                      </a>
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Supporting evidence */}
        <div className="rounded-[var(--radius-control)] border border-border p-3.5">
          <h3 className="text-[13px] font-semibold text-foreground">
            Supporting evidence ({evidence.length})
          </h3>
          {evidence.length === 0 ? (
            <p className="mt-1 text-[12px] text-muted">
              No supporting evidence recorded yet for this company.
            </p>
          ) : (
            <ul className="mt-2 grid gap-2 text-[12px]">
              {evidence.map((ev) => (
                <li
                  key={ev.retrieval_record_id}
                  className="border-b border-border/60 pb-2 last:border-none last:pb-0"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-foreground">
                      [{ev.entity_type}] {ev.document_title}
                    </span>
                    <Badge variant={verificationBadgeVariant(ev.verification_status)}>
                      {ev.verification_status}
                    </Badge>
                  </div>
                  <p className="mt-0.5 text-muted">{ev.content}</p>
                  {ev.source_url && (
                    <p className="mt-0.5 text-muted">
                      Source:{" "}
                      <a
                        href={ev.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="underline hover:text-foreground"
                      >
                        {ev.source_title ?? ev.source_url}
                      </a>
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </CardContent>
    </Card>
  );
}

export function ResultsView({
  input,
  resumeFilename,
  pipelineResult,
  onResetSearch,
  onOpenOutreach,
}: ResultsViewProps) {
  const [oppFilter, setOppFilter] = useState<
    "all" | "active" | "hidden" | "insufficient_evidence"
  >("all");
  const { candidateProfile, matches } = pipelineResult;
  const isDemo =
    candidateProfile.data_origin === "demo" ||
    matches.some((m) => m.company.data_origin === "demo");
  const resolvedFilename = resumeFilename ?? input.resume?.name ?? "Saved resume";
  const inputSummary = `Resume PDF (${resolvedFilename})`;
  const basic = candidateProfile.profile?.basic_info;
  const skills = candidateProfile.profile?.skills ?? [];
  const filteredMatches =
    oppFilter === "all"
      ? matches
      : matches.filter((m) => m.summary.opportunity_type === oppFilter);

  return (
    <div className="grid gap-6">
      <div className="flex flex-col gap-3 rounded-[var(--radius-card)] border border-border bg-surface p-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={isDemo ? "warning" : "success"}>
              {isDemo ? "Sample data" : "Live research"}
            </Badge>
            <span className="text-[13px] font-medium text-foreground">
              Matched startups ({matches.length})
            </span>
          </div>
          <p className="mt-1 text-[12px] text-muted">
            Based on {inputSummary}
            {isDemo ? " · Using sample startup data for testing." : ""}
          </p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={onResetSearch}
          className="shrink-0"
        >
          New search
        </Button>
      </div>

      {/* Candidate Profile */}
      <Card variant="standard">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle className="text-[18px]">Your profile</CardTitle>
            <Badge variant={candidateProfile.data_origin === "demo" ? "warning" : "success"}>
              {candidateProfile.data_origin === "demo" ? "Sample profile" : "Ready"}
            </Badge>
          </div>
          <CardDescription>
            {basic?.full_name ?? "Candidate"}
            {basic?.headline ? ` — ${basic.headline}` : ""}
            {candidateProfile.page_count
              ? ` · ${candidateProfile.page_count} page(s)`
              : ""}
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-3">
          {skills.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {skills.map((skill) => (
                <Badge key={skill.name} variant="neutral">
                  {skill.name}
                </Badge>
              ))}
            </div>
          )}
          {candidateProfile.warnings.length > 0 && (
            <p className="text-[12px] text-warning">
              Warnings: {candidateProfile.warnings.join(" · ")}
            </p>
          )}
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {(
            [
              ["all", `All (${matches.length})`],
              [
                "active",
                `Active (${matches.filter((m) => m.summary.opportunity_type === "active").length})`,
              ],
              [
                "hidden",
                `Hidden (${matches.filter((m) => m.summary.opportunity_type === "hidden").length})`,
              ],
              [
                "insufficient_evidence",
                `Insufficient evidence (${matches.filter((m) => m.summary.opportunity_type === "insufficient_evidence").length})`,
              ],
            ] as const
          ).map(([key, label]) => (
            <Button
              key={key}
              variant={oppFilter === key ? "primary" : "secondary"}
              size="sm"
              onClick={() => setOppFilter(key)}
            >
              {label}
            </Button>
          ))}
        </div>
        {onOpenOutreach && (
          <Button variant="primary" size="sm" onClick={onOpenOutreach}>
            Open Outreach Workspace
          </Button>
        )}
      </div>

      <div className="grid gap-6">
        {filteredMatches.map((match) => (
          <BackendMatchCard key={match.summary.match_id} match={match} />
        ))}
      </div>
    </div>
  );
}
