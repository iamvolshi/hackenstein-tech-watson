import { escapeHtml, getMonthFromWeekKey, getWeekFromDayKey } from "./shared.js";

export function buildChronologyTree(buckets) {
  const byYear = {};
  for (const b of buckets) {
    const y = b.year;
    const m = b.month;
    const w = b.week;
    const d = b.day;
    if (!byYear[y]) byYear[y] = {};
    if (!byYear[y][m]) byYear[y][m] = {};
    if (!byYear[y][m][w]) byYear[y][m][w] = {};
    if (!byYear[y][m][w][d]) byYear[y][m][w][d] = { count: 0, words: 0, hours: [] };
    byYear[y][m][w][d].count += b.artifactCount;
    byYear[y][m][w][d].words += b.totalWords;
    byYear[y][m][w][d].hours.push({
      dateKey: b.hour,
      tier: "hour",
      eventCount: b.artifactCount,
      wordCount: b.totalWords,
      insights: b.artifactCount,
      readingWords: b.totalWords,
      readingTimeLabel: b.readingTimeLabel,
      branches: []
    });
  }

  const sortDesc = (arr) => arr.sort((a, b) => String(b.dateKey).localeCompare(String(a.dateKey)));

  return Object.entries(byYear).sort(([a], [b]) => b.localeCompare(a)).map(([yearStr, months]) => {
    const monthNodes = Object.entries(months).sort(([a], [b]) => (MONTH_RANK[b] || 0) - (MONTH_RANK[a] || 0)).map(([monthStr, weeks]) => {
      const weekNodes = Object.entries(weeks).sort(([a], [b]) => b.localeCompare(a)).map(([weekStr, days]) => {
        const dayNodes = Object.entries(days).sort(([a], [b]) => (DAY_RANK[b] || 0) - (DAY_RANK[a] || 0)).map(([dayStr, dayData]) => {
          const dayNode = {
            dateKey: dayStr,
            tier: "day",
            eventCount: dayData.count,
            wordCount: dayData.words,
            insights: dayData.count,
            readingWords: dayData.words,
            readingTimeLabel: readingTime(dayData.words),
            summaries: [],
            branches: sortDesc(dayData.hours)
          };
          return dayNode;
        });
        const wc = dayNodes.reduce((s, n) => s + n.eventCount, 0);
        const ww = dayNodes.reduce((s, n) => s + n.wordCount, 0);
        return { dateKey: `${yearStr}_${monthStr}_${weekStr}`, tier: "week", eventCount: wc, wordCount: ww, insights: wc, readingWords: ww, readingTimeLabel: readingTime(ww), summaries: [], branches: sortDesc(dayNodes) };
      });
      const mc = weekNodes.reduce((s, n) => s + n.eventCount, 0);
      const mw = weekNodes.reduce((s, n) => s + n.wordCount, 0);
      return { dateKey: `${yearStr}_${monthStr}`, tier: "month", eventCount: mc, wordCount: mw, insights: mc, readingWords: mw, readingTimeLabel: readingTime(mw), summaries: [], branches: sortDesc(weekNodes) };
    });
    const yc = monthNodes.reduce((s, n) => s + n.eventCount, 0);
    const yw = monthNodes.reduce((s, n) => s + n.wordCount, 0);
    return { dateKey: yearStr, tier: "year", eventCount: yc, wordCount: yw, insights: yc, readingWords: yw, readingTimeLabel: readingTime(yw), summaries: [], branches: sortDesc(monthNodes) };
  });
}

