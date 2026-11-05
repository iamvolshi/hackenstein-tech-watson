import { collection, doc, serverTimestamp, setDoc } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { ref, uploadBytesResumable } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-storage.js";
import { db, storage } from "./firebaseClient.js";
import {
    renderUploadFailure,
    renderUploadProgress,
    renderUploadQueued,
    resetDropZone,
    updateUploadProgress
} from "./ui.js";

const ALLOWED_EXTENSIONS = new Set(["zip", "json", "txt", "md", "csv", "log", "pdf", "png", "jpg", "jpeg", "gif", "webp"]);

export function validateSourceFile(file) {
    const extension = String(file?.name || "").split(".").pop().toLowerCase();
    if (!ALLOWED_EXTENSIONS.has(extension)) {
        throw new Error(`Unsupported file type: .${extension || "unknown"}`);
    }
}

function safeStorageName(fileName) {
    const cleaned = fileName
        .normalize("NFKD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/[^a-zA-Z0-9._-]+/g, "_")
        .replace(/^_+|_+$/g, "");

    return cleaned || "upload.bin";
}

function uploadFile(storageRef, file, onProgress) {
    const task = uploadBytesResumable(storageRef, file);

    return new Promise((resolve, reject) => {
        task.on(
            "state_changed",
            (snapshot) => {
                updateUploadProgress(snapshot.bytesTransferred, snapshot.totalBytes);
                onProgress?.(snapshot);
            },
            reject,
            resolve
        );
    });
}

export async function uploadSourceFile({ file, state, dropZone, addConsoleLog, caseId, ingestion }) {
    if (!file) return;
    if (!state.currentUserId) {
        addConsoleLog("AUTH", "BLOCKED", "Sign in with Google before uploading files.", "amber");
        window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "warning", title: "Sign in required", message: "Link your Google account before uploading evidence.", duration: 8000 } }));
        return;
    }
    validateSourceFile(file);

    const ownerId = state.currentUserId;
    const projectId = state.currentProjectId;
    const timestamp = Date.now();
    const cleanedName = safeStorageName(file.name);
    const sourceRef = doc(collection(db, "users", ownerId, "projects", projectId, "sources"), `${timestamp}-${cleanedName}`);
    const storagePath = `users/${ownerId}/projects/${projectId}/sources/${sourceRef.id}/${timestamp}_${cleanedName}`;
    const jobRef = doc(collection(db, "jobs"));
    const fileInfo = {
        name: file.name,
        size: file.size,
        mimeType: file.type || "application/octet-stream"
    };
    ingestion?.begin({
        fileName: file.name,
        jobId: jobRef.id,
        sourceId: sourceRef.id,
        caseId: caseId || projectId,
        projectId,
        totalBytes: file.size
    });

    try {
        renderUploadProgress(dropZone, file);
        addConsoleLog("INTAKE", "INITIALIZED", `Parsing: ${file.name}`, "cyan");
        await uploadFile(ref(storage, storagePath), file, (snapshot) => ingestion?.updateUpload({
            sourceId: sourceRef.id,
            bytesTransferred: snapshot.bytesTransferred,
            totalBytes: snapshot.totalBytes
        }));
        ingestion?.record({
            stage: "VERIFY",
            message: "Upload verified",
            detail: `${file.name} · ${file.size.toLocaleString()} bytes`
        });

        await setDoc(sourceRef, {
            fileName: file.name,
            storagePath,
            mimeType: file.type || "application/octet-stream",
            uploadedAt: serverTimestamp(),
            fileLastModified: file.lastModified || null,
            caseId: caseId || null
        });
        ingestion?.record({
            stage: "STORE",
            message: "Source record committed",
            detail: sourceRef.id
        });

        try {
            await setDoc(jobRef, {
                uid: ownerId,
                projectId,
                sourceId: sourceRef.id,
                status: "queued",
                progressPercentage: 0,
                error: {
                    message: null,
                    code: null
                },
                fileInfo,
                createdAt: serverTimestamp(),
                startedAt: null,
                updatedAt: serverTimestamp(),
                completedAt: null
            });
        } catch (jobError) {
            addConsoleLog("JOB", "FAULT", `Could not register the job for processing: ${jobError.message}. Please try again.`, "rose");
            throw jobError;
        }

        ingestion?.record({
            stage: "STATUS",
            message: "Ingestion worker queued",
            detail: `Job ${jobRef.id}`
        });
        addConsoleLog("JOB", "QUEUED", `${file.name} has been received and queued for processing.`, "amber");
        renderUploadQueued(dropZone, `Evidence received. Preparing investigation — ${file.name}.`);
        addConsoleLog("STORAGE", "COMMITTED", "Evidence received. Preparing investigation.", "emerald");
        window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "success", title: "Evidence received", message: file.name + " was added to the case.", duration: 5000 } }));
        window.setTimeout(() => resetDropZone(dropZone), 2500);

        return { sourceId: sourceRef.id, jobId: jobRef.id, storagePath };
    } catch (error) {
        ingestion?.fail({
            sourceId: sourceRef.id,
            code: error.code || "upload_failed",
            message: error.message || "The evidence could not be uploaded."
        });
        const msg = error.code === "storage/unauthorized" ? "Upload failed: permission denied. Check your storage access." :
                    error.code === "storage/canceled" ? "Upload was cancelled." :
                    "Upload failed: " + (error.message || "network error. Check your connection and try again.");
        addConsoleLog("FAULT", "ERROR", msg, "rose");
        window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "Upload failed", message: msg, duration: 10000 } }));
        renderUploadFailure(dropZone, msg);
        window.setTimeout(() => resetDropZone(dropZone), 5000);
        throw error;
    }
}
