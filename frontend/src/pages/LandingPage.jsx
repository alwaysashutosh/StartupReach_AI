import React, { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  CaretDown,
  X,
} from "@phosphor-icons/react";
import "../styles/landing.css";

const NAV_ITEMS = [
  { id: "gate", label: "Signal", alt: "469 Roles" },
  { id: "pathways", label: "Pillars", alt: "3 Engines" },
  { id: "pipeline", label: "Workflow", alt: "5 Steps" },
  { id: "faq", label: "FAQ", alt: "Answers" },
  { id: "closing", label: "Start", alt: "Upload" },
];

const HERO_CHIPS = [
  {
    num: "01",
    title: "Resume Parsing",
    desc: "PyMuPDF extracts skills, projects & education.",
    target: "pathways",
  },
  {
    num: "02",
    title: "Weighted Match",
    desc: "Five-factor 0–100 score with full reasoning.",
    target: "gate",
  },
  {
    num: "03",
    title: "Contact Index",
    desc: "451 contacts labeled conservatively by role.",
    target: "pipeline",
  },
  {
    num: "04",
    title: "Email Studio",
    desc: "Grounded 120–180 word drafts, never auto-sent.",
    target: "closing",
  },
];

const PILLAR_CARDS = [
  {
    idx: "01 / 03",
    label: "Resume Intelligence",
    sub: "PyMuPDF + Local NLP",
    detail:
      "Validate PDFs up to 5 MB, extract education, graduation batch, skills, experience & projects, and edit every field before saving.",
    glowStyle: { right: "-30px", top: "-20px" },
  },
  {
    idx: "02 / 03",
    label: "Weighted Matching",
    sub: "30 · 25 · 20 · 15 · 10",
    detail:
      "Rank 469 roles across skills, role relevance, experience, career interests, and location with explicit matching and missing skills.",
    glowStyle: { left: "35%", top: "24%" },
  },
  {
    idx: "03 / 03",
    label: "Email Studio",
    sub: "Zero Paid AI APIs",
    detail:
      "Generate tailored 120–180 word outreach grounded strictly in your confirmed profile and verified company records.",
    glowStyle: { left: "-20px", bottom: "10%" },
  },
];

const WORKFLOW_ROWS = [
  {
    k: "01",
    title: "Upload PDF Resume",
    desc: "Private PyMuPDF extraction with file type, size, and readable-text validation.",
    metric: "PyMuPDF",
  },
  {
    k: "02",
    title: "Confirm Candidate Profile",
    desc: "Review extracted college, graduation year, skills, projects, and preferred locations.",
    metric: "Editable",
  },
  {
    k: "03",
    title: "Discover & Rank Roles",
    desc: "Filter 469 openings across 448 companies by match score, batch, compensation & city.",
    metric: "0–100 Score",
  },
  {
    k: "04",
    title: "Inspect Hiring Contacts",
    desc: "Search 451 contacts categorized honestly as HR, Recruiter, Careers, General, or Unknown.",
    metric: "451 Contacts",
  },
  {
    k: "05",
    title: "Craft & Save Outreach",
    desc: "Compose concise, non-generic drafts adapted to contact category with full draft history.",
    metric: "120–180w",
  },
];

const FAQS = [
  {
    q: "How does StartupReach AI score and rank opportunities?",
    a: "Each opportunity is scored 0–100 across five explicit weights: Technical Skills (30%), Role Relevance (25%), Experience & Batch Fit (20%), Career Interests (15%), and Location Preference (10%). Missing profile fields receive 0 rather than an inflated default.",
  },
  {
    q: "Do I need any paid AI API keys?",
    a: "No. Resume parsing uses PyMuPDF plus deterministic Python rules, matching runs locally, and Email Studio composes grounded drafts locally with zero paid API dependency.",
  },
  {
    q: "How are hiring contacts categorized and verified?",
    a: "Contacts are normalized to lowercase and classified strictly from available evidence into HR, Recruiter, Careers, General company contact, or Unknown. Syntax validity never claims mailbox deliverability.",
  },
  {
    q: "Will StartupReach AI email real companies automatically?",
    a: "No. External email sending to real founders, recruiters, or companies is disabled. You review, edit, and store drafts securely inside your own account.",
  },
  {
    q: "How is my uploaded PDF resume stored?",
    a: "Uploaded PDFs are stored in a private user-scoped directory that is never publicly served, and extracted text is kept private in your MongoDB profile.",
  },
];

const TAGLINE_WORDS =
  "Stop sending blind resumes into crowded portals. Match your real skills to Indian startups and write grounded outreach that earns a reply.".split(
    " "
  );

