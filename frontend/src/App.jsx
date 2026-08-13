import { useState } from "react";
import "./App.css";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

function extractErrorDetail(body, fallback) {
  if (!body) return fallback;
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail) && body.detail.length > 0) {
    const messages = body.detail
      .map((d) => (d && typeof d.msg === "string" ? d.msg.replace(/^Value error,\s*/, "") : null))
      .filter(Boolean);
    if (messages.length > 0) return messages.join(" ");
  }
  return fallback;
}

function jumpToCategory(className) {
  const target = document.getElementById(`category-${className}`);
  if (!target) return;
  target.scrollIntoView({ behavior: "smooth", block: "center" });
  target.classList.remove("highlight");
  // Force reflow so the animation replays even on a repeat click.
  void target.offsetWidth;
  target.classList.add("highlight");
  setTimeout(() => target.classList.remove("highlight"), 1000);
}

function SignalChart({ positive, negative, urgent }) {
  const rows = [
    { label: "Positive", count: positive, className: "positive" },
    { label: "Negative", count: negative, className: "negative" },
    { label: "Urgent", count: urgent, className: "urgent" },
  ];
  const max = Math.max(1, ...rows.map((r) => r.count));

  return (
    <div className="chart">
      {rows.map((r) => (
        <div className="chart-row" key={r.label} onClick={() => jumpToCategory(r.className)}>
          <span className="chart-label">{r.label}</span>
          <div className="chart-track">
            <div
              className={`chart-bar ${r.className}`}
              style={{ width: `${Math.max(4, (r.count / max) * 100)}%` }}
            />
          </div>
          <span className="chart-count">{r.count}</span>
        </div>
      ))}
    </div>
  );
}

function isEmptyBrief(result) {
  return (
    result.positive.length === 0 &&
    result.negative.length === 0 &&
    result.urgent.length === 0 &&
    result.top_three.length === 0 &&
    result.sources.length === 0
  );
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    } catch {
      // no-op
    }
  }

  return (
    <button
      type="button"
      className="copy-btn"
      onClick={handleCopy}
      aria-label={copied ? "Copied to clipboard" : "Copy to clipboard"}
      title={copied ? "Copied!" : "Copy"}
    >
      {copied ? "✓" : "⧉"}
    </button>
  );
}

function toCopyText(items, { numbered = false } = {}) {
  return items.map((item, i) => (numbered ? `${i + 1}. ${item}` : `• ${item}`)).join("\n");
}

