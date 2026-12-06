const TOKEN_KEY = "startupreach_jwt";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

function toQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "" && v !== false) {
      qs.set(k, String(v));
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : "";
}

async function request(path, options = {}) {
  const token = getToken();
  const isFormData = options.body instanceof FormData;
  const headers = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d) => d.msg).join(", ")
      : data.detail;
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  health: () => request("/api/health"),
  register: (payload) =>
    request("/api/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) =>
    request("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  me: () => request("/api/auth/me"),
  getProfile: () => request("/api/profile"),
  saveProfile: (payload) =>
    request("/api/profile", { method: "PUT", body: JSON.stringify(payload) }),
  uploadResume: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/api/profile/resume", { method: "POST", body: formData });
  },

  // Phase 3: Discovery, Matching, Companies & Hiring Contacts
  getMatches: (params = {}) => request(`/api/matches${toQuery(params)}`),
  listCompanies: (params = {}) => request(`/api/companies${toQuery(params)}`),
  getCompany: (id) => request(`/api/companies/${encodeURIComponent(id)}`),
  listOpportunities: (params = {}) => request(`/api/opportunities${toQuery(params)}`),
  saveOpportunity: (id) =>
    request(`/api/opportunities/${encodeURIComponent(id)}/save`, { method: "POST" }),
  unsaveOpportunity: (id) =>
    request(`/api/opportunities/${encodeURIComponent(id)}/save`, { method: "DELETE" }),
  listContacts: (params = {}) => request(`/api/contacts${toQuery(params)}`),
  saveContact: (id) =>
    request(`/api/contacts/${encodeURIComponent(id)}/save`, { method: "POST" }),
  unsaveContact: (id) =>
    request(`/api/contacts/${encodeURIComponent(id)}/save`, { method: "DELETE" }),

  // Phase 4: Personalized Cold Email Studio & Drafts
  listSavedOpportunities: () => request("/api/opportunities/saved?limit=100"),
  generateEmail: (payload) =>
    request("/api/emails/generate", { method: "POST", body: JSON.stringify(payload) }),
  listDrafts: (params = {}) => request(`/api/emails/drafts${toQuery(params)}`),
  createDraft: (payload) =>
    request("/api/emails/drafts", { method: "POST", body: JSON.stringify(payload) }),
  updateDraft: (id, payload) =>
    request(`/api/emails/drafts/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  deleteDraft: (id) =>
    request(`/api/emails/drafts/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // Phase 5: Controlled Test Sending & Outreach Tracker
  sendDraftTest: (id, payload = {}) =>
    request(`/api/emails/drafts/${encodeURIComponent(id)}/send-test`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listOutreach: (params = {}) => request(`/api/outreach${toQuery(params)}`),
  updateOutreach: (id, payload) =>
    request(`/api/outreach/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteOutreach: (id) =>
    request(`/api/outreach/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // Admin Operations & Curation
  adminOverview: () => request("/api/admin/overview"),
  adminUsers: () => request("/api/admin/users"),
  adminUpdateUserRole: (userId, role) =>
    request(`/api/admin/users/${encodeURIComponent(userId)}/role`, {
      method: "PATCH",
      body: JSON.stringify({ role }),
    }),
  adminCompanies: (params = {}) => request(`/api/admin/companies${toQuery(params)}`),
  adminUpdateCompany: (companyId, payload) =>
    request(`/api/admin/companies/${encodeURIComponent(companyId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  adminContacts: (params = {}) => request(`/api/admin/contacts${toQuery(params)}`),
  adminUpdateContact: (contactId, payload) =>
    request(`/api/admin/contacts/${encodeURIComponent(contactId)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  adminCheckContactDomain: (contactId) =>
    request(`/api/admin/contacts/${encodeURIComponent(contactId)}/check-domain`, {
      method: "POST",
    }),
  adminIngestCsv: (dryRun = true) =>
    request(`/api/admin/ingest-csv?dry_run=${dryRun ? "true" : "false"}`, {
      method: "POST",
    }),
};
