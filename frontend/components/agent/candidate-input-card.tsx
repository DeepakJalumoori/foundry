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
} from "@/components/ui";
import { ResumeUploadCard } from "@/components/app/profile/resume-upload-card";
import type { ResumeFileMeta } from "@/components/app/profile/profile-types";
import { getSourcesStatus, type SourceRegistryItem } from "@/lib/api";

export interface CandidateRunInput {
  resume: ResumeFileMeta | null;
  dataMode: "real" | "demo";
  fundingWindowDays: 7 | 30 | 90 | 180;
}

interface CandidateInputCardProps {
  initialInput: CandidateRunInput;
  submitLabel?: string;
  onRunAgent: (input: CandidateRunInput) => void;
  showDiscoverySettings?: boolean;
}

export function CandidateInputCard({
  initialInput,
  submitLabel = "Extract profile from resume",
  onRunAgent,
  showDiscoverySettings = true,
}: CandidateInputCardProps) {
  const [resume, setResume] = useState<ResumeFileMeta | null>(
    initialInput.resume,
  );
  const [dataMode, setDataMode] = useState<"real" | "demo">(
    initialInput.dataMode,
  );
  const [fundingWindowDays, setFundingWindowDays] = useState<7 | 30 | 90 | 180>(
    initialInput.fundingWindowDays,
  );
  const [sources, setSources] = useState<SourceRegistryItem[]>([]);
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
    setFormError(undefined);

    if (!resume?.file) {
      setFormError("Upload a PDF resume to extract your candidate profile.");
      return;
    }

    onRunAgent({ resume, dataMode, fundingWindowDays });
  };

  return (
    <div className="mx-auto w-full max-w-2xl">
      <form onSubmit={handleSubmit} noValidate className="grid gap-5">
        <ResumeUploadCard
          resume={resume}
          onChange={(nextResume) => {
            setResume(nextResume);
            if (formError) setFormError(undefined);
          }}
        />

        {showDiscoverySettings && (
          <Card variant="standard">
            <CardHeader>
              <CardTitle className="text-[16px]">Discovery settings</CardTitle>
              <CardDescription>
                Search live public startup sources or use sample data for testing.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <label htmlFor="discovery-data-mode" className="grid gap-1.5 text-[13px]">
                <span className="font-medium text-foreground">
                  Information source
                </span>
                <select
                  id="discovery-data-mode"
                  name="data_mode"
                  className="h-9 rounded-[var(--radius-control)] border border-border bg-surface px-2.5 text-[13px] text-foreground"
                  value={dataMode}
                  onChange={(e) => setDataMode(e.target.value as "real" | "demo")}
                >
                  <option value="real">Live public sources</option>
                  <option value="demo">Sample dataset (for testing)</option>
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
                  Information sources ({sources.filter((s) => s.is_enabled).length} active ·{" "}
                  {sources.filter((s) => !s.is_enabled).length} unavailable)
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
        )}

        {formError && (
          <p role="alert" className="text-[13px] font-medium text-danger">
            {formError}
          </p>
        )}

        <Card variant="bordered">
          <CardFooter className="flex-col items-stretch justify-between gap-3 sm:flex-row sm:items-center">
            <p className="text-[12px] text-muted">
              Uploads your PDF resume and extracts your structured profile for
              review before running startup discovery.
            </p>
            <Button type="submit" variant="primary" size="md">
              {submitLabel}
            </Button>
          </CardFooter>
        </Card>
      </form>
    </div>
  );
}
