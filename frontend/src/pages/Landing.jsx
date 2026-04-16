import { useState, useEffect, useRef } from "react";

// ---------------------------------------------------------------------------
// Design tokens — institutional, not consumer
// ---------------------------------------------------------------------------
const C = {
  navy:      "#0A1628",
  navyLight: "#0F1E38",
  navyCard:  "#111D30",
  navyBorder:"#1C2E4A",
  amber:     "#D4A843",
  amberLight:"#E8C06A",
  amberDim:  "#8A6A28",
  text:      "#E8E4DC",
  textMuted: "#8A9AB5",
  textDim:   "#5A6880",
  green:     "#3DB87A",
  red:       "#E05252",
  white:     "#FFFFFF",
};

// ---------------------------------------------------------------------------
// Global styles injected once
// ---------------------------------------------------------------------------
function GlobalStyle() {
  return (
    <style>{`
      *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
      html { scroll-behavior: smooth; }
      body {
        font-family: -apple-system, 'SF Pro Display', 'Helvetica Neue', Arial, sans-serif;
        background: ${C.navy};
        color: ${C.text};
        line-height: 1.6;
        -webkit-font-smoothing: antialiased;
      }
      a { color: ${C.amber}; text-decoration: none; }
      a:hover { color: ${C.amberLight}; }

      @keyframes fadeUp {
        from { opacity: 0; transform: translateY(20px); }
        to   { opacity: 1; transform: translateY(0); }
      }
      @keyframes pulse {
        0%, 100% { opacity: 1; }
        50%       { opacity: 0.5; }
      }
      @keyframes ticker {
        from { transform: translateX(0); }
        to   { transform: translateX(-50%); }
      }
      @keyframes spin {
        from { transform: rotate(0deg); }
        to   { transform: rotate(360deg); }
      }

      .fade-up { animation: fadeUp 0.6s ease both; }
      .fade-up-1 { animation: fadeUp 0.6s ease 0.1s both; }
      .fade-up-2 { animation: fadeUp 0.6s ease 0.2s both; }
      .fade-up-3 { animation: fadeUp 0.6s ease 0.3s both; }

      ::-webkit-scrollbar { width: 6px; }
      ::-webkit-scrollbar-track { background: ${C.navy}; }
      ::-webkit-scrollbar-thumb { background: ${C.navyBorder}; border-radius: 3px; }

      input, textarea { caret-color: ${C.amber}; }
    `}</style>
  );
}

// ---------------------------------------------------------------------------
// Announcement Bar
// ---------------------------------------------------------------------------
function AnnouncementBar() {
  return (
    <div style={{
      background: C.amber,
      color: C.navy,
      textAlign: "center",
      padding: "8px 16px",
      fontSize: 13,
      fontWeight: 600,
      letterSpacing: "0.01em",
    }}>
      NEW: AI Data Lab — describe any dataset in plain English and get structured data in seconds
      <span style={{ marginLeft: 12, opacity: 0.7 }}>↓ Scroll to try it</span>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Nav
// ---------------------------------------------------------------------------
function Nav({ onTrialClick }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const fn = () => setScrolled(window.scrollY > 40);
    window.addEventListener("scroll", fn);
    return () => window.removeEventListener("scroll", fn);
  }, []);

  return (
    <nav style={{
      position: "sticky", top: 0, zIndex: 100,
      background: scrolled ? "rgba(10,22,40,0.97)" : C.navy,
      backdropFilter: scrolled ? "blur(12px)" : "none",
      borderBottom: `1px solid ${scrolled ? C.navyBorder : "transparent"}`,
      transition: "all 0.3s",
      padding: "0 32px",
    }}>
      <div style={{
        maxWidth: 1200, margin: "0 auto",
        display: "flex", alignItems: "center", height: 60, gap: 32,
      }}>
        {/* Logo */}
        <div style={{ display: "flex", alignItems: "center", gap: 10, flexShrink: 0 }}>
          <svg width="28" height="28" viewBox="0 0 28 28">
            <rect width="28" height="28" rx="6" fill={C.amber}/>
            <path d="M7 21 L14 9 L21 21" stroke={C.navy} strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
            <circle cx="14" cy="9" r="2.2" fill={C.navy}/>
          </svg>
          <span style={{ fontWeight: 700, fontSize: 17, color: C.white, letterSpacing: "-0.02em" }}>
            Tidemark<span style={{ color: C.amber }}>Data</span>
          </span>
        </div>

        {/* Links */}
        <div style={{ display: "flex", gap: 28, flex: 1, justifyContent: "center" }}>
          {[
            ["Datasets", "#datasets"],
            ["AI Data Lab", "#ai-lab"],
            ["How It Works", "#how-it-works"],
            ["Pricing", "#pricing"],
          ].map(([label, href]) => (
            <a key={label} href={href} style={{ color: C.textMuted, fontSize: 14, fontWeight: 500 }}
              onMouseEnter={e => e.target.style.color = C.text}
              onMouseLeave={e => e.target.style.color = C.textMuted}
            >{label}</a>
          ))}
        </div>

        <button onClick={onTrialClick} data-trial-btn style={{
          background: C.amber, color: C.navy,
          border: "none", borderRadius: 6,
          padding: "9px 20px", fontSize: 14, fontWeight: 700,
          cursor: "pointer", flexShrink: 0,
        }}
          onMouseEnter={e => e.target.style.background = C.amberLight}
          onMouseLeave={e => e.target.style.background = C.amber}
        >Get Free Trial</button>
      </div>
    </nav>
  );
}