function CategoryCard({ title, className, items, emptyText }) {
  return (
    <section id={`category-${className}`} className={`category ${className}`}>
      <div className="block-header">
        <span className="label">{title}</span>
        {items.length > 0 && <CopyButton text={toCopyText(items)} />}
      </div>
      {items.length > 0 ? (
        <ul>
          {items.map((item, i) => (
            <li key={i}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="empty">{emptyText}</p>
      )}
    </section>
  );
}

const _FORMAT_BADGES = {
  pdf: { label: "PDF", className: "badge-pdf" },
  pptx: { label: "PPT", className: "badge-pptx" },
  docx: { label: "DOC", className: "badge-docx" },
};

function FormatBadge({ kind }) {
  const { label, className } = _FORMAT_BADGES[kind];
  return (
    <span className={`format-badge ${className}`} aria-hidden="true">
      {label}
    </span>
  );
}

function ExportBar({ result }) {
  const [downloadingKind, setDownloadingKind] = useState(null);
  const [downloadError, setDownloadError] = useState("");

  async function downloadFile(kind, extension) {
    setDownloadingKind(kind);
    setDownloadError("");
    try {
      const res = await fetch(`${API_URL}/api/export/${kind}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(result),
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(extractErrorDetail(body, `Download failed (${res.status})`));
      }
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${result.company.replace(/\s+/g, "_")}_brief.${extension}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (e) {
      setDownloadError(e.message || "Couldn't download the file.");
    } finally {
      setDownloadingKind(null);
    }
  }

  return (
    <>
      <button
        className="secondary download-btn"
        onClick={() => downloadFile("pdf", "pdf")}
        disabled={!!downloadingKind}
      >
        <FormatBadge kind="pdf" />
        {downloadingKind === "pdf" ? "Preparing…" : "Download PDF"}
      </button>
      <button
        className="secondary download-btn"
        onClick={() => downloadFile("pptx", "pptx")}
        disabled={!!downloadingKind}
      >
        <FormatBadge kind="pptx" />
        {downloadingKind === "pptx" ? "Preparing…" : "Download Deck"}
      </button>
      <button
        className="secondary download-btn"
        onClick={() => downloadFile("docx", "docx")}
        disabled={!!downloadingKind}
      >
        <FormatBadge kind="docx" />
        {downloadingKind === "docx" ? "Preparing…" : "Download Word"}
      </button>
      {downloadError && <span className="export-status error">{downloadError}</span>}
    </>
  );
}

export default function App() {
  const [company, setCompany] = useState("");
  const [loading, setLoading] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const [result, setResult] = useState(null);

  async function getBrief() {
    if (!company.trim()) return;
    setLoading(true);
    setFeedback(null);
    setResult(null);

    try {
      const res = await fetch(`${API_URL}/api/insights`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ company: company.trim() }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        const message = extractErrorDetail(body, `Request failed (${res.status})`);
        // 422 means the input itself doesn't look like a company name --
        // that's guidance for the user to fix, not the app being broken.
        setFeedback({ kind: res.status === 422 ? "notice" : "error", message });
        return;
      }

      setResult(await res.json());
    } catch (e) {
      setFeedback({
        kind: "error",
        message: e.message || "Something went wrong fetching this brief.",
      });
    } finally {
      setLoading(false);
    }
  }

  function handleKeydown(e) {
    if (e.key === "Enter") getBrief();
  }

  return (
    <main>
      <div className="shell">
        <header>
          {/* Text wordmark placeholder, not Bain's actual logo mark --
              reproducing a company's trademarked logo artwork isn't
              something to fabricate here. Swap for the official SVG/PNG
              asset from Bain's brand team before this goes anywhere real. */}
          <div className="brand-mark" aria-label="Bain & Company">
            BAIN <span className="brand-amp">&amp;</span> COMPANY
          </div>
          <span className="eyebrow">Client Insight Brief</span>
          <h1>Walk in sharper.</h1>
          <p className="sub">
            Enter a company. Get the news that matters before your next conversation.
          </p>
        </header>

        <div className="search-row">
          <input
            type="text"
            placeholder="e.g. Stripe, Unilever, Databricks…"
            value={company}
            onChange={(e) => setCompany(e.target.value)}
            onKeyDown={handleKeydown}
            disabled={loading}
          />
          <button onClick={getBrief} disabled={loading || !company.trim()}>
            {loading ? "Reading…" : "GO"}
          </button>
          {result && !isEmptyBrief(result) && <ExportBar result={result} />}
        </div>

        {feedback && (
          <div className={`panel ${feedback.kind}`}>
            <strong>
              {feedback.kind === "error" ? "Couldn't build a brief." : "One thing first"}
            </strong>
            <p>{feedback.message}</p>
          </div>
        )}

        {loading && (
          <div className="panel loading">
            <div className="spinner" role="status" aria-label="Loading">
              <div className="newspaper-doodle" aria-hidden="true">
                <div className="newspaper-body">
                  <div className="np-line"></div>
                  <div className="np-line"></div>
                  <div className="np-line short"></div>
                </div>
                <div className="newspaper-page"></div>
              </div>
              <span className="spinner-text">Flipping through today's headlines…</span>
            </div>
            <div className="pulse-line"></div>
            <div className="pulse-line short"></div>
            <div className="pulse-line"></div>
          </div>
        )}

        {result && isEmptyBrief(result) && (
          <div className="panel notice">
            <strong>No recent news found for {result.company}.</strong>
            <p>Consider checking the spelling or trying a related entity name.</p>
          </div>
        )}

        {result && !isEmptyBrief(result) && (
          <div className="brief">
            <div className="dashboard-row">
              <section className="chart-card">
                <span className="label">News sentiment breakdown</span>
                <SignalChart
                  positive={result.positive.length}
                  negative={result.negative.length}
                  urgent={result.urgent.length}
                />
              </section>

              {result.top_three.length > 0 && (
                <section className="top-three">
                  <div className="block-header">
                    <span className="label">Top 3 insights</span>
                    <CopyButton text={toCopyText(result.top_three, { numbered: true })} />
                  </div>
                  <ol className="top-three-list">
                    {result.top_three.map((point, i) => (
                      <li key={i}>
                        <span className="rank">{i + 1}</span>
                        <span>{point}</span>
                      </li>
                    ))}
                  </ol>
                </section>
              )}
            </div>

            <div className="category-grid">
              <CategoryCard
                title="Positive"
                className="positive"
                items={result.positive}
                emptyText="Nothing notably positive surfaced."
              />
              <CategoryCard
                title="Negative"
                className="negative"
                items={result.negative}
                emptyText="No negative signals surfaced."
              />
              <CategoryCard
                title="Immediate attention needed"
                className="urgent"
                items={result.urgent}
                emptyText="Nothing needs immediate attention."
              />
            </div>

            {result.recommendations.length > 0 && (
              <section className="recommendations">
                <div className="block-header">
                  <span className="label">Recommendations</span>
                  <CopyButton text={toCopyText(result.recommendations)} />
                </div>
                <ul>
                  {result.recommendations.map((point, i) => (
                    <li key={i}>{point}</li>
                  ))}
                </ul>
              </section>
            )}

            {result.sources.length > 0 && (
              <details className="sources">
                <summary className="label">Sources ({result.sources.length})</summary>
                <ol>
                  {result.sources.map((article, i) => (
                    <li key={i}>
                      <a href={article.url} target="_blank" rel="noopener noreferrer">
                        {article.title}
                      </a>
                      {article.source && <span className="domain">{article.source}</span>}
                    </li>
                  ))}
                </ol>
              </details>
            )}
          </div>
        )}
      </div>
    </main>
  );
}