export function buildTemporalTree(summaries) {
    const byTier = { year: [], month: [], week: [], day: [] };
    for (const s of summaries) {
        if (byTier[s.tier]) byTier[s.tier].push(s);
    }
    for (const t of Object.keys(byTier)) {
        byTier[t].sort((a, b) => b.dateKey.localeCompare(a.dateKey));
    }

    const dayWeekMap = {};
    for (const d of byTier.day) {
        const wk = getWeekFromDayKey(d.dateKey);
        (dayWeekMap[wk] = dayWeekMap[wk] || []).push(d);
    }
    const weekMonthMap = {};
    for (const w of byTier.week) {
        const mk = getMonthFromWeekKey(w.dateKey);
        (weekMonthMap[mk] = weekMonthMap[mk] || []).push(w);
    }
    const monthYearMap = {};
    for (const m of byTier.month) {
        const yk = m.dateKey.slice(0, 4);
        (monthYearMap[yk] = monthYearMap[yk] || []).push(m);
    }

    function attachDays(week) {
        const days = dayWeekMap[week.dateKey] || [];
        week.branches = days;
        week.insights = days.reduce((s, d) => s + d.eventCount, 0) || week.eventCount;
        week.readingWords = days.reduce((s, d) => s + d.wordCount, 0) || week.wordCount;
        return week;
    }

    function attachWeeks(month) {
        const weeks = (weekMonthMap[month.dateKey] || []).map(attachDays);
        month.branches = weeks;
        month.insights = weeks.reduce((s, w) => s + w.insights, 0) || month.eventCount;
        month.readingWords = weeks.reduce((s, w) => s + w.readingWords, 0) || month.wordCount;
        return month;
    }

    function attachMonths(year) {
        const months = (monthYearMap[year.dateKey] || []).map(attachWeeks);
        year.branches = months;
        year.insights = months.reduce((s, m) => s + m.insights, 0) || year.eventCount;
        year.readingWords = months.reduce((s, m) => s + m.readingWords, 0) || year.wordCount;
        return year;
    }

    return byTier.year.map(attachMonths);
}

function treeContainsSelectedDay(node, selectedDayKey) {
    if (!selectedDayKey || !node.branches) return false;
    return node.branches.some((child) =>
        child.dateKey === selectedDayKey || treeContainsSelectedDay(child, selectedDayKey)
    );
}

export function renderTemporalTreeNode(node, selectedDayKey = null) {
    const tierIcons = { year: "fa-calendar", month: "fa-calendar-days", week: "fa-calendar-week", day: "fa-calendar-day", hour: "fa-clock" };
    const insightCount = node.insights || node.eventCount || 0;
    const readingWords = node.readingWords || node.wordCount || 0;

    const pills = `
        <span class="inline-flex items-center gap-1 bg-slate-800 text-emerald-400 text-[10px] font-mono px-2 py-0.5 rounded-full border border-slate-700">${insightCount.toLocaleString()} insights</span>
        <span class="inline-flex items-center gap-1 bg-slate-800 text-cyan-400 text-[10px] font-mono px-2 py-0.5 rounded-full border border-slate-700">${readingTime(readingWords)}</span>
    `;

    if (!node.branches || node.branches.length === 0) {
        return `
            <div class="temporal-folder-item" style="display:flex;align-items:center;gap:0.5rem;padding:0.35rem 0.5rem">
                <i class="fa-regular fa-folder-open text-slate-500" style="width:1rem"></i>
                <span class="font-mono text-xs text-slate-300">${escapeHtml(node.dateKey)}</span>
                ${pills}
            </div>
        `;
    }

    const maxEvt = Math.max(...node.branches.map((c) => c.eventCount), 1);
    const isSelected = node.tier === "day" && node.dateKey === selectedDayKey;
    const selectedClass = isSelected ? " chronos-day-selected" : "";
    const branchHTML = node.branches.map((child) => {
        const pct = ((child.eventCount / maxEvt) * 100).toFixed(0);
        return `
            <div class="temporal-folder-branch" style="position:relative">
                <div style="position:absolute;bottom:0;left:0;right:0;height:2px;background:#1e293b;border-radius:2px;overflow:hidden">
                    <div style="height:100%;width:${pct}%;background:#3b82f6;border-radius:2px;transition:width 0.3s"></div>
                </div>
                ${renderTemporalTreeNode(child, selectedDayKey)}
            </div>
        `;
    }).join("");

    return `
        <details class="temporal-folder-tier${selectedClass}" data-tier="${escapeHtml(node.tier)}" data-key="${escapeHtml(node.dateKey)}" ${node.tier === "year" || treeContainsSelectedDay(node, selectedDayKey) ? "open" : ""} style="margin-bottom:0.25rem">
            <summary class="temporal-folder-summary" style="display:flex;align-items:center;gap:0.5rem;padding:0.35rem 0.5rem;cursor:pointer;border-radius:4px">
                <i class="fa-solid ${tierIcons[node.tier] || "fa-calendar"} text-cyan-400" style="width:1rem"></i>
                <span class="font-mono font-bold text-xs text-slate-300 uppercase tracking-wider">${escapeHtml(node.dateKey)}</span>
                ${pills}
            </summary>
            <div class="temporal-folder-items" style="padding-left:1.25rem;margin-top:0.25rem">
                ${branchHTML}
            </div>
        </details>
    `;
}
