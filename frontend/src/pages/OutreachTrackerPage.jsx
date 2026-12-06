import React, { useEffect, useState } from "react";
import { api } from "../api/client.js";
import LoadingSkeleton from "../components/LoadingSkeleton.jsx";

const STATUS_OPTIONS = [
  "Test Sent",
  "Follow-up Due",
  "Follow-up Scheduled",
  "Replied",
  "Archived",
];

function statusBadgeClass(st) {
  if (st === "Replied") return "ok";
  if (st === "Follow-up Due") return "warn";
  return "";
}

export default function OutreachTrackerPage({ onGoToStudio }) {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [statusCounts, setStatusCounts] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [expandedId, setExpandedId] = useState(null);
  const [edits, setEdits] = useState({});
  const [savingId, setSavingId] = useState(null);

  async function loadOutreach() {
    setLoading(true);
    setError("");
    try {
      const res = await api.listOutreach({
        q,
        status: statusFilter,
      });
      const list = res.items || [];
      setItems(list);
      setTotal(res.total || 0);
      setStatusCounts(res.status_counts || {});
      const initialEdits = {};
      list.forEach((item) => {
        initialEdits[item.id] = {
          status: item.status,
          follow_up_date: item.follow_up_date || "",
          notes: item.notes || "",
        };
      });
      setEdits(initialEdits);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadOutreach();
  }, [q, statusFilter]);

  async function handleSaveUpdate(id) {
    const patch = edits[id];
    if (!patch) return;
    setSavingId(id);
    setError("");
    setNotice("");
    try {
      const updated = await api.updateOutreach(id, patch);
      setItems((prev) => prev.map((it) => (it.id === id ? updated : it)));
      setNotice(`Updated tracking record for ${updated.company_name}.`);
      // Refresh counts
      const refreshed = await api.listOutreach({ q, status: statusFilter });
      setStatusCounts(refreshed.status_counts || {});
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingId(null);
    }
  }

  async function handleDelete(id) {
    setError("");
    setNotice("");
    try {
      await api.deleteOutreach(id);
      await loadOutreach();
    } catch (err) {
      setError(err.message);
    }
  }

  const totalAll = Object.values(statusCounts).reduce((a, b) => a + b, 0);

  return (
    <div>
      <div className="status-banner" style={{ marginBottom: 16 }}>
        <strong>Outreach &amp; Follow-up Tracker:</strong> All test sends are strictly restricted to your own registered email address. Track follow-ups, replies, and personal notes here.
      </div>

      <div className="grid-3" style={{ marginBottom: 16 }}>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted">Total Tracked</div>
          <h2 style={{ margin: "4px 0" }}>{totalAll}</h2>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted">Test Sent / Follow-up</div>
          <h2 style={{ margin: "4px 0" }}>
            {(statusCounts["Test Sent"] || 0) +
              (statusCounts["Follow-up Scheduled"] || 0) +
              (statusCounts["Follow-up Due"] || 0)}
          </h2>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="muted">Replied</div>
          <h2 style={{ margin: "4px 0" }}>{statusCounts["Replied"] || 0}</h2>
        </div>
      </div>

      <div className="card">
        <div className="row-between" style={{ marginBottom: 12 }}>
          <div>
            <h2 style={{ margin: 0 }}>Outreach Pipeline ({total})</h2>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Update statuses, schedule follow-up dates, and keep notes per company.
            </p>
          </div>
          <button type="button" className="secondary" onClick={onGoToStudio}>
            Go to Email Studio
          </button>
        </div>

        <div className="filter-grid">
          <input
            placeholder="Search company, role, or intended email..."
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            {STATUS_OPTIONS.map((st) => (
              <option key={st} value={st}>
                {st} ({statusCounts[st] || 0})
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && <div className="error">{error}</div>}
      {notice && <div className="status-banner ok" style={{ marginBottom: 14 }}>{notice}</div>}

      {loading ? (
        <LoadingSkeleton count={3} />
      ) : items.length === 0 ? (
        <div className="card">
          <p className="muted" style={{ margin: 0 }}>
            No outreach records yet. Save a draft in Email Studio and click <strong>Send Test to My Email</strong> to log your first test outreach.
          </p>
        </div>
      ) : (
        items.map((item) => {
          const draftEdit = edits[item.id] || {
            status: item.status,
            follow_up_date: item.follow_up_date || "",
            notes: item.notes || "",
          };
          return (
            <div className="card card-interactive" key={item.id}>
              <div className="row-between">
                <div>
                  <div className="chip-row">
                    <h3 style={{ margin: 0 }}>{item.company_name} — {item.role}</h3>
                    <span className={`badge ${statusBadgeClass(item.status)}`}>{item.status}</span>
                    <span className={`badge ${item.delivery_mode === "smtp_sent" ? "ok" : "warn"}`}>
                      {item.delivery_mode === "smtp_sent" ? "SMTP Test Sent" : "Simulated Test Log"}
                    </span>
                  </div>
                  <div className="muted" style={{ marginTop: 4, fontSize: 13 }}>
                    Intended contact: <strong>{item.intended_contact_email}</strong> ({item.contact_type}) · Delivered only to:{" "}
                    <strong>{item.delivered_to_email}</strong> · {new Date(item.sent_at).toLocaleString()}
                  </div>
                </div>

                <div style={{ display: "flex", gap: 8 }}>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => setExpandedId(expandedId === item.id ? null : item.id)}
                  >
                    {expandedId === item.id ? "Hide Email" : "View Email"}
                  </button>
                  <button
                    type="button"
                    className="danger-link"
                    onClick={() => handleDelete(item.id)}
                  >
                    Delete
                  </button>
                </div>
              </div>

              {expandedId === item.id && (
                <div className="subcard" style={{ marginTop: 12 }}>
                  <div><strong>Subject:</strong> {item.subject}</div>
                  <pre className="preview-box">
                    {item.body}
                  </pre>
                </div>
              )}

              <div className="grid-3" style={{ marginTop: 14, alignItems: "end" }}>
                <label style={{ margin: 0 }}>
                  Status
                  <select
                    style={{ marginBottom: 0 }}
                    value={draftEdit.status}
                    onChange={(e) =>
                      setEdits({
                        ...edits,
                        [item.id]: { ...draftEdit, status: e.target.value },
                      })
                    }
                  >
                    {STATUS_OPTIONS.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </select>
                </label>

                <label style={{ margin: 0 }}>
                  Follow-up Date
                  <input
                    type="date"
                    style={{ marginBottom: 0 }}
                    value={draftEdit.follow_up_date}
                    onChange={(e) =>
                      setEdits({
                        ...edits,
                        [item.id]: { ...draftEdit, follow_up_date: e.target.value },
                      })
                    }
                  />
                </label>

                <label style={{ margin: 0 }}>
                  Follow-up Notes
                  <input
                    style={{ marginBottom: 0 }}
                    placeholder="e.g., Follow up after 4 days"
                    value={draftEdit.notes}
                    onChange={(e) =>
                      setEdits({
                        ...edits,
                        [item.id]: { ...draftEdit, notes: e.target.value },
                      })
                    }
                  />
                </label>
              </div>

              <div style={{ marginTop: 12 }}>
                <button
                  type="button"
                  disabled={savingId === item.id}
                  onClick={() => handleSaveUpdate(item.id)}
                >
                  {savingId === item.id ? "Saving..." : "Save Update"}
                </button>
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}
