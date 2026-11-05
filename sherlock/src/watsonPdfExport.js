/* ============================================
   WATSON Premium Report — PDF export
   Deterministic client-side PDF rendering of the
   canonical WATSON report document. No model call,
   no generation request, no Stripe, no storage.
   ============================================ */

const JSPDF_CDN = "https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js";

let jsPDFModulePromise = null;

function loadJsPDF() {
  if (jsPDFModulePromise) return jsPDFModulePromise;
  jsPDFModulePromise = (async () => {
    try {
      const mod = await import(JSPDF_CDN);
      if (mod && typeof mod.jsPDF === "function") return mod.jsPDF;
    } catch (_) { /* fall through to global */ }
    const globalCtor = globalThis.jspdf?.jsPDF;
    if (typeof globalCtor === "function") return globalCtor;
    throw new Error("WATSON PDF renderer could not be loaded.");
  })();
  return jsPDFModulePromise;
}

/**
 * Pure text cleaner for canonical WATSON content: removes the small
 * Markdown subset WATSON actually produces (bold/italic markers, inline
 * backtick filenames, heading prefixes) without building a Markdown engine.
 */
export function cleanReportText(text) {
  if (!text) return "";
  return String(text)
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/\*([^*]+)\*/g, "$1")
    .replace(/`([^`]*)`/g, "$1")
    .split(/\r?\n/)
    .map((line) => line.replace(/^\s*#{1,6}\s*/, "").trimEnd())
    .join("\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function toMillis(value) {
  if (!value) return null;
  if (typeof value === "number") return value;
  if (typeof value.toMillis === "function") return value.toMillis();
  if (typeof value.getTime === "function") return value.getTime();
  const parsed = Date.parse(String(value));
  return Number.isFinite(parsed) ? parsed : null;
}

/**
 * Normalize the canonical WATSON report document into PDF content.
 * Preserves canonical section names, order, and bodies; skips only
 * sections with no body content (never omits findings).
 */
export function normalizeWatsonPdfContent(report) {
  const source = report || {};
  const sections = Array.isArray(source.sections) ? source.sections : [];
  const renderedSections = sections
    .map((s) => ({ heading: String(s.heading || "").trim(), body: cleanReportText(s.body) }))
    .filter((s) => s.body.length > 0);
  const citations = Array.isArray(source.citations) ? source.citations : [];
  return {
    title: String(source.title || "WATSON Premium Report").slice(0, 200),
    reportId: source.generationId || source.reportId || source.id || null,
    caseId: source.caseId || null,
    projectId: source.projectId || null,
    completedAtMs: toMillis(source.completedAt || source.updatedAt || source.createdAt),
    summary: cleanReportText(source.summary),
    sections: renderedSections,
    evidenceCounts: {
      artifacts: source.evidenceCounts?.artifacts ?? null,
      sources: source.evidenceCounts?.sources ?? null,
      timelineEvents: source.evidenceCounts?.timelineEvents ?? null,
      recoveryArtifacts: source.evidenceCounts?.recoveryArtifacts ?? null
    },
    citations: citations
      .map((c) => ({ artifactId: String(c.artifactId || ""), fileName: String(c.fileName || "") }))
      .filter((c) => c.artifactId || c.fileName)
  };
}

export function buildWatsonPdfFilename(content, dateLabel = null) {
  const stamp = dateLabel || (content.completedAtMs
    ? new Date(content.completedAtMs).toISOString().slice(0, 10)
    : new Date().toISOString().slice(0, 10));
  const casePart = String(content.caseId || "case").replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 12);
  const runPart = String(content.reportId || "run").replace(/[^a-zA-Z0-9_-]/g, "_").slice(0, 20);
  // Unique immutable run identity keeps reports from the same case/date unambiguous.
  return `watson-premium-report-${casePart}-${runPart}-${stamp}.pdf`;
}

function wrapTokens(doc, text, maxWidth) {
  const pieces = [];
  for (const token of String(text).split(/(\s+)/)) {
    if (!token) continue;
    if (/^\s+$/.test(token)) { pieces.push(token); continue; }
    const charW = doc.getCharWidth(token.charAt(0)) || 4.5;
    if (token.length * charW > maxWidth) {
      const cap = Math.max(1, Math.floor(maxWidth / charW));
      for (let i = 0; i < token.length; i += cap) pieces.push(token.slice(i, i + cap));
    } else {
      pieces.push(token);
    }
  }
  return pieces.join("");
}

function renderSection(doc, heading, body, layout) {
  if (doc.getY() + 40 > layout.bottom) doc.addPage();
  doc.setFont("helvetica", "bold");
  doc.setFontSize(13);
  doc.setTextColor(30, 40, 36);
  doc.text(cleanReportText(heading).toUpperCase(), layout.marginLeft, doc.getY() + 4);
  doc.setLineWidth(0.75);
  doc.setDrawColor(120, 140, 132);
  doc.line(layout.marginLeft, doc.getY() + 10, layout.pageWidth - layout.marginRight, doc.getY() + 10);
  doc.setY(doc.getY() + 18);

  doc.setFont("helvetica", "normal");
  doc.setFontSize(10);
  doc.setTextColor(35, 45, 41);
  const maxWidth = layout.pageWidth - layout.marginLeft - layout.marginRight;
  const lines = String(body).split(/\n/);
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) { doc.setY(doc.getY() + 6); continue; }
    const isBullet = /^[-•*]\s+/.test(line);
    const textToDraw = wrapTokens(doc, isBullet ? line.replace(/^[-•*]\s+/, "") : line, maxWidth);
    const wrapped = doc.splitTextToSize(textToDraw, maxWidth - (isBullet ? 16 : 0));
    for (const segment of wrapped) {
      if (doc.getY() + 14 > layout.bottom) doc.addPage();
      if (isBullet) {
        doc.setFont("helvetica", "bold");
        doc.text("\u2022", layout.marginLeft + 4, doc.getY() + 10);
        doc.setFont("helvetica", "normal");
        doc.text(segment, layout.marginLeft + 16, doc.getY() + 10);
      } else {
        doc.text(segment, layout.marginLeft, doc.getY() + 10);
      }
      doc.setY(doc.getY() + 15);
    }
  }
  doc.setY(doc.getY() + 8);
}

/**
 * Render the canonical report into a paginated A4 PDF document.
 */
export async function renderWatsonPdf(report, caseId = null) {
  const jsPDF = await loadJsPDF();
  const content = normalizeWatsonPdfContent({ ...report, caseId: caseId || report?.caseId });
  const doc = new jsPDF({ unit: "pt", format: "a4", compress: true });
  const layout = {
    pageWidth: doc.internal.pageSize.getWidth(),
    pageHeight: doc.internal.pageSize.getHeight(),
    marginLeft: 56,
    marginRight: 56,
    top: 64,
    bottom: 800
  };

  // Header block
  doc.setFont("helvetica", "bold");
  doc.setFontSize(16);
  doc.setTextColor(30, 40, 36);
  doc.text("SHERLOCK", layout.marginLeft, 40);
  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.setTextColor(120, 130, 126);
  doc.text("Find Your Work", layout.marginLeft, 54);

  doc.setFont("helvetica", "bold");
  doc.setFontSize(14);
  doc.setTextColor(30, 40, 36);
  doc.text(cleanReportText(content.title).toUpperCase(), layout.marginLeft, layout.top + 8);

  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.setTextColor(90, 100, 96);
  if (content.caseId) doc.text(`CASE  ${content.caseId}`, layout.marginLeft, layout.top + 24);
  if (content.completedAtMs) {
    const stamp = new Date(content.completedAtMs).toLocaleString([], {
      year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit"
    });
    doc.text(`GENERATED  ${stamp}`, layout.marginLeft, layout.top + 36);
  }
  doc.setY(layout.top + 52);

  if (content.summary) {
    doc.setFont("helvetica", "bold");
    doc.setFontSize(13);
    doc.setTextColor(30, 40, 36);
    doc.text("EXECUTIVE SUMMARY", layout.marginLeft, doc.getY());
    doc.setY(doc.getY() + 16);
    doc.setFont("helvetica", "normal");
    doc.setFontSize(10);
    doc.setTextColor(35, 45, 41);
    const maxWidth = layout.pageWidth - layout.marginLeft - layout.marginRight;
    const wrapped = doc.splitTextToSize(wrapTokens(doc, content.summary, maxWidth), maxWidth);
    for (const segment of wrapped) {
      if (doc.getY() + 14 > layout.bottom) doc.addPage();
      doc.text(segment, layout.marginLeft, doc.getY() + 10);
      doc.setY(doc.getY() + 15);
    }
    doc.setY(doc.getY() + 6);
  }

  const counts = content.evidenceCounts;
  if (counts.artifacts != null || counts.sources != null || counts.timelineEvents != null) {
    renderSection(doc, "Evidence Reviewed", [
      `Artifacts reviewed: ${counts.artifacts ?? "—"}`,
      `Sources reviewed: ${counts.sources ?? "—"}`,
      `Timeline events reviewed: ${counts.timelineEvents ?? "—"}`
    ].join("\n"), layout);
  }

  for (const section of content.sections) {
    renderSection(doc, section.heading, section.body, layout);
  }

  if (content.citations.length) {
    const citationBody = content.citations
      .map((c) => `- ${c.fileName || "artifact"}${c.artifactId && c.artifactId !== c.fileName ? `  (${c.artifactId})` : ""}`)
      .join("\n");
    renderSection(doc, "Evidence References", citationBody, layout);
  }

  // Page numbers
  const totalPages = doc.getNumberOfPages();
  for (let page = 1; page <= totalPages; page++) {
    doc.setPage(page);
    doc.setFont("helvetica", "normal");
    doc.setFontSize(8);
    doc.setTextColor(140, 148, 145);
    doc.text(`Page ${page} of ${totalPages}`, layout.pageWidth - layout.marginRight, 828, { align: "right" });
  }

  return doc;
}

export async function saveWatsonPdf(report, caseId = null) {
  const doc = await renderWatsonPdf(report, caseId);
  const filename = buildWatsonPdfFilename(normalizeWatsonPdfContent({ ...report, caseId: caseId || report?.caseId }));
  doc.save(filename);
  return { filename, pages: doc.getNumberOfPages() };
}
