"use client";

import { useEffect, useRef, useState } from "react";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  ErrorState,
  StatusIndicator,
} from "@/components/ui";
import type { CandidateRunInput } from "@/components/agent/candidate-input-card";
import { ApiRequestError, humanizeApiError } from "@/lib/api";
import {
  extractResumeProfilePipeline,
  runDiscoveryAndMatchingPipeline,
  type PipelineResult,
  type PipelineStageKey,
} from "@/lib/pipeline";
import type { CandidateProfileResponse } from "@/lib/api";

const EXTRACTION_STAGES: ReadonlyArray<{
  key: PipelineStageKey;
  label: string;
}> = [
  { key: "upload", label: "Reading your resume" },
  { key: "extraction", label: "Building your professional profile" },
];

const DISCOVERY_STAGES: ReadonlyArray<{
  key: PipelineStageKey;
  label: string;
}> = [
  { key: "discovery", label: "Finding relevant startups" },
  { key: "research", label: "Researching companies, hiring & founders" },
  { key: "matching", label: "Evaluating startup fit & gathering evidence" },
];

interface ProcessingStateProps {
  mode: "extract" | "discover";
  input: CandidateRunInput;
  existingCandidateId?: string | null;
  existingRunId?: string | null;
  candidateProfile?: CandidateProfileResponse | null;
  onExtractComplete?: (res: {
    runId: string;
    candidateId: string;
    candidateProfile: CandidateProfileResponse;
  }) => void;
  onDiscoverComplete?: (result: PipelineResult) => void;
  onCancel: () => void;
}

export function ProcessingState({
  mode,
  input,
  existingCandidateId,
  existingRunId,
  candidateProfile,
  onExtractComplete,
  onDiscoverComplete,
  onCancel,
}: ProcessingStateProps) {
  const stages = mode === "extract" ? EXTRACTION_STAGES : DISCOVERY_STAGES;
  const [activeIndex, setActiveIndex] = useState(0);
  const activeIndexRef = useRef(0);
  const [failedIndex, setFailedIndex] = useState<number | null>(null);
  const [errorInfo, setErrorInfo] = useState<{
    code: string;
    message: string;
    rawDetail: string;
  } | null>(null);
  const [retryCount, setRetryCount] = useState(0);
  const createdRunRef = useRef<{ runId: string; candidateId: string } | null>(
    existingRunId && existingCandidateId
      ? { runId: existingRunId, candidateId: existingCandidateId }
      : null,
  );

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    const onStageChange = (stage: PipelineStageKey) => {
      if (cancelled) return;
      const idx = stages.findIndex((s) => s.key === stage);
      if (idx >= 0) {
        activeIndexRef.current = idx;
        setActiveIndex(idx);
      }
    };

    const run = async () => {
      if (mode === "extract") {
        const res = await extractResumeProfilePipeline(
          {
            resumeFile: input.resume?.file,
            candidateId:
              createdRunRef.current?.candidateId ??
              existingCandidateId ??
              undefined,
            existingRunId: createdRunRef.current?.runId ?? existingRunId ?? undefined,
          },
          {
            signal: controller.signal,
            onStageChange,
            onRunCreated: (newRunId, newCandidateId) => {
              createdRunRef.current = {
                runId: newRunId,
                candidateId: newCandidateId,
              };
            },
          },
        );
        if (!cancelled) onExtractComplete?.(res);
      } else {
        if (!existingCandidateId || !candidateProfile) {
          throw new ApiRequestError(
            422,
            "MISSING_PROFILE",
            "Save your candidate profile before running startup discovery.",
          );
        }
        const res = await runDiscoveryAndMatchingPipeline(
          {
            runId: existingRunId ?? existingCandidateId,
            candidateId: existingCandidateId,
            candidateProfile,
            fundingWindowDays: input.fundingWindowDays,
            dataMode: input.dataMode,
          },
          { signal: controller.signal, onStageChange },
        );
        if (!cancelled) onDiscoverComplete?.(res);
      }
    };

    run().catch((err: unknown) => {
      if (cancelled) return;
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      setFailedIndex(activeIndexRef.current);
      if (err instanceof ApiRequestError) {
        setErrorInfo({
          code: err.code,
          message: humanizeApiError(err.code, err.message),
          rawDetail: err.message,
        });
      } else if (err instanceof Error) {
        setErrorInfo({
          code: "PIPELINE_ERROR",
          message: err.message,
          rawDetail: err.message,
        });
      } else {
        setErrorInfo({
          code: "PIPELINE_ERROR",
          message: "Unexpected error while running Foundry.",
          rawDetail: "Unknown error",
        });
      }
    });

    return () => {
      cancelled = true;
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, retryCount]);

  const isFailed = errorInfo !== null;
  const inputSummary = input.resume
    ? `Resume PDF: ${input.resume.name}`
    : "Saved candidate profile";

  return (
    <div className="mx-auto w-full max-w-xl">
      <Card variant="standard">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Badge variant={isFailed ? "danger" : "primary"}>
              {isFailed
                ? "Step failed"
                : mode === "extract"
                  ? "Profile extraction"
                  : "Startup discovery & matching"}
            </Badge>
            <StatusIndicator
              label={isFailed ? "Stopped on error" : "Running"}
              tone={isFailed ? "danger" : "info"}
              live={!isFailed}
            />
          </div>
          <CardTitle className="mt-2 text-[20px]">
            {isFailed
              ? mode === "extract"
                ? "Resume extraction stopped"
                : "Startup discovery stopped"
              : mode === "extract"
                ? "Extracting your candidate profile"
                : "Discovering & matching startups"}
          </CardTitle>
          <CardDescription>{inputSummary}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          <ol className="grid gap-3">
            {stages.map((stage, index) => {
              const isStageFailed = failedIndex === index;
              const isDone = !isStageFailed && index < activeIndex;
              const isCurrent = !isStageFailed && !isFailed && index === activeIndex;
              return (
                <li
                  key={stage.key}
                  className="flex items-center justify-between gap-3 rounded-[var(--radius-control)] border border-border bg-surface-muted/40 px-3.5 py-2.5"
                >
                  <span className="text-[14px] font-medium text-foreground">
                    {index + 1}. {stage.label}
                  </span>
                  <Badge
                    variant={
                      isStageFailed
                        ? "danger"
                        : isDone
                          ? "success"
                          : isCurrent
                            ? "primary"
                            : "neutral"
                    }
                  >
                    {isStageFailed
                      ? "Failed"
                      : isDone
                        ? "Done"
                        : isCurrent
                          ? "In progress"
                          : "Pending"}
                  </Badge>
                </li>
              );
            })}
          </ol>

          {errorInfo && (
            <div className="grid gap-1">
              <ErrorState
                title="Unable to complete this step"
                description={errorInfo.message}
              />
              <details className="text-[11px] text-muted">
                <summary className="cursor-pointer hover:text-foreground">
                  Technical details
                </summary>
                <p className="mt-1 font-mono">Reference: {errorInfo.code}</p>
              </details>
            </div>
          )}
        </CardContent>
        <CardFooter className="justify-between gap-2">
          <Button variant="tertiary" size="sm" onClick={onCancel}>
            {mode === "extract" ? "Back to upload" : "Back to profile"}
          </Button>
          {isFailed && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setErrorInfo(null);
                setFailedIndex(null);
                setActiveIndex(0);
                activeIndexRef.current = 0;
                setRetryCount((c) => c + 1);
              }}
            >
              Try again
            </Button>
          )}
        </CardFooter>
      </Card>
    </div>
  );
}