function HorizonCanvas() {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frameId = null;
    let width = 0;
    let height = 0;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const draw = (t) => {
      ctx.clearRect(0, 0, width, height);
      const time = reduced ? 0 : t * 0.00025;

      // 1. Subtle glowing vermilion moon / orb in the upper-right sky
      const moonX = width * 0.76;
      const moonY = height * 0.22;
      const moonR = Math.min(width, height) * 0.085;
      const halo = ctx.createRadialGradient(moonX, moonY, moonR * 0.15, moonX, moonY, moonR * 3.4);
      halo.addColorStop(0, "rgba(255, 110, 82, 0.32)");
      halo.addColorStop(0.35, "rgba(224, 35, 28, 0.16)");
      halo.addColorStop(1, "rgba(5, 7, 10, 0)");
      ctx.fillStyle = halo;
      ctx.beginPath();
      ctx.arc(moonX, moonY, moonR * 3.4, 0, Math.PI * 2);
      ctx.fill();

      ctx.beginPath();
      ctx.arc(moonX, moonY, moonR, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(224, 35, 28, 0.18)";
      ctx.fill();
      ctx.strokeStyle = "rgba(255, 120, 92, 0.28)";
      ctx.lineWidth = 1;
      ctx.stroke();

      // 2. Startup-candidate network constellation nodes in upper sky
      const nodeCount = 26;
      const nodes = [];
      for (let i = 0; i < nodeCount; i += 1) {
        const nx = ((Math.sin(i * 12.9898) * 43758.5453) % 1 + 1) % 1;
        const ny = ((Math.sin(i * 78.233) * 19341.123) % 1 + 1) % 1;
        const x = nx * width + Math.sin(time * 2 + i) * 10;
        const y = ny * height * 0.66 + Math.cos(time * 1.6 + i) * 8;
        nodes.push({ x, y, r: (i % 3) + 1 });
      }

      ctx.lineWidth = 0.7;
      for (let i = 0; i < nodes.length; i += 1) {
        for (let j = i + 1; j < nodes.length; j += 1) {
          const dx = nodes[i].x - nodes[j].x;
          const dy = nodes[i].y - nodes[j].y;
          const dist = Math.hypot(dx, dy);
          if (dist < 170) {
            ctx.strokeStyle = `rgba(223, 231, 224, ${(1 - dist / 170) * 0.12})`;
            ctx.beginPath();
            ctx.moveTo(nodes[i].x, nodes[i].y);
            ctx.lineTo(nodes[j].x, nodes[j].y);
            ctx.stroke();
          }
        }
      }

      nodes.forEach((n, idx) => {
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.fillStyle = idx % 5 === 0 ? "rgba(255, 90, 60, 0.55)" : "rgba(223, 231, 224, 0.35)";
        ctx.fill();
      });

      // 3. Layered atmospheric ridge silhouettes with faint rim stroke
      const ridges = [
        { yBase: 0.64, amp: 34, freq: 0.0022, color: "rgba(18, 26, 32, 0.72)", rim: "rgba(223, 231, 224, 0.09)", speed: 0.5 },
        { yBase: 0.76, amp: 24, freq: 0.0034, color: "rgba(11, 16, 21, 0.86)", rim: "rgba(224, 35, 28, 0.12)", speed: 0.9 },
        { yBase: 0.87, amp: 16, freq: 0.0048, color: "rgba(5, 7, 10, 0.96)", rim: "rgba(223, 231, 224, 0.06)", speed: 1.3 },
      ];

      ridges.forEach((ridge, idx) => {
        ctx.beginPath();
        ctx.moveTo(0, height);
        for (let x = 0; x <= width + 20; x += 20) {
          const y =
            height * ridge.yBase +
            Math.sin(x * ridge.freq + time * ridge.speed + idx * 1.9) * ridge.amp +
            Math.cos(x * ridge.freq * 0.55 - idx) * (ridge.amp * 0.65);
          ctx.lineTo(x, y);
        }
        ctx.lineTo(width, height);
        ctx.closePath();
        ctx.fillStyle = ridge.color;
        ctx.fill();

        ctx.beginPath();
        for (let x = 0; x <= width + 20; x += 20) {
          const y =
            height * ridge.yBase +
            Math.sin(x * ridge.freq + time * ridge.speed + idx * 1.9) * ridge.amp +
            Math.cos(x * ridge.freq * 0.55 - idx) * (ridge.amp * 0.65);
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = ridge.rim;
        ctx.lineWidth = 1;
        ctx.stroke();
      });

      if (!reduced) {
        frameId = window.requestAnimationFrame(draw);
      }
    };

    resize();
    draw(0);
    window.addEventListener("resize", resize);
    return () => {
      window.removeEventListener("resize", resize);
      if (frameId !== null) window.cancelAnimationFrame(frameId);
    };
  }, []);

  return <canvas ref={canvasRef} className="kg-horizon-canvas" aria-hidden="true" />;
}

