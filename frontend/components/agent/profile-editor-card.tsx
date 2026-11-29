"use client";

import { useState } from "react";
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
  Input,
  Textarea,
} from "@/components/ui";
import {
  ApiRequestError,
  humanizeApiError,
  updateCandidateProfile,
  type CandidateProfileResponse,
} from "@/lib/api";

type StructuredProfile = NonNullable<CandidateProfileResponse["profile"]>;

interface ProfileEditorCardProps {
  candidateId: string;
  resumeFilename: string | null;
  profileResponse: CandidateProfileResponse;
  onProfileSaved: (updated: CandidateProfileResponse) => void;
  onReplaceResume: () => void;
  onProceedToDiscovery: () => void;
}

export function ProfileEditorCard({
  candidateId,
  resumeFilename,
  profileResponse,
  onProfileSaved,
  onReplaceResume,
  onProceedToDiscovery,
}: ProfileEditorCardProps) {
  const initial = profileResponse.profile;
  const [fullName, setFullName] = useState(initial?.basic_info.full_name ?? "");
  const [headline, setHeadline] = useState(initial?.basic_info.headline ?? "");
  const [location, setLocation] = useState(initial?.basic_info.location ?? "");
  const [currentRole, setCurrentRole] = useState(
    initial?.basic_info.current_role ?? "",
  );
  const [summary, setSummary] = useState(
    initial?.additional_info.summary ?? "",
  );
  const [skills, setSkills] = useState(initial?.skills ?? []);
  const [newSkill, setNewSkill] = useState("");
  const [workExperience, setWorkExperience] = useState(
    initial?.work_experience ?? [],
  );
  const [projects, setProjects] = useState(initial?.projects ?? []);
  const [education, setEducation] = useState(initial?.education ?? []);

  const [saving, setSaving] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);

  if (!initial) {
    return (
      <Card variant="standard">
        <CardHeader>
          <CardTitle>Profile needs attention</CardTitle>
          <CardDescription>
            No structured profile data is available yet for{" "}
            {resumeFilename ?? "this resume"}.
          </CardDescription>
        </CardHeader>
        <CardFooter>
          <Button variant="secondary" onClick={onReplaceResume}>
            Upload a different PDF
          </Button>
        </CardFooter>
      </Card>
    );
  }

  const handleAddSkill = () => {
    const trimmed = newSkill.trim();
    if (!trimmed) return;
    if (skills.some((s) => s.name.toLowerCase() === trimmed.toLowerCase())) {
      setNewSkill("");
      return;
    }
    setSkills((prev) => [
      ...prev,
      {
        name: trimmed,
        category: "other_technical",
        proficiency: null,
        evidence_snippet: "Added during candidate profile review",
        page_number: 1,
        evidence_status: "explicitly_stated",
      },
    ]);
    setNewSkill("");
  };

  const handleSave = async () => {
    setSaving(true);
    setErrorMessage(null);
    setFeedbackMessage(null);

    const updatedProfile: StructuredProfile = {
      ...initial,
      basic_info: {
        ...initial.basic_info,
        full_name: fullName.trim() || null,
        headline: headline.trim() || null,
        location: location.trim() || null,
        current_role: currentRole.trim() || null,
      },
      additional_info: {
        ...initial.additional_info,
        summary: summary.trim() || null,
      },
      skills,
      work_experience: workExperience,
      projects,
      education,
    };

    try {
      const saved = await updateCandidateProfile(candidateId, updatedProfile);
      onProfileSaved(saved);
      setFeedbackMessage(
        "Profile saved. Discovery, matching, and outreach will use this reviewed profile.",
      );
    } catch (err) {
      if (err instanceof ApiRequestError) {
        setErrorMessage(humanizeApiError(err.code, err.message));
      } else {
        setErrorMessage("Failed to save profile changes.");
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="grid gap-5">
      <Card variant="standard">
        <CardHeader className="border-b border-border pb-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle className="text-[20px]">Review &amp; edit your profile</CardTitle>
              <CardDescription className="mt-1">
                Resume: {resumeFilename ?? "Uploaded resume"} ·{" "}
                {profileResponse.page_count ?? 1} page(s)
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge
                variant={
                  profileResponse.data_origin === "demo" ? "warning" : "success"
                }
              >
                {profileResponse.data_origin === "demo"
                  ? "Sample profile"
                  : "Profile ready"}
              </Badge>
              <Button variant="tertiary" size="sm" onClick={onReplaceResume}>
                Replace PDF
              </Button>
            </div>
          </div>
        </CardHeader>

        <CardContent className="grid gap-5 pt-5">
          {errorMessage && (
            <ErrorState title="Could not save profile" description={errorMessage} />
          )}
          {feedbackMessage && (
            <p className="rounded-[var(--radius-control)] border border-primary/20 bg-primary-soft px-3 py-2 text-[13px] text-foreground">
              {feedbackMessage}
            </p>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              id="profile-full-name"
              name="full_name"
              label="Full name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
            <Input
              id="profile-headline"
              name="headline"
              label="Professional headline"
              value={headline}
              onChange={(e) => setHeadline(e.target.value)}
            />
            <Input
              id="profile-current-role"
              name="current_role"
              label="Current / target role"
              value={currentRole}
              onChange={(e) => setCurrentRole(e.target.value)}
            />
            <Input
              id="profile-location"
              name="location"
              label="Location"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
            />
          </div>

          <Textarea
            id="profile-summary"
            name="summary"
            label="Summary"
            value={summary}
            onChange={(e) => setSummary(e.target.value)}
            rows={4}
          />

          {/* Skills */}
          <div className="grid gap-2">
            <p className="text-[13px] font-semibold text-foreground">
              Skills ({skills.length})
            </p>
            <div className="flex flex-wrap gap-1.5">
              {skills.map((skill, idx) => (
                <button
                  key={`${skill.name}-${idx}`}
                  type="button"
                  onClick={() =>
                    setSkills((prev) => prev.filter((_, i) => i !== idx))
                  }
                  className="inline-flex items-center gap-1 rounded-[var(--radius-control)] border border-border bg-surface-muted/60 px-2.5 py-1 text-[12px] text-foreground hover:border-danger/50 hover:text-danger"
                  title="Click to remove skill"
                >
                  <span>{skill.name}</span>
                  <span aria-hidden="true">×</span>
                </button>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              <div className="min-w-[200px] flex-1">
                <Input
                  id="profile-add-skill"
                  name="new_skill"
                  label="Add skill"
                  placeholder="e.g. Kubernetes"
                  value={newSkill}
                  onChange={(e) => setNewSkill(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      handleAddSkill();
                    }
                  }}
                />
              </div>
              <div className="flex items-end">
                <Button variant="secondary" size="sm" onClick={handleAddSkill}>
                  Add skill
                </Button>
              </div>
            </div>
          </div>

          {/* Work Experience */}
          {workExperience.length > 0 && (
            <div className="grid gap-3">
              <p className="text-[13px] font-semibold text-foreground">
                Experience ({workExperience.length})
              </p>
              {workExperience.map((exp, idx) => (
                <div
                  key={`${exp.organization}-${idx}`}
                  className="grid gap-2 rounded-[var(--radius-control)] border border-border p-3"
                >
                  <div className="grid gap-2 sm:grid-cols-2">
                    <Input
                      label="Role"
                      value={exp.job_title}
                      onChange={(e) =>
                        setWorkExperience((prev) =>
                          prev.map((item, i) =>
                            i === idx ? { ...item, job_title: e.target.value } : item,
                          ),
                        )
                      }
                    />
                    <Input
                      label="Organization"
                      value={exp.organization}
                      onChange={(e) =>
                        setWorkExperience((prev) =>
                          prev.map((item, i) =>
                            i === idx
                              ? { ...item, organization: e.target.value }
                              : item,
                          ),
                        )
                      }
                    />
                  </div>
                  <Textarea
                    label="Description"
                    value={exp.description ?? ""}
                    rows={2}
                    onChange={(e) =>
                      setWorkExperience((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, description: e.target.value } : item,
                        ),
                      )
                    }
                  />
                </div>
              ))}
            </div>
          )}

          {/* Projects */}
          {projects.length > 0 && (
            <div className="grid gap-3">
              <p className="text-[13px] font-semibold text-foreground">
                Projects ({projects.length})
              </p>
              {projects.map((proj, idx) => (
                <div
                  key={`${proj.name}-${idx}`}
                  className="grid gap-2 rounded-[var(--radius-control)] border border-border p-3"
                >
                  <Input
                    label="Project name"
                    value={proj.name}
                    onChange={(e) =>
                      setProjects((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, name: e.target.value } : item,
                        ),
                      )
                    }
                  />
                  <Textarea
                    label="Description"
                    value={proj.description ?? ""}
                    rows={2}
                    onChange={(e) =>
                      setProjects((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, description: e.target.value } : item,
                        ),
                      )
                    }
                  />
                </div>
              ))}
            </div>
          )}

          {/* Education */}
          {education.length > 0 && (
            <div className="grid gap-3">
              <p className="text-[13px] font-semibold text-foreground">
                Education ({education.length})
              </p>
              {education.map((edu, idx) => (
                <div
                  key={`${edu.institution}-${idx}`}
                  className="grid gap-2 rounded-[var(--radius-control)] border border-border p-3 sm:grid-cols-2"
                >
                  <Input
                    label="Institution"
                    value={edu.institution}
                    onChange={(e) =>
                      setEducation((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, institution: e.target.value } : item,
                        ),
                      )
                    }
                  />
                  <Input
                    label="Degree"
                    value={edu.degree ?? ""}
                    onChange={(e) =>
                      setEducation((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, degree: e.target.value } : item,
                        ),
                      )
                    }
                  />
                </div>
              ))}
            </div>
          )}
        </CardContent>

        <CardFooter className="flex-wrap justify-between gap-3">
          <Button
            variant="secondary"
            onClick={() => void handleSave()}
            disabled={saving}
          >
            {saving ? "Saving..." : "Save profile"}
          </Button>
          <Button variant="primary" onClick={onProceedToDiscovery}>
            Continue to Discover Startups
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
}
