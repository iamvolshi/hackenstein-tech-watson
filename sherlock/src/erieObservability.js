/* ============================================
   ERIE observability adapter — AGENT DECISIONS terminal.
   BOUNDED READ-ONLY load of existing deterministic ERIE persisted state
   for a project, normalized by the pure erieObservabilityModel.
   Never recomputes cognition, never mutates state, never invokes models.
   ============================================ */

import { collection, doc, getDoc, getDocs, limit, query, onSnapshot } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { normalizeErieObservability, filterObservability, SOURCE_ERIE, SOURCE_AGENT } from "./erieObservabilityModel.js";

// Bounded observability reads: the terminal demonstrates cognition, never
// database volume. The noun universe is surfaced as summary state only.
const EVENT_LIMIT = 15;
const PROJECTION_LIMIT = 15;
const TARGET_LIMIT = 8;
const CRITERION_LIMIT = 12;
const COMMITMENT_LIMIT = 10;
const DEPENDENCY_LIMIT = 12;

/**
 * BOUNDED read adapter: reads existing ERIE persisted state for a project.
 * Read-only. No recomputation, no mutation, no model calls.
 * Returns display records via normalizeErieObservability.
 */
export async function loadErieObservability({ db, uid, projectId, onLiveChange = null }) {
  if (!uid || !projectId) return { records: [], unsubscribe: null };

  async function readOnce() {
    const read = async (name, lim) => {
      // Read errors (permission denied, invalid query, network) PROPAGATE:
      // a failed read must never masquerade as an honest zero-result read.
      const snap = await getDocs(query(collection(db, "users", uid, "projects", projectId, name), limit(lim)));
      return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
    };
    const stateSnap = await getDoc(doc(db, "users", uid, "projects", projectId, "state", "erieLedger")).catch(() => null);
    const nounSnap = await getDoc(doc(db, "users", uid, "projects", projectId, "state", "nounSummary")).catch(() => null);
    const chronosSnap = await getDoc(doc(db, "users", uid, "projects", projectId, "state", "chronosSummaryGeneration")).catch(() => null);
    const [events, projections, targets, criteria, commitments, dependencies] = await Promise.all([
      read("erieEvents", EVENT_LIMIT),
      read("erieProjections", PROJECTION_LIMIT),
      read("erieTargets", TARGET_LIMIT),
      read("erieCriteria", CRITERION_LIMIT),
      read("erieCommitments", COMMITMENT_LIMIT),
      read("erieEventDependencies", DEPENDENCY_LIMIT)
    ]);
    return normalizeErieObservability({
      events,
      projections,
      targets,
      criteria,
      commitments,
      dependencies,
      nounState: nounSnap?.exists ? nounSnap.data() : null,
      erieState: stateSnap?.exists ? stateSnap.data() : null,
      chronosState: chronosSnap?.exists ? chronosSnap.data() : null
    });
  }

  const records = await readOnce();

  // Optional live refresh: a single cheap subscription to the ERIE build
  // state doc — refreshes when cognition is rebuilt, never recomputes.
  let unsubscribe = null;
  if (typeof onLiveChange === "function") {
    unsubscribe = onSnapshot(
      doc(db, "users", uid, "projects", projectId, "state", "erieLedger"),
      async () => {
        try {
          const fresh = await readOnce();
          onLiveChange(fresh);
        } catch (err) {
          // Never silently drop a refresh failure: observable, and the
          // terminal stays in its last good state rather than fabricating.
          console.error("[sherlock] ERIE live refresh failed:", err);
        }
      },
      (err) => console.error("[sherlock] ERIE ledger listener error:", err)
    );
  }
  return { records, unsubscribe };
}

export { normalizeErieObservability, filterObservability, SOURCE_ERIE, SOURCE_AGENT };