function Reveal({ children, className = "" }) {
  const ref = useRef(null);
  const [inView, setInView] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setInView(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setInView(true);
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12 }
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={ref} className={`kg-rv ${className}`} data-in={inView ? "true" : "false"}>
      {children}
    </div>
  );
}

function TaglineReveal() {
  const ref = useRef(null);
  const [litCount, setLitCount] = useState(0);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setLitCount(TAGLINE_WORDS.length);
      return;
    }
    let rafId = null;
    const update = () => {
      rafId = null;
      const rect = el.getBoundingClientRect();
      const vh = window.innerHeight || 800;
      const start = vh * 0.85;
      const end = vh * 0.25;
      const p = Math.min(1, Math.max(0, (start - rect.top) / (start - end)));
      setLitCount(Math.round(p * TAGLINE_WORDS.length));
    };
    const onScroll = () => {
      if (rafId === null) rafId = window.requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (rafId !== null) window.cancelAnimationFrame(rafId);
    };
  }, []);

  return (
    <section className="kg-tagline-sec" aria-label="Core tagline">
      <div className="kg-tagline-box" ref={ref}>
        <div className="kg-eyebrow" style={{ marginBottom: "18px" }}>
          <span className="kg-dot" /> Why StartupReach AI
        </div>
        <h2 className="kg-display kg-h-sec" style={{ textTransform: "none" }}>
          {TAGLINE_WORDS.map((word, idx) => (
            <span
              key={`${word}-${idx}`}
              className="kg-word"
              data-lit={idx < litCount ? "true" : "false"}
            >
              {word}
            </span>
          ))}
        </h2>
      </div>
    </section>
  );
}

