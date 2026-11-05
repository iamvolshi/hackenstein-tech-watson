export function renderDashboardHeader({ tierLabel, previewCount, onRecover, revision = "1.0.1" }) {
    const container = document.createElement("div");
    container.className = "flex items-center gap-3 min-w-0";

    const title = document.createElement("h2");
    title.id = "workspace-title";
    title.className = "text-base font-semibold text-white tracking-tight truncate";
    title.textContent = "My Cases";

    const projectBadge = document.createElement("span");
    projectBadge.className = "hidden sm:inline text-xs font-mono bg-slate-900 border border-slate-800 text-slate-400 px-2 py-0.5 rounded-md";
    projectBadge.textContent = "sherlock-xprize";

    const tierBadge = document.createElement("span");
    tierBadge.id = "tier-badge";
    tierBadge.className = "tier-badge";
    tierBadge.textContent = `${tierLabel || "ADMIN"} | ${(previewCount ?? 999999).toLocaleString()} preview items`;

    const recoverBtn = document.createElement("button");
    recoverBtn.id = "recover-jobs-btn";
    recoverBtn.className = "text-[10px] font-mono bg-amber-600/20 hover:bg-amber-600/30 text-amber-400 border border-amber-600/30 px-2 py-0.5 rounded-md transition-all duration-200";
    recoverBtn.textContent = "Recover Stuck Jobs";
    if (typeof onRecover === "function") {
        recoverBtn.addEventListener("click", onRecover);
    }

    const revStamp = document.createElement("span");
    revStamp.className = "text-[9px] font-mono text-slate-600 border border-slate-800 px-1.5 py-0.5 rounded";
    revStamp.textContent = `[Rev: ${revision}]`;

    container.append(title, projectBadge, tierBadge, recoverBtn, revStamp);
    return container;
}
