/**
 * Tidemark Data — Ticker Tear Sheet
 *
 * Printable / PDF-ready signal summary for a single ticker.
 * Access: /tearsheet?ticker=NVDA&api_key=td_your_key
 *
 * Shows: insider activity, congressional trades, institutional flow,
 *        backtest performance, sentiment, government contracts, and FDA pipeline.
 *
 * Print to PDF via browser print (Ctrl+P / Cmd+P) — styles optimised for A4/Letter.
 */

import { useState, useEffect } from "react";

const C = {
  navy:       "#0A1628",
  navyLight:  "#0F1E38",
  navyCard:   "#111D30",
  navyBorder: "#1C2E4A",
  amber:      "#D4A843",
  text:       "#E8E4DC",
  textMuted:  "#8A9AB5",
  textDim:    "#5A6880",
  green:      "#3DB87A",
  red:        "#E05252",
  white:      "#FFFFFF",
};

function TearSheetStyles() {
  return (
    <style>{`
      *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
      body {
        font-family: -apple-system, 'SF Pro Display', 'Helvetica Neue', Arial, sans-serif;
        background: ${C.navy};
        color: ${C.text};
        -webkit-font-smoothing: antialiased;
        font-size: 13px;
        line-height: 1.5;
      }
      @media print {
        body { background: white !important; color: #111 !important; font-size: 11px; }
        .no-print { display: none !important; }
        .print-page { padding: 12px !important; }
        .card { background: #f9f9f9 !important; border: 1px solid #ddd !important; border-radius: 6px !important; }
        .section-title { color: #333 !important; }
        .label { color: #666 !important; }
        .value { color: #111 !important; }
        .badge { background: #eee !important; color: #333 !important; }
        .buy  { color: #1a7a40 !important; }
        .sell { color: #a02020 !important; }
        .amber { color: #8a6a00 !important; }
        .green { color: #1a7a40 !important; }
        .red   { color: #a02020 !important; }
        table th, table td { border-color: #ddd !important; }
        table thead { background: #f0f0f0 !important; }
      }
      ::-webkit-scrollbar { width: 4px; }
      ::-webkit-scrollbar-track { background: ${C.navy}; }
      ::-webkit-scrollbar-thumb { background: ${C.navyBorder}; border-radius: 2px; }
    `}</style>
  );
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function getParam(key) {
  return new URLSearchParams(window.location.search).get(key) || "";
}

function fmt(val, prefix = "", suffix = "") {
  if (val == null) return "—";
  if (typeof val === "number") return prefix + val.toLocaleString() + suffix;
  return String(val);
}

function fmtDate(d) {
  if (!d) return "—";
  return d.slice(0, 10);
}

function SignalBadge({ score }) {
  const s = parseFloat(score) || 0;
  const color = s >= 3 ? C.green : s >= 2 ? C.amber : C.textMuted;
  return (
    <span className="badge" style={{
      display: "inline-flex", alignItems: "center",
      background: color + "20", color, padding: "2px 8px",
      borderRadius: 10, fontSize: 11, fontWeight: 700,
    }}>{s.toFixed(1)}</span>
  );
}

function SectionHeader({ title, count, color = C.amber }) {
  return (
    <div style={{
      display: "flex", alignItems: "center", justifyContent: "space-between",
      marginBottom: 10, paddingBottom: 8, borderBottom: `1px solid ${C.navyBorder}`,
    }}>
      <span className="section-title" style={{ fontWeight: 700, fontSize: 12, color, letterSpacing: "0.07em", textTransform: "uppercase" }}>
        {title}
      </span>
      {count != null && (
        <span className="badge" style={{ fontSize: 11, color: C.textDim, background: C.navyCard, padding: "2px 8px", borderRadius: 8 }}>
          {count} records
        </span>
      )}
    </div>
  );
}

function EmptyState({ msg = "No data" }) {
  return <div style={{ color: C.textDim, fontSize: 12, padding: "12px 0", fontStyle: "italic" }}>{msg}</div>;
}

// ---------------------------------------------------------------------------
// Data table component
// ---------------------------------------------------------------------------
function MiniTable({ rows, cols, colorFn }) {
  if (!rows || !rows.length) return <EmptyState />;
  return (
    <div style={{ overflowX: "auto" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
        <thead>
          <tr>
            {cols.map(([key, label]) => (
              <th key={key} style={{
                padding: "6px 10px", textAlign: "left", whiteSpace: "nowrap",
                fontWeight: 600, fontSize: 11, color: C.textMuted,
                borderBottom: `1px solid ${C.navyBorder}`,
              }}>{label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} style={{ background: i % 2 ? "rgba(255,255,255,0.02)" : "transparent" }}>
              {cols.map(([key]) => {
                const val = row[key];
                const style = {
                  padding: "6px 10px", borderBottom: `1px solid ${C.navyBorder}20`,
                  whiteSpace: "nowrap", maxWidth: 180, overflow: "hidden", textOverflow: "ellipsis",
                };
                if (colorFn) Object.assign(style, colorFn(key, val, row));
                return (
                  <td key={key} style={style}>
                    {val != null ? String(val).slice(0, 50) : "—"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main tear sheet
// ---------------------------------------------------------------------------
export default function TearSheet() {
  const ticker  = (getParam("ticker") || "NVDA").toUpperCase();
  const apiKey  = getParam("api_key");
  const API_BASE = import.meta.env.VITE_API_URL || "https://tidemark-data.onrender.com";

  const [signals,  setSignals]  = useState(null);
  const [backtest, setBacktest] = useState(null);
  const [loading,  setLoading]  = useState(true);
  const [error,    setError]    = useState("");

  useEffect(() => {
    if (!apiKey) { setError("No API key — add ?api_key=td_your_key to the URL"); setLoading(false); return; }

    const headers = { "X-API-Key": apiKey };
    Promise.all([
      fetch(`${API_BASE}/api/v1/cross-signals?ticker=${ticker}&api_key=${apiKey}`, { headers }).then(r => r.json()),
      fetch(`${API_BASE}/api/v1/backtest?min_score=0&api_key=${apiKey}`, { headers }).then(r => r.json()),
    ]).then(([sig, bt]) => {
      setSignals(sig);
      setBacktest(bt);
      setLoading(false);
    }).catch(e => {
      setError(e.message);
      setLoading(false);
    });
  }, [ticker, apiKey]);

  if (loading) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", minHeight: "100vh", flexDirection: "column", gap: 16 }}>
      <TearSheetStyles />
      <div style={{ width: 32, height: 32, border: `3px solid ${C.navyBorder}`, borderTopColor: C.amber, borderRadius: "50%", animation: "spin 0.8s linear infinite" }}/>
      <div style={{ color: C.textMuted, fontSize: 14 }}>Loading {ticker} signals…</div>
      <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>
    </div>
  );

  if (error) return (
    <div style={{ display: "flex", alignItems: "center", justifyContent: "center", minHeight: "100vh", flexDirection: "column", gap: 12 }}>
      <TearSheetStyles />
      <div style={{ color: C.red, fontSize: 16, fontWeight: 700 }}>Error loading tear sheet</div>
      <div style={{ color: C.textMuted, fontSize: 13 }}>{error}</div>
      <a href="/" style={{ color: C.amber, fontSize: 13, marginTop: 8 }}>← Back to Tidemark Data</a>
    </div>
  );

  const s    = signals?.signals || {};
  const ins  = s.insider_transactions || [];
  const cong = s.congressional_trades || [];
  const hold = s.institutional_holdings || [];
  const gov  = s.gov_contracts || [];
  const fda  = s.fda_pipeline || [];
  const sent = s.sentiment || [];
  const pat  = s.patents || [];
  const bt   = backtest?.buckets?.filter(b => b.score_bucket === "3+") || [];

  // Top insider signal score
  const topScore = ins.reduce((m, r) => Math.max(m, parseFloat(r.signal_score) || 0), 0);
  const recentBuys = ins.filter(r => r.transaction_type === "P" || r.transaction_type === "Purchase").length;
  const avgSentiment = sent.length ? (sent.reduce((s, r) => s + (r.sentiment_score || 0), 0) / sent.length).toFixed(2) : null;

  return (
    <>
      <TearSheetStyles />

      {/* Toolbar (hidden on print) */}
      <div className="no-print" style={{
        background: C.navyLight, borderBottom: `1px solid ${C.navyBorder}`,
        padding: "12px 24px", display: "flex", alignItems: "center", gap: 16,
        position: "sticky", top: 0, zIndex: 10,
      }}>
        <a href="/" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <svg width="22" height="22" viewBox="0 0 28 28">
            <rect width="28" height="28" rx="6" fill={C.amber}/>
            <path d="M7 21 L14 9 L21 21" stroke={C.navy} strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
            <circle cx="14" cy="9" r="2.2" fill={C.navy}/>
          </svg>
          <span style={{ fontWeight: 700, fontSize: 14, color: C.white }}>Tidemark<span style={{ color: C.amber }}>Data</span></span>
        </a>

        <span style={{ color: C.navyBorder }}>|</span>
        <span style={{ fontWeight: 700, color: C.amber, fontSize: 16 }}>{ticker}</span>
        <span style={{ color: C.textMuted, fontSize: 13 }}>Signal Tear Sheet</span>

        <div style={{ marginLeft: "auto", display: "flex", gap: 10 }}>
          <a href={`/tearsheet?ticker=${encodeURIComponent(ticker)}&api_key=${apiKey}`}
            style={{
              fontSize: 12, color: C.textMuted, border: `1px solid ${C.navyBorder}`,
              borderRadius: 6, padding: "6px 14px", cursor: "pointer",
            }}
          >↻ Refresh</a>
          <button onClick={() => window.print()} style={{
            background: C.amber, color: C.navy, border: "none",
            borderRadius: 6, padding: "7px 18px",
            fontSize: 13, fontWeight: 700, cursor: "pointer",
          }}>Print / Save PDF</button>
        </div>
      </div>

      {/* Tear sheet content */}
      <div className="print-page" style={{ maxWidth: 1100, margin: "0 auto", padding: "24px 24px 48px" }}>

        {/* Header */}
        <div style={{
          display: "flex", justifyContent: "space-between", alignItems: "flex-start",
          marginBottom: 20, paddingBottom: 16, borderBottom: `2px solid ${C.amber}`,
        }}>
          <div>
            <div style={{ fontSize: 32, fontWeight: 900, color: C.white, letterSpacing: "-0.02em" }}>{ticker}</div>
            <div style={{ fontSize: 14, color: C.textMuted, marginTop: 4 }}>
              Signal Tear Sheet · Generated {new Date().toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" })}
            </div>
          </div>

          {/* Summary badges */}
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap", justifyContent: "flex-end" }}>
            <div style={{ textAlign: "center", background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: "10px 16px", minWidth: 80 }}>
              <div className="amber" style={{ fontSize: 22, fontWeight: 800, color: C.amber }}>{topScore.toFixed(1)}</div>
              <div className="label" style={{ fontSize: 10, color: C.textDim, marginTop: 2 }}>Top Score</div>
            </div>
            <div style={{ textAlign: "center", background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: "10px 16px", minWidth: 80 }}>
              <div className="green" style={{ fontSize: 22, fontWeight: 800, color: C.green }}>{recentBuys}</div>
              <div className="label" style={{ fontSize: 10, color: C.textDim, marginTop: 2 }}>Recent Buys</div>
            </div>
            <div style={{ textAlign: "center", background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: "10px 16px", minWidth: 80 }}>
              <div style={{ fontSize: 22, fontWeight: 800, color: avgSentiment > 0 ? C.green : avgSentiment < 0 ? C.red : C.textMuted }}>
                {avgSentiment != null ? avgSentiment : "—"}
              </div>
              <div className="label" style={{ fontSize: 10, color: C.textDim, marginTop: 2 }}>Sentiment</div>
            </div>
            <div style={{ textAlign: "center", background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: "10px 16px", minWidth: 80 }}>
              <div className="amber" style={{ fontSize: 22, fontWeight: 800, color: C.amber }}>{signals?.signal_counts ? Object.values(signals.signal_counts).reduce((a, b) => a + b, 0) : 0}</div>
              <div className="label" style={{ fontSize: 10, color: C.textDim, marginTop: 2 }}>Total Signals</div>
            </div>
          </div>
        </div>

        {/* 2-column grid */}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>

          {/* ── Insider Transactions ── */}
          <div className="card" style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: 16, gridColumn: "1 / -1" }}>
            <SectionHeader title="Insider Transactions (SEC Form 4)" count={ins.length} color={C.amber} />
            <MiniTable
              rows={ins.slice(0, 8)}
              cols={[
                ["trade_date",       "Date"],
                ["insider_name",     "Insider"],
                ["insider_title",    "Title"],
                ["transaction_type", "Type"],
                ["shares",           "Shares"],
                ["total_value",      "Value (USD)"],
                ["signal_score",     "Score"],
              ]}
              colorFn={(key, val, row) => {
                if (key === "transaction_type") return { color: (val === "P" || val === "Purchase") ? C.green : C.red, fontWeight: 700 };
                if (key === "signal_score") return { color: parseFloat(val) >= 2 ? C.green : C.textMuted, fontWeight: 700 };
                if (key === "total_value" && val) return { color: C.amber };
                return {};
              }}
            />
          </div>

          {/* ── Congressional Trades ── */}
          <div className="card" style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: 16 }}>
            <SectionHeader title="Congressional Trades" count={cong.length} color="#7B9CE8" />
            <MiniTable
              rows={cong.slice(0, 6)}
              cols={[
                ["disclosure_date",  "Date"],
                ["member_name",      "Member"],
                ["chamber",          "Chamber"],
                ["transaction_type", "Type"],
                ["amount_range_low", "Amount ($)"],
              ]}
              colorFn={(key, val) => {
                if (key === "transaction_type") return { color: (val || "").toLowerCase().includes("purchase") ? C.green : C.red, fontWeight: 600 };
                return {};
              }}
            />
          </div>

          {/* ── Institutional Holdings ── */}
          <div className="card" style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: 16 }}>
            <SectionHeader title="Institutional Holdings (13F)" count={hold.length} color={C.green} />
            <MiniTable
              rows={hold.slice(0, 6)}
              cols={[
                ["period_date",      "Period"],
                ["filer_name",       "Fund"],
                ["shares_held",      "Shares"],
                ["value_thousands",  "Value ($k)"],
                ["share_change",     "Δ Shares"],
                ["is_new_position",  "New Pos"],
              ]}
              colorFn={(key, val) => {
                if (key === "share_change") return { color: parseFloat(val) > 0 ? C.green : parseFloat(val) < 0 ? C.red : C.textMuted };
                if (key === "is_new_position" && val) return { color: C.amber, fontWeight: 700 };
                return {};
              }}
            />
          </div>

          {/* ── Backtest ── */}
          <div className="card" style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: 16 }}>
            <SectionHeader title="Backtest Performance (Score 3+ Signals)" count={null} color={C.green} />
            {bt.length ? (
              <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
                {bt.slice(0, 3).map(b => (
                  <div key={b.holding_days} style={{ background: "rgba(61,184,122,0.07)", border: `1px solid rgba(61,184,122,0.2)`, borderRadius: 8, padding: "12px 14px" }}>
                    <div style={{ fontSize: 10, color: C.textDim, marginBottom: 6, fontWeight: 600 }}>{b.holding_days}-DAY HOLD</div>
                    <div className="green" style={{ fontSize: 18, fontWeight: 800, color: C.green }}>+{b.avg_return_pct}%</div>
                    <div style={{ fontSize: 10, color: C.textDim }}>return</div>
                    <div style={{ fontSize: 14, fontWeight: 700, color: C.amber, marginTop: 6 }}>+{b.avg_alpha_pct}%</div>
                    <div style={{ fontSize: 10, color: C.textDim }}>alpha vs SPY</div>
                    <div style={{ fontSize: 12, color: C.text, marginTop: 6 }}>{b.win_rate_pct}% win rate</div>
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState msg="No backtest data — run refresh=true to compute" />
            )}
          </div>

          {/* ── Government Contracts ── */}
          <div className="card" style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: 16 }}>
            <SectionHeader title="Government Contracts" count={gov.length} color="#E8A87C" />
            <MiniTable
              rows={gov.slice(0, 5)}
              cols={[
                ["award_date",       "Date"],
                ["awarding_agency",  "Agency"],
                ["contract_value",   "Value ($)"],
                ["description",      "Description"],
              ]}
              colorFn={(key, val) => {
                if (key === "contract_value") return { color: C.amber, fontWeight: 700 };
                return {};
              }}
            />
          </div>

          {/* ── FDA Pipeline ── */}
          <div className="card" style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: 16 }}>
            <SectionHeader title="FDA Pipeline" count={fda.length} color="#A87CE8" />
            <MiniTable
              rows={fda.slice(0, 5)}
              cols={[
                ["approval_date",    "Date"],
                ["drug_name",        "Drug"],
                ["application_type", "Type"],
                ["action_type",      "Action"],
                ["indication",       "Indication"],
              ]}
              colorFn={(key, val) => {
                if (key === "action_type" && (val || "").toLowerCase().includes("approv")) return { color: C.green, fontWeight: 700 };
                return {};
              }}
            />
          </div>

          {/* ── Social Sentiment ── */}
          <div className="card" style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: 16 }}>
            <SectionHeader title="Social Sentiment (Reddit)" count={sent.length} color="#E87C7C" />
            <MiniTable
              rows={sent.slice(0, 7)}
              cols={[
                ["sentiment_date",  "Date"],
                ["source",          "Source"],
                ["mention_count",   "Mentions"],
                ["sentiment_score", "Score"],
              ]}
              colorFn={(key, val) => {
                if (key === "sentiment_score") return { color: parseFloat(val) > 0 ? C.green : parseFloat(val) < 0 ? C.red : C.textMuted, fontWeight: 700 };
                return {};
              }}
            />
          </div>

          {/* ── Patents ── */}
          <div className="card" style={{ background: C.navyCard, border: `1px solid ${C.navyBorder}`, borderRadius: 10, padding: 16 }}>
            <SectionHeader title="Patent Activity (USPTO)" count={pat.length} color="#7CE8A8" />
            <MiniTable
              rows={pat.slice(0, 5)}
              cols={[
                ["patent_date",  "Date"],
                ["patent_title", "Title"],
                ["category",     "Category"],
                ["num_claims",   "Claims"],
              ]}
              colorFn={() => ({})}
            />
          </div>

        </div>

        {/* Footer */}
        <div style={{ marginTop: 28, paddingTop: 16, borderTop: `1px solid ${C.navyBorder}`, display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <svg width="16" height="16" viewBox="0 0 28 28">
              <rect width="28" height="28" rx="6" fill={C.amber}/>
              <path d="M7 21 L14 9 L21 21" stroke={C.navy} strokeWidth="2.5" fill="none" strokeLinejoin="round"/>
              <circle cx="14" cy="9" r="2.2" fill={C.navy}/>
            </svg>
            <span style={{ fontWeight: 700, fontSize: 12, color: C.white }}>Tidemark<span style={{ color: C.amber }}>Data</span></span>
            <span style={{ color: C.textDim, fontSize: 11 }}>· tidemarkdata.com</span>
          </div>
          <div style={{ fontSize: 10, color: C.textDim, maxWidth: 500, textAlign: "right", lineHeight: 1.5 }}>
            Data sourced from SEC EDGAR, USASpending.gov, openFDA, BLS, TSA.gov, USPTO, and Reddit.
            Not investment advice. Past performance does not guarantee future results.
          </div>
        </div>
      </div>
    </>
  );
}
