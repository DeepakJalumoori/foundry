"use client";

import { useEffect, useState, type FormEvent } from "react";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  Input,
} from "@/components/ui";
import { ResumeUploadCard } from "@/components/app/profile/resume-upload-card";
import {
  isValidHttpUrl,
  type ResumeFileMeta,
} from "@/components/app/profile/profile-types";
import { getSourcesStatus, type SourceRegistryItem } from "@/lib/api";

export interface CandidateRunInput {
  linkedinUrl: string;
  resume: ResumeFileMeta | null;
  dataMode: "real" | "demo";
  fundingWindowDays: 7 | 30 | 90 | 180;
}

interface CandidateInputCardProps {
  initialInput: CandidateRunInput;
  onRunAgent: (input: CandidateRunInput) => void;
}

export function CandidateInputCard({
  initialInput,
  onRunAgent,
}: CandidateInputCardProps) {
  const [linkedinUrl, setLinkedinUrl] = useState(initialInput.linkedinUrl);
  const [resume, setResume] = useState<ResumeFileMeta | null>(
    initialInput.resume
  );
  const [dataMode, setDataMode] = useState<"real" | "demo">(
    initialInput.dataMode,
  );
  const [fundingWindowDays, setFundingWindowDays] = useState<7 | 30 | 90 | 180>(
    initialInput.fundingWindowDays,
  );
  const [sources, setSources] = useState<SourceRegistryItem[]>([]);
  const [urlError, setUrlError] = useState<string | undefined>(undefined);
  const [formError, setFormError] = useState<string | undefined>(undefined);

  useEffect(() => {
    const controller = new AbortController();
    getSourcesStatus(controller.signal)
      .then((res) => setSources(res.items))
      .catch(() => setSources([]));
    return () => controller.abort();
  }, []);

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setUrlError(undefined);
    setFormError(undefined);

    const trimmedUrl = linkedinUrl.trim();

    if (!trimmedUrl && !resume) {
      setFormError(
        "Provide either a LinkedIn profile URL or a PDF resume to run the agent."
      );
      return;
    }

    if (trimmedUrl && !isValidHttpUrl(trimmedUrl)) {
      setUrlError(
        "Enter a valid URL starting with https:// or http:// (for example, https://linkedin.com/in/your-name)."
      );
      return;
    }

    onRunAgent({ linkedinUrl: trimmedUrl, resume, dataMode, fundingWindowDays });
  };

  return (
    <div className="mx-auto w-full max-w-2xl">
      <form onSubmit={handleSubmit} noValidate className="grid gap-5">
        <Card variant="standard">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-[20px]">Candidate input</CardTitle>
              <Badge variant="primary">Backend pipeline</Badge>
            </div>
            <CardDescription>
              Attach a PDF resume (recommended) or provide a LinkedIn profile
              URL. Only one input method is required per run.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4">
            <Input
              id="candidate-linkedin-url"
              name="linkedin_url"
              type="url"
              label="LinkedIn profile URL"
              placeholder="https://linkedin.com/in/your-profile"
              value={linkedinUrl}
              onChange={(event) => {
                setLinkedinUrl(event.target.value);
                if (urlError) setUrlError(undefined);
                if (formError) setFormError(undefined);
              }}
              error={urlError}
              hint="No unauthorized LinkedIn scraping is performed. Automated extraction currently requires a PDF resume."
            />
          </CardContent>
        </Card>

        <ResumeUploadCard
          resume={resume}
          onChange={(nextResume) => {
            setResume(nextResume);
            if (formError) setFormError(undefined);
          }}
        />

        <Card variant="standard">
          <CardHeader>
            <CardTitle className="text-[16px]">Discovery settings</CardTitle>
            <CardDescription>
              Choose real-world public sources or isolated demo providers for
              startup discovery and company research. Profile extraction,
              matching assessment, and outreach drafting use the backend&apos;s
              configured AI provider.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <label htmlFor="discovery-data-mode" className="grid gap-1.5 text-[13px]">
              <span className="font-medium text-foreground">
                Startup discovery data mode
              </span>
              <select
                id="discovery-data-mode"
                name="data_mode"
                className="h-9 rounded-[var(--radius-control)] border border-border bg-surface px-2.5 text-[13px] text-foreground"
                value={dataMode}
                onChange={(e) => setDataMode(e.target.value as "real" | "demo")}
              >
                <option value="real">Real-world sources (live public APIs &amp; RSS)</option>
                <option value="demo">Demo providers (deterministic test dataset)</option>
              </select>
            </label>

            <label htmlFor="discovery-funding-window" className="grid gap-1.5 text-[13px]">
              <span className="font-medium text-foreground">Funding window</span>
              <select
                id="discovery-funding-window"
                name="funding_window_days"
                className="h-9 rounded-[var(--radius-control)] border border-border bg-surface px-2.5 text-[13px] text-foreground"
                value={fundingWindowDays}
                onChange={(e) =>
                  setFundingWindowDays(Number(e.target.value) as 7 | 30 | 90 | 180)
                }
              >
                <option value={7}>Last 7 days</option>
                <option value={30}>Last 30 days (default)</option>
                <option value={90}>Last 90 days</option>
                <option value={180}>Last 180 days</option>
              </select>
            </label>
          </CardContent>
          {sources.length > 0 && (
            <CardContent className="border-t border-border pt-3">
              <p className="text-[12px] font-medium text-foreground">
                Registered sources ({sources.filter((s) => s.is_enabled).length} enabled /{" "}
                {sources.filter((s) => !s.is_enabled).length} blocked or unconfigured)
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {sources.map((s) => (
                  <Badge
                    key={s.source_id}
                    variant={
                      s.health_status === "healthy"
                        ? "success"
                        : s.health_status === "blocked"
                          ? "danger"
                          : "neutral"
                    }
                  >
                    {s.source_name}: {s.health_status}
                  </Badge>
                ))}
              </div>
            </CardContent>
          )}
        </Card>

        {formError && (
          <p role="alert" className="text-[13px] font-medium text-danger">
            {formError}
          </p>
        )}

        <Card variant="bordered">
          <CardFooter className="flex-col items-stretch justify-between gap-3 sm:flex-row sm:items-center">
            <p className="text-[12px] text-muted">
              Submits your input to the Foundry backend for profile extraction,
              startup discovery, matching, and evidence-grounded outreach.
            </p>
            <Button type="submit" variant="primary" size="md">
              Run job search agent
            </Button>
          </CardFooter>
        </Card>
      </form>
    </div>
  );
}
