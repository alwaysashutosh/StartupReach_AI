import React, { useEffect, useState } from "react";
import { api } from "../api/client.js";
import LoadingSkeleton from "../components/LoadingSkeleton.jsx";

export default function AdminPage({ currentUser }) {
  const [section, setSection] = useState("overview");
  const [overview, setOverview] = useState(null);
  const [users, setUsers] = useState([]);
  const [companies, setCompanies] = useState([]);
  const [companiesTotal, setCompaniesTotal] = useState(0);
  const [contacts, setContacts] = useState([]);
  const [contactsTotal, setContactsTotal] = useState(0);

  const [companyFilter, setCompanyFilter] = useState({ q: "", only_anonymous: false, only_unenriched: false });
  const [editingCompany, setEditingCompany] = useState(null);

  const [contactFilter, setContactFilter] = useState({ q: "", contact_type: "", verification_status: "" });
  const [ingestResult, setIngestResult] = useState(null);
  const [ingesting, setIngesting] = useState(false);

  const [loading, setLoading] = useState(true);
  const [statusMsg, setStatusMsg] = useState("");
  const [error, setError] = useState("");

  async function loadOverview() {
    setLoading(true);
    setError("");
    try {
      const res = await api.adminOverview();
      setOverview(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadUsers() {
    setLoading(true);
    setError("");
    try {
      const res = await api.adminUsers();
      setUsers(res.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadCompanies() {
    setLoading(true);
    setError("");
    try {
      const res = await api.adminCompanies({
        q: companyFilter.q,
        only_anonymous: companyFilter.only_anonymous ? true : undefined,
        only_unenriched: companyFilter.only_unenriched ? true : undefined,
        limit: 30,
      });
      setCompanies(res.items || []);
      setCompaniesTotal(res.total || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function loadContacts() {
    setLoading(true);
    setError("");
    try {
      const res = await api.adminContacts({
        q: contactFilter.q,
        contact_type: contactFilter.contact_type,
        verification_status: contactFilter.verification_status,
        limit: 30,
      });
      setContacts(res.items || []);
      setContactsTotal(res.total || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (section === "overview") loadOverview();
    if (section === "users") loadUsers();
    if (section === "companies") loadCompanies();
    if (section === "contacts") loadContacts();
  }, [section, companyFilter, contactFilter]);

  async function handleRoleToggle(targetUser) {
    setError("");
    setStatusMsg("");
    const nextRole = targetUser.role === "admin" ? "candidate" : "admin";
    try {
      const updated = await api.adminUpdateUserRole(targetUser.id, nextRole);
      setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
      setStatusMsg(`Updated ${updated.email} role to ${updated.role}.`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveCompany(e) {
    e.preventDefault();
    if (!editingCompany) return;
    setError("");
    setStatusMsg("");
    try {
      const updated = await api.adminUpdateCompany(editingCompany.id, {
        company_name: editingCompany.company_name,
        location: editingCompany.location,
        website: editingCompany.website || "",
        industry: editingCompany.industry || "",
        description: editingCompany.description || "",
        source: editingCompany.source,
      });
      setCompanies((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setEditingCompany(null);
      setStatusMsg(`Updated company "${updated.company_name}".`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleContactUpdate(contactId, patch) {
    setError("");
    setStatusMsg("");
    try {
      const updated = await api.adminUpdateContact(contactId, patch);
      setContacts((prev) => prev.map((c) => (c.id === updated.id ? { ...c, ...updated } : c)));
      setStatusMsg(`Updated ${updated.email} (${updated.contact_type} · ${updated.verification_status}).`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCheckDomain(contactId) {
    setError("");
    setStatusMsg("");
    try {
      const res = await api.adminCheckContactDomain(contactId);
      setContacts((prev) =>
        prev.map((c) =>
          c.id === contactId ? { ...c, verification_status: res.verification_status } : c
        )
      );
      setStatusMsg(`${res.domain}: ${res.note}`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleIngest(dryRun) {
    setError("");
    setStatusMsg("");
    setIngesting(true);
    try {
      const summary = await api.adminIngestCsv(dryRun);
      setIngestResult(summary);
      setStatusMsg(
        dryRun
          ? "Dry-run completed (no database writes)."
          : "CSV dataset synced into MongoDB Atlas."
      );
      if (!dryRun) await loadOverview();
    } catch (err) {
      setError(err.message);
    } finally {
      setIngesting(false);
    }
  }

  return (
    <div>
      <div className="card">
        <div className="row-between">
          <div>
            <h2 style={{ margin: 0 }}>Admin Operations &amp; Curation</h2>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Monitor platform metrics, curate company &amp; contact records, check domain MX records, and manage roles.
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className={section === "overview" ? "" : "secondary"}
              onClick={() => setSection("overview")}
            >
              Overview &amp; CSV
            </button>
            <button
              type="button"
              className={section === "companies" ? "" : "secondary"}
              onClick={() => setSection("companies")}
            >
              Curate Companies
            </button>
            <button
              type="button"
              className={section === "contacts" ? "" : "secondary"}
              onClick={() => setSection("contacts")}
            >
              Verify Contacts
            </button>
            <button
              type="button"
              className={section === "users" ? "" : "secondary"}
              onClick={() => setSection("users")}
            >
              Users &amp; Roles
            </button>
          </div>
        </div>
      </div>

      {error && <div className="error">{error}</div>}
      {statusMsg && <div className="status-banner ok" style={{ marginBottom: 14 }}>{statusMsg}</div>}

      {section === "overview" && (
        <>
          {loading || !overview ? (
            <LoadingSkeleton count={2} />
          ) : (
            <>
              <div className="grid-3" style={{ marginBottom: 16 }}>
                <div className="card" style={{ marginBottom: 0 }}>
                  <div className="muted">Users &amp; Profiles</div>
                  <h2 style={{ margin: "6px 0" }}>{overview.total_users} Users</h2>
                  <div className="muted" style={{ fontSize: 13 }}>
                    {overview.admin_users} admin · {overview.completed_profiles}/{overview.total_profiles} confirmed profiles
                  </div>
                </div>
                <div className="card" style={{ marginBottom: 0 }}>
                  <div className="muted">Companies &amp; Roles</div>
                  <h2 style={{ margin: "6px 0" }}>{overview.total_companies} Companies</h2>
                  <div className="muted" style={{ fontSize: 13 }}>
                    {overview.total_opportunities} opportunities · {overview.anonymous_companies} anonymous · {overview.enriched_companies} enriched
                  </div>
                </div>
                <div className="card" style={{ marginBottom: 0 }}>
                  <div className="muted">Contacts &amp; Drafts</div>
                  <h2 style={{ margin: "6px 0" }}>{overview.total_contacts} Contacts</h2>
                  <div className="muted" style={{ fontSize: 13 }}>
                    {overview.total_email_drafts} drafts · {overview.total_saved_opportunities} saved roles · {overview.total_saved_contacts} saved contacts
                  </div>
                </div>
              </div>

              <div className="grid-2">
                <div className="card">
                  <h3 style={{ marginTop: 0 }}>Contacts by Category</h3>
                  {Object.entries(overview.contacts_by_type || {}).map(([k, v]) => (
                    <div className="row-between" key={k} style={{ padding: "4px 0" }}>
                      <span>{k}</span>
                      <span className="badge">{v}</span>
                    </div>
                  ))}
                </div>
                <div className="card">
                  <h3 style={{ marginTop: 0 }}>Contacts by Verification Status</h3>
                  {Object.entries(overview.contacts_by_verification || {}).map(([k, v]) => (
                    <div className="row-between" key={k} style={{ padding: "4px 0" }}>
                      <span>{k}</span>
                      <span className="badge warn">{v}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}

          <div className="card">
            <div className="row-between">
              <div>
                <h3 style={{ margin: 0 }}>CSV Dataset Ingestion</h3>
                <p className="muted" style={{ margin: "4px 0 0" }}>
                  Re-run idempotent ingestion from <code>Openings_Sheet.csv</code> (preserves original file untouched).
                </p>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  className="secondary"
                  disabled={ingesting}
                  onClick={() => handleIngest(true)}
                >
                  {ingesting ? "Running..." : "Run Dry-Run"}
                </button>
                <button
                  type="button"
                  disabled={ingesting}
                  onClick={() => handleIngest(false)}
                >
                  {ingesting ? "Syncing..." : "Sync CSV to MongoDB"}
                </button>
              </div>
            </div>
            {ingestResult && (
              <pre className="preview-box">{JSON.stringify(ingestResult, null, 2)}</pre>
            )}
          </div>
        </>
      )}

      {section === "companies" && (
        <div>
          <div className="card">
            <div className="filter-grid">
              <input
                placeholder="Search company or location..."
                value={companyFilter.q}
                onChange={(e) => setCompanyFilter({ ...companyFilter, q: e.target.value })}
              />
              <label className="checkbox-inline">
                <input
                  type="checkbox"
                  checked={companyFilter.only_anonymous}
                  onChange={(e) =>
                    setCompanyFilter({ ...companyFilter, only_anonymous: e.target.checked })
                  }
                />
                Anonymous / Needs Review
              </label>
              <label className="checkbox-inline">
                <input
                  type="checkbox"
                  checked={companyFilter.only_unenriched}
                  onChange={(e) =>
                    setCompanyFilter({ ...companyFilter, only_unenriched: e.target.checked })
                  }
                />
                Unenriched Only
              </label>
            </div>
          </div>

          {editingCompany && (
            <form onSubmit={handleSaveCompany} className="card card-highlight">
              <div className="row-between">
                <h3 style={{ marginTop: 0 }}>Curate Company: {editingCompany.company_name}</h3>
                <button type="button" className="secondary" onClick={() => setEditingCompany(null)}>
                  Cancel
                </button>
              </div>
              <div className="grid-2">
                <label>
                  Company Name
                  <input
                    required
                    value={editingCompany.company_name}
                    onChange={(e) =>
                      setEditingCompany({ ...editingCompany, company_name: e.target.value })
                    }
                  />
                </label>
                <label>
                  Location
                  <input
                    value={editingCompany.location || ""}
                    onChange={(e) =>
                      setEditingCompany({ ...editingCompany, location: e.target.value })
                    }
                  />
                </label>
                <label>
                  Official Website
                  <input
                    value={editingCompany.website || ""}
                    onChange={(e) =>
                      setEditingCompany({ ...editingCompany, website: e.target.value })
                    }
                    placeholder="https://company.com"
                  />
                </label>
                <label>
                  Industry
                  <input
                    value={editingCompany.industry || ""}
                    onChange={(e) =>
                      setEditingCompany({ ...editingCompany, industry: e.target.value })
                    }
                    placeholder="e.g., AI / SaaS, FinTech"
                  />
                </label>
              </div>
              <label>
                Verified Company Description
                <textarea
                  rows={3}
                  value={editingCompany.description || ""}
                  onChange={(e) =>
                    setEditingCompany({ ...editingCompany, description: e.target.value })
                  }
                />
              </label>
              <label>
                Source Attribution
                <input
                  value={editingCompany.source || ""}
                  onChange={(e) =>
                    setEditingCompany({ ...editingCompany, source: e.target.value })
                  }
                />
              </label>
              <button type="submit">Save Company Metadata</button>
            </form>
          )}

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Companies ({companiesTotal})</h3>
            {loading ? (
              <LoadingSkeleton count={3} />
            ) : (
              companies.map((c) => (
                <div className="company-row" key={c.id}>
                  <div>
                    <strong>{c.company_name}</strong>{" "}
                    {c.is_anonymous && <span className="badge warn">Anonymous</span>}
                    {c.website && <span className="badge ok">Enriched</span>}
                    <div className="muted" style={{ marginTop: 4 }}>
                      Location: {c.location || "Unspecified"} · Roles: {c.opportunity_count} · Contacts: {c.contact_count}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => setEditingCompany({ ...c })}
                  >
                    Edit / Enrich
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {section === "contacts" && (
        <div>
          <div className="card">
            <div className="filter-grid">
              <input
                placeholder="Search company or email..."
                value={contactFilter.q}
                onChange={(e) => setContactFilter({ ...contactFilter, q: e.target.value })}
              />
              <select
                value={contactFilter.contact_type}
                onChange={(e) =>
                  setContactFilter({ ...contactFilter, contact_type: e.target.value })
                }
              >
                <option value="">All Categories</option>
                <option value="HR">HR</option>
                <option value="Recruiter">Recruiter</option>
                <option value="Careers">Careers</option>
                <option value="General company contact">General company contact</option>
                <option value="Unknown">Unknown</option>
              </select>
              <select
                value={contactFilter.verification_status}
                onChange={(e) =>
                  setContactFilter({ ...contactFilter, verification_status: e.target.value })
                }
              >
                <option value="">All Verification Statuses</option>
                <option value="Unverified">Unverified</option>
                <option value="Syntax valid">Syntax valid</option>
                <option value="Domain checked">Domain checked</option>
                <option value="Verified">Verified</option>
              </select>
            </div>
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Contacts ({contactsTotal})</h3>
            {loading ? (
              <LoadingSkeleton count={3} />
            ) : (
              contacts.map((ct) => (
                <div className="company-row" key={ct.id}>
                  <div>
                    <strong>{ct.email}</strong>
                    <div className="muted" style={{ marginTop: 2 }}>
                      {ct.company_name} · Source: {ct.source}
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                    <select
                      style={{ width: "auto", margin: 0 }}
                      value={ct.contact_type}
                      onChange={(e) =>
                        handleContactUpdate(ct.id, { contact_type: e.target.value })
                      }
                    >
                      <option value="HR">HR</option>
                      <option value="Recruiter">Recruiter</option>
                      <option value="Careers">Careers</option>
                      <option value="General company contact">General company contact</option>
                      <option value="Unknown">Unknown</option>
                    </select>
                    <select
                      style={{ width: "auto", margin: 0 }}
                      value={ct.verification_status}
                      onChange={(e) =>
                        handleContactUpdate(ct.id, { verification_status: e.target.value })
                      }
                    >
                      <option value="Unverified">Unverified</option>
                      <option value="Syntax valid">Syntax valid</option>
                      <option value="Domain checked">Domain checked</option>
                      <option value="Verified">Verified</option>
                    </select>
                    <button
                      type="button"
                      className="secondary"
                      onClick={() => handleCheckDomain(ct.id)}
                    >
                      Check Domain MX
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {section === "users" && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Registered Users ({users.length})</h3>
          <p className="muted">
            Private resume text and password hashes are never exposed in admin views.
          </p>
          {loading ? (
            <LoadingSkeleton count={2} />
          ) : (
            users.map((u) => (
              <div className="company-row" key={u.id}>
                <div>
                  <strong>{u.full_name}</strong> ({u.email}){" "}
                  <span className={`badge ${u.role === "admin" ? "ok" : ""}`}>{u.role}</span>
                  <div className="muted" style={{ marginTop: 4 }}>
                    Profile: {u.profile_completed ? "Confirmed" : "Incomplete"} · Resume:{" "}
                    {u.has_resume ? "Uploaded" : "None"} · Joined:{" "}
                    {new Date(u.created_at).toLocaleDateString()}
                  </div>
                </div>
                <button
                  type="button"
                  className="secondary"
                  disabled={u.id === currentUser?.id}
                  onClick={() => handleRoleToggle(u)}
                >
                  {u.id === currentUser?.id
                    ? "Current Admin"
                    : u.role === "admin"
                    ? "Demote to Candidate"
                    : "Promote to Admin"}
                </button>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
