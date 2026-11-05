/* ============================================
   Case cognition readiness — deterministic, READ-ONLY projection
   (frontend mirror of functions/caseCognitionReadiness.js).
   Answers authoritatively: is ingestion / Chronos / nouns / ERIE /
   temporal summaries done for this case? Renders a compact status
   block in the INDEXING workspace. Reads existing state docs only;
   never triggers processing; never calls models.
   ============================================ */

import { collection, doc, getDoc, getDocs, onSnapshot, query, limit } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { db, auth } from "./firebaseClient.js";
import { STATES, projectCaseCognition } from "./caseCognitionModel.js";

/* ------------------------------------------------------------------ */
/*  Live status block (INDEXING workspace)                             */
/* ------------------------------------------------------------------ */

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function renderRow(label, state, detail) {
  const row = el("div", "case-cognition-row");
  row.append(el("span", "case-cognition-label", label));
  row.append(el("span", `case-cognition-state case-cognition-state--${String(state).toLowerCase()}`, state));
  if (detail) row.append(el("span", "case-cognition-detail", detail));
  return row;
}

function renderBlock(root, projection) {
  root.replaceChildren();
  const c = projection.components;
  const counts = projection.counts;
  const head = el("div", "case-cognition-head");
  head.append(el("span", "case-cognition-title", "CASE COGNITION"));
  head.append(el("span", `case-cognition-state case-cognition-state--${String(projection.caseCognition).toLowerCase()}`, projection.caseCognition));
  root.append(head);
  root.append(renderRow("INGESTION", c.ingestion));
  root.append(renderRow("CHRONOS", c.chronos));
  root.append(renderRow("NOUNS", c.nouns,
    counts.nouns.discovered != null ? `${counts.nouns.materialized ?? 0}/${counts.nouns.discovered} materialized` : null));
  root.append(renderRow("ERIE", c.erie,
    counts.erie.events != null ? `${counts.erie.events} events · ${counts.erie.projections ?? 0} projections · ${counts.erie.knownUnknowns ?? 0} unknowns` : null));
  root.append(renderRow("SUMMARIES", c.summaries,
    counts.summaries.day != null ? `${counts.summaries.day} DAY · ${counts.summaries.week ?? 0} WEEK · ${counts.summaries.month ?? 0} MONTH · ${counts.summaries.year ?? 0} YEAR` : null));
  root.append(renderRow("SUMMARY-FIRST", projection.summaryFirst));
}

/**
 * Mount the live readiness block. Reads existing state docs via cheap
 * onSnapshot listeners; NEVER triggers processing; NEVER calls models.
 * Rescopes to the active case on workspace/case changes.
 */
