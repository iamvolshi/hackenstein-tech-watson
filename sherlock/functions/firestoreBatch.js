const MAX_BATCH_BYTES = 8 * 1024 * 1024;
const MAX_BATCH_OPS = 500;

function serializedBytes(data) {
  return Buffer.byteLength(JSON.stringify(data));
}

async function writeBatchesBySize(db, operations, options = {}) {
  const maxBatchBytes = options.maxBatchBytes || MAX_BATCH_BYTES;
  const maxBatchOps = options.maxBatchOps || MAX_BATCH_OPS;
  const onBatch = typeof options.onBatch === "function" ? options.onBatch : null;
  const stats = {
    batchCount: 0,
    largestBatchBytes: 0,
    largestDocBytes: 0,
    batchSizes: []
  };

  let batch = db.batch();
  let batchBytes = 0;
  let batchOps = 0;
  let opsCompleted = 0;

  const flush = async () => {
    if (batchOps === 0) return;
    await batch.commit();
    stats.batchCount += 1;
    stats.largestBatchBytes = Math.max(stats.largestBatchBytes, batchBytes);
    stats.batchSizes.push(batchBytes);
    opsCompleted += batchOps;
    batch = db.batch();
    batchBytes = 0;
    batchOps = 0;
    if (onBatch) {
      onBatch({ batchCount: stats.batchCount, opsCompleted });
    }
  };

  for (const op of operations) {
    const opBytes = op.type === "delete" ? 1 : serializedBytes(op.data);
    stats.largestDocBytes = Math.max(stats.largestDocBytes, opBytes);
    if (batchOps > 0 && (batchBytes + opBytes > maxBatchBytes || batchOps >= maxBatchOps)) {
      await flush();
    }
    if (op.type === "delete") batch.delete(op.ref);
    else batch.set(op.ref, op.data, op.options || {});
    batchBytes += opBytes;
    batchOps += 1;
  }
  await flush();
  stats.opsCompleted = opsCompleted;
  return stats;
}

module.exports = {
  MAX_BATCH_BYTES,
  MAX_BATCH_OPS,
  serializedBytes,
  writeBatchesBySize
};
