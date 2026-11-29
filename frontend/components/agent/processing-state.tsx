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
import { ApiRequestError } from "@/lib/api";
import {
  runFoundryPipeline,
  type PipelineResult,
  type PipelineStageKey,
} from "@/lib/pipeline";

const PROCESSING_STAGES: ReadonlyArray<{
  key: PipelineStageKey;
  label: string;
}> = [
  { key: "upload", label: "Uploading & creating candidate run" },
  { key: "extraction", label: "Extracting candidate profile" },
  { key: "discovery", label: "Discovering startups" },
  { key: "research", label: "Loading company research, funding & founders" },
  { key: "matching", label: "Running matching & evidence retrieval" },
];

interface ProcessingStateProps {
  input: CandidateRunInput;
  onComplete: (result: PipelineResult) => void;
  onCancel: () => void;
}

export function ProcessingState({
  input,
  onComplete,
  onCancel,
}: ProcessingStateProps) {
  const [activeIndex, setActiveIndex] = useState(0);
  const activeIndexRef = useRef(0);
  const [failedIndex, setFailedIndex] = useState<number | null>(null);
  const [errorInfo, setErrorInfo] = useState<{
    code: string;
    message: string;
  } | null>(null);
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;

    runFoundryPipeline(
      {
        linkedinUrl: input.linkedinUrl.trim() || undefined,
        resumeFile: input.resume?.file,
        fundingWindowDays: input.fundingWindowDays,
        dataMode: input.dataMode,
      },
      {
        signal: controller.signal,
        onStageChange: (stage) => {
          if (cancelled) return;
          const idx = PROCESSING_STAGES.findIndex((s) => s.key === stage);
          if (idx >= 0) {
            activeIndexRef.current = idx;
            setActiveIndex(idx);
          }
        },
      },
    )
      .then((result) => {
        if (!cancelled) {
          onComplete(result);
        }
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setFailedIndex(activeIndexRef.current);
        if (err instanceof ApiRequestError) {
          setErrorInfo({ code: err.code, message: err.message });
        } else if (err instanceof Error) {
          setErrorInfo({ code: "PIPELINE_ERROR", message: err.message });
        } else {
          setErrorInfo({
            code: "PIPELINE_ERROR",
            message: "Unexpected error while running the Foundry pipeline.",
          });
        }
      });

    return () => {
      cancelled = true;
      controller.abort();
    };
    // activeIndex is intentionally excluded so stage updates do not re-trigger the pipeline.
  }, [input, retryCount, onComplete]);

  const inputSummary = input.resume
    ? `Resume PDF: ${input.resume.name}`
    : `LinkedIn URL: ${input.linkedinUrl}`;

  const isFailed = errorInfo !== null;

  return (
    <div className="mx-auto w-full max-w-xl">
      <Card variant="standard">
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Badge variant={isFailed ? "danger" : "primary"}>
              {isFailed ? "Pipeline failed" : "Live backend pipeline"}
            </Badge>
            <StatusIndicator
              label={isFailed ? "Stopped on error" : "Processing"}
              tone={isFailed ? "danger" : "info"}
              live={!isFailed}
            />
          </div>
          <CardTitle className="mt-2 text-[20px]">
            Running job search agent
          </CardTitle>
          <CardDescription>{inputSummary}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          <ol className="grid gap-3">
            {PROCESSING_STAGES.map((stage, index) => {
              const isStageFailed = isFailed && index === (failedIndex ?? activeIndex);
              const isDone =
                !isStageFailed &&
                (isFailed ? index < (failedIndex ?? activeIndex) : index < activeIndex);
              const isCurrent = !isFailed && index === activeIndex;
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
            <ErrorState
              title={`Pipeline error (${errorInfo.code})`}
              description={errorInfo.message}
            />
          )}
        </CardContent>
        <CardFooter className="justify-between">
          <Button variant="tertiary" size="sm" onClick={onCancel}>
            Back to input
          </Button>
          {isFailed && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setFailedIndex(null);
                setErrorInfo(null);
                setActiveIndex(0);
                setRetryCount((c) => c + 1);
              }}
            >
              Retry
            </Button>
          )}
        </CardFooter>
      </Card>
    </div>
  );
}
