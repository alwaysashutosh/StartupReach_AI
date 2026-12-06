import React, { useEffect, useState } from "react";
import { api } from "../api/client.js";

function countWords(text) {
  const matches = (text || "").trim().match(/\S+/g);
  return matches ? matches.length : 0;
}

export default function EmailStudioPage({ initialContext, onClearInitialContext, userEmail, onOpenTracker }) {
  const [sourceMode, setSourceMode] = useState("discovered");
  const [oppSearch, setOppSearch] = useState("");
  const [opportunities, setOpportunities] = useState([]);
  const [oppsLoading, setOppsLoading] = useState(true);

  const [selectedOppId, setSelectedOppId] = useState("");
  const [selectedCompany, setSelectedCompany] = useState(null);
  const [contacts, setContacts] = useState([]);
  const [selectedContactId, setSelectedContactId] = useState("");
  const [recipientEmail, setRecipientEmail] = useState("");
  const [customFocus, setCustomFocus] = useState("");
  const [variant, setVariant] = useState(0);

  const [activeDraftId, setActiveDraftId] = useState(null);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [generationMethod, setGenerationMethod] = useState("structured_personalization_v1");
  const [draftStatus, setDraftStatus] = useState("Draft");
  const [warnings, setWarnings] = useState([]);

  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [sendingTest, setSendingTest] = useState(false);
  const [followUpDate, setFollowUpDate] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [error, setError] = useState("");

  const [drafts, setDrafts] = useState([]);
  const [draftsLoading, setDraftsLoading] = useState(true);

  // Load saved drafts
  async function loadDrafts() {
    setDraftsLoading(true);
    try {
      const res = await api.listDrafts();
      setDrafts(res.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setDraftsLoading(false);
    }
  }

  useEffect(() => {
    loadDrafts();
  }, []);

  // Load opportunities based on sourceMode / search
  useEffect(() => {
    let active = true;
    setOppsLoading(true);
    const loader =
      sourceMode === "saved"
        ? api.listSavedOpportunities()
        : api.listOpportunities({ q: oppSearch, limit: 50 });

    loader
      .then((res) => {
        if (!active) return;
        const items = res.items || [];
        setOpportunities(items);
        if (!selectedOppId && items.length > 0 && !initialContext?.opportunityId) {
          setSelectedOppId(items[0].id);
        }
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setOppsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [sourceMode, oppSearch]);

  // Apply deep-link context from Discover / Companies / Contacts
  useEffect(() => {
    if (!initialContext) return;
    async function applyContext() {
      setError("");
      setStatusMsg("");
      try {
        if (initialContext.opportunityId) {
          setSelectedOppId(initialContext.opportunityId);
        } else if (initialContext.companyId) {
          const detail = await api.getCompany(initialContext.companyId);
          if (detail.opportunities?.length > 0) {
            setOpportunities((prev) => {
              const existingIds = new Set(prev.map((p) => p.id));
              const merged = [...prev];
              detail.opportunities.forEach((o) => {
                if (!existingIds.has(o.id)) merged.unshift(o);
              });
              return merged;
            });
            setSelectedOppId(detail.opportunities[0].id);
          }
        }
        if (initialContext.contactId) {
          setSelectedContactId(initialContext.contactId);
        }
      } catch (err) {
        setError(err.message);
      } finally {
        onClearInitialContext?.();
      }
    }
    applyContext();
  }, [initialContext]);

  // Load company + hiring contacts when opportunity changes
  useEffect(() => {
    const opp = opportunities.find((o) => o.id === selectedOppId);
    if (!opp) return;
    let active = true;

    api
      .getCompany(opp.company_id)
      .then((detail) => {
        if (!active) return;
        setSelectedCompany(detail.company);
        const cts = detail.contacts || [];
        setContacts(cts);
        const preferredContact =
          cts.find((c) => c.id === selectedContactId) || cts[0] || null;
        if (preferredContact) {
          setSelectedContactId(preferredContact.id);
          setRecipientEmail(preferredContact.normalized_email);
        } else {
          setSelectedContactId("");
          setRecipientEmail("");
        }
      })
      .catch((err) => {
        if (active) setError(err.message);
      });

    return () => {
      active = false;
    };
  }, [selectedOppId, opportunities]);

  function handleSelectContact(contactId) {
    setSelectedContactId(contactId);
    const ct = contacts.find((c) => c.id === contactId);
    if (ct) {
      setRecipientEmail(ct.normalized_email);
    }
  }

  async function handleGenerate(nextVariant = 0) {
    if (!selectedOppId) {
      setError("Please select an opportunity first.");
      return;
    }
    setError("");
    setStatusMsg("");
    setGenerating(true);
    try {
      const res = await api.generateEmail({
        opportunity_id: selectedOppId,
        contact_id: selectedContactId || null,
        recipient_email: recipientEmail.trim() || null,
        variant: nextVariant,
        custom_focus: customFocus.trim(),
      });
      setSubject(res.subject);
      setBody(res.body);
      setRecipientEmail(res.recipient_email);
      setGenerationMethod(res.generation_method);
      setWarnings(res.warnings || []);
      setVariant(nextVariant);
      if (!activeDraftId) {
        setDraftStatus("Draft");
      }
      setStatusMsg(
        `Generated ${res.word_count}-word personalized draft using ${res.generation_method}. Review and edit before saving.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setGenerating(false);
    }
  }

  async function handleSaveDraft(e) {
    e.preventDefault();
    if (!selectedOppId || !selectedCompany) {
      setError("Select an opportunity before saving a draft.");
      return;
    }
    setError("");
    setStatusMsg("");
    setSaving(true);
    try {
      let saved;
      if (activeDraftId) {
        saved = await api.updateDraft(activeDraftId, {
          contact_id: selectedContactId || null,
          recipient_email: recipientEmail.trim(),
          subject: subject.trim(),
          body: body.trim(),
          status: draftStatus,
        });
        setStatusMsg("Draft updated in MongoDB.");
      } else {
        saved = await api.createDraft({
          company_id: selectedCompany.id,
          opportunity_id: selectedOppId,
          contact_id: selectedContactId || null,
          recipient_email: recipientEmail.trim(),
          subject: subject.trim(),
          body: body.trim(),
          generation_method: generationMethod,
          status: draftStatus,
        });
        setActiveDraftId(saved.id);
        setStatusMsg("Draft saved to MongoDB.");
      }
      setDraftStatus(saved.status);
      setWarnings(saved.warnings || []);
      await loadDrafts();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleReopenDraft(draft) {
    setError("");
    setStatusMsg("");
    setActiveDraftId(draft.id);
    setSelectedOppId(draft.opportunity_id);
    setSelectedContactId(draft.contact_id || "");
    setRecipientEmail(draft.recipient_email);
    setSubject(draft.subject);
    setBody(draft.body);
    setGenerationMethod(draft.generation_method);
    setDraftStatus(draft.status);
    setWarnings(draft.warnings || []);

    // Ensure opportunity is in list if not already loaded
    if (!opportunities.some((o) => o.id === draft.opportunity_id)) {
      try {
        const detail = await api.getCompany(draft.company_id);
        setSelectedCompany(detail.company);
        setContacts(detail.contacts || []);
        setOpportunities((prev) => [...(detail.opportunities || []), ...prev]);
      } catch (err) {
        setError(err.message);
      }
    }
    setStatusMsg(`Reopened saved draft for ${draft.company_name} (${draft.role}).`);
  }

  async function handleDeleteDraft(draftId) {
    setError("");
    try {
      await api.deleteDraft(draftId);
      if (activeDraftId === draftId) {
        setActiveDraftId(null);
        setSubject("");
        setBody("");
        setDraftStatus("Draft");
      }
      await loadDrafts();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSendTest(targetDraftId = activeDraftId) {
    if (!targetDraftId) {
      setError("Save the draft first before sending a test email.");
      return;
    }
    setError("");
    setStatusMsg("");
    setSendingTest(true);
    try {
      const res = await api.sendDraftTest(targetDraftId, {
        follow_up_date: followUpDate || null,
      });
      setStatusMsg(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setSendingTest(false);
    }
  }

  function handleResetNew() {
    setActiveDraftId(null);
    setSubject("");
    setBody("");
    setDraftStatus("Draft");
    setWarnings([]);
    setStatusMsg("");
    setError("");
  }

  const wordCount = countWords(body);
  const selectedContact = contacts.find((c) => c.id === selectedContactId) || null;

  return (
    <div>
      <div className="status-banner" style={{ marginBottom: 16 }}>
        <strong>Safe Test Sending Only:</strong> External sending to real founders, HR, or recruiters is disabled. Test emails are delivered strictly to your own registered email (<strong>{userEmail}</strong>) and logged in Outreach Tracker.
      </div>

      {error && <div className="error">{error}</div>}
      {statusMsg && <div className="status-banner ok" style={{ marginBottom: 14 }}>{statusMsg}</div>}

      <div className="card">
        <div className="row-between" style={{ marginBottom: 12 }}>
          <div>
            <h2 style={{ margin: 0 }}>AI Cold Email Studio</h2>
            <p className="muted" style={{ margin: "4px 0 0" }}>
              Choose an opportunity and hiring contact, generate a concise grounded outreach email, edit, and save drafts.
            </p>
          </div>
          {activeDraftId && (
            <button type="button" className="secondary" onClick={handleResetNew}>
              + Start New Draft
            </button>
          )}
        </div>

        <div className="grid-2">
          <div>
            <div className="row-between" style={{ marginBottom: 6 }}>
              <label style={{ fontWeight: 600 }}>1. Opportunity Source</label>
              <div style={{ display: "flex", gap: 6 }}>
                <button
                  type="button"
                  className={sourceMode === "discovered" ? "" : "secondary"}
                  style={{ padding: "4px 10px", fontSize: 13 }}
                  onClick={() => setSourceMode("discovered")}
                >
                  All / Search
                </button>
                <button
                  type="button"
                  className={sourceMode === "saved" ? "" : "secondary"}
                  style={{ padding: "4px 10px", fontSize: 13 }}
                  onClick={() => setSourceMode("saved")}
                >
                  Saved Only
                </button>
              </div>
            </div>

            {sourceMode === "discovered" && (
              <input
                placeholder="Filter opportunities by company or role..."
                value={oppSearch}
                onChange={(e) => setOppSearch(e.target.value)}
              />
            )}

            {oppsLoading ? (
              <p className="muted">Loading opportunities...</p>
            ) : opportunities.length === 0 ? (
              <p className="muted">
                {sourceMode === "saved"
                  ? "No saved opportunities yet. Save opportunities in Discover Opportunities or switch to All / Search."
                  : "No opportunities match your search."}
              </p>
            ) : (
              <select
                value={selectedOppId}
                onChange={(e) => {
                  setSelectedOppId(e.target.value);
                  setSelectedContactId("");
                }}
              >
                {opportunities.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.company_name} — {o.role} ({o.location || "Unspecified"})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div>
            <label style={{ fontWeight: 600 }}>2. Hiring Contact ({contacts.length} found)</label>
            {contacts.length > 0 ? (
              <select
                value={selectedContactId}
                onChange={(e) => handleSelectContact(e.target.value)}
              >
                {contacts.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.email} [{c.contact_type} · {c.verification_status}]
                  </option>
                ))}
              </select>
            ) : (
              <p className="muted" style={{ marginTop: 8 }}>
                No contact listed for this company in CSV. Enter a valid email below if known.
              </p>
            )}

            <label>
              Recipient Email
              <input
                type="email"
                required
                value={recipientEmail}
                onChange={(e) => setRecipientEmail(e.target.value)}
                placeholder="hiring@company.com"
              />
            </label>
          </div>
        </div>

        {selectedContact && (
          <div className="chip-row" style={{ marginBottom: 10 }}>
            <span className="badge">{selectedContact.contact_type}</span>
            <span className="badge warn">{selectedContact.verification_status}</span>
            <span className="muted" style={{ fontSize: 12 }}>
              Source: {selectedContact.source}
            </span>
          </div>
        )}

        <div className="grid-2" style={{ alignItems: "end" }}>
          <label style={{ margin: 0 }}>
            Optional Focus Note (e.g., project or angle to emphasize)
            <input
              value={customFocus}
              onChange={(e) => setCustomFocus(e.target.value)}
              placeholder="Highlight my FastAPI and PyMuPDF project"
            />
          </label>
          <div style={{ display: "flex", gap: 10, marginBottom: 12 }}>
            <button
              type="button"
              disabled={generating || !selectedOppId}
              onClick={() => handleGenerate(0)}
            >
              {generating ? "Generating..." : "Generate Email"}
            </button>
            <button
              type="button"
              className="secondary"
              disabled={generating || !selectedOppId}
              onClick={() => handleGenerate(variant + 1)}
            >
              Regenerate
            </button>
          </div>
        </div>
      </div>

      {warnings.length > 0 && (
        <div className="status-banner warn" style={{ marginBottom: 14 }}>
          <strong>Quality Controls:</strong> {warnings.join(" ")}
        </div>
      )}

      <form onSubmit={handleSaveDraft} className="card">
        <div className="row-between" style={{ marginBottom: 10 }}>
          <h3 style={{ margin: 0 }}>
            {activeDraftId ? "Edit Saved Draft" : "Draft Editor"}
          </h3>
          <div className="chip-row">
            <span className={`badge ${wordCount >= 110 && wordCount <= 190 ? "ok" : "warn"}`}>
              {wordCount} words (target 120–180)
            </span>
            <span className="badge">{generationMethod}</span>
          </div>
        </div>

        <label>
          Subject
          <input
            required
            value={subject}
            onChange={(e) => {
              setSubject(e.target.value);
              if (activeDraftId && draftStatus === "Draft") setDraftStatus("Edited");
            }}
            placeholder="Generate an email or write a subject line..."
          />
        </label>

        <label>
          Email Body
          <textarea
            required
            rows={11}
            value={body}
            onChange={(e) => {
              setBody(e.target.value);
              if (activeDraftId && draftStatus === "Draft") setDraftStatus("Edited");
            }}
            placeholder="Click 'Generate Email' above to compose a personalized draft grounded in your profile..."
          />
        </label>

        <div className="row-between">
          <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
            <label style={{ margin: 0, fontWeight: 600 }}>Status:</label>
            <select
              style={{ width: "auto", margin: 0 }}
              value={draftStatus}
              onChange={(e) => setDraftStatus(e.target.value)}
            >
              <option value="Draft">Draft</option>
              <option value="Edited">Edited</option>
              <option value="Ready for review">Ready for review</option>
            </select>
            <label style={{ margin: 0, fontWeight: 600 }}>Follow-up:</label>
            <input
              type="date"
              style={{ width: "auto", margin: 0 }}
              value={followUpDate}
              onChange={(e) => setFollowUpDate(e.target.value)}
            />
          </div>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button type="submit" disabled={saving || !subject.trim() || !body.trim() || !recipientEmail.trim()}>
              {saving ? "Saving..." : activeDraftId ? "Update Draft" : "Save Draft"}
            </button>
            {activeDraftId && (
              <button
                type="button"
                className="secondary"
                disabled={sendingTest}
                onClick={() => handleSendTest(activeDraftId)}
              >
                {sendingTest ? "Sending Test..." : `Send Test to ${userEmail}`}
              </button>
            )}
            {onOpenTracker && (
              <button type="button" className="secondary" onClick={onOpenTracker}>
                Open Tracker
              </button>
            )}
          </div>
        </div>
      </form>

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Saved Email Drafts ({drafts.length})</h3>
        {draftsLoading ? (
          <p className="muted">Loading saved drafts...</p>
        ) : drafts.length === 0 ? (
          <p className="muted">No saved drafts yet. Generate an email above and click Save Draft.</p>
        ) : (
          drafts.map((d) => (
            <div className="company-row" key={d.id}>
              <div>
                <div className="chip-row">
                  <strong>{d.subject}</strong>
                  <span className={`badge ${d.status === "Ready for review" ? "ok" : ""}`}>
                    {d.status}
                  </span>
                  <span className="badge">{d.word_count} words</span>
                </div>
                <div className="muted" style={{ marginTop: 4 }}>
                  {d.company_name} · {d.role} · To: <strong>{d.recipient_email}</strong>
                </div>
                <div className="muted" style={{ fontSize: 12 }}>
                  Updated: {new Date(d.updated_at).toLocaleString()}
                </div>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  className="secondary"
                  disabled={sendingTest}
                  onClick={() => handleSendTest(d.id)}
                >
                  Send Test to Self
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => handleReopenDraft(d)}
                >
                  Reopen / Edit
                </button>
                <button
                  type="button"
                  className="danger-link"
                  onClick={() => handleDeleteDraft(d.id)}
                >
                  Delete
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
