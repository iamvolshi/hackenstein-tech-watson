/**
 * SHERLOCK AI-Native Workspace — Resiliency Worker Engine
 * Location: D:\sherlock\functions\resiliencyWorker.js
 * Responsibility: Scans, identifies, and self-heals stalled pipeline jobs.
 */

const { logger } = require("firebase-functions");
const { getFirestore } = require("firebase-admin/firestore");

/**
 * Core recovery routine logic
 * Evaluates stuck processing nodes and resets execution parameters
 */
async function executeQueueRecovery(projectId) {
    const db = getFirestore();
    const now = new Date();

    // Define the stalling threshold (e.g., 5 minutes ago)
    const STALL_THRESHOLD_MS = 5 * 60 * 1000;
    const stallCutoffTime = new Date(now.getTime() - STALL_THRESHOLD_MS);

    logger.info(`Starting execution queue recovery pass for project: ${projectId}`);

    // Query for sources/jobs stuck in processing or queued states
    const jobsRef = db.collection("jobs");
    const stalledJobsQuery = jobsRef
        .where("status", "in", ["processing", "queued"])
        .where("updatedAt", "<", stallCutoffTime);

    const snapshot = await stalledJobsQuery.get();

    if (snapshot.empty) {
        logger.info("Resiliency check complete: No stalled or hanging jobs detected in the active queue.");
        return { recoveredCount: 0, status: "clean" };
    }

    logger.warn(`Detected ${snapshot.size} stalled jobs. Initiating batch recovery transformation...`);

    const batch = db.batch();
    let recoveredCount = 0;

    snapshot.docs.forEach((doc) => {
        const jobData = doc.data();
        const currentRetries = jobData.retryCount || 0;

        const docRef = jobsRef.doc(doc.id);

        if (currentRetries < 3) {
            // Re-queue the job for execution if under retry budget
            batch.update(docRef, {
                status: "queued",
                retryCount: currentRetries + 1,
                updatedAt: now,
                errorLog: "Job stalled in queue; automatically re-queued by ResiliencyWorker."
            });
            logger.info(`Job [${doc.id}] — Resetting to 'queued' (Attempt ${currentRetries + 1}/3)`);
        } else {
            // Hard fail the job if retries are exhausted to unblock the channel
            batch.update(docRef, {
                status: "failed",
                updatedAt: now,
                errorLog: "Job killed by ResiliencyWorker: Maximum execution timeout retries exceeded."
            });
            logger.error(`Job [${doc.id}] — Hard exhaustion rule triggered. Marked as failed.`);
        }

        recoveredCount++;
    });

    // Commit all updates atomized in a single transaction pass
    await batch.commit();
    logger.info(`Successfully processed batch transaction. Cleared ${recoveredCount} jobs from blockages.`);

    return {
        recoveredCount,
        status: "healed",
        timestamp: now.toISOString()
    };
}

module.exports = {
    executeQueueRecovery
};
