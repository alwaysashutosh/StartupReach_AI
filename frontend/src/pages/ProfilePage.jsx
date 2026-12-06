import React, { useEffect, useState } from "react";
import { api } from "../api/client.js";
import LoadingSkeleton from "../components/LoadingSkeleton.jsx";

function toList(text) {
  return text
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

function fromList(arr) {
  return Array.isArray(arr) ? arr.join(", ") : "";
}

export default function ProfilePage({ user }) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadStatus, setUploadStatus] = useState(null);
  const [saveMessage, setSaveMessage] = useState("");
  const [error, setError] = useState("");
  const [showRawPreview, setShowRawPreview] = useState(false);

  const [profile, setProfile] = useState({
    full_name: user?.full_name || "",
    email: user?.email || "",
    college_university: "",
    degree: "",
    graduation_year: "",
    education: [],
    skillsText: "",
    technologiesText: "",
    interestsText: "",
    companiesText: "",
    jobTitlesText: "",
    work_experience: [],
    projects: [],
    preferredRolesText: "",
    preferredLocationsText: "",
    career_goals: "",
    has_resume: false,
    resume_filename: null,
    extracted_text_preview: null,
    profile_completed: false,
    updated_at: null,
  });

  useEffect(() => {
    setLoading(true);
    api
      .getProfile()
      .then((data) => {
        setProfile({
          full_name: data.full_name || user?.full_name || "",
          email: data.email || user?.email || "",
          college_university: data.college_university || "",
          degree: data.degree || "",
          graduation_year: data.graduation_year ? String(data.graduation_year) : "",
          education: data.education || [],
          skillsText: fromList(data.skills),
          technologiesText: fromList(data.technologies),
          interestsText: fromList(data.interests),
          companiesText: fromList(data.companies),
          jobTitlesText: fromList(data.job_titles),
          work_experience: data.work_experience || [],
          projects: data.projects || [],
          preferredRolesText: fromList(data.preferred_roles),
          preferredLocationsText: fromList(data.preferred_locations),
          career_goals: data.career_goals || "",
          has_resume: Boolean(data.has_resume),
          resume_filename: data.resume_filename || null,
          extracted_text_preview: data.extracted_text_preview || null,
          profile_completed: Boolean(data.profile_completed),
          updated_at: data.updated_at || null,
        });
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [user]);

  async function handleFileUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;

    setError("");
    setSaveMessage("");
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Please select a valid PDF file (.pdf).");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("PDF file must be 5 MB or smaller.");
      return;
    }

    setUploading(true);
    setUploadStatus({ type: "info", text: `Uploading "${file.name}" and extracting text with PyMuPDF...` });

    try {
      const res = await api.uploadResume(file);
      const ex = res.extracted;
      setProfile((prev) => ({
        ...prev,
        full_name: ex.full_name || prev.full_name,
        college_university: ex.college_university || prev.college_university,
        degree: ex.degree || prev.degree,
        graduation_year: ex.graduation_year ? String(ex.graduation_year) : prev.graduation_year,
        education: ex.education?.length ? ex.education : prev.education,
        skillsText: ex.skills?.length ? fromList(ex.skills) : prev.skillsText,
        technologiesText: ex.technologies?.length ? fromList(ex.technologies) : prev.technologiesText,
        interestsText: ex.interests?.length ? fromList(ex.interests) : prev.interestsText,
        companiesText: ex.companies?.length ? fromList(ex.companies) : prev.companiesText,
        jobTitlesText: ex.job_titles?.length ? fromList(ex.job_titles) : prev.jobTitlesText,
        work_experience: ex.work_experience?.length ? ex.work_experience : prev.work_experience,
        projects: ex.projects?.length ? ex.projects : prev.projects,
        has_resume: true,
        resume_filename: res.filename,
        extracted_text_preview: res.extracted_text_preview,
      }));
      setUploadStatus({
        type: "success",
        text: `Extracted ${res.char_count} characters across ${res.page_count} page(s) from "${res.filename}". Review and edit any fields below, then save your profile.`,
      });
    } catch (err) {
      setUploadStatus(null);
      setError(err.message);
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleSave(e) {
    e.preventDefault();
    setError("");
    setSaveMessage("");
    setSaving(true);

    const payload = {
      full_name: profile.full_name.trim(),
      email: profile.email.trim(),
      college_university: profile.college_university.trim(),
      degree: profile.degree.trim(),
      graduation_year: profile.graduation_year ? Number(profile.graduation_year) : null,
      education: profile.education.map((ed) => ({
        institution: ed.institution || "",
        degree: ed.degree || "",
        field_of_study: ed.field_of_study || "",
        graduation_year: ed.graduation_year ? Number(ed.graduation_year) : null,
      })),
      skills: toList(profile.skillsText),
      technologies: toList(profile.technologiesText),
      interests: toList(profile.interestsText),
      companies: toList(profile.companiesText),
      job_titles: toList(profile.jobTitlesText),
      work_experience: profile.work_experience.map((exp) => ({
        company: exp.company || "",
        job_title: exp.job_title || "",
        duration: exp.duration || "",
        highlights: Array.isArray(exp.highlights)
          ? exp.highlights.filter(Boolean)
          : String(exp.highlights || "")
              .split("\n")
              .map((s) => s.trim())
              .filter(Boolean),
      })),
      projects: profile.projects.map((p) => ({
        name: p.name || "",
        description: p.description || "",
        technologies: Array.isArray(p.technologies)
          ? p.technologies
          : toList(String(p.technologies || "")),
      })),
      preferred_roles: toList(profile.preferredRolesText),
      preferred_locations: toList(profile.preferredLocationsText),
      career_goals: profile.career_goals.trim(),
    };

    try {
      const saved = await api.saveProfile(payload);
      setProfile((prev) => ({
        ...prev,
        profile_completed: saved.profile_completed,
        updated_at: saved.updated_at,
      }));
      setSaveMessage("Confirmed profile saved to MongoDB.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <LoadingSkeleton count={2} />;
  }

  return (
    <div>
      {error && <div className="error">{error}</div>}
      {saveMessage && <div className="status-banner ok">{saveMessage}</div>}

      <div className="card">
        <div className="row-between">
          <div>
            <h2 style={{ margin: 0 }}>Resume Upload &amp; Intelligence</h2>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Upload a text-based PDF resume (max 5 MB). Extracted text is stored privately and never exposed publicly.
            </p>
          </div>
          {profile.has_resume && (
            <span className="badge ok">Resume: {profile.resume_filename || "Uploaded"}</span>
          )}
        </div>

        <div className="upload-box">
          <input
            id="resume-file-input"
            type="file"
            accept=".pdf,application/pdf"
            onChange={handleFileUpload}
            disabled={uploading}
          />
          {uploading && <span className="muted">Processing PDF...</span>}
        </div>

        {uploadStatus && (
          <div className={`status-banner ${uploadStatus.type === "success" ? "ok" : ""}`}>
            {uploadStatus.text}
          </div>
        )}

        {profile.extracted_text_preview && (
          <div style={{ marginTop: 10 }}>
            <button
              type="button"
              className="secondary"
              onClick={() => setShowRawPreview((v) => !v)}
            >
              {showRawPreview ? "Hide Extracted Text Preview" : "Show Extracted Text Preview"}
            </button>
            {showRawPreview && (
              <pre className="preview-box">{profile.extracted_text_preview}</pre>
            )}
          </div>
        )}
      </div>

      <form onSubmit={handleSave} className="card">
        <div className="row-between" style={{ marginBottom: 14 }}>
          <div>
            <h2 style={{ margin: 0 }}>Review &amp; Confirm Profile</h2>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Correct any extraction errors or enter your background manually before saving.
            </p>
          </div>
          <span className={`badge ${profile.profile_completed ? "ok" : "warn"}`}>
            {profile.profile_completed ? "Profile Confirmed" : "Needs Confirmation"}
          </span>
        </div>

        <div className="grid-2">
          <label>
            Full Name *
            <input
              required
              value={profile.full_name}
              onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
            />
          </label>
          <label>
            Email *
            <input
              type="email"
              required
              value={profile.email}
              onChange={(e) => setProfile({ ...profile, email: e.target.value })}
            />
          </label>
          <label>
            College / University
            <input
              value={profile.college_university}
              onChange={(e) => setProfile({ ...profile, college_university: e.target.value })}
              placeholder="e.g., IIT Delhi, NIT Trichy"
            />
          </label>
          <div className="grid-2">
            <label>
              Degree
              <input
                value={profile.degree}
                onChange={(e) => setProfile({ ...profile, degree: e.target.value })}
                placeholder="e.g., B.Tech CSE"
              />
            </label>
            <label>
              Graduation Year
              <input
                type="number"
                min={1980}
                max={2035}
                value={profile.graduation_year}
                onChange={(e) => setProfile({ ...profile, graduation_year: e.target.value })}
                placeholder="2026"
              />
            </label>
          </div>
        </div>

        <div className="section-block">
          <div className="row-between">
            <h3>Education Details</h3>
            <button
              type="button"
              className="secondary"
              onClick={() =>
                setProfile({
                  ...profile,
                  education: [
                    ...profile.education,
                    { institution: "", degree: "", field_of_study: "", graduation_year: "" },
                  ],
                })
              }
            >
              + Add Education
            </button>
          </div>
          {profile.education.map((ed, idx) => (
            <div key={idx} className="subcard">
              <div className="grid-2">
                <label>
                  Institution
                  <input
                    value={ed.institution || ""}
                    onChange={(e) => {
                      const next = [...profile.education];
                      next[idx] = { ...ed, institution: e.target.value };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                </label>
                <label>
                  Degree
                  <input
                    value={ed.degree || ""}
                    onChange={(e) => {
                      const next = [...profile.education];
                      next[idx] = { ...ed, degree: e.target.value };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                </label>
                <label>
                  Field of Study
                  <input
                    value={ed.field_of_study || ""}
                    onChange={(e) => {
                      const next = [...profile.education];
                      next[idx] = { ...ed, field_of_study: e.target.value };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                </label>
                <label>
                  Graduation Year
                  <input
                    type="number"
                    value={ed.graduation_year || ""}
                    onChange={(e) => {
                      const next = [...profile.education];
                      next[idx] = { ...ed, graduation_year: e.target.value };
                      setProfile({ ...profile, education: next });
                    }}
                  />
                </label>
              </div>
              <button
                type="button"
                className="danger-link"
                onClick={() =>
                  setProfile({
                    ...profile,
                    education: profile.education.filter((_, i) => i !== idx),
                  })
                }
              >
                Remove Education
              </button>
            </div>
          ))}
        </div>

        <div className="section-block">
          <h3>Skills, Technologies &amp; Interests</h3>
          <div className="grid-2">
            <label>
              Skills (comma-separated)
              <input
                value={profile.skillsText}
                onChange={(e) => setProfile({ ...profile, skillsText: e.target.value })}
                placeholder="Python, FastAPI, React, MongoDB"
              />
            </label>
            <label>
              Technologies (comma-separated)
              <input
                value={profile.technologiesText}
                onChange={(e) => setProfile({ ...profile, technologiesText: e.target.value })}
                placeholder="Docker, PyMuPDF, PostgreSQL"
              />
            </label>
            <label>
              Interests (comma-separated)
              <input
                value={profile.interestsText}
                onChange={(e) => setProfile({ ...profile, interestsText: e.target.value })}
                placeholder="AI & ML, Developer Tools, FinTech"
              />
            </label>
            <label>
              Past Companies / Job Titles (comma-separated)
              <div className="grid-2">
                <input
                  value={profile.companiesText}
                  onChange={(e) => setProfile({ ...profile, companiesText: e.target.value })}
                  placeholder="Companies"
                />
                <input
                  value={profile.jobTitlesText}
                  onChange={(e) => setProfile({ ...profile, jobTitlesText: e.target.value })}
                  placeholder="Job Titles"
                />
              </div>
            </label>
          </div>
        </div>

        <div className="section-block">
          <div className="row-between">
            <h3>Work Experience</h3>
            <button
              type="button"
              className="secondary"
              onClick={() =>
                setProfile({
                  ...profile,
                  work_experience: [
                    ...profile.work_experience,
                    { company: "", job_title: "", duration: "", highlights: [] },
                  ],
                })
              }
            >
              + Add Experience
            </button>
          </div>
          {profile.work_experience.map((exp, idx) => (
            <div key={idx} className="subcard">
              <div className="grid-3">
                <label>
                  Company
                  <input
                    value={exp.company || ""}
                    onChange={(e) => {
                      const next = [...profile.work_experience];
                      next[idx] = { ...exp, company: e.target.value };
                      setProfile({ ...profile, work_experience: next });
                    }}
                  />
                </label>
                <label>
                  Job Title
                  <input
                    value={exp.job_title || ""}
                    onChange={(e) => {
                      const next = [...profile.work_experience];
                      next[idx] = { ...exp, job_title: e.target.value };
                      setProfile({ ...profile, work_experience: next });
                    }}
                  />
                </label>
                <label>
                  Duration
                  <input
                    value={exp.duration || ""}
                    onChange={(e) => {
                      const next = [...profile.work_experience];
                      next[idx] = { ...exp, duration: e.target.value };
                      setProfile({ ...profile, work_experience: next });
                    }}
                  />
                </label>
              </div>
              <label>
                Key Highlights (one per line)
                <textarea
                  rows={2}
                  value={Array.isArray(exp.highlights) ? exp.highlights.join("\n") : exp.highlights || ""}
                  onChange={(e) => {
                    const next = [...profile.work_experience];
                    next[idx] = { ...exp, highlights: e.target.value.split("\n") };
                    setProfile({ ...profile, work_experience: next });
                  }}
                />
              </label>
              <button
                type="button"
                className="danger-link"
                onClick={() =>
                  setProfile({
                    ...profile,
                    work_experience: profile.work_experience.filter((_, i) => i !== idx),
                  })
                }
              >
                Remove Experience
              </button>
            </div>
          ))}
        </div>

        <div className="section-block">
          <div className="row-between">
            <h3>Projects</h3>
            <button
              type="button"
              className="secondary"
              onClick={() =>
                setProfile({
                  ...profile,
                  projects: [...profile.projects, { name: "", description: "", technologies: [] }],
                })
              }
            >
              + Add Project
            </button>
          </div>
          {profile.projects.map((proj, idx) => (
            <div key={idx} className="subcard">
              <div className="grid-2">
                <label>
                  Project Name
                  <input
                    value={proj.name || ""}
                    onChange={(e) => {
                      const next = [...profile.projects];
                      next[idx] = { ...proj, name: e.target.value };
                      setProfile({ ...profile, projects: next });
                    }}
                  />
                </label>
                <label>
                  Technologies (comma-separated)
                  <input
                    value={Array.isArray(proj.technologies) ? proj.technologies.join(", ") : proj.technologies || ""}
                    onChange={(e) => {
                      const next = [...profile.projects];
                      next[idx] = { ...proj, technologies: toList(e.target.value) };
                      setProfile({ ...profile, projects: next });
                    }}
                  />
                </label>
              </div>
              <label>
                Description
                <textarea
                  rows={2}
                  value={proj.description || ""}
                  onChange={(e) => {
                    const next = [...profile.projects];
                    next[idx] = { ...proj, description: e.target.value };
                    setProfile({ ...profile, projects: next });
                  }}
                />
              </label>
              <button
                type="button"
                className="danger-link"
                onClick={() =>
                  setProfile({
                    ...profile,
                    projects: profile.projects.filter((_, i) => i !== idx),
                  })
                }
              >
                Remove Project
              </button>
            </div>
          ))}
        </div>

        <div className="section-block">
          <h3>Preferences &amp; Career Goals</h3>
          <div className="grid-2">
            <label>
              Preferred Roles (comma-separated)
              <input
                value={profile.preferredRolesText}
                onChange={(e) => setProfile({ ...profile, preferredRolesText: e.target.value })}
                placeholder="AI Engineer Intern, Backend Developer Intern"
              />
            </label>
            <label>
              Preferred Locations (comma-separated)
              <input
                value={profile.preferredLocationsText}
                onChange={(e) => setProfile({ ...profile, preferredLocationsText: e.target.value })}
                placeholder="Remote, Bengaluru, Gurugram"
              />
            </label>
          </div>
          <label>
            Career Goals
            <textarea
              rows={3}
              value={profile.career_goals}
              onChange={(e) => setProfile({ ...profile, career_goals: e.target.value })}
              placeholder="What kind of startups, problems, or founding engineering teams do you want to work with?"
            />
          </label>
        </div>

        <div style={{ display: "flex", gap: 12, alignItems: "center", marginTop: 16 }}>
          <button type="submit" disabled={saving}>
            {saving ? "Saving..." : "Confirm & Save Profile"}
          </button>
          {profile.updated_at && (
            <span className="muted">
              Last saved: {new Date(profile.updated_at).toLocaleString()}
            </span>
          )}
        </div>
      </form>
    </div>
  );
}