export default function LandingPage({ onOpenAuth, onOpenLegal }) {
  const [navStuck, setNavStuck] = useState(false);
  const [navHide, setNavHide] = useState(false);
  const [activeSec, setActiveSec] = useState("hero");
  const [menuOpen, setMenuOpen] = useState(false);
  const [openFaq, setOpenFaq] = useState(0);

  useEffect(() => {
    let lastY = window.scrollY;
    let raf = null;

    const onScroll = () => {
      if (raf !== null) return;
      raf = window.requestAnimationFrame(() => {
        raf = null;
        const y = window.scrollY;
        setNavStuck(y > 32);
        if (!menuOpen && y > 160 && y > lastY + 8) {
          setNavHide(true);
        } else if (y < lastY - 4 || y <= 120) {
          setNavHide(false);
        }
        lastY = y;
      });
    };

    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (raf !== null) window.cancelAnimationFrame(raf);
    };
  }, [menuOpen]);

  useEffect(() => {
    const ids = ["hero", "gate", "pathways", "pipeline", "closing"];
    const elements = ids.map((id) => document.getElementById(id)).filter(Boolean);
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) setActiveSec(entry.target.id);
        });
      },
      { rootMargin: "-35% 0px -45% 0px" }
    );
    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  function scrollTo(id) {
    setMenuOpen(false);
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  return (
    <div className="kg-root">
      <a href="#main-content" className="kg-skip">
        Skip to content
      </a>

      <div className="kg-backdrop" aria-hidden="true" />
      <HorizonCanvas />
      <div className="kg-grain" aria-hidden="true" />
      <div className="kg-vignette" aria-hidden="true" />

      {/* Sticky Editorial Nav */}
      <header className={`kg-nav ${navStuck ? "stuck" : ""} ${navHide ? "hide" : ""}`}>
        <a
          className="kg-brand"
          href="#hero"
          onClick={(e) => {
            e.preventDefault();
            scrollTo("hero");
          }}
        >
          <svg viewBox="0 0 36 36" width="32" height="32" fill="none" aria-hidden="true">
            <circle cx="18" cy="18" r="9" fill="#e0231c" fillOpacity="0.9" />
            <path d="M5 13h26M9 23h18M18 6v24" stroke="#dfe7e0" strokeWidth="1.4" />
          </svg>
          <span className="kg-brand-tx">
            <b>StartupReach</b>
            <i>Indian Startup Outreach</i>
          </span>
        </a>

        <nav className="kg-nav-links" aria-label="Primary navigation">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.id}
              href={`#${item.id}`}
              className={`kg-nav-link ${activeSec === item.id ? "on" : ""}`}
              onClick={(e) => {
                e.preventDefault();
                scrollTo(item.id);
              }}
            >
              <span>{item.label}</span>
              <span className="alt">{item.alt}</span>
            </a>
          ))}
        </nav>

        <div className="kg-nav-actions">
          <button type="button" className="kg-nav-btn" onClick={() => onOpenAuth("login")}>
            Sign in
          </button>
        </div>

        <button
          type="button"
          className={`kg-burger ${menuOpen ? "active" : ""}`}
          aria-label={menuOpen ? "Close menu" : "Open menu"}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((v) => !v)}
        >
          <i />
          <i />
        </button>
      </header>

      {/* Mobile Slide Sheet */}
      <div className={`kg-mobile-sheet ${menuOpen ? "open" : ""}`}>
        {NAV_ITEMS.map((item) => (
          <a
            key={item.id}
            href={`#${item.id}`}
            className="kg-mobile-item"
            onClick={(e) => {
              e.preventDefault();
              scrollTo(item.id);
            }}
          >
            {item.label}
          </a>
        ))}
        <button
          type="button"
          className="kg-cta"
          style={{ marginTop: "20px", justifyContent: "center" }}
          onClick={() => {
            setMenuOpen(false);
            onOpenAuth("register");
          }}
        >
          <i />
          <span>Upload your resume free</span>
          <ArrowRight size={15} weight="bold" aria-hidden="true" />
        </button>
        <button
          type="button"
          className="kg-nav-btn"
          style={{ marginTop: "8px", padding: "12px 16px" }}
          onClick={() => {
            setMenuOpen(false);
            onOpenAuth("login");
          }}
        >
          Sign in to existing account
        </button>
      </div>

      {/* Right-Edge Progress Rail */}
      <div className="kg-rail" aria-label="Section progress">
        {["hero", "gate", "pathways", "pipeline", "closing"].map((id) => (
          <button
            key={id}
            type="button"
            className={activeSec === id ? "on" : ""}
            aria-label={`Jump to ${id}`}
            onClick={() => scrollTo(id)}
          >
            <i />
          </button>
        ))}
      </div>

      <main id="main-content" className="kg-page">
        {/* Hero */}
        <section className="kg-hero" id="hero">
          <div className="kg-hero-grid">
            <div className="kg-hero-top">
              <div className="kg-eyebrow">
                <span className="kg-dot" /> 469 Roles · 448 Companies · 451 Contacts
              </div>
              <h1 className="kg-display kg-h-hero">
                Reach Indian
                <br />
                startups with
                <br />
                grounded pitch.
              </h1>
              <p className="kg-hero-sub kg-body">
                Upload your PDF resume, rank 469 openings by weighted skill fit, inspect verified contact categories, and compose concise outreach drafts without paid AI APIs.
              </p>
              <div className="kg-hero-cta-row">
                <button
                  type="button"
                  className="kg-cta"
                  onClick={() => onOpenAuth("register")}
                >
                  <i />
                  <span>Upload your resume free</span>
                  <ArrowUpRight size={15} weight="bold" aria-hidden="true" />
                </button>
              </div>
            </div>

            {/* Floating Peek Window (Kage .peek inspired) */}
            <a
              href="#pipeline"
              className="kg-peek"
              onClick={(e) => {
                e.preventDefault();
                scrollTo("pipeline");
              }}
            >
              <div className="kg-peek-fr">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "14px" }}>
                  <span className="kg-eyebrow" style={{ color: "var(--ember)" }}>
                    Live Match Preview
                  </span>
                  <span className="kg-mono" style={{ fontSize: "12px", color: "var(--bone)" }}>
                    78.3% MATCH
                  </span>
                </div>
                <div style={{ fontSize: "19px", fontWeight: 400, marginBottom: "6px" }}>
                  AI Engineer Intern — Bryckel.ai
                </div>
                <p className="kg-body" style={{ fontSize: "12px", marginBottom: "16px" }}>
                  Remote (India) · Batch 2024–2027 · Skills: Python, ML, LLMs
                </p>
                <div style={{ borderTop: "1px solid var(--line-soft)", paddingTop: "12px", fontSize: "12px", color: "#b4bfb7" }}>
                  Draft ready (142 words) → <span className="kg-mono">vinish@bryckel.ai</span> · Syntax valid
                </div>
              </div>
              <div className="kg-peek-cap">
                <b>Email Studio</b>
                <i>Inspect 5-step workflow</i>
              </div>
            </a>
          </div>

          <div className="kg-hero-spacer" />

          <div className="kg-hero-foot">
            <div className="kg-hero-cue">
              <span>Scroll to explore</span>
              <span className="track">
                <i />
              </span>
            </div>
            <div className="kg-chapters">
              {HERO_CHIPS.map((chip) => (
                <button
                  key={chip.num}
                  type="button"
                  className="kg-chip"
                  onClick={() => scrollTo(chip.target)}
                >
                  <span className="kg-num kg-mono">{chip.num}</span>
                  <span className="tx">
                    <b>{chip.title}</b>
                    <p>{chip.desc}</p>
                  </span>
                </button>
              ))}
            </div>
          </div>
        </section>

        {/* Chapter 01: The Signal */}
        <section className="kg-sec" id="gate">
          <div className="kg-sec-head">
            <span className="k">
              <b>01</b> — The Signal
            </span>
            <span className="kg-rule" />
            <span className="k">Dataset</span>
          </div>

          <Reveal>
            <div className="kg-gate-grid">
              <h2 className="kg-display kg-h-sec">
                Four hundred sixty nine openings, filtered to what fits.
              </h2>
              <div className="kg-gate-copy">
                <p className="lead">
                  Cold outreach fails when candidates spray generic templates at unranked spreadsheets or trust AI tools that invent projects they never built.
                </p>
                <p className="kg-body">
                  StartupReach AI ingests real internship and engineering openings, preserves original sheet notes and contact provenance, scores fit transparently across five factors, and composes concise emails using strictly verified facts.
                </p>
                <button
                  type="button"
                  className="kg-arrowlink"
                  onClick={() => scrollTo("pathways")}
                >
                  <span>Explore core pillars</span>
                  <span className="ar">
                    <ArrowUpRight size={14} weight="bold" aria-hidden="true" />
                  </span>
                </button>
              </div>
            </div>

            <div className="kg-gate-stats">
              <div>
                <b className="kg-mono">469</b>
                <span>Open roles</span>
              </div>
              <div>
                <b className="kg-mono">448</b>
                <span>Companies</span>
              </div>
              <div>
                <b className="kg-mono">451</b>
                <span>Hiring contacts</span>
              </div>
              <div>
                <b className="kg-mono">0₹</b>
                <span>Paid AI APIs</span>
              </div>
            </div>
          </Reveal>
        </section>

        {/* Chapter 02: Core Pillars (Staggered 3-Card Cascade) */}
        <section className="kg-sec" id="pathways">
          <div className="kg-sec-head">
            <span className="k">
              <b>02</b> — Core Pillars
            </span>
            <span className="kg-rule" />
            <span className="k">Architecture</span>
          </div>

          <Reveal>
            <div className="kg-cards">
              {/* Card 01: Resume Intelligence Visual */}
              <article className="kg-card" onClick={() => onOpenAuth("register")}>
                <div className="kg-card-fr">
                  <i className="kg-glow" style={PILLAR_CARDS[0].glowStyle} aria-hidden="true" />
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", position: "relative", zIndex: 2 }}>
                    <span className="kg-eyebrow">PDF · MAX 5 MB</span>
                    <span className="kg-card-ar">
                      <ArrowUpRight size={18} weight="bold" aria-hidden="true" />
                    </span>
                  </div>

                  <div className="kg-card-visual">
                    <div className="kg-mini-row">
                      <span className="kg-mono" style={{ color: "var(--bone)" }}>resume_2026.pdf</span>
                      <span className="kg-chip-tag accent">Parsed</span>
                    </div>
                    <div className="kg-mini-row">
                      <span style={{ color: "var(--bone-dim)" }}>NIT Surathkal</span>
                      <span className="kg-mono" style={{ color: "var(--muted)" }}>B.Tech · 2026</span>
                    </div>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "6px", marginTop: "4px" }}>
                      <span className="kg-chip-tag">Python</span>
                      <span className="kg-chip-tag">FastAPI</span>
                      <span className="kg-chip-tag">React</span>
                      <span className="kg-chip-tag">MongoDB</span>
                      <span className="kg-chip-tag">PyMuPDF</span>
                    </div>
                  </div>

                  <div className="kg-card-lab" style={{ position: "relative", zIndex: 2 }}>
                    <b>{PILLAR_CARDS[0].label}</b>
                    <p className="kg-body" style={{ fontSize: "13px" }}>
                      {PILLAR_CARDS[0].detail}
                    </p>
                  </div>
                </div>
                <div className="kg-card-meta">
                  <span>{PILLAR_CARDS[0].sub}</span>
                  <span className="kg-mono">{PILLAR_CARDS[0].idx}</span>
                </div>
              </article>

              {/* Card 02: Weighted Matching Visual */}
              <article className="kg-card" onClick={() => onOpenAuth("register")}>
                <div className="kg-card-fr">
                  <i className="kg-glow" style={PILLAR_CARDS[1].glowStyle} aria-hidden="true" />
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", position: "relative", zIndex: 2 }}>
                    <span className="kg-eyebrow">5-FACTOR RANKING</span>
                    <span className="kg-card-ar">
                      <ArrowUpRight size={18} weight="bold" aria-hidden="true" />
                    </span>
                  </div>

                  <div className="kg-card-visual">
                    <div className="kg-mini-row">
                      <span>Bryckel.ai · AI Intern</span>
                      <span className="kg-chip-tag accent">78.3%</span>
                    </div>
                    {[
                      { label: "Technical Skills (30%)", pct: "88%" },
                      { label: "Role Relevance (25%)", pct: "84%" },
                      { label: "Experience & Batch (20%)", pct: "72%" },
                      { label: "Location Fit (10%)", pct: "100%" },
                    ].map((bar) => (
                      <div key={bar.label} style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: "11px", color: "var(--bone-dim)" }}>
                          <span>{bar.label}</span>
                          <span className="kg-mono">{bar.pct}</span>
                        </div>
                        <div className="kg-bar-track">
                          <div className="kg-bar-fill" style={{ width: bar.pct }} />
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="kg-card-lab" style={{ position: "relative", zIndex: 2 }}>
                    <b>{PILLAR_CARDS[1].label}</b>
                    <p className="kg-body" style={{ fontSize: "13px" }}>
                      {PILLAR_CARDS[1].detail}
                    </p>
                  </div>
                </div>
                <div className="kg-card-meta">
                  <span>{PILLAR_CARDS[1].sub}</span>
                  <span className="kg-mono">{PILLAR_CARDS[1].idx}</span>
                </div>
              </article>

              {/* Card 03: Email Studio Visual */}
              <article className="kg-card" onClick={() => onOpenAuth("register")}>
                <div className="kg-card-fr">
                  <i className="kg-glow" style={PILLAR_CARDS[2].glowStyle} aria-hidden="true" />
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", position: "relative", zIndex: 2 }}>
                    <span className="kg-eyebrow">GROUNDED DRAFT</span>
                    <span className="kg-card-ar">
                      <ArrowUpRight size={18} weight="bold" aria-hidden="true" />
                    </span>
                  </div>

                  <div className="kg-card-visual">
                    <div className="kg-mini-row">
                      <span className="kg-mono" style={{ fontSize: "11px" }}>vinish@bryckel.ai</span>
                      <span className="kg-chip-tag">Syntax valid</span>
                    </div>
                    <div style={{ fontSize: "12px", color: "var(--bone)", lineHeight: 1.45 }}>
                      Subject: Interest in AI Engineer Intern at Bryckel.ai
                    </div>
                    <div style={{ fontSize: "11px", color: "#9aa5a0", lineHeight: 1.55 }}>
                      “Built FastAPI + PyMuPDF pipelines and LLM search tools. Available immediately for remote collaboration...”
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "4px" }}>
                      <span className="kg-chip-tag accent">142 words</span>
                      <span className="kg-mono" style={{ fontSize: "10px", color: "var(--muted)" }}>DRAFT SAVED</span>
                    </div>
                  </div>

                  <div className="kg-card-lab" style={{ position: "relative", zIndex: 2 }}>
                    <b>{PILLAR_CARDS[2].label}</b>
                    <p className="kg-body" style={{ fontSize: "13px" }}>
                      {PILLAR_CARDS[2].detail}
                    </p>
                  </div>
                </div>
                <div className="kg-card-meta">
                  <span>{PILLAR_CARDS[2].sub}</span>
                  <span className="kg-mono">{PILLAR_CARDS[2].idx}</span>
                </div>
              </article>
            </div>
          </Reveal>
        </section>

        {/* Tagline Scroll Reveal */}
        <TaglineReveal />

        {/* Chapter 03: Workflow Atlas & FAQ */}
        <section className="kg-sec" id="pipeline">
          <div className="kg-sec-head">
            <span className="k">
              <b>03</b> — The Workflow
            </span>
            <span className="kg-rule" />
            <span className="k">End to End</span>
          </div>

          <Reveal>
            <div className="kg-cur-head">
              <h2 className="kg-display kg-h-sec">
                Five steps. Two minutes. Zero guesswork.
              </h2>
              <p className="kg-body-lg">
                From PDF resume extraction to ranked opportunities, hiring contact curation, and saved Email Studio drafts in MongoDB Atlas.
              </p>
            </div>

            <div className="kg-cur">
              {WORKFLOW_ROWS.map((row) => (
                <div className="kg-les" key={row.k}>
                  <span className="k kg-mono">{row.k}</span>
                  <h3>{row.title}</h3>
                  <p>{row.desc}</p>
                  <span className="t kg-mono">{row.metric}</span>
                  <i className="bar" />
                </div>
              ))}
            </div>

            <div id="faq" className="kg-faq-wrap">
              <div className="kg-eyebrow" style={{ marginBottom: "16px" }}>
                <span className="kg-dot" /> Frequently Asked Questions
              </div>
              {FAQS.map((item, idx) => {
                const isOpen = openFaq === idx;
                return (
                  <div className="kg-faq-item" key={item.q}>
                    <button
                      type="button"
                      className="kg-faq-btn"
                      aria-expanded={isOpen}
                      onClick={() => setOpenFaq(isOpen ? -1 : idx)}
                    >
                      <span>{item.q}</span>
                      <CaretDown
                        size={16}
                        weight="bold"
                        aria-hidden="true"
                        style={{
                          transform: isOpen ? "rotate(180deg)" : "rotate(0deg)",
                          transition: "transform 0.3s cubic-bezier(0.22,0.61,0.36,1)",
                          flexShrink: 0,
                        }}
                      />
                    </button>
                    {isOpen && <p className="kg-faq-ans">{item.a}</p>}
                  </div>
                );
              })}
            </div>
          </Reveal>
        </section>

        {/* Chapter 04: Monumental Closing */}
        <section className="kg-sec kg-fin" id="closing">
          <Reveal>
            <div className="kg-eyebrow">
              <span className="kg-dot" /> Chapter 04 — Start Now
            </div>
            <h2 className="kg-display">Reach Out</h2>
            <p className="kg-body-lg">
              Upload your PDF resume, inspect which Indian startups match your background, and compose outreach grounded strictly in real facts.
            </p>
            <button
              type="button"
              className="kg-cta"
              onClick={() => onOpenAuth("register")}
            >
              <i />
              <span>Upload your resume free</span>
              <ArrowRight size={15} weight="bold" aria-hidden="true" />
            </button>
          </Reveal>
        </section>

        {/* Footer */}
        <footer className="kg-foot">
          <div className="kg-foot-grid">
            <div>
              <div className="kg-brand" style={{ marginBottom: "14px" }}>
                <svg viewBox="0 0 36 36" width="28" height="28" fill="none" aria-hidden="true">
                  <circle cx="18" cy="18" r="9" fill="#e0231c" fillOpacity="0.9" />
                  <path d="M5 13h26M9 23h18M18 6v24" stroke="#dfe7e0" strokeWidth="1.4" />
                </svg>
                <span className="kg-brand-tx">
                  <b>StartupReach AI</b>
                  <i>Grounded Candidate Outreach</i>
                </span>
              </div>
              <p className="kg-body" style={{ maxWidth: "34ch" }}>
                Built with FastAPI, PyMongo Async, PyMuPDF, and React for discovering Indian startup roles and writing factual outreach drafts.
              </p>
            </div>

            <div>
              <h4>Sections</h4>
              <ul>
                <li>
                  <a href="#gate" onClick={(e) => { e.preventDefault(); scrollTo("gate"); }}>
                    The Signal
                  </a>
                </li>
                <li>
                  <a href="#pathways" onClick={(e) => { e.preventDefault(); scrollTo("pathways"); }}>
                    Core Pillars
                  </a>
                </li>
                <li>
                  <a href="#pipeline" onClick={(e) => { e.preventDefault(); scrollTo("pipeline"); }}>
                    Workflow
                  </a>
                </li>
                <li>
                  <a href="#faq" onClick={(e) => { e.preventDefault(); scrollTo("faq"); }}>
                    FAQ
                  </a>
                </li>
              </ul>
            </div>

            <div>
              <h4>Access</h4>
              <ul>
                <li>
                  <button type="button" onClick={() => onOpenAuth("register")}>
                    Create account
                  </button>
                </li>
                <li>
                  <button type="button" onClick={() => onOpenAuth("login")}>
                    Sign in
                  </button>
                </li>
              </ul>
            </div>

            <div>
              <h4>Legal</h4>
              <ul>
                <li>
                  <button type="button" onClick={() => onOpenLegal("privacy")}>
                    Privacy policy
                  </button>
                </li>
                <li>
                  <button type="button" onClick={() => onOpenLegal("terms")}>
                    Terms of use
                  </button>
                </li>
              </ul>
            </div>
          </div>

          <div className="kg-foot-base">
            <span>© 2026 StartupReach AI</span>
            <span>469 Roles · 448 Companies · 451 Contacts</span>
            <span>FastAPI · MongoDB Atlas · React</span>
          </div>
        </footer>
      </main>
    </div>
  );
}

