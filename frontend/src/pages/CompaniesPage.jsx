import React, { useEffect, useState } from "react";
import { api } from "../api/client.js";
import LoadingSkeleton from "../components/LoadingSkeleton.jsx";

export default function CompaniesPage({ selectedCompanyId, onSelectCompanyId, onDraftEmail }) {
  const [companies, setCompanies] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const [filters, setFilters] = useState({
    q: "",
    location: "",
    has_contacts: false,
    offset: 0,
    limit: 25,
  });

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    api
      .listCompanies({
        q: filters.q,
        location: filters.location,
        has_contacts: filters.has_contacts ? true : undefined,
        offset: filters.offset,
        limit: filters.limit,
      })
      .then((res) => {
        if (!active) return;
        setCompanies(res.items || []);
        setTotal(res.total || 0);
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

  useEffect(() => {
    if (!selectedCompanyId) {
      setDetail(null);
      return;
    }
    let active = true;
    setDetailLoading(true);
    api
      .getCompany(selectedCompanyId)
      .then((res) => {
        if (active) setDetail(res);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setDetailLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedCompanyId]);

  async function handleSaveContact(contactId) {
    try {
      await api.saveContact(contactId);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="card">
        <div className="row-between" style={{ marginBottom: 12 }}>
          <div>
            <h2 style={{ margin: 0 }}>Company Directory ({total})</h2>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Browse companies, locations, open roles, and associated hiring contacts.
            </p>
          </div>
        </div>

        <div className="filter-grid">
          <input
            placeholder="Search company, role, or domain..."
            value={filters.q}
            onChange={(e) => setFilters({ ...filters, q: e.target.value, offset: 0 })}
          />
          <input
            placeholder="Filter by city / Remote"
            value={filters.location}
            onChange={(e) => setFilters({ ...filters, location: e.target.value, offset: 0 })}
          />
          <label className="checkbox-inline">
            <input
              type="checkbox"
              checked={filters.has_contacts}
              onChange={(e) =>
                setFilters({ ...filters, has_contacts: e.target.checked, offset: 0 })
              }
            />
            Has Contact Email
          </label>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {detailLoading && <LoadingSkeleton count={1} />}

      {detail && !detailLoading && (
        <div className="card card-highlight">
          <div className="row-between">
            <div>
              <h3 style={{ margin: 0 }}>{detail.company.company_name}</h3>
              <div className="muted" style={{ marginTop: 4 }}>
                Location: {detail.company.location || "Unspecified"} · Source: {detail.company.source}
              </div>
            </div>
            <button
              type="button"
              className="secondary"
              onClick={() => onSelectCompanyId(null)}
            >
              Close Details
            </button>
          </div>

          <h4 style={{ marginBottom: 8 }}>Hiring &amp; Company Contacts ({detail.contacts.length})</h4>
          {detail.contacts.length === 0 ? (
            <p className="muted">No contact emails listed in the source dataset for this company.</p>
          ) : (
            detail.contacts.map((ct) => (
              <div className="company-row" key={ct.id}>
                <div>
                  <strong>{ct.email}</strong>{" "}
                  <span className="badge">{ct.contact_type}</span>{" "}
                  <span className="badge warn">{ct.verification_status}</span>
                  <div className="muted" style={{ fontSize: 12 }}>
                    Source: {ct.source} (Note: Syntax valid does not guarantee deliverability)
                  </div>
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    type="button"
                    onClick={() => onDraftEmail?.({ companyId: detail.company.id, contactId: ct.id })}
                  >
                    Draft Email
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => handleSaveContact(ct.id)}
                  >
                    Save Contact
                  </button>
                </div>
              </div>
            ))
          )}

          <h4 style={{ marginBottom: 8 }}>Opportunities ({detail.opportunities.length})</h4>
          {detail.opportunities.map((opp) => (
            <div className="company-row" key={opp.id}>
              <div>
                <strong>{opp.role}</strong>
                <div className="muted">
                  Batch: {opp.batch_eligible || "N/A"} · Compensation: {opp.compensation || "N/A"} · Location:{" "}
                  {opp.location || "N/A"}
                </div>
                {opp.notes && <div className="muted">Notes: {opp.notes}</div>}
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="card">
        {loading ? (
          <LoadingSkeleton count={4} />
        ) : companies.length === 0 ? (
          <p className="muted">No companies match your search criteria.</p>
        ) : (
          companies.map((c) => (
            <div className="company-row" key={c.id}>
              <div>
                <strong>{c.company_name}</strong>{" "}
                {c.is_anonymous && <span className="badge">Anonymous Listing</span>}
                <span className="badge">{c.contact_count} Contacts</span>{" "}
                <span className="badge ok">{c.opportunity_count} Role{c.opportunity_count === 1 ? "" : "s"}</span>
                <div className="muted" style={{ marginTop: 4 }}>
                  Location: {c.location || "Unspecified"}
                </div>
                {c.roles_preview?.length > 0 && (
                  <div className="muted" style={{ fontSize: 13 }}>
                    Roles: {c.roles_preview.join(" · ")}
                  </div>
                )}
              </div>
              <button
                type="button"
                className="secondary"
                onClick={() => onSelectCompanyId(c.id)}
              >
                View Details
              </button>
            </div>
          ))
        )}

        {total > filters.limit && (
          <div className="row-between" style={{ marginTop: 14 }}>
            <span className="muted">
              Showing {filters.offset + 1}–{Math.min(filters.offset + companies.length, total)} of {total}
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
    </div>
  );
}
