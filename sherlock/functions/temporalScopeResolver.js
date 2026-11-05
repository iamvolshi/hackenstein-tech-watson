/* ============================================
   Temporal scope resolver — PURE, deterministic.
   Resolves a natural-language question into a temporal summary scope so
   investigation can START at the highest relevant summary resolution.

   Canonical timezone: UTC (matches chronosSummaryGenerator bucketing).
   Boundaries are deterministic; no date is ever inferred or fabricated.

   Resolution priority (most specific first): DAY > WEEK > MONTH > YEAR.
   Returns null when no temporal scope can be established deterministically
   (callers fall back to existing investigation behavior).
   ============================================ */

const MONTH_NAMES = Object.freeze({
  jan: 1, january: 1,
  feb: 2, february: 2,
  mar: 3, march: 3,
  apr: 4, april: 4,
  may: 5,
  jun: 6, june: 6,
  jul: 7, july: 7,
  aug: 8, august: 8,
  sep: 9, sept: 9, september: 9,
  oct: 10, october: 10,
  nov: 11, november: 11,
  dec: 12, december: 12
});

const MONTH_NAME_PATTERN = `(?:${Object.keys(MONTH_NAMES).join("|")})`;

function pad(n) {
  return String(n).padStart(2, "0");
}

function validDate(year, month, day) {
  const d = new Date(Date.UTC(year, month - 1, day));
  return d.getUTCFullYear() === year && d.getUTCMonth() === month - 1 && d.getUTCDate() === day;
}

function isoWeekOf(date) {
  const target = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate()));
  const dayNum = target.getUTCDay() || 7;
  target.setUTCDate(target.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(target.getUTCFullYear(), 0, 1));
  const week = Math.ceil((((target - yearStart) / 86400000) + 1) / 7);
  return { isoYear: target.getUTCFullYear(), week };
}

function monthKeyOf(year, month) {
  return `${String(year).padStart(4, "0")}-${pad(month)}`;
}

function daysInMonth(month, year = null) {
  if (year !== null) return new Date(Date.UTC(year, month, 0)).getUTCDate();
  return [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1] || 31;
}

function scope(level, dateKey) {
  return { level, dateKey, summaryId: `${level}_${dateKey}` };
}

/**
 * Resolve a question into a temporal summary scope.
 * @param {string} query
 * @returns {null | {level, dateKey, summaryId, dateKeySuffix, periodStart, periodEnd}}
 *   dateKeySuffix is set when a year-less month/day is resolved (e.g. "August" ->
 *   month "-08"; "August 14" -> day "-08-14"); retrieval then matches bounded
 *   summaries by suffix rather than a single fabricated year.
 */
