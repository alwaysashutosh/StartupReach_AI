import React, { useEffect, useState } from "react";
import { api } from "../api/client.js";
import LoadingSkeleton from "../components/LoadingSkeleton.jsx";

function scoreColorClass(score) {
  if (score >= 70) return "ok";
  if (score >= 40) return "";
  return "warn";
}

export default function DiscoverPage({ onInspectCompany, onGoToProfile, onDraftEmail }) {
  const [matches, setMatches] = useState([]);
  const [total, setTotal] = useState(0);
  const [warnings, setWarnings] = useState([]);
  const [profileCompleted, setProfileCompleted] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expandedId, setExpandedId] = useState(null);

  const [filters, setFilters] = useState({
    q: "",
    location: "",
    batch: "",
    min_score: 0,
    min_comp: "",
    has_contacts: false,
    saved_only: false,
    offset: 0,
    limit: 20,
  });

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    api
      .getMatches({
        q: filters.q,
        location: filters.location,
        batch: filters.batch,
        min_score: filters.min_score > 0 ? filters.min_score : undefined,
        min_comp: filters.min_comp,
        has_contacts: filters.has_contacts ? true : undefined,
        saved_only: filters.saved_only ? true : undefined,
        limit: filters.limit,
        offset: filters.offset,
      })
      .then((res) => {
        if (!active) return;
        setMatches(res.items || []);
        setTotal(res.total || 0);
        setWarnings(res.profile_warnings || []);
        setProfileCompleted(Boolean(res.profile_completed));
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [filters]);

  async function toggleSaveOpportunity(item) {
    try {
      if (item.is_saved) {
        await api.unsaveOpportunity(item.opportunity_id);
      } else {
        await api.saveOpportunity(item.opportunity_id);
      }
      setMatches((prev) =>
        prev.map((m) =>
          m.opportunity_id === item.opportunity_id ? { ...m, is_saved: !m.is_saved } : m
        )
      );
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      {!profileCompleted && (
        <div className="status-banner" style={{ marginBottom: 16 }}>
          <strong>Complete your profile for accurate matching.</strong>{" "}
          {warnings[0] || "Upload your resume or enter skills & preferences."}{" "}
          <button
            type="button"
            className="secondary"
            style={{ marginLeft: 10, padding: "4px 10px" }}
            onClick={onGoToProfile}
          >
            Go to Profile &amp; Resume
          </button>
        </div>
      )}

      {profileCompleted && warnings.length > 0 && (
        <div className="status-banner" style={{ marginBottom: 16 }}>
          <strong>Match Tips:</strong> {warnings.join(" ")}
        </div>
      )}

      <div className="card">
        <div className="row-between" style={{ marginBottom: 12 }}>
          <div>
            <h2 style={{ margin: 0 }}>Discover Opportunities ({total})</h2>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Ranked using weighted scoring: Skills (30%), Role (25%), Experience (20%), Interests (15%), Location (10%).
            </p>
          </div>
        </div>

        <div className="filter-grid">
          <input
            placeholder="Search role, company, or skill..."
            value={filters.q}
            onChange={(e) => setFilters({ ...filters, q: e.target.value, offset: 0 })}
          />
          <input
            placeholder="Location (e.g. Remote, Bengaluru)"
            value={filters.location}
            onChange={(e) => setFilters({ ...filters, location: e.target.value, offset: 0 })}
          />
          <select
            value={filters.batch}
            onChange={(e) => setFilters({ ...filters, batch: e.target.value, offset: 0 })}
          >
            <option value="">All Batches</option>
            <option value="2025">2025 Batch</option>
            <option value="2026">2026 Batch</option>
            <option value="2027">2027 Batch</option>
            <option value="2028">2028 Batch</option>
          </select>
          <select
            value={filters.min_comp}
            onChange={(e) => setFilters({ ...filters, min_comp: e.target.value, offset: 0 })}
          >
            <option value="">Any Compensation</option>
            <option value="15000">15,000+ / mo or LPA</option>
            <option value="25000">25,000+ / mo or LPA</option>
            <option value="40000">40,000+ / mo or LPA</option>
          </select>
          <select
            value={filters.min_score}
            onChange={(e) => setFilters({ ...filters, min_score: Number(e.target.value), offset: 0 })}
          >
            <option value={0}>Any Match Score</option>
            <option value={30}>Match &ge; 30%</option>
            <option value={50}>Match &ge; 50%</option>
            <option value={70}>Match &ge; 70%</option>
          </select>
          <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={filters.has_contacts}
                onChange={(e) =>
                  setFilters({ ...filters, has_contacts: e.target.checked, offset: 0 })
                }
              />
              Has Contacts
            </label>
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={filters.saved_only}
                onChange={(e) =>
                  setFilters({ ...filters, saved_only: e.target.checked, offset: 0 })
                }
              />
              Saved Only
            </label>
          </div>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {loading ? (
        <LoadingSkeleton count={4} />
      ) : matches.length === 0 ? (
        <div className="card">
          <p className="muted" style={{ margin: 0 }}>
            No matching opportunities found for the current filters. Try lowering the minimum match score or clearing filters.
          </p>
        </div>
      ) : (
        matches.map((m) => (
          <div className="card card-interactive" key={m.opportunity_id}>
            <div className="row-between">
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                  <h3 style={{ margin: 0 }}>{m.role}</h3>
                  <span className={`badge ${scoreColorClass(m.overall_score)}`}>
                    {m.overall_score}% Match
                  </span>
                  <span className="badge">
                    {m.contact_count} Contact{m.contact_count === 1 ? "" : "s"}
                  </span>
                </div>
                <div className="muted" style={{ marginTop: 4 }}>
                  <strong>{m.company_name}</strong> · {m.location} · {m.compensation} · Batch:{" "}
                  {m.batch_eligible || "Not specified"}
                </div>
              </div>

              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  onClick={() => onDraftEmail?.({ opportunityId: m.opportunity_id, companyId: m.company_id })}
                >
                  Draft Email
                </button>
                <button
                  type="button"
                  className={m.is_saved ? "" : "secondary"}
                  onClick={() => toggleSaveOpportunity(m)}
                >
                  {m.is_saved ? "Saved" : "Save"}
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => onInspectCompany(m.company_id)}
                >
                  Company &amp; Contacts
                </button>
              </div>
            </div>

            <div style={{ marginTop: 12 }}>
              <div style={{ fontSize: 14 }}>
                <strong>Why it matches:</strong> {m.recommendation_reason}
              </div>

              {m.matching_skills?.length > 0 && (
                <div className="chip-row" style={{ marginTop: 8 }}>
                  <span className="muted" style={{ fontSize: 12 }}>Matching skills:</span>
                  {m.matching_skills.map((sk) => (
                    <span className="badge ok" key={sk}>{sk}</span>
                  ))}
                </div>
              )}

              {m.missing_skills?.length > 0 && (
                <div className="chip-row" style={{ marginTop: 6 }}>
                  <span className="muted" style={{ fontSize: 12 }}>Unmatched / extra skills:</span>
                  {m.missing_skills.map((sk) => (
                    <span className="badge warn" key={sk}>{sk}</span>
                  ))}
                </div>
              )}

              {m.notes && (
                <div className="muted" style={{ marginTop: 6, fontSize: 13 }}>
                  Notes: {m.notes}
                </div>
              )}
            </div>

            <div style={{ marginTop: 10 }}>
              <button
                type="button"
                className="danger-link"
                style={{ color: "var(--ember)" }}
                onClick={() =>
                  setExpandedId(expandedId === m.opportunity_id ? null : m.opportunity_id)
                }
              >
                {expandedId === m.opportunity_id ? "Hide Score Breakdown" : "Show Score Breakdown"}
              </button>

              {expandedId === m.opportunity_id && (
                <div className="subcard" style={{ marginTop: 8 }}>
                  <div className="grid-3" style={{ fontSize: 13 }}>
                    <div>
                      <strong>Technical Skills (30%):</strong> {m.factor_scores.technical_skills}% ({m.factor_scores.technical_skills_weighted} pts)
                    </div>
                    <div>
                      <strong>Role Relevance (25%):</strong> {m.factor_scores.role_relevance}% ({m.factor_scores.role_relevance_weighted} pts)
                    </div>
                    <div>
                      <strong>Experience (20%):</strong> {m.factor_scores.experience}% ({m.factor_scores.experience_weighted} pts)
                    </div>
                    <div>
                      <strong>Interests (15%):</strong> {m.factor_scores.career_interests}% ({m.factor_scores.career_interests_weighted} pts)
                    </div>
                    <div>
                      <strong>Location (10%):</strong> {m.factor_scores.location_preference}% ({m.factor_scores.location_preference_weighted} pts)
                    </div>
                  </div>
                  <div className="muted" style={{ marginTop: 6, fontSize: 13 }}>
                    {m.role_relevance_explanation} {m.location_compatibility}
                  </div>
                </div>
              )}
            </div>
          </div>
        ))
      )}

      {total > filters.limit && (
        <div className="row-between card">
          <span className="muted">
            Showing {filters.offset + 1}–{Math.min(filters.offset + matches.length, total)} of {total}
          </span>
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className="secondary"
              disabled={filters.offset === 0}
              onClick={() => setFilters({ ...filters, offset: Math.max(0, filters.offset - filters.limit) })}
            >
              Previous
            </button>
            <button
              type="button"
              className="secondary"
              disabled={filters.offset + filters.limit >= total}
              onClick={() => setFilters({ ...filters, offset: filters.offset + filters.limit })}
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
