"use client";

import { useEffect, useState } from "react";
import { PageContainer } from "@/components/shared/page-container";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
} from "@/components/ui";
import {
  CandidateInputCard,
  type CandidateRunInput,
} from "@/components/agent/candidate-input-card";
import { ProcessingState } from "@/components/agent/processing-state";
import { ProfileEditorCard } from "@/components/agent/profile-editor-card";
import { ResultsView } from "@/components/agent/results-view";
import { OutreachWorkspacePanel } from "@/components/agent/outreach-panel";
import {
  getWorkspaceSnapshot,
  type CandidateProfileResponse,
  type WorkspaceSnapshotResponse,
} from "@/lib/api";
import { hydrateMatchingRun, type PipelineResult } from "@/lib/pipeline";

type WorkspaceTab = "overview" | "profile" | "discover" | "outreach";
type ProfileSubMode = "view" | "upload" | "extracting";
type DiscoverSubMode = "configure" | "running" | "results";

const INITIAL_INPUT: CandidateRunInput = {
  resume: null,
  dataMode: "real",
  fundingWindowDays: 30,
};

export function FoundryAgentFlow() {
  const [activeTab, setActiveTab] = useState<WorkspaceTab>("overview");
  const [workspaceLoading, setWorkspaceLoading] = useState(true);
  const [workspace, setWorkspace] = useState<WorkspaceSnapshotResponse | null>(
    null,
  );
  const [runInput, setRunInput] = useState<CandidateRunInput>(INITIAL_INPUT);
  const [candidateId, setCandidateId] = useState<string | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [resumeFilename, setResumeFilename] = useState<string | null>(null);
  const [candidateProfile, setCandidateProfile] =
    useState<CandidateProfileResponse | null>(null);
  const [pipelineResult, setPipelineResult] = useState<PipelineResult | null>(
    null,
  );

  const [profileSubMode, setProfileSubMode] = useState<ProfileSubMode>("upload");
  const [discoverSubMode, setDiscoverSubMode] =
    useState<DiscoverSubMode>("configure");

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    getWorkspaceSnapshot(controller.signal)
      .then(async (snap) => {
        if (!active) return;
        setWorkspace(snap);
        setRunInput((prev) => ({
          ...prev,
          dataMode: snap.configured_data_mode === "demo" ? "demo" : "real",
        }));

        if (snap.candidate) {
          setCandidateId(snap.candidate.id);
          setResumeFilename(snap.candidate.resume_filename ?? null);
        }
        if (snap.latest_run) {
          setRunId(snap.latest_run.run_id);
        }
        if (snap.profile) {
          setCandidateProfile(snap.profile);
          setProfileSubMode("view");
        } else {
          setProfileSubMode("upload");
        }

        if (
          snap.candidate &&
          snap.profile &&
          snap.latest_discovery_run &&
          snap.latest_matching_run &&
          snap.latest_matches.length > 0
        ) {
          try {
            const hydrated = await hydrateMatchingRun(
              {
                runId: snap.latest_run?.run_id ?? snap.candidate.id,
                candidateId: snap.candidate.id,
                discoveryRunId: snap.latest_discovery_run.run_id,
                matchingRunId: snap.latest_matching_run.run_id,
                candidateProfile: snap.profile,
                discoveryWarnings: snap.latest_discovery_run.warnings,
                matchingWarnings: snap.latest_matching_run.warnings,
              },
              controller.signal,
            );
            if (active) {
              setPipelineResult(hydrated);
              setDiscoverSubMode("results");
            }
          } catch {
            // Keep discoverSubMode at configure if hydration is aborted/unavailable
          }
        }
      })
      .catch(() => {
        // Backend offline; allow user to interact gracefully
      })
      .finally(() => {
        if (active) setWorkspaceLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  const navTabs: ReadonlyArray<{ id: WorkspaceTab; label: string }> = [
    { id: "overview", label: "Overview" },
    { id: "profile", label: "My Profile" },
    { id: "discover", label: "Discover Startups" },
    { id: "outreach", label: "Outreach" },
  ];

  return (
    <div className="flex min-h-full flex-1 flex-col">
      <header className="border-b border-border bg-surface">
        <PageContainer className="flex flex-wrap items-center justify-between gap-3 py-3">
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="flex h-7 w-7 items-center justify-center rounded-[var(--radius-control)] bg-primary text-[13px] font-semibold text-white"
            >
              F
            </span>
            <span className="text-[15px] font-semibold tracking-tight text-foreground">
              Foundry
            </span>
          </div>

          <nav aria-label="Primary workspace navigation" className="flex flex-wrap gap-1.5">
            {navTabs.map((tab) => (
              <Button
                key={tab.id}
                variant={activeTab === tab.id ? "primary" : "tertiary"}
                size="sm"
                onClick={() => setActiveTab(tab.id)}
              >
                {tab.label}
              </Button>
            ))}
          </nav>
        </PageContainer>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 py-8 sm:py-10 focus:outline-none"
      >
        <PageContainer>
          {workspaceLoading ? (
            <Card variant="standard">
              <CardHeader>
                <CardTitle>Loading your Foundry workspace...</CardTitle>
                <CardDescription>
                  Restoring your saved resume profile, discoveries, and outreach drafts.
                </CardDescription>
              </CardHeader>
            </Card>
          ) : (
            <>
              {activeTab === "overview" && (
                <div className="grid gap-6">
                  <Card variant="standard">
                    <CardHeader>
                      <CardTitle className="text-[20px]">
                        Personal Startup Discovery Workspace
                      </CardTitle>
                      <CardDescription>
                        Your resume, reviewed profile, discovered startups, evidence, and
                        founder outreach drafts persist across sessions. Nothing runs
                        automatically on page load.
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="grid gap-4 sm:grid-cols-3">
                      <div className="rounded-[var(--radius-control)] border border-border p-4">
                        <p className="text-[12px] text-muted">Candidate profile</p>
                        <p className="mt-1 text-[15px] font-semibold text-foreground">
                          {candidateProfile?.profile?.basic_info.full_name ??
                            (resumeFilename ? "Pending extraction" : "No resume uploaded")}
                        </p>
                        <p className="mt-1 text-[12px] text-muted">
                          {resumeFilename
                            ? `Resume: ${resumeFilename}`
                            : "Upload a PDF resume to get started."}
                        </p>
                        <Button
                          variant="secondary"
                          size="sm"
                          className="mt-3"
                          onClick={() => setActiveTab("profile")}
                        >
                          {candidateProfile ? "Review profile" : "Upload resume"}
                        </Button>
                      </div>

                      <div className="rounded-[var(--radius-control)] border border-border p-4">
                        <p className="text-[12px] text-muted">Startup discovery</p>
                        <p className="mt-1 text-[15px] font-semibold text-foreground">
                          {pipelineResult
                            ? `${pipelineResult.matches.length} matched companies`
                            : workspace?.latest_discovery_run
                              ? `${workspace.latest_discovery_run.discovered_count} discovered`
                              : "No discovery runs yet"}
                        </p>
                        <p className="mt-1 text-[12px] text-muted">
                          {pipelineResult
                            ? `${pipelineResult.matches.filter((m) => m.summary.opportunity_type === "active").length} active · ${pipelineResult.matches.filter((m) => m.summary.opportunity_type === "hidden").length} hidden`
                            : "Run discovery when your profile is ready."}
                        </p>
                        <Button
                          variant="secondary"
                          size="sm"
                          className="mt-3"
                          onClick={() => setActiveTab("discover")}
                        >
                          {pipelineResult ? "View companies" : "Discover startups"}
                        </Button>
                      </div>

                      <div className="rounded-[var(--radius-control)] border border-border p-4">
                        <p className="text-[12px] text-muted">Founder outreach</p>
                        <p className="mt-1 text-[15px] font-semibold text-foreground">
                          {workspace?.outreach_drafts.length ?? 0} saved draft(s)
                        </p>
                        <p className="mt-1 text-[12px] text-muted">
                          Human review &amp; approval required; no auto-sending.
                        </p>
                        <Button
                          variant="secondary"
                          size="sm"
                          className="mt-3"
                          onClick={() => setActiveTab("outreach")}
                        >
                          Open outreach
                        </Button>
                      </div>
                    </CardContent>
                  </Card>

                  {!candidateProfile && (
                    <EmptyState
                      title="Start by uploading your PDF resume"
                      description="Upload your resume once, review and edit the extracted profile, and then run startup discovery."
                    />
                  )}
                </div>
              )}

              {activeTab === "profile" && (
                <div className="grid gap-5">
                  {profileSubMode === "upload" && (
                    <CandidateInputCard
                      initialInput={runInput}
                      showDiscoverySettings={false}
                      submitLabel={
                        candidateId ? "Upload & extract new resume" : "Extract profile from resume"
                      }
                      onRunAgent={(input) => {
                        setRunInput(input);
                        setProfileSubMode("extracting");
                      }}
                    />
                  )}

                  {profileSubMode === "extracting" && (
                    <ProcessingState
                      mode="extract"
                      input={runInput}
                      existingCandidateId={candidateId}
                      existingRunId={null}
                      onExtractComplete={(res) => {
                        setRunId(res.runId);
                        setCandidateId(res.candidateId);
                        setCandidateProfile(res.candidateProfile);
                        setResumeFilename(
                          runInput.resume?.name ?? resumeFilename,
                        );
                        setProfileSubMode("view");
                      }}
                      onCancel={() =>
                        setProfileSubMode(candidateProfile ? "view" : "upload")
                      }
                    />
                  )}

                  {profileSubMode === "view" && candidateId && candidateProfile && (
                    <ProfileEditorCard
                      key={candidateProfile.profile_id}
                      candidateId={candidateId}
                      resumeFilename={resumeFilename}
                      profileResponse={candidateProfile}
                      onProfileSaved={(updated) => setCandidateProfile(updated)}
                      onReplaceResume={() => setProfileSubMode("upload")}
                      onProceedToDiscovery={() => {
                        setDiscoverSubMode(
                          pipelineResult ? "results" : "configure",
                        );
                        setActiveTab("discover");
                      }}
                    />
                  )}
                </div>
              )}

              {activeTab === "discover" && (
                <div className="grid gap-5">
                  {!candidateId || !candidateProfile ? (
                    <Card variant="standard">
                      <CardHeader>
                        <CardTitle>Candidate profile required</CardTitle>
                        <CardDescription>
                          Upload and extract your PDF resume in My Profile before
                          starting startup discovery.
                        </CardDescription>
                      </CardHeader>
                      <CardContent>
                        <Button
                          variant="primary"
                          onClick={() => setActiveTab("profile")}
                        >
                          Go to My Profile
                        </Button>
                      </CardContent>
                    </Card>
                  ) : discoverSubMode === "configure" ? (
                    <Card variant="standard" className="mx-auto w-full max-w-2xl">
                      <CardHeader>
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <CardTitle className="text-[20px]">
                            Discover Startups
                          </CardTitle>
                          <Badge variant="neutral">
                            Using profile:{" "}
                            {candidateProfile.profile?.basic_info.full_name ??
                              "Saved profile"}
                          </Badge>
                        </div>
                        <CardDescription>
                          Search live public startup sources or use sample data
                          for testing.
                        </CardDescription>
                      </CardHeader>
                      <CardContent className="grid gap-4 sm:grid-cols-2">
                        <label
                          htmlFor="discover-data-mode"
                          className="grid gap-1.5 text-[13px]"
                        >
                          <span className="font-medium text-foreground">
                            Information source
                          </span>
                          <select
                            id="discover-data-mode"
                            className="h-9 rounded-[var(--radius-control)] border border-border bg-surface px-2.5 text-[13px] text-foreground"
                            value={runInput.dataMode}
                            onChange={(e) =>
                              setRunInput((prev) => ({
                                ...prev,
                                dataMode: e.target.value as "real" | "demo",
                              }))
                            }
                          >
                            <option value="real">Live public sources</option>
                            <option value="demo">
                              Sample dataset (for testing)
                            </option>
                          </select>
                        </label>

                        <label
                          htmlFor="discover-funding-window"
                          className="grid gap-1.5 text-[13px]"
                        >
                          <span className="font-medium text-foreground">
                            Funding window
                          </span>
                          <select
                            id="discover-funding-window"
                            className="h-9 rounded-[var(--radius-control)] border border-border bg-surface px-2.5 text-[13px] text-foreground"
                            value={runInput.fundingWindowDays}
                            onChange={(e) =>
                              setRunInput((prev) => ({
                                ...prev,
                                fundingWindowDays: Number(e.target.value) as
                                  | 7
                                  | 30
                                  | 90
                                  | 180,
                              }))
                            }
                          >
                            <option value={7}>Last 7 days</option>
                            <option value={30}>Last 30 days (default)</option>
                            <option value={90}>Last 90 days</option>
                            <option value={180}>Last 180 days</option>
                          </select>
                        </label>
                      </CardContent>
                      <CardContent className="flex flex-wrap justify-between gap-2 border-t border-border pt-4">
                        {pipelineResult && (
                          <Button
                            variant="tertiary"
                            size="sm"
                            onClick={() => setDiscoverSubMode("results")}
                          >
                            Back to saved results
                          </Button>
                        )}
                        <Button
                          variant="primary"
                          onClick={() => setDiscoverSubMode("running")}
                        >
                          Start discovery &amp; matching
                        </Button>
                      </CardContent>
                    </Card>
                  ) : discoverSubMode === "running" ? (
                    <ProcessingState
                      mode="discover"
                      input={runInput}
                      existingCandidateId={candidateId}
                      existingRunId={runId}
                      candidateProfile={candidateProfile}
                      onDiscoverComplete={(result) => {
                        setPipelineResult(result);
                        setDiscoverSubMode("results");
                      }}
                      onCancel={() =>
                        setDiscoverSubMode(
                          pipelineResult ? "results" : "configure",
                        )
                      }
                    />
                  ) : (
                    pipelineResult && (
                      <ResultsView
                        input={runInput}
                        resumeFilename={resumeFilename}
                        pipelineResult={pipelineResult}
                        onResetSearch={() => setDiscoverSubMode("configure")}
                        onOpenOutreach={() => setActiveTab("outreach")}
                      />
                    )
                  )}
                </div>
              )}

              {activeTab === "outreach" && (
                <OutreachWorkspacePanel
                  key={`${candidateId ?? "none"}-${pipelineResult?.matchingRunId ?? "none"}`}
                  initialCandidateId={candidateId ?? ""}
                  initialMatchingRunId={pipelineResult?.matchingRunId ?? ""}
                />
              )}
            </>
          )}
        </PageContainer>
      </main>
    </div>
  );
}
