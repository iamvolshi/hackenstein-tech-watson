import { validateSourceFile } from "./uploader.js";
import { formatBytes } from "./ui/formatters.js";

const ALLOWED_EXTENSIONS = new Set([
    "zip", "json", "txt", "md", "csv", "pdf",
    "png", "jpg", "jpeg", "gif", "webp"
]);

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
}

function fileIcon(file) {
    const ext = String(file.name || "").split(".").pop().toLowerCase();
    if (["png", "jpg", "jpeg", "gif", "webp"].includes(ext)) return "fa-solid fa-image";
    if (ext === "pdf") return "fa-solid fa-file-pdf";
    if (["txt", "md"].includes(ext)) return "fa-solid fa-file-lines";
    if (ext === "csv") return "fa-solid fa-table";
    if (ext === "json") return "fa-solid fa-code";
    if (ext === "zip") return "fa-solid fa-box-archive";
    return "fa-solid fa-file";
}

function formatFileItem(file) {
    const item = el("div", "upload-modal-file-item");
    item.dataset.fileId = String(file.lastModified) + "-" + file.name;
    const icon = el("i", `file-icon ${fileIcon(file)}`);
    const nameWrap = el("div", "file-name");
    nameWrap.textContent = file.name;
    const name = nameWrap;
    const size = el("span", "file-size", formatBytes(file.size));
    item.append(icon, name, size);
    return item;
}

function renderFileList(fileInput) {
    const list = document.getElementById("upload-modal-file-list");
    if (!list) return;
    const files = Array.from(fileInput.files || []);
    list.innerHTML = "";
    if (files.length === 0) {
        list.innerHTML = '<div class="upload-modal-empty">No files selected.</div>';
        return files;
    }
    list.append(...files.map(formatFileItem));
    return files;
}

export function createUploadModal({ onUpload, onCancel, getCaseName, addConsoleLog } = {}) {
    const overlay = document.getElementById("upload-modal");
    if (!overlay) {
        console.error("[UPLOAD_MODAL] Missing overlay element");
        return null;
    }

    const dialog = overlay.querySelector(".upload-modal-dialog");
    const dropzone = overlay.querySelector(".upload-modal-dropzone");
    const fileInput = overlay.querySelector("#upload-modal-file-input");
    const fileList = overlay.querySelector("#upload-modal-file-list");
    const backBtn = overlay.querySelector("#upload-modal-back-btn");
    const cancelBtn = overlay.querySelector("#upload-modal-cancel-btn");
    const uploadBtn = overlay.querySelector("#upload-modal-upload-btn");
    const closeBtn = overlay.querySelector("#upload-modal-close-btn");

    let selectedFiles = [];
    let isImporting = false;

    function setImporting(active) {
        isImporting = active;
        uploadBtn.disabled = active;
        uploadBtn.textContent = active ? "Uploading…" : "Upload Selected";
        dropzone.style.pointerEvents = active ? "none" : "";
    }

    function open() {
        overlay.classList.remove("hidden");
        overlay.setAttribute("aria-hidden", "false");
        document.body.style.overflow = "hidden";
        fileList.innerHTML = '<div class="upload-modal-empty">No files selected.</div>';
        fileInput.value = "";
        selectedFiles = [];
        isImporting = false;
        uploadBtn.disabled = true;
        uploadBtn.textContent = "Upload Selected";
        dropzone.style.pointerEvents = "";
        setTimeout(() => fileInput.focus(), 100);
    }

    function close() {
        if (isImporting) return;
        overlay.classList.add("hidden");
        overlay.setAttribute("aria-hidden", "true");
        document.body.style.overflow = "";
        selectedFiles = [];
        fileInput.value = "";
    }

    function refreshFileList() {
        const files = Array.from(fileInput.files || []);
        selectedFiles = files;
        fileList.innerHTML = "";
        if (files.length === 0) {
            fileList.innerHTML = '<div class="upload-modal-empty">No files selected.</div>';
            uploadBtn.disabled = true;
        } else {
            uploadBtn.disabled = false;
            fileList.append(...files.map(formatFileItem));
        }
    }

    function handleFiles(files) {
        for (const file of files) {
            try { validateSourceFile(file); } catch (e) {
                addConsoleLog?.("ERROR", "SKIPPED", file.name + " — " + e.message, "rose");
            }
        }
    }

    dropzone.addEventListener("click", () => fileInput.click());
    dropzone.addEventListener("keydown", (e) => {
        if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            fileInput.click();
        }
    });

    dropzone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropzone.style.borderColor = "var(--clean-accent)";
    });
    dropzone.addEventListener("dragleave", () => {
        dropzone.style.borderColor = "";
    });
    dropzone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropzone.style.borderColor = "";
        const files = Array.from(e.dataTransfer?.files || []);
        handleFiles(files);
        const dt = new DataTransfer();
        for (const f of files) dt.items.add(f);
        fileInput.files = dt.files;
        refreshFileList();
    });

    fileInput.addEventListener("change", () => {
        const files = Array.from(fileInput.files || []);
        handleFiles(files);
        refreshFileList();
    });

    uploadBtn.addEventListener("click", async () => {
        const files = Array.from(fileInput.files || []);
        if (files.length === 0 || isImporting) return;
        setImporting(true);
        try {
            await onUpload?.(files, { caseName: getCaseName?.() || null });
        } catch (err) {
            addConsoleLog?.("ERROR", "UPLOAD_FAILED", err.message || "Upload failed", "rose");
        } finally {
            setImporting(false);
        }
    });

    backBtn.addEventListener("click", () => {
        if (isImporting) return;
        onCancel?.("back");
        close();
    });

    cancelBtn.addEventListener("click", () => {
        if (isImporting) return;
        onCancel?.("cancel");
        close();
    });

    closeBtn.addEventListener("click", () => {
        if (isImporting) return;
        close();
    });

    overlay.addEventListener("click", (e) => {
        if (e.target === overlay && !isImporting) close();
    });

    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && !overlay.classList.contains("hidden") && !isImporting) {
            close();
        }
    });

    let lastEscapeTime = 0;
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape" && !overlay.classList.contains("hidden") && isImporting) {
            const now = Date.now();
            if (now - lastEscapeTime < 400) {
                e.preventDefault();
            }
            lastEscapeTime = now;
        }
    });

    function isFileSelected(file) {
        return selectedFiles.some((f) => f.name === file.name && f.size === file.size);
    }

    return {
        open,
        close,
        isOpen: () => !overlay.classList.contains("hidden"),
        isImporting: () => isImporting,
        addFiles: (files) => {
            const dt = new DataTransfer();
            for (const existing of Array.from(fileInput.files || [])) {
                dt.items.add(existing);
            }
            for (const file of files) {
                try { validateSourceFile(file); dt.items.add(file); } catch (e) {
                    addConsoleLog?.("ERROR", "SKIPPED", file.name + " — " + e.message, "rose");
                }
            }
            fileInput.files = dt.files;
            refreshFileList();
        }
    };
}