export function initCaseCognitionStatus({ root } = {}) {
  const host = root || document.getElementById("case-cognition-status");
  if (!host) return null;
  const unsubscribers = [];
  let uid = null;
  let projectId = null;

  function activeCaseId() {
    // The workspace's persisted active case (dashboardSync) is authoritative,
    // matching the Agent Decisions terminal's scoping rule.
    try {
      return localStorage.getItem("sherlock.activeCaseId") || null;
    } catch (_) {
      return null;
    }
  }

  function resync() {
    const nextUid = (auth && auth.currentUser && auth.currentUser.uid) || null;
    const nextProjectId = activeCaseId();
    if (typeof window !== "undefined") {
      window.__sherlockCognitionDebug = {
        uid: nextUid,
        projectId: nextProjectId,
        t: Date.now()
      };
    }
    if (nextUid === uid && nextProjectId === projectId) return;
    while (unsubscribers.length) {
      const unsub = unsubscribers.pop();
      try { unsub(); } catch (_) {}
    }
    uid = nextUid;
    projectId = nextProjectId;
    if (!uid || !projectId) {
      renderBlock(host, projectCaseCognition({}));
      return;
    }
    // NOTE: projectBase is the project DOCUMENT (4 segments — a valid doc
    // reference). Subcollections and state docs derive from it, yielding
    // valid 5/6-segment collection/doc references. A 4-segment COLLECTION
    // reference here is illegal in Firestore and would abort listener setup.
    let projectBase;
    try {
      projectBase = doc(db, "users", uid, "projects", projectId);
    } catch (err) {
      console.error("[sherlock] case-cognition readiness invalid project path:", err);
      return;
    }
    const rerender = () => render(host);
    unsubscribers.push(onSnapshot(query(collection(projectBase, "sources"), limit(50)), rerender, (err) => console.error("[sherlock] sources listen failed:", err)));
    unsubscribers.push(onSnapshot(query(collection(projectBase, "sourceSignals"), limit(50)), rerender, (err) => console.error("[sherlock] sourceSignals listen failed:", err)));
    unsubscribers.push(onSnapshot(doc(projectBase, "state", "nounSummary"), rerender, (err) => console.error("[sherlock] nounSummary listen failed:", err)));
    unsubscribers.push(onSnapshot(doc(projectBase, "state", "erieLedger"), rerender, (err) => console.error("[sherlock] erieLedger listen failed:", err)));
    unsubscribers.push(onSnapshot(doc(projectBase, "state", "chronosSummaryGeneration"), rerender, (err) => console.error("[sherlock] chronosSummaryGeneration listen failed:", err)));
  }

  async function render(hostNode) {
    if (!uid || !projectId) {
      // No case context yet — do not publish a stale or global READY.
      renderBlock(hostNode, projectCaseCognition({}));
      return null;
    }
    const readUid = uid;
    const readProjectId = projectId;
    // projectBase is the project DOCUMENT reference; subcollections (sources,
    // sourceSignals) and state docs derive from it as valid 5/6-segment refs.
    const projectBase = doc(db, "users", readUid, "projects", readProjectId);
    try {
      const [sourceSnap, signalSnap, nounSnap, erieSnap, summarySnap] = await Promise.all([
        getDocs(query(collection(projectBase, "sources"), limit(50))),
        getDocs(query(collection(projectBase, "sourceSignals"), limit(50))),
        getDoc(doc(projectBase, "state", "nounSummary")),
        getDoc(doc(projectBase, "state", "erieLedger")),
        getDoc(doc(projectBase, "state", "chronosSummaryGeneration"))
      ]);
      const projection = projectCaseCognition({
        sources: sourceSnap.docs.map((d) => d.data()),
        signals: signalSnap.docs.map((d) => d.data()),
        nounState: nounSnap.exists ? nounSnap.data() : null,
        erieState: erieSnap.exists ? erieSnap.data() : null,
        summaryState: summarySnap.exists ? summarySnap.data() : null
      });
      // STALE ASYNC RESULT GUARD: if the active case changed while the reads
      // were in flight, do NOT publish the previous case's projection.
      if (uid !== readUid || projectId !== readProjectId) return null;
      // Authoritative projection exposed globally, bound to its case identity.
      // The Agent Decisions terminal consumes the SAME truth for its CURRENT
      // STATE — never decision history — and only when the case matches.
      window.__sherlockCaseCognition = { ...projection, caseId: readProjectId, uid: readUid };
      window.dispatchEvent(new CustomEvent("sherlock:cognition-readiness", {
        detail: { caseCognition: projection.caseCognition, caseId: readProjectId }
      }));
      renderBlock(hostNode, projection);
      return projection;
    } catch (err) {
      // READ FAILURE != cognition WAITING. Never fabricate a state; leave the
      // projection unset (terminal stays neutral, never READY) and make the
      // failure observable.
      console.error("[sherlock] case-cognition readiness read failed:", err);
      window.__sherlockCognitionLastError = { message: err && err.message ? err.message : String(err), t: Date.now() };
      return null;
    }
  }

  window.addEventListener("sherlock:investigation-change", resync);
  window.addEventListener("sherlock:context-change", resync);
  window.addEventListener("sherlock:workspace-reset", resync);
  window.addEventListener("sherlock:case-context-ready", resync);
  // On-demand bounded refresh: lets consumers (the Agent Decisions terminal)
  // obtain the authoritative projection for the active case without polling.
  // Returns a Promise resolving to the projection (or null on read failure),
  // and still publishes the global + "sherlock:cognition-readiness" event.
  window.__sherlockRequestCognitionRefresh = function () {
    resync();
    return render(host);
  };
  resync();
  return {
    destroy() {
      while (unsubscribers.length) {
        const unsub = unsubscribers.pop();
        try { unsub(); } catch (_) {}
      }
      window.removeEventListener("sherlock:investigation-change", resync);
      window.removeEventListener("sherlock:context-change", resync);
      window.removeEventListener("sherlock:workspace-reset", resync);
      window.removeEventListener("sherlock:case-context-ready", resync);
    }
  };
}
