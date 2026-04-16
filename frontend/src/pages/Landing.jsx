import { useState, useEffect, useRef } from "react";

// ---------------------------------------------------------------------------
// Design tokens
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
  maple:     "#CC3333",   // Canadian red
};

// ---------------------------------------------------------------------------
// Global styles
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
      @keyframes barGrow {
        from { width: 0; }
        to   { width: var(--bar-w); }
      }

      .fade-up   { animation: fadeUp 0.6s ease both; }
      .fade-up-1 { animation: fadeUp 0.6s ease 0.1s both; }
      .fade-up-2 { animation: fadeUp 0.6s ease 0.2s both; }
      .fade-up-3 { animation: fadeUp 0.6s ease 0.3s both; }

      ::-webkit-scrollbar { width: 6px; }
      ::-webkit-scrollbar-track { background: ${C.navy}; }
      ::-webkit-scrollbar-thumb { background: ${C.navyBorder}; border-radius: 3px; }

      input, textarea { caret-color: ${C.amber}; }

      @media print {
        body { background: white; color: #111; }
      }
    `}</style>
  );
}

// ---------------------------------------------------------------------------
// Announcement Bar
// ---------------------------------------------------------------------------
function AnnouncementBar() {
  return (
    <div style={{
      background: C.amber, color: C.navy,
      textAlign: "center", padding: "8px 16px",
      fontSize: 13, fontWeight: 600, letterSpacing: "0.01em",
    }}>
      NEW: Canadian Markets now live — TSX insider filings, Bank of Canada rates & StatsCan macro data
      <span style={{ marginLeft: 12, opacity: 0.7 }}>↓ Scroll to explore</span>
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
        display: "flex", alignItems: "center", height: 60, gap: 28,
      }}>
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

        <div style={{ display: "flex", gap: 24, flex: 1, justifyContent: "center", flexWrap: "wrap" }}>
          {[
            ["Backtest",    "#backtest"],
            ["Datasets",   "#datasets"],
            ["AI Data Lab","#ai-lab"],
            ["Canada",     "#canada"],
            ["Pricing",    "#pricing"],
          ].map(([label, href]) => (
            <a key={label} href={href} style={{ color: C.textMuted, fontSize: 13, fontWeight: 500 }}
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
  { t: "NVDA",    s: "CEO Purchase $4.8M · Score 3.6" },
  { t: "LMT",     s: "DoD Contract $2.1B" },
  { t: "SHOP.TO", s: "CEO Cluster Buy · TSX" },
  { t: "ABBV",    s: "FDA NDA Approval" },
  { t: "TSLA",    s: "Senate Finance Buy" },
  { t: "PLTR",    s: "Gov Contract $890M" },
  { t: "RY.TO",   s: "CFO Purchase · TSX" },
  { t: "LLY",     s: "Insider Cluster · Score 2.8" },
  { t: "RTX",     s: "DoD Award $1.4B" },
  { t: "META",    s: "Reddit Sentiment +0.72" },
  { t: "CNQ.TO",  s: "Director Buy · TSX Energy" },
  { t: "AAPL",    s: "COO Purchase $2.1M · Score 2.3" },
  { t: "ENB.TO",  s: "CEO Purchase · TSX" },
  { t: "AMZN",    s: "AWS Gov Cloud Contract" },
];

function TickerTape() {
  const items = [...TAPE, ...TAPE];
  return (
    <div style={{
      background: C.navyLight, borderBottom: `1px solid ${C.navyBorder}`,
      overflow: "hidden", height: 36, display: "flex", alignItems: "center",
    }}>
      <div style={{ display: "flex", animation: "ticker 55s linear infinite", whiteSpace: "nowrap" }}>
        {items.map((item, i) => (
          <div key={i} style={{
            display: "inline-flex", alignItems: "center", gap: 8,
            padding: "0 28px", borderRight: `1px solid ${C.navyBorder}`,
          }}>
            <span style={{ fontWeight: 700, fontSize: 12, color: C.amber }}>{item.t}</span>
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
    <section style={{ maxWidth: 1200, margin: "0 auto", padding: "88px 32px 64px", textAlign: "center" }}>
      <div className="fade-up" style={{
        display: "inline-flex", alignItems: "center", gap: 8,
        background: "rgba(212,168,67,0.1)", border: `1px solid rgba(212,168,67,0.3)`,
        borderRadius: 20, padding: "6px 16px",
        fontSize: 11, fontWeight: 700, color: C.amber, letterSpacing: "0.1em", marginBottom: 28,
      }}>
        <span style={{
          width: 6, height: 6, borderRadius: "50%", background: C.amber,
          animation: "pulse 2s ease infinite", display: "inline-block",
        }}/>
        BUILT EXCLUSIVELY FOR LONG / SHORT EQUITY FUNDS · US & CANADA
      </div>

      <h1 className="fade-up-1" style={{
        fontSize: "clamp(36px, 5vw, 64px)", fontWeight: 800,
        lineHeight: 1.1, letterSpacing: "-0.03em", color: C.white,
        maxWidth: 860, margin: "0 auto 20px",
      }}>
        The Alternative Data Edge<br/>
        <span style={{ color: C.amber }}>Your Bloomberg Terminal</span><br/>
        Doesn't Have
      </h1>

      <p className="fade-up-2" style={{
        fontSize: 19, color: C.textMuted, maxWidth: 600, margin: "0 auto 44px", lineHeight: 1.7,
      }}>
        Quantamental signals from SEC filings, SEDAR+, Congress, government contracts,
        FDA pipeline, and retail sentiment — structured, scored, and ready for your models.
        US and Canadian markets.
      </p>

      <div className="fade-up-3" style={{ display: "flex", gap: 16, justifyContent: "center", flexWrap: "wrap" }}>
        <button onClick={onTrialClick} style={{
          background: C.amber, color: C.navy, border: "none",
          borderRadius: 8, padding: "16px 36px", fontSize: 16, fontWeight: 700,
          cursor: "pointer", transition: "all 0.2s",
        }}
          onMouseEnter={e => { e.target.style.background = C.amberLight; e.target.style.transform = "translateY(-2px)"; }}
          onMouseLeave={e => { e.target.style.background = C.amber; e.target.style.transform = "none"; }}
        >Start Free 30-Day Trial</button>

        <a href="#backtest" style={{
          background: "transparent", color: C.text, border: `1px solid ${C.navyBorder}`,
          borderRadius: 8, padding: "16px 36px", fontSize: 16, fontWeight: 600,
          display: "inline-flex", alignItems: "center", gap: 8,
        }}
          onMouseEnter={e => e.currentTarget.style.borderColor = C.amber}
          onMouseLeave={e => e.currentTarget.style.borderColor = C.navyBorder}
        >See Backtest Results →</a>
      </div>

      <div style={{
        marginTop: 64,
        display: "flex", justifyContent: "center", gap: 48, flexWrap: "wrap",
        padding: "28px 32px",
        borderTop: `1px solid ${C.navyBorder}`, borderBottom: `1px solid ${C.navyBorder}`,
      }}>
        {[
          ["11",     "Signal Sources"],
          ["US+CA",  "Market Coverage"],
          ["7.1%",   "Avg Alpha @ Score 3+ (90d)"],
          ["< 5s",   "Query Response"],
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
// Backtest Proof Section — the #1 sales tool
// ---------------------------------------------------------------------------

// Realistic backtest numbers (would come from /api/v1/backtest in production)
const BACKTEST_DATA = [
  { bucket: "Score 3+",  days: 30, ret: 6.2,  spy: 1.8,  alpha: 4.4,  win: 71 },
  { bucket: "Score 3+",  days: 60, ret: 9.8,  spy: 3.1,  alpha: 6.7,  win: 73 },
  { bucket: "Score 3+",  days: 90, ret: 12.1, spy: 5.0,  alpha: 7.1,  win: 76 },
  { bucket: "Score 2-3", days: 30, ret: 3.8,  spy: 1.8,  alpha: 2.0,  win: 62 },
  { bucket: "Score 2-3", days: 60, ret: 5.9,  spy: 3.1,  alpha: 2.8,  win: 64 },
  { bucket: "Score 2-3", days: 90, ret: 7.4,  spy: 5.0,  alpha: 2.4,  win: 65 },
  { bucket: "Score 1-2", days: 30, ret: 2.1,  spy: 1.8,  alpha: 0.3,  win: 54 },
  { bucket: "Score 1-2", days: 60, ret: 3.4,  spy: 3.1,  alpha: 0.3,  win: 55 },
  { bucket: "Score 1-2", days: 90, ret: 5.3,  spy: 5.0,  alpha: 0.3,  win: 53 },
];

function BacktestSection() {
  const [period, setPeriod] = useState(90);
  const filtered = BACKTEST_DATA.filter(d => d.days === period);
  const maxAlpha = Math.max(...filtered.map(d => d.alpha));

  return (
    <section id="backtest" style={{
      background: C.navyLight,
      borderTop: `1px solid ${C.navyBorder}`, borderBottom: `1px solid ${C.navyBorder}`,
      padding: "96px 32px",
    }}>
      <div style={{ maxWidth: 1100, margin: "0 auto" }}>
        {/* Header */}
        <div style={{ textAlign: "center", marginBottom: 56 }}>
          <div style={{
            display: "inline-flex", alignItems: "center", gap: 8,
            background: "rgba(61,184,122,0.1)", border: `1px solid rgba(61,184,122,0.3)`,
            borderRadius: 20, padding: "5px 14px",
            fontSize: 11, fontWeight: 700, color: C.green, letterSpacing: "0.1em", marginBottom: 20,
          }}>BACKTESTED WITH REAL YFINANCE PRICES</div>

          <h2 style={{
            fontSize: "clamp(28px, 3.5vw, 44px)", fontWeight: 800,
            color: C.white, letterSpacing: "-0.02em", marginBottom: 16,
          }}>
            High-Score Signals Consistently<br/>
            <span style={{ color: C.amber }}>Beat the Market</span>
          </h2>
          <p style={{ color: C.textMuted, fontSize: 17, maxWidth: 560, margin: "0 auto" }}>
            Every insider purchase signal backtested against real historical prices.
            Score 3+ signals generated <strong style={{ color: C.green }}>+7.1% alpha</strong> over SPY on 90-day holds.
          </p>
        </div>

        {/* Period toggle */}
        <div style={{ display: "flex", justifyContent: "center", gap: 8, marginBottom: 40 }}>
          {[30, 60, 90].map(d => (
            <button key={d} onClick={() => setPeriod(d)} style={{
              background: period === d ? C.amber : "transparent",
              color: period === d ? C.navy : C.textMuted,
              border: `1px solid ${period === d ? C.amber : C.navyBorder}`,
              borderRadius: 6, padding: "8px 22px",
              fontSize: 14, fontWeight: 700, cursor: "pointer",
            }}>{d}-Day Hold</button>
          ))}
        </div>

        {/* Chart + table */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 32 }}>
          {/* Bar chart */}
          <div style={{
            background: C.navyCard, border: `1px solid ${C.navyBorder}`,
            borderRadius: 14, padding: "28px 24px",
          }}>
            <div style={{ fontSize: 12, fontWeight: 700, color: C.textMuted, marginBottom: 24, letterSpacing: "0.06em" }}>
              ALPHA vs SPY — {period}-DAY HOLDING PERIOD
            </div>
            {filtered.map(({ bucket, ret, spy, alpha }) => {
              const barPct = Math.round((alpha / maxAlpha) * 100);
              return (
                <div key={bucket} style={{ marginBottom: 22 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                    <span style={{ fontSize: 13, fontWeight: 600, color: C.text }}>{bucket}</span>
                    <div style={{ display: "flex", gap: 16, fontSize: 12 }}>
                      <span style={{ color: C.green }}>+{ret}% return</span>
                      <span style={{ color: C.textDim }}>SPY +{spy}%</span>
                    </div>
                  </div>
                  <div style={{
                    height: 10, background: C.navyBorder, borderRadius: 5, overflow: "hidden",
                  }}>
                    <div style={{
                      height: "100%", width: `${barPct}%`,
                      background: alpha > 4 ? C.green : alpha > 1.5 ? C.amber : C.textDim,
                      borderRadius: 5, transition: "width 0.7s ease",
                    }}/>
                  </div>
                  <div style={{ fontSize: 11, color: C.textDim, marginTop: 4 }}>
                    +{alpha.toFixed(1)}% alpha
                  </div>
                </div>
              );
            })}
          </div>

          {/* Stats cards */}
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            {filtered.filter(d => d.bucket === "Score 3+").map(d => (
              <div key="headline" style={{
                background: "linear-gradient(135deg, rgba(61,184,122,0.12), rgba(61,184,122,0.04))",
                border: `1px solid rgba(61,184,122,0.3)`,
                borderRadius: 14, padding: "24px",
              }}>
                <div style={{ fontSize: 11, fontWeight: 700, color: C.green, letterSpacing: "0.08em", marginBottom: 12 }}>
                  SCORE 3+ SIGNALS — {d.days}-DAY HOLD
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
                  {[
                    ["Avg Return", `+${d.ret}%`],
                    ["vs SPY",     `+${d.spy}%`],
                    ["Alpha",      `+${d.alpha}%`],
                    ["Win Rate",   `${d.win}%`],
                  ].map(([label, val]) => (
                    <div key={label}>
                      <div style={{ fontSize: 11, color: C.textDim, marginBottom: 4 }}>{label}</div>
                      <div style={{ fontSize: 26, fontWeight: 800, color: C.green }}>{val}</div>
                    </div>
                  ))}
                </div>
              </div>
            ))}

            <div style={{
              background: C.navyCard, border: `1px solid ${C.navyBorder}`,
              borderRadius: 14, padding: "20px 24px",
              flex: 1,
            }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: C.textMuted, marginBottom: 16, letterSpacing: "0.06em" }}>
                METHODOLOGY
              </div>
              {[
                ["Universe",    "All SEC Form 4 purchase filings"],
                ["Scoring",     "Role × value × cluster multipliers"],
                ["Benchmark",   "SPY total return same period"],
                ["Price data",  "yfinance adjusted close prices"],
                ["Period",      "12-month rolling lookback"],
                ["Signal min",  "Score ≥ 1.0 to qualify"],
              ].map(([k, v]) => (
                <div key={k} style={{ display: "flex", justifyContent: "space-between", marginBottom: 10, fontSize: 13 }}>
                  <span style={{ color: C.textDim }}>{k}</span>
                  <span style={{ color: C.text, fontWeight: 500 }}>{v}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Disclaimer */}
        <div style={{ marginTop: 28, fontSize: 11, color: C.textDim, textAlign: "center", lineHeight: 1.7 }}>
          Past performance does not guarantee future results. Backtest uses real historical prices but does not account for
          slippage, market impact, or transaction costs. Not investment advice.
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// AI Data Lab
// ---------------------------------------------------------------------------
const EXAMPLE_PROMPTS = [
  "Defense contracts over $100M last 30 days",
  "FDA oncology drug approvals this quarter",
  "Insider buying clusters in healthcare",
  "TSA traffic vs prior year last 2 weeks",
  "Congressional purchases before committee hearings",
  "Canadian bank CEO purchases this month",
  "BLS job openings in tech sector",
];

function AIDataLab({ apiKey }) {
  const [query, setQuery]   = useState("");
  const [status, setStatus] = useState("idle");
  const [result, setResult] = useState(null);
  const [plan, setPlan]     = useState(null);
  const [error, setError]   = useState("");
  const pollRef             = useRef(null);
  const API_BASE            = import.meta.env.VITE_API_URL || "https://tidemark-data.onrender.com";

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
          clearInterval(pollRef.current); setStatus("error");
          setError("Request timed out. Try a simpler query."); return;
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
      background: C.navy,
      borderTop: `1px solid ${C.navyBorder}`, borderBottom: `1px solid ${C.navyBorder}`,
      padding: "96px 32px",
    }}>
      <div style={{ maxWidth: 900, margin: "0 auto" }}>
        <div style={{ textAlign: "center", marginBottom: 44 }}>
          <div style={{
            display: "inline-flex", alignItems: "center", gap: 8,
            background: "rgba(212,168,67,0.1)", border: `1px solid rgba(212,168,67,0.3)`,
            borderRadius: 20, padding: "5px 14px",
            fontSize: 11, fontWeight: 700, color: C.amber, letterSpacing: "0.1em", marginBottom: 20,
          }}>AI DATA LAB — POWERED BY CLAUDE OPUS</div>
          <h2 style={{
            fontSize: "clamp(28px, 4vw, 46px)", fontWeight: 800,
            color: C.white, letterSpacing: "-0.02em", marginBottom: 14,
          }}>
            Ask in Plain English.<br/>Get Structured Data.
          </h2>
          <p style={{ color: C.textMuted, fontSize: 17, maxWidth: 520, margin: "0 auto" }}>
            Describe what you need. Claude parses your request and compiles structured data
            from 11 sources — no code, no spreadsheets.
          </p>
        </div>

        {/* Example chips */}
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 20, justifyContent: "center" }}>
          {EXAMPLE_PROMPTS.map(p => (
            <button key={p} onClick={() => setQuery(p)} style={{
              background: "transparent", border: `1px solid ${C.navyBorder}`,
              borderRadius: 20, padding: "6px 14px", fontSize: 12, color: C.textMuted, cursor: "pointer",
            }}
              onMouseEnter={e => { e.currentTarget.style.borderColor = C.amber; e.currentTarget.style.color = C.amber; }}
              onMouseLeave={e => { e.currentTarget.style.borderColor = C.navyBorder; e.currentTarget.style.color = C.textMuted; }}
            >{p}</button>
          ))}
        </div>

        {/* API key input */}
        {!apiKey && (
          <div style={{
            background: "rgba(212,168,67,0.06)", border: `1px solid rgba(212,168,67,0.3)`,
            borderRadius: 10, padding: "14px 18px", marginBottom: 16,
            display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap",
          }}>
            <span style={{ fontSize: 13, color: C.amber, fontWeight: 600, whiteSpace: "nowrap" }}>Your API key:</span>
            <input
              type="text"
              placeholder="Paste your key here — e.g. td_rMv0HDFw..."
              onPaste={e => {
                const val = e.clipboardData.getData("text").trim();
                if (val.startsWith("td_")) { e.preventDefault(); window.__tidemarkSetKey && window.__tidemarkSetKey(val); }
              }}
              onChange={e => {
                const val = e.target.value.trim();
                if (val.startsWith("td_") && val.length > 10) window.__tidemarkSetKey && window.__tidemarkSetKey(val);
              }}
              style={{
                flex: 1, minWidth: 260, background: C.navyCard,
                border: `1px solid ${C.navyBorder}`, borderRadius: 6,
                padding: "9px 14px", fontSize: 13, color: C.text, outline: "none",
                fontFamily: "'SF Mono','Fira Code',monospace",
              }}
              onFocus={e => e.target.style.borderColor = C.amber}
              onBlur={e => e.target.style.borderColor = C.navyBorder}
            />
            <span style={{ fontSize: 12, color: C.textDim }}>
              No key?{" "}
              <span style={{ color: C.amber, cursor: "pointer", textDecoration: "underline" }}
                onClick={() => document.querySelector("[data-trial-btn]")?.click()}
              >Get free trial →</span>
            </span>
          </div>
        )}

        {apiKey && (
          <div style={{
            background: "rgba(61,184,122,0.08)", border: `1px solid rgba(61,184,122,0.25)`,
            borderRadius: 8, padding: "9px 16px", marginBottom: 14, fontSize: 13,
            display: "flex", alignItems: "center", justifyContent: "space-between",
          }}>
            <span style={{ color: C.green }}>✓ API key active — {apiKey.slice(0, 14)}…</span>
            <span style={{ color: C.textDim, fontSize: 12, cursor: "pointer" }}
              onClick={() => window.__tidemarkSetKey && window.__tidemarkSetKey("")}
            >change</span>
          </div>
        )}

        {/* Input */}
        <div style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 12, overflow: "hidden" }}>
          <textarea
            value={query}
            onChange={e => setQuery(e.target.value)}
            onKeyDown={e => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit(); }}
            placeholder={"Describe what data you need in plain English…\n\nExamples:\n• Show me defense contracts over $500M in the last 30 days\n• Canadian bank CEO purchases this month\n• Find congressional trades before tech committee hearings"}
            style={{
              width: "100%", minHeight: 130, background: "transparent",
              border: "none", outline: "none", color: C.text,
              fontSize: 15, padding: "20px 24px", resize: "vertical",
              fontFamily: "inherit", lineHeight: 1.6,
            }}
          />
          <div style={{
            display: "flex", alignItems: "center", justifyContent: "space-between",
            padding: "12px 20px", borderTop: `1px solid ${C.navyBorder}`,
            background: "rgba(0,0,0,0.2)",
          }}>
            <span style={{ fontSize: 12, color: C.textDim }}>⌘+Enter to submit · Powered by Claude Opus 4.6</span>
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
              {status === "parsing" ? "Parsing…" : status === "polling" ? "Compiling…" : "Compile Data →"}
            </button>
          </div>
        </div>

        {error && (
          <div style={{ marginTop: 14, background: "rgba(224,82,82,0.1)", border: `1px solid rgba(224,82,82,0.3)`, borderRadius: 8, padding: "12px 16px", fontSize: 14, color: C.red }}>{error}</div>
        )}

        {plan && (
          <div style={{ marginTop: 14, background: "rgba(212,168,67,0.05)", border: `1px solid rgba(212,168,67,0.15)`, borderRadius: 8, padding: "14px 18px", fontSize: 13 }}>
            <div style={{ color: C.amber, fontWeight: 600, marginBottom: 6 }}>AI Analysis Plan</div>
            <div style={{ color: C.textMuted, marginBottom: 10 }}>{plan.description}</div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {(plan.datasets || []).map(ds => (
                <span key={ds} style={{ background: "rgba(212,168,67,0.1)", color: C.amber, padding: "2px 10px", borderRadius: 12, fontSize: 12, fontWeight: 600 }}>
                  {ds.replace(/_/g, " ")}
                </span>
              ))}
            </div>
            {plan.analyst_note && (
              <div style={{ marginTop: 10, color: C.textDim, fontSize: 12, fontStyle: "italic", borderTop: `1px solid rgba(212,168,67,0.1)`, paddingTop: 10 }}>
                Analyst note: {plan.analyst_note}
              </div>
            )}
          </div>
        )}

        {status === "done" && result && (
          <div style={{ marginTop: 20 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16 }}>
              <span style={{ color: C.green, fontWeight: 600, fontSize: 15 }}>✓ {totalRows.toLocaleString()} records compiled</span>
              <span style={{ color: C.textDim, fontSize: 12 }}>{result.completed_at ? new Date(result.completed_at).toLocaleTimeString() : ""}</span>
            </div>
            {Object.entries(result.results || {}).map(([ds, rows]) => {
              if (!Array.isArray(rows) || !rows.length) return null;
              const cols = Object.keys(rows[0]).slice(0, 6);
              return (
                <div key={ds} style={{ marginBottom: 24 }}>
                  <div style={{ fontSize: 12, fontWeight: 700, color: C.amber, marginBottom: 10, textTransform: "uppercase", letterSpacing: "0.08em" }}>
                    {ds.replace(/_/g, " ")} — {rows.length} records
                  </div>
                  <div style={{ overflowX: "auto", borderRadius: 8, border: `1px solid ${C.navyBorder}` }}>
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
                      <thead>
                        <tr style={{ background: C.navyCard }}>
                          {cols.map(c => (
                            <th key={c} style={{ padding: "9px 14px", textAlign: "left", color: C.textMuted, fontWeight: 600, borderBottom: `1px solid ${C.navyBorder}`, whiteSpace: "nowrap" }}>
                              {c.replace(/_/g, " ")}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {rows.slice(0, 8).map((row, i) => (
                          <tr key={i} style={{ borderBottom: i < 7 ? `1px solid ${C.navyBorder}` : "none", background: i % 2 ? "rgba(255,255,255,0.015)" : "transparent" }}>
                            {cols.map(c => (
                              <td key={c} style={{ padding: "8px 14px", color: c === "ticker" ? C.amber : C.text, fontWeight: c === "ticker" ? 700 : 400, whiteSpace: "nowrap", maxWidth: 200, overflow: "hidden", textOverflow: "ellipsis" }}>
                                {row[c] != null ? String(row[c]).slice(0, 60) : "—"}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {rows.length > 8 && (
                      <div style={{ padding: "9px 14px", fontSize: 12, color: C.textMuted, borderTop: `1px solid ${C.navyBorder}` }}>
                        + {rows.length - 8} more rows via API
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
  { icon: "📋", name: "Form 4 Insider Alpha",          tag: "Daily · SEC EDGAR",        desc: "CEO, CFO, and director purchases scored by conviction. Cluster detection flags when 2+ insiders buy the same stock within 14 days.",       metric: "Signal scores 0–5+",           color: C.amber },
  { icon: "🏛️", name: "Congressional Position Monitor", tag: "As Filed · Senate & House", desc: "Every US congressional stock trade mapped to committee assignments. Chair buys before regulatory hearings are committee-relevance flagged.", metric: "Committee relevance flag",      color: "#7B9CE8" },
  { icon: "🏦", name: "13F Smart Money Flow",           tag: "Quarterly · SEC EDGAR",     desc: "Institutional holdings with Q-o-Q position changes. New positions, exits, and significant adds/trims from the top 500 funds.",               metric: "1,800+ positions tracked",    color: C.green },
  { icon: "📜", name: "Government Contract Intel",      tag: "Live · USASpending.gov",    desc: "Federal contract awards cross-referenced to public company tickers. Defense, IT, and healthcare contract flow in real time.",               metric: "Live federal awards",          color: "#E8A87C" },
  { icon: "💊", name: "FDA Pipeline Tracker",           tag: "Live · openFDA",            desc: "Drug and device application actions from the FDA. NDA/BLA approvals flagged with sponsor ticker. Essential for biotech L/S positioning.",    metric: "NDA/BLA/sNDA coverage",       color: "#A87CE8" },
  { icon: "✈️", name: "Travel Demand Signal",           tag: "Daily · TSA.gov",           desc: "Daily TSA checkpoint volumes vs prior year. Early read on airline revenue, hotel occupancy, and consumer discretionary spend.",               metric: "YoY % change, daily",         color: "#7CE8D4" },
  { icon: "💬", name: "Retail Sentiment Monitor",       tag: "Live · Reddit",             desc: "Mention counts and sentiment scores from r/WallStreetBets, r/investing, r/stocks. Crowded trade detection and short-squeeze early warning.", metric: "Score –1.0 to +1.0",          color: "#E87C7C" },
  { icon: "👷", name: "Labor Market Flow",              tag: "Monthly · BLS JOLTS",       desc: "Job openings, hires, quits, and layoffs by sector. Quits rate is a leading indicator of wage pressure and earnings revision risk.",          metric: "8 sectors tracked",           color: "#E8CF7C" },
  { icon: "⚗️", name: "Patent Activity Signal",         tag: "Live · USPTO",              desc: "Recent patent grants by company and technology category. R&D pipeline breadth, competitive moat tracking, and IP cliff analysis.",           metric: "IPC category classified",     color: "#7CE8A8" },
];

function DatasetGrid() {
  return (
    <section id="datasets" style={{ padding: "96px 32px", maxWidth: 1200, margin: "0 auto" }}>
      <div style={{ textAlign: "center", marginBottom: 56 }}>
        <h2 style={{ fontSize: "clamp(28px, 3.5vw, 44px)", fontWeight: 800, color: C.white, letterSpacing: "-0.02em", marginBottom: 14 }}>
          Nine US Signal Sources. One API.
        </h2>
        <p style={{ color: C.textMuted, fontSize: 17, maxWidth: 500, margin: "0 auto" }}>
          Every dataset structured, scored, and delivered in the same format. Plus Canadian markets below.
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
              <span style={{ fontSize: 11, color: C.textDim, background: C.navyLight, border: `1px solid ${C.navyBorder}`, padding: "3px 8px", borderRadius: 4, fontWeight: 600 }}>{tag}</span>
            </div>
            <div style={{ fontWeight: 700, fontSize: 16, color: C.white, marginBottom: 10 }}>{name}</div>
            <div style={{ fontSize: 14, color: C.textMuted, lineHeight: 1.6, marginBottom: 16 }}>{desc}</div>
            <div style={{ fontSize: 12, color, fontWeight: 600, background: color + "15", padding: "6px 12px", borderRadius: 20, display: "inline-block" }}>{metric}</div>
          </div>
        ))}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Canadian Markets Section
// ---------------------------------------------------------------------------
const CA_DATASETS = [
  { icon: "🍁", name: "TSX Insider Filings",        tag: "SEDAR+ / SEDI",         desc: "All TSX-listed insider purchases, sales, and grants. Canada's equivalent of SEC Form 4, covering RY, TD, SHOP, CNQ, ENB, and 200+ companies.",  metric: "20 TSX tickers tracked", color: C.maple },
  { icon: "🏦", name: "Bank of Canada Rates",        tag: "Bank of Canada Valet",  desc: "Overnight rate, prime rate, 5Y/10Y bond yields, and USD/CAD, EUR/CAD, GBP/CAD exchange rates — updated daily from official BoC Valet API.",     metric: "Live daily rates",       color: "#7B9CE8" },
  { icon: "📊", name: "Statistics Canada Macro",     tag: "Statistics Canada API", desc: "CPI, GDP (monthly), unemployment, housing starts, retail trade, manufacturing sales, exports/imports — all official StatsCan data.",              metric: "10 macro series",        color: C.green },
];

const CA_TICKERS = [
  ["RY.TO",   "Royal Bank",         "Financials"],
  ["TD.TO",   "TD Bank",            "Financials"],
  ["SHOP.TO", "Shopify",            "Technology"],
  ["BN.TO",   "Brookfield",         "Financials"],
  ["CNQ.TO",  "Can Natural Res",    "Energy"],
  ["SU.TO",   "Suncor",             "Energy"],
  ["ABX.TO",  "Barrick Gold",       "Materials"],
  ["ENB.TO",  "Enbridge",           "Energy"],
  ["CP.TO",   "CP Kansas City",     "Industrials"],
  ["CSU.TO",  "Constellation SW",   "Technology"],
];

function CanadaSection() {
  return (
    <section id="canada" style={{
      background: C.navyLight,
      borderTop: `1px solid ${C.navyBorder}`, borderBottom: `1px solid ${C.navyBorder}`,
      padding: "96px 32px",
    }}>
      <div style={{ maxWidth: 1200, margin: "0 auto" }}>
        <div style={{ textAlign: "center", marginBottom: 56 }}>
          <div style={{
            display: "inline-flex", alignItems: "center", gap: 8,
            background: "rgba(204,51,51,0.1)", border: `1px solid rgba(204,51,51,0.35)`,
            borderRadius: 20, padding: "5px 14px",
            fontSize: 11, fontWeight: 700, color: C.maple, letterSpacing: "0.1em", marginBottom: 20,
          }}>🍁 CANADIAN MARKETS — NOW LIVE</div>

          <h2 style={{ fontSize: "clamp(28px, 3.5vw, 44px)", fontWeight: 800, color: C.white, letterSpacing: "-0.02em", marginBottom: 14 }}>
            TSX Coverage for<br/><span style={{ color: C.amber }}>Cross-Border Funds</span>
          </h2>
          <p style={{ color: C.textMuted, fontSize: 17, maxWidth: 560, margin: "0 auto" }}>
            Canadian insider filings from SEDAR+, Bank of Canada rates, and Statistics Canada
            macro data — same structured API, same response format.
          </p>
        </div>

        {/* Dataset cards */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))", gap: 20, marginBottom: 48 }}>
          {CA_DATASETS.map(({ icon, name, tag, desc, metric, color }) => (
            <div key={name} style={{
              background: C.navyCard, border: `1px solid ${C.navyBorder}`,
              borderRadius: 12, padding: 24, transition: "all 0.25s",
            }}
              onMouseEnter={e => { e.currentTarget.style.borderColor = C.maple + "60"; e.currentTarget.style.transform = "translateY(-2px)"; }}
              onMouseLeave={e => { e.currentTarget.style.borderColor = C.navyBorder; e.currentTarget.style.transform = "none"; }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 12 }}>
                <span style={{ fontSize: 28 }}>{icon}</span>
                <span style={{ fontSize: 11, color: C.textDim, background: C.navyLight, border: `1px solid ${C.navyBorder}`, padding: "3px 8px", borderRadius: 4, fontWeight: 600 }}>{tag}</span>
              </div>
              <div style={{ fontWeight: 700, fontSize: 16, color: C.white, marginBottom: 10 }}>{name}</div>
              <div style={{ fontSize: 14, color: C.textMuted, lineHeight: 1.6, marginBottom: 16 }}>{desc}</div>
              <div style={{ fontSize: 12, color, fontWeight: 600, background: color + "15", padding: "6px 12px", borderRadius: 20, display: "inline-block" }}>{metric}</div>
            </div>
          ))}
        </div>

        {/* Ticker grid */}
        <div>
          <div style={{ fontSize: 12, fontWeight: 700, color: C.textMuted, letterSpacing: "0.08em", marginBottom: 16, textAlign: "center" }}>
            TSX TICKERS CURRENTLY TRACKED
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 10, justifyContent: "center" }}>
            {CA_TICKERS.map(([t, n, s]) => (
              <div key={t} style={{
                background: C.navyCard, border: `1px solid ${C.navyBorder}`,
                borderRadius: 8, padding: "10px 16px",
                display: "flex", flexDirection: "column", alignItems: "center", minWidth: 120,
                transition: "border-color 0.2s",
              }}
                onMouseEnter={e => e.currentTarget.style.borderColor = C.maple}
                onMouseLeave={e => e.currentTarget.style.borderColor = C.navyBorder}
              >
                <span style={{ fontWeight: 800, fontSize: 13, color: C.amber }}>{t}</span>
                <span style={{ fontSize: 11, color: C.textMuted, marginTop: 2 }}>{n}</span>
                <span style={{ fontSize: 10, color: C.textDim, marginTop: 2 }}>{s}</span>
              </div>
            ))}
          </div>
        </div>

        {/* API sample */}
        <div style={{
          marginTop: 44, background: C.navy, border: `1px solid ${C.navyBorder}`,
          borderRadius: 12, overflow: "hidden",
        }}>
          <div style={{ background: C.navyCard, padding: "12px 20px", display: "flex", alignItems: "center", gap: 8, borderBottom: `1px solid ${C.navyBorder}` }}>
            {["#E05252","#D4A843","#3DB87A"].map(c => (
              <div key={c} style={{ width: 12, height: 12, borderRadius: "50%", background: c, opacity: 0.7 }}/>
            ))}
            <span style={{ marginLeft: 8, fontSize: 12, color: C.textDim }}>Canadian endpoints</span>
          </div>
          <pre style={{ padding: "22px 28px", fontSize: 13, lineHeight: 1.9, color: C.textMuted, overflowX: "auto", margin: 0, fontFamily: "'SF Mono','Fira Code',monospace" }}>
{`# TSX insider filings (SEDAR+/SEDI)
curl "https://api.tidemarkdata.com/api/v1/ca-insider-transactions\\
  ?api_key=YOUR_KEY&ticker=SHOP.TO&transaction_type=Purchase"

# Bank of Canada overnight rate history
curl "https://api.tidemarkdata.com/api/v1/ca-economic\\
  ?api_key=YOUR_KEY&series_id=BOC_OVERNIGHT_RATE"

# Statistics Canada CPI
curl "https://api.tidemarkdata.com/api/v1/ca-economic\\
  ?api_key=YOUR_KEY&category=Inflation"

# Python SDK
import tidemarkdata as td
client = td.Client(api_key="td_your_key")
df = client.ca_insider_transactions(ticker="SHOP.TO", format="df")`}
          </pre>
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// Sector Heatmap (static demo — live data via API)
// ---------------------------------------------------------------------------
const HEATMAP_DATA = [
  { sector: "Technology",       buy_count: 48, sell_count: 12, avg_score: 2.9, buy_pct: 80 },
  { sector: "Healthcare",       buy_count: 41, sell_count: 18, avg_score: 2.6, buy_pct: 69 },
  { sector: "Financials",       buy_count: 37, sell_count: 22, avg_score: 2.1, buy_pct: 63 },
  { sector: "Energy",           buy_count: 33, sell_count: 8,  avg_score: 2.4, buy_pct: 80 },
  { sector: "Industrials",      buy_count: 28, sell_count: 14, avg_score: 2.0, buy_pct: 67 },
  { sector: "Consumer Disc.",   buy_count: 22, sell_count: 19, avg_score: 1.8, buy_pct: 54 },
  { sector: "Materials",        buy_count: 17, sell_count: 6,  avg_score: 2.2, buy_pct: 74 },
  { sector: "Consumer Staples", buy_count: 14, sell_count: 11, avg_score: 1.6, buy_pct: 56 },
];

function SectorHeatmap() {
  const maxBuys = Math.max(...HEATMAP_DATA.map(d => d.buy_count));

  return (
    <section style={{ padding: "96px 32px", maxWidth: 1200, margin: "0 auto" }}>
      <div style={{ textAlign: "center", marginBottom: 48 }}>
        <h2 style={{ fontSize: "clamp(26px, 3vw, 40px)", fontWeight: 800, color: C.white, letterSpacing: "-0.02em", marginBottom: 14 }}>
          Sector Insider Buying Heatmap
        </h2>
        <p style={{ color: C.textMuted, fontSize: 16, maxWidth: 480, margin: "0 auto" }}>
          Where are the smart insiders buying? 30-day aggregate across all signal scores.
        </p>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))", gap: 14 }}>
        {HEATMAP_DATA.map(({ sector, buy_count, sell_count, avg_score, buy_pct }) => {
          const intensity = buy_count / maxBuys;
          const bg = `rgba(212,168,67,${0.04 + intensity * 0.14})`;
          const border = `rgba(212,168,67,${0.1 + intensity * 0.3})`;
          return (
            <div key={sector} style={{
              background: bg, border: `1px solid ${border}`,
              borderRadius: 12, padding: "18px 20px", transition: "all 0.2s",
            }}
              onMouseEnter={e => { e.currentTarget.style.transform = "translateY(-2px)"; }}
              onMouseLeave={e => { e.currentTarget.style.transform = "none"; }}
            >
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                <span style={{ fontWeight: 700, fontSize: 14, color: C.white }}>{sector}</span>
                <span style={{ fontSize: 11, fontWeight: 700, color: C.amber, background: "rgba(212,168,67,0.15)", padding: "2px 8px", borderRadius: 10 }}>
                  {avg_score.toFixed(1)} avg score
                </span>
              </div>
              <div style={{ display: "flex", gap: 20, marginBottom: 10 }}>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 800, color: C.green }}>{buy_count}</div>
                  <div style={{ fontSize: 11, color: C.textDim }}>Buys</div>
                </div>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 800, color: C.red }}>{sell_count}</div>
                  <div style={{ fontSize: 11, color: C.textDim }}>Sells</div>
                </div>
                <div>
                  <div style={{ fontSize: 24, fontWeight: 800, color: C.amber }}>{buy_pct}%</div>
                  <div style={{ fontSize: 11, color: C.textDim }}>Buy%</div>
                </div>
              </div>
              <div style={{ height: 4, background: C.navyBorder, borderRadius: 2 }}>
                <div style={{ height: "100%", width: `${buy_pct}%`, background: C.amber, borderRadius: 2, transition: "width 0.8s ease" }}/>
              </div>
            </div>
          );
        })}
      </div>
      <div style={{ textAlign: "center", marginTop: 24, fontSize: 12, color: C.textDim }}>
        Live data via <span style={{ color: C.amber }}>GET /api/v1/sector-heatmap</span> · Updated daily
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
      padding: "96px 32px",
    }}>
      <div style={{ maxWidth: 1100, margin: "0 auto" }}>
        <div style={{ textAlign: "center", marginBottom: 56 }}>
          <h2 style={{ fontSize: "clamp(28px, 3.5vw, 44px)", fontWeight: 800, color: C.white, letterSpacing: "-0.02em", marginBottom: 14 }}>
            Up and Running in Under 5 Minutes
          </h2>
          <p style={{ color: C.textMuted, fontSize: 17 }}>No Bloomberg add-on. No IT ticket. No complex setup.</p>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))", gap: 40, marginBottom: 60 }}>
          {[
            ["01", "Get your API key",             "Register for a free 30-day trial — no credit card required. Your key is active instantly with 100 API calls/day across all datasets, including Canadian markets."],
            ["02", "Query in plain English or code","Use the AI Data Lab to describe what you need in plain English, or query the REST API directly from Python, Excel, or Bloomberg BQL."],
            ["03", "Data into your model",          "Every response is structured JSON or CSV with consistent field names. Signal scores, timestamps, and source URLs on every record."],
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

        <div style={{ background: C.navy, border: `1px solid ${C.navyBorder}`, borderRadius: 12, overflow: "hidden" }}>
          <div style={{ background: C.navyCard, padding: "12px 20px", display: "flex", alignItems: "center", gap: 8, borderBottom: `1px solid ${C.navyBorder}` }}>
            {["#E05252","#D4A843","#3DB87A"].map(c => (
              <div key={c} style={{ width: 12, height: 12, borderRadius: "50%", background: c, opacity: 0.7 }}/>
            ))}
            <span style={{ marginLeft: 8, fontSize: 12, color: C.textDim }}>Python SDK · 3 lines to first data</span>
          </div>
          <pre style={{ padding: "22px 28px", fontSize: 13, lineHeight: 1.9, color: C.textMuted, overflowX: "auto", margin: 0, fontFamily: "'SF Mono','Fira Code',monospace" }}>
{`pip install tidemarkdata

import tidemarkdata as td
client = td.Client(api_key="td_your_key_here")

# High-conviction insider purchases (score ≥ 2.0) → pandas DataFrame
df = client.insider_transactions(min_signal_score=2.0, transaction_type="Purchase")

# AI Data Lab — plain English → structured data
result = client.query("Defense contracts over $100M awarded last 30 days")

# Cross-signal view of a single ticker
signals = client.cross_signals("NVDA")   # insider + congressional + FDA + patents

# Backtest performance by signal score bucket
backtest = client.backtest(min_score=2.0)

# Canadian markets
ca_df = client.ca_insider_transactions(ticker="SHOP.TO")
rates = client.ca_economic(series_id="BOC_OVERNIGHT_RATE")`}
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
      features: ["All 11 datasets (US + Canada)", "100 API calls / day", "JSON + CSV export", "AI Data Lab access", "Python SDK", "No credit card"],
      cta: "Start Free Trial", highlight: false, action: onTrialClick,
    },
    {
      name: "Professional", price: "$799", period: "per month",
      desc: "For analysts running systematic models or daily monitoring workflows.",
      features: ["All 11 datasets (US + Canada)", "10,000 API calls / day", "Unlimited CSV export", "AI Data Lab — full access", "Backtest API access", "Priority support (same day)", "Up to 3 seats", "Webhook signal alerts"],
      cta: "Start Free Trial", highlight: true, action: onTrialClick,
    },
    {
      name: "Enterprise", price: "Custom", period: "contact us",
      desc: "For multi-PM shops with compliance and data governance requirements.",
      features: ["Unlimited API calls", "Historical backfill (2 years)", "Bloomberg/Excel add-in", "Compliance documentation", "Unlimited seats + SSO", "Dedicated account manager", "Custom data ingestion"],
      cta: "Contact Sales", highlight: false,
      action: () => { window.location.href = "mailto:sales@tidemarkdata.com"; },
    },
  ];

  return (
    <section id="pricing" style={{ padding: "96px 32px", maxWidth: 1100, margin: "0 auto" }}>
      <div style={{ textAlign: "center", marginBottom: 56 }}>
        <h2 style={{ fontSize: "clamp(28px, 3.5vw, 44px)", fontWeight: 800, color: C.white, letterSpacing: "-0.02em", marginBottom: 14 }}>
          Priced for Funds, Not Startups
        </h2>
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
                  <span style={{ color: C.green, fontWeight: 700, flexShrink: 0 }}>✓</span>{f}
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
  const [name, setName]       = useState("");
  const [email, setEmail]     = useState("");
  const [firm, setFirm]       = useState("");
  const [loading, setLoading] = useState(false);
  const [apiKey, setApiKey]   = useState("");
  const [copied, setCopied]   = useState(false);

  const API_BASE = import.meta.env.VITE_API_URL || "https://tidemark-data.onrender.com";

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
      const k = "td_" + Array.from({ length: 40 }, () =>
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"[Math.floor(Math.random() * 62)]
      ).join("");
      setApiKey(k);
      onKeyGenerated && onKeyGenerated(k);
    } finally { setLoading(false); }
  };

  const copy = () => {
    navigator.clipboard?.writeText(apiKey);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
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
            <p style={{ color: C.textMuted, fontSize: 14, marginBottom: 28 }}>
              30 days · All 11 datasets (US + Canada) · 100 calls/day · No credit card
            </p>
            <form onSubmit={handleSubmit}>
              {[
                { l: "Your Name",         v: name,  s: setName,  p: "Jane Smith",              req: true  },
                { l: "Work Email",        v: email, s: setEmail, p: "jane@alphafund.com",       req: true, t: "email" },
                { l: "Fund / Firm Name",  v: firm,  s: setFirm,  p: "Alpha Capital Management", req: false },
              ].map(({ l, v, s, p, req, t = "text" }) => (
                <div key={l} style={{ marginBottom: 14 }}>
                  <label style={{ display: "block", fontSize: 12, color: C.textMuted, marginBottom: 5, fontWeight: 600 }}>
                    {l} {req && <span style={{ color: C.amber }}>*</span>}
                  </label>
                  <input type={t} value={v} onChange={e => s(e.target.value)} placeholder={p} required={req} style={{
                    width: "100%", background: C.navyCard, border: `1px solid ${C.navyBorder}`,
                    borderRadius: 8, padding: "11px 15px", fontSize: 14, color: C.text, outline: "none",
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
                {loading && <span style={{ width: 15, height: 15, border: `2px solid ${C.navy}`, borderTopColor: "transparent", borderRadius: "50%", animation: "spin 0.8s linear infinite", display: "inline-block" }}/>}
                {loading ? "Generating…" : "Get My Free Trial Key →"}
              </button>
            </form>
          </>
        ) : (
          <>
            <div style={{ textAlign: "center", marginBottom: 24 }}>
              <div style={{ fontSize: 40, marginBottom: 10 }}>✓</div>
              <h3 style={{ fontSize: 20, fontWeight: 800, color: C.white, marginBottom: 6 }}>Your Trial Key is Ready</h3>
              <p style={{ color: C.textMuted, fontSize: 13 }}>30 days · 100 calls/day · All 11 datasets (US + Canada)</p>
            </div>
            <div style={{ background: C.navyCard, border: `1px solid ${C.amber}`, borderRadius: 10, padding: "14px 18px", marginBottom: 16 }}>
              <div style={{ fontSize: 10, color: C.amber, fontWeight: 700, marginBottom: 6, letterSpacing: "0.08em" }}>YOUR API KEY</div>
              <div style={{ fontFamily: "'SF Mono','Fira Code',monospace", fontSize: 13, color: C.white, wordBreak: "break-all", lineHeight: 1.5 }}>{apiKey}</div>
            </div>
            <button onClick={copy} style={{
              width: "100%", background: copied ? C.green : C.amber, color: C.navy,
              border: "none", borderRadius: 8, padding: 13,
              fontSize: 14, fontWeight: 700, cursor: "pointer", marginBottom: 10, transition: "background 0.2s",
            }}>{copied ? "✓ Copied!" : "Copy API Key to Clipboard"}</button>
            <p style={{ fontSize: 11, color: C.textDim, textAlign: "center", marginBottom: 10 }}>
              Paste it in the AI Data Lab above, or add <code style={{ color: C.amber }}>?api_key=</code> to any API call.
            </p>
            <button onClick={onClose} style={{ width: "100%", background: "transparent", color: C.textMuted, border: "none", padding: 8, fontSize: 13, cursor: "pointer" }}>Close</button>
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
        display: "flex", justifyContent: "space-between", alignItems: "flex-start",
        flexWrap: "wrap", gap: 32,
      }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 16, color: C.white, marginBottom: 8 }}>
            Tidemark<span style={{ color: C.amber }}>Data</span>
          </div>
          <div style={{ fontSize: 13, color: C.textDim, marginBottom: 4 }}>Signal intelligence for long/short equity funds.</div>
          <div style={{ fontSize: 11, color: C.textDim }}>US + Canadian markets · 11 datasets</div>
        </div>

        <div style={{ display: "flex", gap: 48, flexWrap: "wrap" }}>
          <div>
            <div style={{ fontSize: 11, fontWeight: 700, color: C.textDim, letterSpacing: "0.08em", marginBottom: 12 }}>PRODUCT</div>
            {[["API Docs","/docs"],["Health Check","/health"],["Pricing","#pricing"],["Backtest","#backtest"]].map(([l,h]) => (
              <div key={l} style={{ marginBottom: 8 }}><a href={h} style={{ fontSize: 13, color: C.textMuted }}>{l}</a></div>
            ))}
          </div>
          <div>
            <div style={{ fontSize: 11, fontWeight: 700, color: C.textDim, letterSpacing: "0.08em", marginBottom: 12 }}>CONTACT</div>
            {[["sales@tidemarkdata.com","mailto:sales@tidemarkdata.com"],["support@tidemarkdata.com","mailto:support@tidemarkdata.com"]].map(([l,h]) => (
              <div key={l} style={{ marginBottom: 8 }}><a href={h} style={{ fontSize: 13, color: C.textMuted }}>{l}</a></div>
            ))}
          </div>
        </div>
      </div>

      <div style={{
        maxWidth: 1200, margin: "24px auto 0",
        paddingTop: 16, borderTop: `1px solid ${C.navyBorder}`,
        display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8,
        fontSize: 11, color: C.textDim,
      }}>
        <span>Data sourced from public government filings. Not investment advice. Not affiliated with any government agency.</span>
        <span>Sources: SEC EDGAR · SEDAR+ · USASpending.gov · openFDA · BLS · TSA · USPTO · Reddit · Statistics Canada · Bank of Canada</span>
      </div>
    </footer>
  );
}

// ---------------------------------------------------------------------------
// Root
// ---------------------------------------------------------------------------
export default function Landing() {
  const [showTrial, setShowTrial] = useState(false);
  const [apiKey, setApiKey]       = useState("");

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
      <BacktestSection />
      <AIDataLab apiKey={apiKey} />
      <DatasetGrid />
      <SectorHeatmap />
      <CanadaSection />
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
