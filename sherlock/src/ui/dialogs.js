export function showCasePrompt(addConsoleLog) {
    return new Promise((resolve) => {
        const overlay = document.createElement("div");
        overlay.className = "case-prompt-overlay";
        overlay.innerHTML = `
            <div class="case-prompt-dialog">
                <div class="case-prompt-header">NEW CASE</div>
                <p class="case-prompt-sub">Name your investigation to begin.</p>
                <input class="case-prompt-input" type="text" placeholder="e.g. Smith Fraud Investigation" autofocus />
                <p class="case-prompt-hint">Leave blank for a temporary auto-generated name — you can rename anytime.</p>
                <button class="case-prompt-btn">Start Investigation</button>
            </div>
        `;
        document.body.appendChild(overlay);

        const input = overlay.querySelector(".case-prompt-input");
        const button = overlay.querySelector(".case-prompt-btn");

        const dismiss = (name) => {
            overlay.remove();
            resolve({ name });
        };

        const cancel = () => {
            overlay.remove();
            resolve(null);
        };

        button.addEventListener("click", () => dismiss(input.value));
        input.addEventListener("keydown", (event) => {
            if (event.key === "Enter") dismiss(input.value);
            if (event.key === "Escape") cancel();
        });
        overlay.addEventListener("click", (event) => {
            if (event.target === overlay) cancel();
        });

        addConsoleLog?.("CASE", "PROMPT", "Awaiting case name...", "slate");
        setTimeout(() => input.focus(), 100);
    });
}
