import { generateSuggestions } from "./sherlockCompanionModel.js";
import { functions, db, auth } from "./firebaseClient.js";
import { doc, getDoc } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";

const EMPTY_INVESTIGATION_MESSAGE = "There is nothing for me to investigate yet.\n\nIndex evidence into this case and I'll begin reconstructing what happened.";
const SHERLOCK_ACTIVITY_MESSAGES = ["Examining the record...", "Checking the case...", "Searching the evidence...", "Preparing answer..."];
const WATSON_ACTIVITY_MESSAGES = ["Reading selected evidence...", "Checking evidence scope...", "Searching the record...", "Preparing answer..."];
const STALL_AFTER_MS = 30000;
const HARD_TIMEOUT_MS = 90000;

function watsonUnlocked() {
    return typeof window !== "undefined" && window.__sherlockWatsonEntitlement === true;
}

function watsonTimeoutMessage() {
    return watsonUnlocked()
        ? "WATSON did not return an answer. Try again."
        : "SHERLOCK did not return an answer. Try again.";
}

function el(tag, className, content) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (content !== undefined && content !== null) {
        if (typeof content === "string") node.textContent = content;
        else if (content instanceof Node) node.append(content);
    }
    return node;
}

function icon(className) {
    const i = document.createElement("i");
    i.className = className;
    return i;
}