function resolveTemporalScope(query) {
  const text = String(query || "").replace(/\s+/g, " ").trim();
  if (!text) return null;

  let sawInvalidDate = false;

  // --- WEEK (before day: "the week of 2026-08-14" names a date but asks for
  // the week) ---
  const isoWeek = text.match(/\b((?:19|20)\d{2}-W(?:0[1-9]|[1-4]\d|5[0-3]))\b/);
  if (isoWeek) {
    return { ...scope("week", isoWeek[1]), dateKeySuffix: null, periodStart: null, periodEnd: null };
  }
  const weekOf = text.match(/\bweek of\s+((?:19|20)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]))\b/i);
  if (weekOf) {
    const [y, m, d] = weekOf[1].split("-").map(Number);
    if (validDate(y, m, d)) {
      const { isoYear, week } = isoWeekOf(new Date(Date.UTC(y, m - 1, d)));
      const key = `${isoYear}-W${pad(week)}`;
      return { ...scope("week", key), dateKeySuffix: null, periodStart: null, periodEnd: null };
    }
    sawInvalidDate = true;
  }

  // --- DAY (most specific) ---
  // ISO date: 2026-08-14
  const isoDay = text.match(/\b((?:19|20)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]))\b/);
  if (isoDay) {
    const [y, m, d] = isoDay[1].split("-").map(Number);
    if (validDate(y, m, d)) {
      return { ...scope("day", isoDay[1]), dateKeySuffix: null, periodStart: `${isoDay[1]}T00:00:00.000Z`, periodEnd: `${isoDay[1]}T23:59:59.999Z` };
    }
    sawInvalidDate = true;
  }
  // "on August 14" / "August 14, 2026" / "August 14th"
  const monthFirstDay = text.match(new RegExp(`\\b(?:on\\s+)?(${MONTH_NAME_PATTERN})\\.?\\s+(\\d{1,2})(?:st|nd|rd|th)?(?:\\s*,?\\s*((?:19|20)\\d{2}))?\\b`, "i"));
  if (monthFirstDay) {
    const month = MONTH_NAMES[monthFirstDay[1].toLowerCase()];
    const day = Number(monthFirstDay[2]);
    if (day >= 1 && day <= 31) {
      if (day > daysInMonth(month)) {
        sawInvalidDate = true;
      } else {
        const year = monthFirstDay[3] ? Number(monthFirstDay[3]) : null;
        if (year && validDate(year, month, day)) {
          const key = `${String(year).padStart(4, "0")}-${pad(month)}-${pad(day)}`;
          return { ...scope("day", key), dateKeySuffix: null, periodStart: `${key}T00:00:00.000Z`, periodEnd: `${key}T23:59:59.999Z` };
        }
        if (!year) {
          const suffix = `-${pad(month)}-${pad(day)}`;
          return { level: "day", dateKey: null, summaryId: null, dateKeySuffix: suffix, periodStart: null, periodEnd: null };
        }
        sawInvalidDate = true;
      }
    }
  }
  // "the 14th of August" / "14 August"
  const dayFirstMonth = text.match(new RegExp(`\\b(?:on\\s+)?(\\d{1,2})(?:st|nd|rd|th)?\\s+(?:of\\s+)?(${MONTH_NAME_PATTERN})\\.?\\b(?:\\s*,?\\s*((?:19|20)\\d{2}))?`, "i"));
  if (dayFirstMonth) {
    const day = Number(dayFirstMonth[1]);
    const month = MONTH_NAMES[dayFirstMonth[2].toLowerCase()];
    if (day >= 1 && day <= 31) {
      if (day > daysInMonth(month)) {
        sawInvalidDate = true;
      } else {
        const year = dayFirstMonth[3] ? Number(dayFirstMonth[3]) : null;
        if (year && validDate(year, month, day)) {
          const key = `${String(year).padStart(4, "0")}-${pad(month)}-${pad(day)}`;
          return { ...scope("day", key), dateKeySuffix: null, periodStart: `${key}T00:00:00.000Z`, periodEnd: `${key}T23:59:59.999Z` };
        }
        if (!year) {
          const suffix = `-${pad(month)}-${pad(day)}`;
          return { level: "day", dateKey: null, summaryId: null, dateKeySuffix: suffix, periodStart: null, periodEnd: null };
        }
        sawInvalidDate = true;
      }
    }
  }

  // A deterministically recognized-but-invalid date reference must not fall
  // through to a looser scope (e.g. the month inside "February 31").
  if (sawInvalidDate) return null;

  // --- MONTH ---
  // "August 2026" / "in August" / "August"
  const monthPhrase = text.match(new RegExp(`\\b(?:in\\s+|during\\s+|of\\s+|since\\s+)?(${MONTH_NAME_PATTERN})\\.?\\s*((?:19|20)\\d{2})?\\b`, "i"));
  if (monthPhrase) {
    const month = MONTH_NAMES[monthPhrase[1].toLowerCase()];
    const year = monthPhrase[2] ? Number(monthPhrase[2]) : null;
    if (year) {
      const key = monthKeyOf(year, month);
      return { ...scope("month", key), dateKeySuffix: null, periodStart: `${key}-01T00:00:00.000Z`, periodEnd: null };
    }
    const suffix = `-${pad(month)}`;
    return { level: "month", dateKey: null, summaryId: null, dateKeySuffix: suffix, periodStart: null, periodEnd: null };
  }

  // A deterministically recognized-but-invalid date reference must not fall
  // through to a looser scope (e.g. the year inside "2026-02-30").
  if (sawInvalidDate) return null;

  // --- YEAR ---
  // "in 2025" / "during 2025" / "year 2025" / "the year 2025" / bare 4-digit year
  const yearMatch = text.match(/\b(?:in|on|during|since|from|around|about|year|the year|of)\s+((?:19|20)\d{2})\b/i) ||
    text.match(/\b((?:19|20)\d{2})\b/);
  if (yearMatch) {
    const year = Number(yearMatch[1]);
    if (year >= 1900 && year <= 2199) {
      const key = String(year);
      return { ...scope("year", key), dateKeySuffix: null, periodStart: `${key}-01-01T00:00:00.000Z`, periodEnd: `${key}-12-31T23:59:59.999Z` };
    }
  }

  return null;
}

module.exports = {
  resolveTemporalScope,
  MONTH_NAMES
};