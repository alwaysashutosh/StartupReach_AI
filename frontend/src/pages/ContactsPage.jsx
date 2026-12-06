import React, { useEffect, useState } from "react";
import { api } from "../api/client.js";
import LoadingSkeleton from "../components/LoadingSkeleton.jsx";

export default function ContactsPage({ onInspectCompany, onDraftEmail }) {
  const [contacts, setContacts] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [filters, setFilters] = useState({
    q: "",
    contact_type: "",
    verification_status: "",
    saved_only: false,
    offset: 0,
    limit: 25,
  });

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    api
      .listContacts({
        q: filters.q,
        contact_type: filters.contact_type,
        verification_status: filters.verification_status,
        saved_only: filters.saved_only ? true : undefined,
        offset: filters.offset,
        limit: filters.limit,
      })
      .then((res) => {
        if (!active) return;
        setContacts(res.items || []);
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

  async function toggleSave(contact) {
    try {
      if (contact.is_saved) {
        await api.unsaveContact(contact.id);
      } else {
        await api.saveContact(contact.id);
      }
      setContacts((prev) =>
        prev.map((c) => (c.id === contact.id ? { ...c, is_saved: !c.is_saved } : c))
      );
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div>
      <div className="card">
        <div className="row-between" style={{ marginBottom: 12 }}>
          <div>
            <h2 style={{ margin: 0 }}>Hiring Contact Directory ({total})</h2>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Conservative email categorization from CSV evidence. Syntax validity does not claim deliverability.
            </p>
          </div>
        </div>

        <div className="filter-grid">
          <input
            placeholder="Search by company or email..."
            value={filters.q}
            onChange={(e) => setFilters({ ...filters, q: e.target.value, offset: 0 })}
          />
          <select
            value={filters.contact_type}
            onChange={(e) => setFilters({ ...filters, contact_type: e.target.value, offset: 0 })}
          >
            <option value="">All Contact Types</option>
            <option value="HR">HR</option>
            <option value="Recruiter">Recruiter</option>
            <option value="Careers">Careers</option>
            <option value="General company contact">General company contact</option>
            <option value="Unknown">Unknown</option>
          </select>
          <select
            value={filters.verification_status}
            onChange={(e) =>
              setFilters({ ...filters, verification_status: e.target.value, offset: 0 })
            }
          >
            <option value="">All Verification Statuses</option>
            <option value="Syntax valid">Syntax valid</option>
            <option value="Unverified">Unverified</option>
            <option value="Domain checked">Domain checked</option>
            <option value="Verified">Verified</option>
          </select>
          <label className="checkbox-inline">
            <input
              type="checkbox"
              checked={filters.saved_only}
              onChange={(e) =>
                setFilters({ ...filters, saved_only: e.target.checked, offset: 0 })
              }
            />
            Saved Contacts Only
          </label>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        {loading ? (
          <LoadingSkeleton count={4} />
        ) : contacts.length === 0 ? (
          <p className="muted">No hiring contacts match your filters.</p>
        ) : (
          contacts.map((ct) => (
            <div className="company-row" key={ct.id}>
              <div>
                <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                  <strong>{ct.email}</strong>
                  <span className="badge">{ct.contact_type}</span>
                  <span className="badge warn">{ct.verification_status}</span>
                </div>
                <div className="muted" style={{ marginTop: 4 }}>
                  Company: <strong>{ct.company_name}</strong> · Source: {ct.source}
                </div>
                {ct.associated_roles?.length > 0 && (
                  <div className="muted" style={{ fontSize: 13 }}>
                    Roles: {ct.associated_roles.join(" · ")}
                  </div>
                )}
              </div>

              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  onClick={() => onDraftEmail?.({ companyId: ct.company_id, contactId: ct.id })}
                >
                  Draft Email
                </button>
                <button
                  type="button"
                  className={ct.is_saved ? "" : "secondary"}
                  onClick={() => toggleSave(ct)}
                >
                  {ct.is_saved ? "Saved" : "Save"}
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => onInspectCompany(ct.company_id)}
                >
                  Company
                </button>
              </div>
            </div>
          ))
        )}

        {total > filters.limit && (
          <div className="row-between" style={{ marginTop: 14 }}>
            <span className="muted">
              Showing {filters.offset + 1}–{Math.min(filters.offset + contacts.length, total)} of {total}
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