export function createSherlockCompanion({ root }) {
    let context = { workspace: "case", tab: "case-overview", caseId: null, projectId: null, investigationId: null, selectedItem: null, investigation: null, data: null };
    let messages = [];
    let draft = "";
    let status = "offline";
    let errorMessage = "";
    let sherlockChatCallable = null;
    let cachedIdentity = null;
    let awaitingResponse = false;
    let requestAbandoned = false;
    let stalled = false;
    let lastQuestion = "";
    let activityInterval = null;
    let stallTimer = null;
    let hardTimer = null;
    let activityStartedAt = 0;
    let requestSeq = 0;

    const elements = {};

    async function getCallable() {
        if (!sherlockChatCallable) {
            try {
                const { httpsCallable } = await await_import();
                sherlockChatCallable = httpsCallable(functions, "sherlockChat");
            } catch {
                return null;
            }
        }
        return sherlockChatCallable;
    }

    let importPromise = null;
    function await_import() {
        if (!importPromise) {
            importPromise = import("https://www.gstatic.com/firebasejs/10.8.0/firebase-functions.js");
        }
        return importPromise;
    }

    async function resolveCaseIdentity() {
        const storedCaseId = (() => {
            try { return localStorage.getItem("sherlock.activeCaseId"); } catch (_) { return null; }
        })();
        const caseId = context.caseId || storedCaseId || null;
        if (!caseId || !auth.currentUser) return { caseId, projectId: context.projectId || null };
        if (cachedIdentity?.caseId === caseId) return cachedIdentity;

        try {
            const snapshot = await getDoc(doc(db, "users", auth.currentUser.uid, "cases", caseId));
            if (snapshot.exists()) {
                const data = snapshot.data() || {};
                let projectId = null;
                if (data.schemaVersion === 2 && data.caseId === caseId && !("projectId" in data)) {
                    projectId = context.projectId || null;
                } else if (data.schemaVersion === 1 && data.projectId === caseId) {
                    projectId = caseId;
                } else if (!("schemaVersion" in data) && !("projectId" in data)) {
                    projectId = "project_sherlock_live";
                } else {
                    projectId = data.projectId || context.projectId || null;
                }
                cachedIdentity = { caseId, projectId };
                return cachedIdentity;
            }
        } catch (_) {
            // Fall through to the current context when the case record cannot be read.
        }

        const projectId = context.projectId === "sherlock-xprize"
            ? caseId
            : (context.projectId || caseId);
        cachedIdentity = { caseId, projectId };
        return cachedIdentity;
    }

    function build() {
        if (!root) return;
        root.replaceChildren();

        const shell = el("div", "sherlock-companion");
        root.append(shell);

        const header = el("div", "sc-header");
        header.append(icon("fa-solid fa-magnifying-glass sc-header-icon"));
        const titleGroup = el("div", "sc-header-titles");
        titleGroup.append(el("div", "sc-header-label", "SHERLOCK"));
        titleGroup.append(el("div", "sc-header-role", "Consulting Investigator"));
        header.append(titleGroup);
        elements.statusDot = el("span", `sc-status-dot sc-status--${status}`);
        header.append(elements.statusDot);
        shell.append(header);

        elements.conversation = el("div", "sc-conversation");
        shell.append(elements.conversation);

        const suggestionsBar = el("div", "sc-suggestions");
        suggestionsBar.setAttribute("aria-label", "Suggested questions");
        elements.suggestionsBar = suggestionsBar;
        shell.append(suggestionsBar);

        const composer = el("div", "sc-composer");
        elements.textarea = el("textarea", "sc-textarea");
        elements.textarea.placeholder = context.investigationId ? "Question the investigation..." : "Question the evidence...";
        elements.textarea.setAttribute("aria-label", "Ask SHERLOCK");
        elements.textarea.rows = 1;
        elements.textarea.addEventListener("input", () => {
            draft = elements.textarea.value;
            autoResize(elements.textarea);
        });
        elements.textarea.addEventListener("keydown", (e) => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                ask(elements.textarea.value);
            }
        });
        composer.append(elements.textarea);
        elements.sendBtn = el("button", "sc-send-btn");
        elements.sendBtn.setAttribute("aria-label", "Ask");
        elements.sendBtn.append(icon("fa-solid fa-paper-plane"));
        elements.sendBtn.addEventListener("click", () => ask(elements.textarea.value));
        composer.append(elements.sendBtn);
        shell.append(composer);

        elements.statusBar = el("div", "sc-status-bar");
        shell.append(elements.statusBar);

        renderConversation();
        renderSuggestions();
        renderStatus();
        setInputEnabled(false);
    }

    function autoResize(textarea) {
        textarea.style.height = "auto";
        textarea.style.height = Math.min(textarea.scrollHeight, 120) + "px";
    }

    function renderConversation() {
        if (!elements.conversation) return;
        elements.conversation.replaceChildren();
        if (messages.length === 0) {
            const empty = el("div", "sc-conversation-empty");
            empty.append(el("div", "sc-conversation-greeting", "What requires examination?"));
            empty.append(el("div", "sc-conversation-hint", "Ask about the record or select an investigative question."));
            elements.conversation.append(empty);
            return;
        }
        for (const msg of messages) {
            const bubble = el("div", `sc-message sc-message--${msg.role}`);
            const text = el("div", "sc-message-text", msg.text);
            bubble.append(text);
            if (msg.error) bubble.classList.add("sc-message--error");
            elements.conversation.append(bubble);
        }
        elements.conversation.scrollTop = elements.conversation.scrollHeight;
    }

    function renderSuggestions() {
        if (!elements.suggestionsBar) return;
        elements.suggestionsBar.replaceChildren();
        const suggestions = generateSuggestions(context);
        if (suggestions.length === 0) {
            elements.suggestionsBar.style.display = "none";
            return;
        }
        elements.suggestionsBar.style.display = "flex";
        for (const s of suggestions) {
            const pill = el("button", "sc-suggestion-pill");
            pill.textContent = s.label;
            pill.setAttribute("aria-label", s.label);
            pill.addEventListener("click", () => ask(s.prompt));
            elements.suggestionsBar.append(pill);
        }
    }

    function renderStatus() {
        const dot = elements.statusDot;
        if (dot) {
            dot.className = `sc-status-dot sc-status--${status}`;
            dot.textContent = status;
        }
        const bar = elements.statusBar;
        if (!bar) return;
        bar.replaceChildren();
        if (status === "submitting") {
            const elapsed = Math.max(0, Math.floor((Date.now() - activityStartedAt) / 1000));
            const messages = watsonUnlocked() ? WATSON_ACTIVITY_MESSAGES : SHERLOCK_ACTIVITY_MESSAGES;
            const stalledText = watsonUnlocked() ? "Still waiting on WATSON..." : "Still checking the case...";
            const activityText = stalled
                ? stalledText
                : messages[Math.floor(elapsed / 5) % messages.length];
            bar.append(el("span", "sc-status-text", `${elapsed}s · ${activityText}`));
            const stop = el("button", "sc-status-action", "Stop");
            stop.addEventListener("click", () => abortRequest());
            bar.append(stop);
        } else if (status === "responding") {
            bar.append(el("span", "sc-status-text", "Finding prepared"));
        } else if (status === "timeout") {
            bar.append(el("span", "sc-status-text sc-status-error", errorMessage || watsonTimeoutMessage()));
            const retry = el("button", "sc-status-action", "Retry");
            retry.addEventListener("click", () => retryLastQuestion());
            bar.append(retry);
        } else if (status === "error") {
            bar.append(el("span", "sc-status-text sc-status-error", errorMessage || "The examination could not be completed."));
            const retry = el("button", "sc-status-action", "Retry");
            retry.addEventListener("click", () => retryLastQuestion());
            bar.append(retry);
        } else if (status === "offline") {
            bar.append(el("span", "sc-status-text sc-status-offline", "Unavailable — authentication required"));
        } else {
            bar.append(el("span", "sc-status-text", "Ready to examine"));
        }
    }

    function setInputEnabled(enabled) {
        if (elements.textarea) elements.textarea.disabled = !enabled;
        if (elements.sendBtn) elements.sendBtn.disabled = !enabled;
    }

    function startActivityWatch() {
        clearActivityWatch();
        activityStartedAt = Date.now();
        stalled = false;
        renderStatus();
        activityInterval = setInterval(() => {
            if (!awaitingResponse) {
                clearActivityWatch();
                return;
            }
            renderStatus();
        }, 1000);
        stallTimer = setTimeout(() => {
            if (!awaitingResponse) return;
            stalled = true;
            renderStatus();
        }, STALL_AFTER_MS);
        hardTimer = setTimeout(() => {
            if (!awaitingResponse) return;
            abortRequest(watsonTimeoutMessage());
        }, HARD_TIMEOUT_MS);
    }

    function clearActivityWatch() {
        if (activityInterval) { clearInterval(activityInterval); activityInterval = null; }
        if (stallTimer) { clearTimeout(stallTimer); stallTimer = null; }
        if (hardTimer) { clearTimeout(hardTimer); hardTimer = null; }
        stalled = false;
    }

    function abortRequest(message) {
        requestAbandoned = true;
        awaitingResponse = false;
        clearActivityWatch();
        if (message) {
            setStatus("timeout", message);
        } else {
            setStatus("idle");
        }
        setInputEnabled(true);
    }

    function retryLastQuestion() {
        if (lastQuestion && !awaitingResponse) ask(lastQuestion);
    }

    async function ask(question) {
        if (!question || !question.trim()) return;
        if (awaitingResponse) return;

        const identity = await resolveCaseIdentity();
        if (!identity.caseId) {
            messages.push({ role: "assistant", text: EMPTY_INVESTIGATION_MESSAGE });
            setStatus("idle");
            renderConversation();
            return;
        }

        const seq = ++requestSeq;
        const text = question.trim();
        lastQuestion = text;
        elements.textarea.value = "";
        draft = "";
        autoResize(elements.textarea);

        messages.push({ role: "user", text });
        renderConversation();
        setStatus("submitting");
        setInputEnabled(false);
        awaitingResponse = true;
        requestAbandoned = false;
        startActivityWatch();

        try {
            const callable = await getCallable();
            if (requestAbandoned) return;
            if (!callable) {
                clearActivityWatch();
                awaitingResponse = false;
                setStatus("error", "SHERLOCK is presently unavailable.");
                setInputEnabled(true);
                return;
            }
            const result = await callable({
                message: text,
                investigationId: context.investigationId || undefined,
                caseId: identity.caseId,
                projectId: identity.projectId,
            });
            clearActivityWatch();
            awaitingResponse = false;
            if (requestAbandoned) return;
            const data = result.data || {};
            const responseText = data.response || "The record yielded no usable answer.";

            setStatus("responding");
            messages.push({ role: "assistant", text: responseText });

            if (data.investigationId && data.investigationId !== context.investigationId) {
                window.dispatchEvent(new CustomEvent("sherlock:investigation-change", {
                    detail: { investigation: { id: data.investigationId } },
                }));
            }

            setTimeout(() => {
                if (requestSeq === seq && !awaitingResponse) setStatus("idle");
            }, 1200);
        } catch (err) {
            clearActivityWatch();
            awaitingResponse = false;
            if (requestAbandoned) return;
            const rawMessage = err?.message || "";
            const emptyInvestigation = /case does not exist|investigation does not exist|case contains no indexed evidence|investigation contains no indexed evidence|no active case/i.test(rawMessage);
            const msg = emptyInvestigation
                ? EMPTY_INVESTIGATION_MESSAGE
                : rawMessage.includes("[functions/internal]")
                    ? "The examination could not be completed. Try the question again."
                    : (rawMessage || "The investigation service did not return a finding.");
            messages.push({ role: "assistant", text: msg, error: !emptyInvestigation });
            setStatus(emptyInvestigation ? "idle" : "error", emptyInvestigation ? "" : msg);
        }

        renderConversation();
        setInputEnabled(true);
    }

    function setStatus(newStatus, errorMsg) {
        status = newStatus;
        errorMessage = errorMsg || "";
        renderStatus();
    }

    function setContext(nextContext) {
        const previousCaseId = context.caseId;
        if (nextContext.workspace !== context.workspace || nextContext.tab !== context.tab) {
            const prevSuggestions = generateSuggestions(context).map((s) => s.id);
            context = { ...context, ...nextContext };
            const newSuggestions = generateSuggestions(context);
            const changed = prevSuggestions.join(",") !== newSuggestions.map((s) => s.id).join(",");
            if (changed) renderSuggestions();
            if (elements.textarea) {
                elements.textarea.placeholder = context.investigationId
                    ? "Question the investigation..."
                    : "Question the evidence...";
            }
        } else {
            context = { ...context, ...nextContext };
        }
        if (context.caseId !== previousCaseId) cachedIdentity = null;
    }

    function setSession(user) {
        cachedIdentity = null;
        clearActivityWatch();
        awaitingResponse = false;
        requestAbandoned = true;
        if (!user) {
            messages = [];
            setStatus("offline");
            setInputEnabled(false);
            renderConversation();
            return;
        }
        messages = messages.filter((m) => m.role === "user" || !m.error);
        setStatus("idle");
        setInputEnabled(true);
        renderConversation();
    }

    build();

    return { setContext, setSession, ask, destroy: () => { clearActivityWatch(); root?.replaceChildren(); } };
}