export function BrandedNotFound({ onReturnHome }) {
  return (
    <div
      className="kg-root"
      style={{ display: "flex", alignItems: "center", justifyContent: "center", padding: "24px" }}
    >
      <div className="kg-modal-card" style={{ maxWidth: "480px" }}>
        <div className="kg-eyebrow" style={{ marginBottom: "14px" }}>
          <span className="kg-dot" /> Error 404
        </div>
        <h1 className="kg-display" style={{ fontSize: "28px", marginBottom: "12px" }}>
          Page not found
        </h1>
        <p className="kg-body" style={{ marginBottom: "22px" }}>
          The address you entered does not match an active view in StartupReach AI.
        </p>
        <button type="button" className="kg-cta" onClick={onReturnHome}>
          <i />
          <span>Return to home</span>
          <ArrowRight size={15} weight="bold" aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}

export function AuthModal({
  mode,
  onChangeMode,
  form,
  onChangeForm,
  error,
  submitting,
  onSubmit,
  onClose,
}) {
  return (
    <div className="kg-modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="auth-modal-title">
      <div className="kg-modal-card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2 id="auth-modal-title" style={{ margin: 0, fontSize: "20px", fontWeight: 400 }}>
            {mode === "register" ? "Create free account" : "Sign in"}
          </h2>
          <button
            type="button"
            className="kg-nav-btn"
            style={{ padding: "6px 10px" }}
            aria-label="Close authentication modal"
            onClick={onClose}
          >
            <X size={16} weight="bold" aria-hidden="true" />
          </button>
        </div>

        <p className="kg-body" style={{ marginBottom: "16px" }}>
          {mode === "register"
            ? "Upload your PDF resume, inspect weighted role matches, and prepare grounded drafts."
            : "Sign in to open your saved roles, contacts, and Email Studio drafts."}
        </p>

        {error && (
          <div className="kg-error-box" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={onSubmit} noValidate>
          {mode === "register" && (
            <label style={{ display: "block", fontSize: "12px", letterSpacing: "0.08em", textTransform: "uppercase", color: "#aab4ad" }}>
              Full name
              <input
                className="kg-input"
                required
                value={form.full_name}
                onChange={(e) => onChangeForm({ ...form, full_name: e.target.value })}
                placeholder="Aarav Sharma"
              />
            </label>
          )}
          <label style={{ display: "block", fontSize: "12px", letterSpacing: "0.08em", textTransform: "uppercase", color: "#aab4ad" }}>
            Email address
            <input
              className="kg-input"
              type="email"
              required
              value={form.email}
              onChange={(e) => onChangeForm({ ...form, email: e.target.value })}
              placeholder="you@example.com"
            />
          </label>
          <label style={{ display: "block", fontSize: "12px", letterSpacing: "0.08em", textTransform: "uppercase", color: "#aab4ad" }}>
            Password
            <input
              className="kg-input"
              type="password"
              required
              minLength={8}
              value={form.password}
              onChange={(e) => onChangeForm({ ...form, password: e.target.value })}
              placeholder="Minimum 8 characters"
            />
          </label>

          <div style={{ display: "flex", flexDirection: "column", gap: "10px", marginTop: "8px" }}>
            <button
              type="submit"
              className="kg-cta kg-cta-solid"
              style={{ justifyContent: "center" }}
              disabled={submitting}
            >
              <span>
                {submitting
                  ? "Please wait..."
                  : mode === "register"
                  ? "Create account and continue"
                  : "Sign in"}
              </span>
            </button>
            <button
              type="button"
              className="kg-nav-btn"
              style={{ padding: "11px 14px" }}
              onClick={() => onChangeMode(mode === "register" ? "login" : "register")}
            >
              {mode === "register" ? "Already have an account? Sign in" : "New here? Create an account"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function LegalModal({ kind, onClose }) {
  if (!kind) return null;
  const isPrivacy = kind === "privacy";
  return (
    <div className="kg-modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="legal-modal-title">
      <div className="kg-modal-card" style={{ maxWidth: "540px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
          <h2 id="legal-modal-title" style={{ margin: 0, fontSize: "20px", fontWeight: 400 }}>
            {isPrivacy ? "Privacy policy" : "Terms of use"}
          </h2>
          <button
            type="button"
            className="kg-nav-btn"
            style={{ padding: "6px 10px" }}
            aria-label="Close dialog"
            onClick={onClose}
          >
            <X size={16} weight="bold" aria-hidden="true" />
          </button>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {isPrivacy ? (
            <>
              <p className="kg-body">
                StartupReach AI stores your account details, confirmed profile fields, and uploaded PDF resume text privately in your user-scoped MongoDB record and private file folder.
              </p>
              <p className="kg-body">
                Uploaded resumes are never mounted on public URLs, never shared with third-party AI APIs, and never exposed in admin views.
              </p>
            </>
          ) : (
            <>
              <p className="kg-body">
                StartupReach AI is provided for candidate discovery, profile matching, and outreach draft preparation. Hiring contact syntax validation does not guarantee mailbox deliverability.
              </p>
              <p className="kg-body">
                Automated outreach to external founders, recruiters, or companies is disabled during assignment phases to protect recipients and respect site terms.
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