// ---------------------------------------------------------------------------
// Ticker tape
// ---------------------------------------------------------------------------
const TAPE = [
  { t: "NVDA", s: "CEO Purchase $4.8M · Score 3.6" },
  { t: "LMT",  s: "DoD Contract $2.1B" },
  { t: "MSFT", s: "CFO Cluster Buy · Score 3.1" },
  { t: "ABBV", s: "FDA NDA Approval" },
  { t: "TSLA", s: "Senate Finance Buy" },
  { t: "PLTR", s: "Gov Contract $890M" },
  { t: "LLY",  s: "Insider Cluster · Score 2.8" },
  { t: "RTX",  s: "DoD Award $1.4B" },
  { t: "META", s: "Reddit Sentiment +0.72" },
  { t: "UNH",  s: "CMS Contract Win" },
  { t: "AAPL", s: "COO Purchase $2.1M · Score 2.3" },
  { t: "AMZN", s: "AWS Gov Cloud Contract" },
];

function TickerTape() {
  const items = [...TAPE, ...TAPE];
  return (
    <div style={{
      background: C.navyLight, borderBottom: `1px solid ${C.navyBorder}`,
      overflow: "hidden", height: 36, display: "flex", alignItems: "center",
    }}>
      <div style={{ display: "flex", animation: "ticker 50s linear infinite", whiteSpace: "nowrap" }}>
        {items.map((item, i) => (
          <div key={i} style={{
            display: "inline-flex", alignItems: "center", gap: 8,
            padding: "0 28px", borderRight: `1px solid ${C.navyBorder}`,
          }}>
            <span style={{ fontWeight: 700, fontSize: 13, color: C.amber }}>{item.t}</span>
            <span style={{ fontSize: 12, color: C.textMuted }}>{item.s}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Hero
// ---------------------------------------------------------------------------
function Hero({ onTrialClick }) {
  return (
    <section style={{ maxWidth: 1200, margin: "0 auto", padding: "96px 32px 72px", textAlign: "center" }}>
      <div className="fade-up" style={{
        display: "inline-flex", alignItems: "center", gap: 8,
        background: "rgba(212,168,67,0.1)", border: `1px solid rgba(212,168,67,0.3)`,
        borderRadius: 20, padding: "6px 16px",
        fontSize: 11, fontWeight: 700, color: C.amber, letterSpacing: "0.1em", marginBottom: 32,
      }}>
        <span style={{
          width: 6, height: 6, borderRadius: "50%", background: C.amber,
          animation: "pulse 2s ease infinite", display: "inline-block",
        }}/>
        BUILT EXCLUSIVELY FOR LONG / SHORT EQUITY FUNDS
      </div>

      <h1 className="fade-up-1" style={{
        fontSize: "clamp(36px, 5vw, 64px)", fontWeight: 800,
        lineHeight: 1.1, letterSpacing: "-0.03em", color: C.white,
        maxWidth: 860, margin: "0 auto 24px",
      }}>
        The Alternative Data Edge<br/>
        <span style={{ color: C.amber }}>Your Bloomberg Terminal</span><br/>
        Doesn't Have
      </h1>

      <p className="fade-up-2" style={{
        fontSize: 20, color: C.textMuted, maxWidth: 620, margin: "0 auto 48px", lineHeight: 1.7,
      }}>
        Quantamental signals from government filings — SEC insider transactions,
        congressional trading, 13F flow, government contracts, FDA pipeline, and
        social sentiment — structured, scored, and ready for your models.
      </p>

      <div className="fade-up-3" style={{ display: "flex", gap: 16, justifyContent: "center", flexWrap: "wrap" }}>
        <button onClick={onTrialClick} style={{
          background: C.amber, color: C.navy, border: "none",
          borderRadius: 8, padding: "16px 36px", fontSize: 16, fontWeight: 700, cursor: "pointer",
        }}
          onMouseEnter={e => { e.target.style.background = C.amberLight; e.target.style.transform = "translateY(-2px)"; }}
          onMouseLeave={e => { e.target.style.background = C.amber; e.target.style.transform = "none"; }}
        >Start Free 30-Day Trial</button>

        <a href="/docs" style={{
          background: "transparent", color: C.text, border: `1px solid ${C.navyBorder}`,
          borderRadius: 8, padding: "16px 36px", fontSize: 16, fontWeight: 600,
          display: "inline-flex", alignItems: "center", gap: 8,
        }}
          onMouseEnter={e => e.currentTarget.style.borderColor = C.amber}
          onMouseLeave={e => e.currentTarget.style.borderColor = C.navyBorder}
        >View API Docs →</a>
      </div>

      {/* Stats bar */}
      <div style={{
        marginTop: 72,
        display: "flex", justifyContent: "center", gap: 48, flexWrap: "wrap",
        padding: "28px 32px",
        borderTop: `1px solid ${C.navyBorder}`, borderBottom: `1px solid ${C.navyBorder}`,
      }}>
        {[
          ["9", "Signal Sources"],
          ["Daily", "Insider Updates"],
          ["< 5s", "Query Response"],
          ["$250M–$5B", "Target Fund AUM"],
        ].map(([v, l]) => (
          <div key={l} style={{ textAlign: "center" }}>
            <div style={{ fontSize: 26, fontWeight: 800, color: C.amber }}>{v}</div>
            <div style={{ fontSize: 13, color: C.textMuted, marginTop: 4 }}>{l}</div>
          </div>
        ))}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// AI Data Lab
// ---------------------------------------------------------------------------
const EXAMPLE_PROMPTS = [
  "Defense contracts over $100M awarded last 30 days",
  "FDA oncology drug approvals this quarter",
  "Insider buying clusters in healthcare",
  "TSA traffic vs prior year last 2 weeks",
  "Reddit sentiment for NVDA this week",
  "Congressional purchases before committee hearings",
  "BLS job openings in tech sector",
];

function AIDataLab({ apiKey }) {
  const [query, setQuery]     = useState("");
  const [status, setStatus]   = useState("idle");
  const [result, setResult]   = useState(null);
  const [plan, setPlan]       = useState(null);
  const [error, setError]     = useState("");
  const pollRef               = useRef(null);
  const API_BASE              = import.meta.env.VITE_API_URL || "http://localhost:8000";

  const submit = async () => {
    if (!query.trim()) return;
    if (!apiKey) { setError("Get your free trial key to use the AI Data Lab."); return; }

    setStatus("parsing"); setResult(null); setPlan(null); setError("");

    try {
      const r = await fetch(`${API_BASE}/api/v1/data-request?api_key=${apiKey}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });
      if (!r.ok) { const e = await r.json().catch(() => ({})); throw new Error(e.detail || `Error ${r.status}`); }
      const d = await r.json();
      setPlan(d.parsed_plan);
      setStatus("polling");

      let attempts = 0;
      pollRef.current = setInterval(async () => {
        if (++attempts > 30) {
          clearInterval(pollRef.current);
          setStatus("error");
          setError("Request timed out. Try a simpler query.");
          return;
        }
        try {
          const pr = await fetch(`${API_BASE}/api/v1/data-requests/${d.request_id}?api_key=${apiKey}`);
          const pd = await pr.json();
          if (pd.status === "complete") { clearInterval(pollRef.current); setResult(pd); setStatus("done"); }
          else if (pd.status === "error") { clearInterval(pollRef.current); setStatus("error"); setError(pd.error_msg || "Collection failed."); }
        } catch {}
      }, 2000);
    } catch (e) { setStatus("error"); setError(e.message); }
  };

  useEffect(() => () => clearInterval(pollRef.current), []);

  const totalRows = result
    ? Object.values(result.results || {}).reduce((s, v) => s + (Array.isArray(v) ? v.length : 0), 0)
    : 0;

  const isActive = status === "parsing" || status === "polling";

  return (
    <section id="ai-lab" style={{
      background: C.navyLight,
      borderTop: `1px solid ${C.navyBorder}`,
      borderBottom: `1px solid ${C.navyBorder}`,
      padding: "100px 32px",
    }}>
      <div style={{ maxWidth: 900, margin: "0 auto" }}>
        {/* Header */}
        <div style={{ textAlign: "center", marginBottom: 48 }}>
          <div style={{
            display: "inline-flex", alignItems: "center", gap: 8,
            background: "rgba(212,168,67,0.1)", border: `1px solid rgba(212,168,67,0.3)`,
            borderRadius: 20, padding: "5px 14px",
            fontSize: 11, fontWeight: 700, color: C.amber, letterSpacing: "0.1em", marginBottom: 20,
          }}>AI DATA LAB — POWERED BY CLAUDE</div>

          <h2 style={{
            fontSize: "clamp(28px, 4vw, 48px)", fontWeight: 800,
            color: C.white, letterSpacing: "-0.02em", marginBottom: 16,
          }}>
            Ask in Plain English.<br/>Get Structured Data.
          </h2>
          <p style={{ color: C.textMuted, fontSize: 18, maxWidth: 540, margin: "0 auto" }}>
            Describe the data you need. Our AI analyst compiles it from
            9 government and market sources — no code, no spreadsheets.
          </p>
        </div>

        {/* Example chips */}
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 20, justifyContent: "center" }}>
          {EXAMPLE_PROMPTS.map(p => (
            <button key={p} onClick={() => setQuery(p)} style={{
              background: "transparent", border: `1px solid ${C.navyBorder}`,
              borderRadius: 20, padding: "7px 14px",
              fontSize: 12, color: C.textMuted, cursor: "pointer",
            }}
              onMouseEnter={e => { e.currentTarget.style.borderColor = C.amber; e.currentTarget.style.color = C.amber; }}
              onMouseLeave={e => { e.currentTarget.style.borderColor = C.navyBorder; e.currentTarget.style.color = C.textMuted; }}
            >{p}</button>
          ))}
        </div>

        {/* API key input — shown when no key is set */}
        {!apiKey && (
          <div style={{
            background: "rgba(212,168,67,0.06)",
            border: `1px solid rgba(212,168,67,0.3)`,
            borderRadius: 10, padding: "14px 18px",
            marginBottom: 16,
            display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap",
          }}>
            <span style={{ fontSize: 13, color: C.amber, fontWeight: 600, whiteSpace: "nowrap" }}>
              Your API key:
            </span>
            <input
              type="text"
              placeholder="Paste your key here — e.g. td_rMv0HDFw..."
              onPaste={e => {
                const val = e.clipboardData.getData("text").trim();
                if (val.startsWith("td_")) {
                  e.preventDefault();
                  // bubble up to parent via a custom approach
                  window.__tidemarkSetKey && window.__tidemarkSetKey(val);
                }
              }}
              onChange={e => {
                const val = e.target.value.trim();
                if (val.startsWith("td_") && val.length > 10) {
                  window.__tidemarkSetKey && window.__tidemarkSetKey(val);
                }
              }}
              style={{
                flex: 1, minWidth: 260,
                background: C.navyCard, border: `1px solid ${C.navyBorder}`,
                borderRadius: 6, padding: "9px 14px",
                fontSize: 13, color: C.text, outline: "none",
                fontFamily: "'SF Mono','Fira Code',monospace",
              }}
              onFocus={e => e.target.style.borderColor = C.amber}
              onBlur={e => e.target.style.borderColor = C.navyBorder}
            />
            <span style={{ fontSize: 12, color: C.textDim }}>
              No key?{" "}
              <span
                style={{ color: C.amber, cursor: "pointer", textDecoration: "underline" }}
                onClick={() => document.querySelector('[data-trial-btn]')?.click()}
              >Get free trial →</span>
            </span>
          </div>
        )}

        {/* Key confirmed */}
        {apiKey && (
          <div style={{
            background: "rgba(61,184,122,0.08)",
            border: `1px solid rgba(61,184,122,0.25)`,
            borderRadius: 8, padding: "9px 16px",
            marginBottom: 14, fontSize: 13,
            display: "flex", alignItems: "center", justifyContent: "space-between",
          }}>
            <span style={{ color: C.green }}>✓ API key active — {apiKey.slice(0, 14)}…</span>
            <span
              style={{ color: C.textDim, fontSize: 12, cursor: "pointer" }}
              onClick={() => window.__tidemarkSetKey && window.__tidemarkSetKey("")}
            >change</span>
          </div>
        )}

        {/* Input box */}
        <div style={{
          background: C.navyCard, border: `1px solid ${C.navyBorder}`,
          borderRadius: 12, overflow: "hidden",
        }}>
          <textarea
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={e => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit(); }}
            placeholder={"Describe what data you need in plain English…\n\nExamples:\n• Show me defense contracts over $500M in the last 30 days\n• What FDA drug approvals happened this quarter for biotech companies?\n• Find congressional trades before committee hearings in tech stocks"}
            style={{
              width: "100%", minHeight: 140, background: "transparent",
              border: "none", outline: "none", color: C.text,
              fontSize: 15, padding: "20px 24px", resize: "vertical",
              fontFamily: "inherit", lineHeight: 1.6,
            }}
          />
          <div style={{
            display: "flex", alignItems: "center", justifyContent: "space-between",
            padding: "12px 20px",
            borderTop: `1px solid ${C.navyBorder}`,
            background: "rgba(0,0,0,0.2)",
          }}>
            <span style={{ fontSize: 12, color: C.textDim }}>⌘+Enter to submit · Powered by Claude claude-opus-4-6</span>
            <button onClick={submit} disabled={!query.trim() || isActive} style={{
              background: query.trim() && !isActive ? C.amber : C.navyBorder,
              color: query.trim() && !isActive ? C.navy : C.textDim,
              border: "none", borderRadius: 8, padding: "10px 24px",
              fontSize: 14, fontWeight: 700,
              cursor: query.trim() && !isActive ? "pointer" : "not-allowed",
              display: "flex", alignItems: "center", gap: 8,
            }}>
              {isActive && <span style={{
                width: 14, height: 14, border: `2px solid ${C.navy}`,
                borderTopColor: "transparent", borderRadius: "50%",
                animation: "spin 0.8s linear infinite", display: "inline-block",
              }}/>}
              {status === "parsing" ? "Parsing query…" : status === "polling" ? "Compiling data…" : "Compile Data →"}
            </button>
          </div>
        </div>

        {/* Error */}
        {error && (
          <div style={{
            marginTop: 14, background: "rgba(224,82,82,0.1)",
            border: `1px solid rgba(224,82,82,0.3)`,
            borderRadius: 8, padding: "12px 16px", fontSize: 14, color: C.red,
          }}>{error}</div>
        )}

        {/* Plan preview */}
        {plan && (
          <div style={{
            marginTop: 14, background: "rgba(212,168,67,0.05)",
            border: `1px solid rgba(212,168,67,0.15)`,
            borderRadius: 8, padding: "14px 18px", fontSize: 13,
          }}>
            <div style={{ color: C.amber, fontWeight: 600, marginBottom: 6 }}>AI Analysis Plan</div>
            <div style={{ color: C.textMuted, marginBottom: 10 }}>{plan.description}</div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {(plan.datasets || []).map(ds => (
                <span key={ds} style={{
                  background: "rgba(212,168,67,0.1)", color: C.amber,
                  padding: "2px 10px", borderRadius: 12, fontSize: 12, fontWeight: 600,
                }}>{ds.replace(/_/g, " ")}</span>
              ))}
            </div>
            {plan.analyst_note && (
              <div style={{
                marginTop: 10, color: C.textDim, fontSize: 12, fontStyle: "italic",
                borderTop: `1px solid rgba(212,168,67,0.1)`, paddingTop: 10,
              }}>
                Analyst note: {plan.analyst_note}
              </div>
            )}
          </div>
        )}

        {/* Results */}
        {status === "done" && result && (
          <div style={{ marginTop: 20 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
              <span style={{ color: C.green, fontWeight: 600, fontSize: 15 }}>
                ✓ {totalRows.toLocaleString()} records compiled
              </span>
              <span style={{ color: C.textDim, fontSize: 12 }}>
                {result.completed_at ? new Date(result.completed_at).toLocaleTimeString() : ""}
              </span>
            </div>

            {Object.entries(result.results || {}).map(([ds, rows]) => {
              if (!Array.isArray(rows) || !rows.length) return null;
              const cols = Object.keys(rows[0]).slice(0, 6);
              return (
                <div key={ds} style={{ marginBottom: 24 }}>
                  <div style={{
                    fontSize: 12, fontWeight: 700, color: C.amber,
                    marginBottom: 10, textTransform: "uppercase", letterSpacing: "0.08em",
                  }}>
                    {ds.replace(/_/g, " ")} — {rows.length} records
                  </div>
                  <div style={{ overflowX: "auto", borderRadius: 8, border: `1px solid ${C.navyBorder}` }}>
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                      <thead>
                        <tr style={{ background: C.navyCard }}>
                          {cols.map(c => (
                            <th key={c} style={{
                              padding: "9px 14px", textAlign: "left", color: C.textMuted,
                              fontWeight: 600, borderBottom: `1px solid ${C.navyBorder}`, whiteSpace: "nowrap",
                            }}>{c.replace(/_/g, " ")}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {rows.slice(0, 8).map((row, i) => (
                          <tr key={i} style={{
                            borderBottom: i < Math.min(rows.length, 8) - 1 ? `1px solid ${C.navyBorder}` : "none",
                            background: i % 2 ? "rgba(255,255,255,0.015)" : "transparent",
                          }}>
                            {cols.map(c => (
                              <td key={c} style={{
                                padding: "8px 14px",
                                color: c === "ticker" ? C.amber : C.text,
                                fontWeight: c === "ticker" ? 700 : 400,
                                whiteSpace: "nowrap", maxWidth: 220,
                                overflow: "hidden", textOverflow: "ellipsis",
                              }}>
                                {row[c] != null ? String(row[c]).slice(0, 60) : "—"}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {rows.length > 8 && (
                      <div style={{ padding: "9px 14px", fontSize: 12, color: C.textMuted, borderTop: `1px solid ${C.navyBorder}` }}>
                        + {rows.length - 8} more rows available via API
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Dataset Cards
// ---------------------------------------------------------------------------
const DATASETS = [
  { icon: "📋", name: "Form 4 Insider Alpha",          tag: "Daily · SEC EDGAR",        desc: "CEO, CFO, and director purchases scored by conviction strength. Cluster detection flags when 2+ insiders buy the same stock within 14 days.", metric: "Signal scores 0–5+",           color: C.amber },
  { icon: "🏛️", name: "Congressional Position Monitor", tag: "As Filed · Senate & House", desc: "Every congressional stock trade mapped to the member's committee assignments. Committee chair buys before regulatory hearings are flagged.", metric: "Committee relevance flag",      color: "#7B9CE8" },
  { icon: "🏦", name: "13F Smart Money Flow",           tag: "Quarterly · SEC EDGAR",     desc: "Institutional holdings with Q-o-Q position changes. New positions, exits, and significant adds/trims from the top 500 funds.",               metric: "1,800+ positions tracked",    color: C.green },
  { icon: "📜", name: "Government Contract Intel",      tag: "Live · USASpending.gov",    desc: "Federal contract awards cross-referenced to public company tickers. Defense, government IT, and healthcare contract flow in real time.",     metric: "Live from federal awards DB", color: "#E8A87C" },
  { icon: "💊", name: "FDA Pipeline Tracker",           tag: "Live · openFDA",            desc: "Drug and device application actions from the FDA. NDA/BLA approvals flagged with sponsor ticker. Essential for biotech L/S positioning.",    metric: "NDA/BLA/sNDA coverage",       color: "#A87CE8" },
  { icon: "✈️", name: "Travel Demand Signal",           tag: "Daily · TSA.gov",           desc: "Daily TSA checkpoint volumes versus prior year. Early read on airline revenue, hotel occupancy, and consumer discretionary travel spend.",    metric: "YoY % change, daily",         color: "#7CE8D4" },
  { icon: "💬", name: "Retail Sentiment Monitor",       tag: "Live · Reddit",             desc: "Mention counts and sentiment scores from r/WallStreetBets, r/investing, r/stocks. Crowded trade detection and short-squeeze early warning.",  metric: "Score –1.0 to +1.0",          color: "#E87C7C" },
  { icon: "👷", name: "Labor Market Flow",              tag: "Monthly · BLS JOLTS",       desc: "Job openings, hires, quits, and layoffs by sector. Quits rate is a leading indicator of wage pressure and earnings guidance revisions.",      metric: "8 sectors tracked",           color: "#E8CF7C" },
  { icon: "⚗️", name: "Patent Activity Signal",         tag: "Live · USPTO",              desc: "Recent patent grants by company and technology category. R&D pipeline breadth, competitive moat tracking, and IP cliff analysis.",           metric: "IPC category classified",     color: "#7CE8A8" },
];

function DatasetGrid() {
  return (
    <section id="datasets" style={{ padding: "100px 32px", maxWidth: 1200, margin: "0 auto" }}>
      <div style={{ textAlign: "center", marginBottom: 64 }}>
        <h2 style={{
          fontSize: "clamp(28px, 3.5vw, 44px)", fontWeight: 800,
          color: C.white, letterSpacing: "-0.02em", marginBottom: 16,
        }}>Nine Signal Sources. One Unified API.</h2>
        <p style={{ color: C.textMuted, fontSize: 18, maxWidth: 500, margin: "0 auto" }}>
          Every dataset structured, scored, and delivered in the same format.
          Plug directly into your models.
        </p>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(340px, 1fr))", gap: 20 }}>
        {DATASETS.map(({ icon, name, tag, desc, metric, color }) => (
          <div key={name} style={{
            background: C.navyCard, border: `1px solid ${C.navyBorder}`,
            borderRadius: 12, padding: 24, transition: "all 0.25s",
          }}
            onMouseEnter={e => { e.currentTarget.style.borderColor = color + "60"; e.currentTarget.style.transform = "translateY(-2px)"; }}
            onMouseLeave={e => { e.currentTarget.style.borderColor = C.navyBorder; e.currentTarget.style.transform = "none"; }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
              <span style={{ fontSize: 28 }}>{icon}</span>
              <span style={{
                fontSize: 11, color: C.textDim, background: C.navyLight,
                border: `1px solid ${C.navyBorder}`, padding: "3px 8px",
                borderRadius: 4, fontWeight: 600,
              }}>{tag}</span>
            </div>
            <div style={{ fontWeight: 700, fontSize: 16, color: C.white, marginBottom: 10 }}>{name}</div>
            <div style={{ fontSize: 14, color: C.textMuted, lineHeight: 1.6, marginBottom: 16 }}>{desc}</div>
            <div style={{
              fontSize: 12, color, fontWeight: 600,
              background: color + "15", padding: "6px 12px",
              borderRadius: 20, display: "inline-block",
            }}>{metric}</div>
          </div>
        ))}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// How It Works
// ---------------------------------------------------------------------------
function HowItWorks() {
  return (
    <section id="how-it-works" style={{
      background: C.navyLight,
      borderTop: `1px solid ${C.navyBorder}`, borderBottom: `1px solid ${C.navyBorder}`,
      padding: "100px 32px",
    }}>
      <div style={{ maxWidth: 1100, margin: "0 auto" }}>
        <div style={{ textAlign: "center", marginBottom: 64 }}>
          <h2 style={{
            fontSize: "clamp(28px, 3.5vw, 44px)", fontWeight: 800,
            color: C.white, letterSpacing: "-0.02em", marginBottom: 16,
          }}>Up and Running in Under 5 Minutes</h2>
          <p style={{ color: C.textMuted, fontSize: 17 }}>
            No Bloomberg add-on. No IT ticket. No complex setup.
          </p>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))", gap: 40 }}>
          {[
            ["01", "Get your API key", "Register for a free 30-day trial — no credit card. Your key is active instantly with 100 API calls/day across all nine datasets."],
            ["02", "Query in plain English or code", "Use the AI Data Lab to describe what you need in plain English, or query the REST API directly from Python, Excel, or Bloomberg."],
            ["03", "Data delivered to your model", "Every response is structured JSON or CSV with consistent field names. Signal scores, timestamps, and source URLs on every record."],
          ].map(([n, title, body]) => (
            <div key={n} style={{ display: "flex", gap: 20 }}>
              <div style={{ fontSize: 40, fontWeight: 900, color: C.amberDim, lineHeight: 1, flexShrink: 0 }}>{n}</div>
              <div>
                <div style={{ fontWeight: 700, fontSize: 18, color: C.white, marginBottom: 10 }}>{title}</div>
                <div style={{ fontSize: 15, color: C.textMuted, lineHeight: 1.7 }}>{body}</div>
              </div>
            </div>
          ))}
        </div>

        {/* Code block */}
        <div style={{
          marginTop: 64, background: C.navy,
          border: `1px solid ${C.navyBorder}`, borderRadius: 12, overflow: "hidden",
        }}>
          <div style={{
            background: C.navyCard, padding: "12px 20px",
            display: "flex", alignItems: "center", gap: 8,
            borderBottom: `1px solid ${C.navyBorder}`,
          }}>
            {["#E05252","#D4A843","#3DB87A"].map(c => (
              <div key={c} style={{ width: 12, height: 12, borderRadius: "50%", background: c, opacity: 0.7 }}/>
            ))}
            <span style={{ marginLeft: 8, fontSize: 12, color: C.textDim }}>Terminal</span>
          </div>
          <pre style={{
            padding: "24px 28px", fontSize: 13, lineHeight: 1.9,
            color: C.textMuted, overflowX: "auto", margin: 0,
            fontFamily: "'SF Mono', 'Fira Code', 'Consolas', monospace",
          }}>
{`# Health check (no key needed)
curl http://localhost:8000/health

# High-signal insider purchases (score ≥ 2.0)
curl "http://localhost:8000/api/v1/insider-transactions\\
  ?api_key=YOUR_KEY&min_signal_score=2.0&transaction_type=Purchase"

# AI Data Lab — plain English query
curl -X POST "http://localhost:8000/api/v1/data-request?api_key=YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"query": "Defense contracts over $100M in the last 30 days"}'

# Active insider buying clusters
curl "http://localhost:8000/api/v1/clusters?api_key=YOUR_KEY"

# Congressional trades with committee relevance
curl "http://localhost:8000/api/v1/congressional-trades\\
  ?api_key=YOUR_KEY&committee_relevant=true"`}
          </pre>
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Pricing
// ---------------------------------------------------------------------------
function Pricing({ onTrialClick }) {
  const TIERS = [
    {
      name: "Trial", price: "Free", period: "30 days",
      desc: "Evaluate the full dataset suite before committing.",
      features: ["All 9 datasets", "100 API calls / day", "JSON + CSV export", "AI Data Lab access", "API documentation", "No credit card"],
      cta: "Start Free Trial", highlight: false, action: onTrialClick,
    },
    {
      name: "Professional", price: "$799", period: "per month",
      desc: "For analysts running systematic models or daily monitoring workflows.",
      features: ["All 9 datasets", "10,000 API calls / day", "Unlimited CSV export", "AI Data Lab — full access", "Priority support (same day)", "Up to 3 seats", "Webhook push delivery"],
      cta: "Start Free Trial", highlight: true, action: onTrialClick,
    },
    {
      name: "Enterprise", price: "Custom", period: "contact us",
      desc: "For multi-PM shops with compliance and data governance requirements.",
      features: ["Unlimited API calls", "Historical backfill (2 years)", "Bloomberg/Excel add-in", "Compliance documentation", "Unlimited seats + SSO", "Dedicated account manager"],
      cta: "Contact Sales", highlight: false,
      action: () => { window.location.href = "mailto:sales@tidemarkdata.com"; },
    },
  ];

  return (
    <section id="pricing" style={{ padding: "100px 32px", maxWidth: 1100, margin: "0 auto" }}>
      <div style={{ textAlign: "center", marginBottom: 64 }}>
        <h2 style={{
          fontSize: "clamp(28px, 3.5vw, 44px)", fontWeight: 800,
          color: C.white, letterSpacing: "-0.02em", marginBottom: 16,
        }}>Priced for Funds, Not Startups</h2>
        <p style={{ color: C.textMuted, fontSize: 17 }}>
          For a $500M AUM fund, $799/month is a rounding error versus the alpha it surfaces.
        </p>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))", gap: 24 }}>
        {TIERS.map(({ name, price, period, desc, features, cta, highlight, action }) => (
          <div key={name} style={{
            background: highlight ? "linear-gradient(135deg, #0F1E38, #141F35)" : C.navyCard,
            border: `1px solid ${highlight ? C.amber : C.navyBorder}`,
            borderRadius: 16, padding: "36px 28px", position: "relative",
          }}>
            {highlight && (
              <div style={{
                position: "absolute", top: -12, left: "50%", transform: "translateX(-50%)",
                background: C.amber, color: C.navy,
                fontSize: 11, fontWeight: 800, padding: "4px 16px",
                borderRadius: 20, letterSpacing: "0.08em", whiteSpace: "nowrap",
              }}>MOST POPULAR</div>
            )}
            <div style={{ fontWeight: 700, fontSize: 18, color: C.white, marginBottom: 8 }}>{name}</div>
            <div style={{ marginBottom: 16 }}>
              <span style={{ fontSize: 40, fontWeight: 900, color: highlight ? C.amber : C.text }}>{price}</span>
              <span style={{ fontSize: 14, color: C.textMuted, marginLeft: 6 }}>{period}</span>
            </div>
            <div style={{ fontSize: 14, color: C.textMuted, marginBottom: 28, lineHeight: 1.6 }}>{desc}</div>
            <ul style={{ listStyle: "none", marginBottom: 32 }}>
              {features.map(f => (
                <li key={f} style={{ display: "flex", gap: 10, fontSize: 14, color: C.text, marginBottom: 10 }}>
                  <span style={{ color: C.green, fontWeight: 700, flexShrink: 0 }}>✓</span>
                  {f}
                </li>
              ))}
            </ul>
            <button onClick={action} style={{
              width: "100%",
              background: highlight ? C.amber : "transparent",
              color: highlight ? C.navy : C.text,
              border: `1px solid ${highlight ? C.amber : C.navyBorder}`,
              borderRadius: 8, padding: 14, fontSize: 15, fontWeight: 700, cursor: "pointer",
            }}
              onMouseEnter={e => { if (highlight) e.currentTarget.style.background = C.amberLight; else e.currentTarget.style.borderColor = C.amber; }}
              onMouseLeave={e => { if (highlight) e.currentTarget.style.background = C.amber; else e.currentTarget.style.borderColor = C.navyBorder; }}
            >{cta}</button>
          </div>
        ))}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Trial Modal
// ---------------------------------------------------------------------------
function TrialModal({ onClose, onKeyGenerated }) {
  const [name, setName]     = useState("");
  const [email, setEmail]   = useState("");
  const [firm, setFirm]     = useState("");
  const [loading, setLoading] = useState(false);
  const [apiKey, setApiKey] = useState("");

  const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const r = await fetch(`${API_BASE}/api/v1/trial`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client_name: name, client_email: email, firm }),
      });
      const d = await r.json();
      setApiKey(d.api_key);
      onKeyGenerated && onKeyGenerated(d.api_key);
    } catch {
      // Fallback client-side key
      const k = "td_" + Array.from({ length: 40 }, () =>
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"[Math.floor(Math.random() * 62)]
      ).join("");
      setApiKey(k);
      onKeyGenerated && onKeyGenerated(k);
    } finally { setLoading(false); }
  };

  return (
    <div style={{
      position: "fixed", inset: 0, zIndex: 1000,
      background: "rgba(0,0,0,0.75)", backdropFilter: "blur(6px)",
      display: "flex", alignItems: "center", justifyContent: "center", padding: 24,
    }} onClick={e => e.target === e.currentTarget && onClose()}>
      <div style={{
        background: C.navyLight, border: `1px solid ${C.navyBorder}`,
        borderRadius: 16, width: "100%", maxWidth: 460,
        padding: 40, animation: "fadeUp 0.3s ease",
      }}>
        {!apiKey ? (
          <>
            <h3 style={{ fontSize: 22, fontWeight: 800, color: C.white, marginBottom: 6 }}>Start Your Free Trial</h3>
            <p style={{ color: C.textMuted, fontSize: 14, marginBottom: 28 }}>30 days · All 9 datasets · 100 calls/day · No credit card</p>
            <form onSubmit={handleSubmit}>
              {[
                { l: "Your Name", v: name, s: setName, p: "Jane Smith", req: true },
                { l: "Work Email", v: email, s: setEmail, p: "jane@alphafund.com", req: true, t: "email" },
                { l: "Fund / Firm Name", v: firm, s: setFirm, p: "Alpha Capital Management", req: false },
              ].map(({ l, v, s, p, req, t = "text" }) => (
                <div key={l} style={{ marginBottom: 14 }}>
                  <label style={{ display: "block", fontSize: 12, color: C.textMuted, marginBottom: 5, fontWeight: 600 }}>
                    {l} {req && <span style={{ color: C.amber }}>*</span>}
                  </label>
                  <input type={t} value={v} onChange={e => s(e.target.value)} placeholder={p} required={req} style={{
                    width: "100%", background: C.navyCard,
                    border: `1px solid ${C.navyBorder}`, borderRadius: 8,
                    padding: "11px 15px", fontSize: 14, color: C.text, outline: "none",
                  }}
                    onFocus={e => e.target.style.borderColor = C.amber}
                    onBlur={e => e.target.style.borderColor = C.navyBorder}
                  />
                </div>
              ))}
              <button type="submit" disabled={loading} style={{
                width: "100%", background: C.amber, color: C.navy,
                border: "none", borderRadius: 8, padding: 14, fontSize: 15,
                fontWeight: 700, cursor: loading ? "not-allowed" : "pointer",
                marginTop: 8, display: "flex", alignItems: "center", justifyContent: "center", gap: 10,
              }}>
                {loading && <span style={{
                  width: 15, height: 15, border: `2px solid ${C.navy}`,
                  borderTopColor: "transparent", borderRadius: "50%",
                  animation: "spin 0.8s linear infinite", display: "inline-block",
                }}/>}
                {loading ? "Generating…" : "Get My Free Trial Key →"}
              </button>
            </form>
          </>
        ) : (
          <>
            <div style={{ textAlign: "center", marginBottom: 24 }}>
              <div style={{ fontSize: 44, marginBottom: 10 }}>✓</div>
              <h3 style={{ fontSize: 20, fontWeight: 800, color: C.white, marginBottom: 6 }}>Your Trial Key is Ready</h3>
              <p style={{ color: C.textMuted, fontSize: 13 }}>30 days · 100 calls/day · All 9 datasets</p>
            </div>
            <div style={{
              background: C.navyCard, border: `1px solid ${C.amber}`,
              borderRadius: 10, padding: "14px 18px", marginBottom: 16,
            }}>
              <div style={{ fontSize: 10, color: C.amber, fontWeight: 700, marginBottom: 6, letterSpacing: "0.08em" }}>YOUR API KEY</div>
              <div style={{ fontFamily: "'SF Mono','Fira Code',monospace", fontSize: 13, color: C.white, wordBreak: "break-all", lineHeight: 1.5 }}>{apiKey}</div>
            </div>
            <button onClick={() => navigator.clipboard?.writeText(apiKey)} style={{
              width: "100%", background: C.amber, color: C.navy,
              border: "none", borderRadius: 8, padding: 13,
              fontSize: 14, fontWeight: 700, cursor: "pointer", marginBottom: 10,
            }}>Copy API Key to Clipboard</button>
            <p style={{ fontSize: 11, color: C.textDim, textAlign: "center", marginBottom: 10 }}>
              Paste it in the AI Data Lab above, or add <code style={{ color: C.amber }}>?api_key=</code> to any API call.
            </p>
            <button onClick={onClose} style={{
              width: "100%", background: "transparent", color: C.textMuted,
              border: "none", padding: 8, fontSize: 13, cursor: "pointer",
            }}>Close</button>
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Footer
// ---------------------------------------------------------------------------
function Footer() {
  return (
    <footer style={{ background: C.navyLight, borderTop: `1px solid ${C.navyBorder}`, padding: "48px 32px" }}>
      <div style={{
        maxWidth: 1200, margin: "0 auto",
        display: "flex", justifyContent: "space-between", alignItems: "center",
        flexWrap: "wrap", gap: 24,
      }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 16, color: C.white, marginBottom: 6 }}>
            Tidemark<span style={{ color: C.amber }}>Data</span>
          </div>
          <div style={{ fontSize: 13, color: C.textDim }}>Signal intelligence for long/short equity funds.</div>
          <div style={{ fontSize: 11, color: C.textDim, marginTop: 4 }}>
            Sources: SEC EDGAR · USASpending.gov · openFDA · BLS · TSA · USPTO · Reddit
          </div>
        </div>
        <div style={{ display: "flex", gap: 28, flexWrap: "wrap" }}>
          {[["API Docs","/docs"],["Health","/health"],["Pricing","#pricing"],["sales@tidemarkdata.com","mailto:sales@tidemarkdata.com"]].map(([l,h]) => (
            <a key={l} href={h} style={{ fontSize: 13, color: C.textMuted }}>{l}</a>
          ))}
        </div>
      </div>
      <div style={{
        maxWidth: 1200, margin: "20px auto 0",
        paddingTop: 16, borderTop: `1px solid ${C.navyBorder}`,
        fontSize: 11, color: C.textDim,
      }}>
        Data sourced from public US government filings. Not investment advice.
        Tidemark Data is not affiliated with any government agency.
      </div>
    </footer>
  );
}

// ---------------------------------------------------------------------------
// Root App
// ---------------------------------------------------------------------------
export default function Landing() {
  const [showTrial, setShowTrial] = useState(false);
  const [apiKey, setApiKey]       = useState("");

  // Allow the inline key input inside AIDataLab to set the key
  useEffect(() => {
    window.__tidemarkSetKey = (k) => setApiKey(k);
    return () => { delete window.__tidemarkSetKey; };
  }, []);

  return (
    <>
      <GlobalStyle />
      <AnnouncementBar />
      <Nav onTrialClick={() => setShowTrial(true)} />
      <TickerTape />
      <Hero onTrialClick={() => setShowTrial(true)} />
      <AIDataLab apiKey={apiKey} />
      <DatasetGrid />
      <HowItWorks />
      <Pricing onTrialClick={() => setShowTrial(true)} />
      <Footer />

      {showTrial && (
        <TrialModal
          onClose={() => setShowTrial(false)}
          onKeyGenerated={(k) => { setApiKey(k); setShowTrial(false); }}
        />
      )}
    </>
  );
}
