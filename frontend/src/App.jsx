import React, { useEffect, useState } from "react";
import { api, clearToken, getToken, setToken } from "./api/client.js";
import AdminPage from "./pages/AdminPage.jsx";
import CompaniesPage from "./pages/CompaniesPage.jsx";
import ContactsPage from "./pages/ContactsPage.jsx";
import DiscoverPage from "./pages/DiscoverPage.jsx";
import EmailStudioPage from "./pages/EmailStudioPage.jsx";
import LandingPage, { AuthModal, BrandedNotFound, LegalModal } from "./pages/LandingPage.jsx";
import OutreachTrackerPage from "./pages/OutreachTrackerPage.jsx";
import ProfilePage from "./pages/ProfilePage.jsx";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function App() {
  const [health, setHealth] = useState(null);
  const [user, setUser] = useState(null);
  const [activeTab, setActiveTab] = useState("discover");
  const [selectedCompanyId, setSelectedCompanyId] = useState(null);
  const [emailContext, setEmailContext] = useState(null);

  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [mode, setMode] = useState("register");
  const [form, setForm] = useState({ full_name: "", email: "", password: "" });
  const [authSubmitting, setAuthSubmitting] = useState(false);
  const [legalModal, setLegalModal] = useState(null);
  const [error, setError] = useState("");
  const [pathname, setPathname] = useState(() => window.location.pathname);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ status: "offline" }));
    if (getToken()) {
      api
        .me()
        .then(setUser)
        .catch(() => clearToken());
    }
  }, []);

  function openAuth(nextMode) {
    setError("");
    setMode(nextMode);
    setAuthModalOpen(true);
  }

  async function handleAuth(e) {
    e.preventDefault();
    setError("");

    const email = form.email.trim();
    if (mode === "register" && !form.full_name.trim()) {
      setError("Enter your full name to create an account.");
      return;
    }
    if (!EMAIL_PATTERN.test(email)) {
      setError("Enter a valid email address.");
      return;
    }
    if (form.password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }

    setAuthSubmitting(true);
    try {
      const res =
        mode === "register"
          ? await api.register({ ...form, email })
          : await api.login({ email, password: form.password });
      setToken(res.access_token);
      setUser(res.user);
      setAuthModalOpen(false);
      setActiveTab(mode === "register" ? "profile" : "discover");
    } catch (err) {
      setError(err.message);
    } finally {
      setAuthSubmitting(false);
    }
  }

  function inspectCompany(companyId) {
    setSelectedCompanyId(companyId);
    setActiveTab("companies");
  }

  function startEmailDraft(ctx) {
    setEmailContext(ctx);
    setActiveTab("studio");
  }

  if (pathname !== "/" && pathname !== "/index.html") {
    return (
      <BrandedNotFound
        onReturnHome={() => {
          window.history.pushState({}, "", "/");
          setPathname("/");
        }}
      />
    );
  }

  if (!user) {
    return (
      <>
        <LandingPage onOpenAuth={openAuth} onOpenLegal={setLegalModal} />
        {authModalOpen && (
          <AuthModal
            mode={mode}
            onChangeMode={(next) => {
              setError("");
              setMode(next);
            }}
            form={form}
            onChangeForm={setForm}
            error={error}
            submitting={authSubmitting}
            onSubmit={handleAuth}
            onClose={() => setAuthModalOpen(false)}
          />
        )}
        <LegalModal kind={legalModal} onClose={() => setLegalModal(null)} />
      </>
    );
  }

  return (
    <div className="app-shell">
      <div className="kg-backdrop" aria-hidden="true" />
      <div className="kg-grain" aria-hidden="true" />
      <div className="kg-vignette" aria-hidden="true" />

      <div className="app-foreground">
        <header className="topbar">
          <div className="brand">
            <svg viewBox="0 0 36 36" width="26" height="26" fill="none" aria-hidden="true">
              <circle cx="18" cy="18" r="9" fill="#e0231c" fillOpacity="0.9" />
              <path d="M5 13h26M9 23h18M18 6v24" stroke="#dfe7e0" strokeWidth="1.4" />
            </svg>
            <span>StartupReach AI</span>
          </div>
          <div style={{ display: "flex", gap: "10px", alignItems: "center", flexWrap: "wrap" }}>
            <nav className="app-nav" aria-label="Workspace navigation">
              <button
                type="button"
                className={`nav-tab ${activeTab === "discover" ? "active" : ""}`}
                onClick={() => setActiveTab("discover")}
              >
                Discover Opportunities
              </button>
              <button
                type="button"
                className={`nav-tab ${activeTab === "companies" ? "active" : ""}`}
                onClick={() => setActiveTab("companies")}
              >
                Company Directory
              </button>
              <button
                type="button"
                className={`nav-tab ${activeTab === "contacts" ? "active" : ""}`}
                onClick={() => setActiveTab("contacts")}
              >
                Hiring Contacts
              </button>
              <button
                type="button"
                className={`nav-tab ${activeTab === "studio" ? "active" : ""}`}
                onClick={() => setActiveTab("studio")}
              >
                Email Studio
              </button>
              <button
                type="button"
                className={`nav-tab ${activeTab === "outreach" ? "active" : ""}`}
                onClick={() => setActiveTab("outreach")}
              >
                Outreach Tracker
              </button>
              <button
                type="button"
                className={`nav-tab ${activeTab === "profile" ? "active" : ""}`}
                onClick={() => setActiveTab("profile")}
              >
                Profile &amp; Resume
              </button>
              {user.role === "admin" && (
                <button
                  type="button"
                  className={`nav-tab ${activeTab === "admin" ? "active" : ""}`}
                  onClick={() => setActiveTab("admin")}
                >
                  Admin
                </button>
              )}
            </nav>

            {health && (
              <span className={`badge ${health.database_connected ? "ok" : "warn"}`}>
                {health.database_connected ? "MongoDB Connected" : "DB Not Connected"}
              </span>
            )}
            {user.role === "admin" && <span className="badge ok">Admin</span>}
            <span className="muted mono" style={{ fontSize: 12 }}>{user.email}</span>
            <button
              className="secondary"
              onClick={() => {
                clearToken();
                setUser(null);
              }}
            >
              Logout
            </button>
          </div>
        </header>

        <main className="container">
          {error && <div className="error">{error}</div>}

          <div className="page-transition" key={activeTab}>
            {activeTab === "discover" ? (
              <DiscoverPage
                onInspectCompany={inspectCompany}
                onGoToProfile={() => setActiveTab("profile")}
                onDraftEmail={startEmailDraft}
              />
            ) : activeTab === "companies" ? (
              <CompaniesPage
                selectedCompanyId={selectedCompanyId}
                onSelectCompanyId={setSelectedCompanyId}
                onDraftEmail={startEmailDraft}
              />
            ) : activeTab === "contacts" ? (
              <ContactsPage
                onInspectCompany={inspectCompany}
                onDraftEmail={startEmailDraft}
              />
            ) : activeTab === "studio" ? (
              <EmailStudioPage
                initialContext={emailContext}
                onClearInitialContext={() => setEmailContext(null)}
                userEmail={user.email}
                onOpenTracker={() => setActiveTab("outreach")}
              />
            ) : activeTab === "outreach" ? (
              <OutreachTrackerPage onGoToStudio={() => setActiveTab("studio")} />
            ) : activeTab === "admin" && user.role === "admin" ? (
              <AdminPage currentUser={user} />
            ) : (
              <ProfilePage user={user} />
            )}
          </div>
        </main>
      </div>
    </div>
  );
}
