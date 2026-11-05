const { resolveTemporalScope } = require("../temporalScopeResolver");

describe("resolveTemporalScope", () => {
  describe("DAY", () => {
    test("ISO date resolves to the day summary", () => {
      const scope = resolveTemporalScope("What happened on 2026-08-14?");
      expect(scope.level).toBe("day");
      expect(scope.summaryId).toBe("day_2026-08-14");
      expect(scope.dateKey).toBe("2026-08-14");
      expect(scope.periodStart).toBe("2026-08-14T00:00:00.000Z");
    });

    test("month-name-first day resolves", () => {
      const scope = resolveTemporalScope("What happened on August 14?");
      expect(scope.level).toBe("day");
      expect(scope.dateKeySuffix).toBe("-08-14");
    });

    test("month-name-first day with year resolves exactly", () => {
      const scope = resolveTemporalScope("What happened August 14, 2026?");
      expect(scope.level).toBe("day");
      expect(scope.summaryId).toBe("day_2026-08-14");
    });

    test("day-first form resolves", () => {
      const scope = resolveTemporalScope("What happened on the 14th of August?");
      expect(scope.level).toBe("day");
      expect(scope.dateKeySuffix).toBe("-08-14");
    });

    test("impossible dates never resolve", () => {
      expect(resolveTemporalScope("What happened on 2026-02-30?")).toBeNull();
      expect(resolveTemporalScope("What happened on February 31?")).toBeNull();
    });
  });

  describe("WEEK", () => {
    test("ISO week resolves", () => {
      const scope = resolveTemporalScope("What happened in 2026-W33?");
      expect(scope.level).toBe("week");
      expect(scope.summaryId).toBe("week_2026-W33");
    });

    test("week of a date resolves to its ISO week", () => {
      const scope = resolveTemporalScope("What happened the week of 2026-08-14?");
      expect(scope.level).toBe("week");
      expect(scope.summaryId).toBe("week_2026-W33");
    });
  });

  describe("MONTH", () => {
    test("month with year resolves exactly", () => {
      const scope = resolveTemporalScope("What happened in August 2026?");
      expect(scope.level).toBe("month");
      expect(scope.summaryId).toBe("month_2026-08");
    });

    test("bare month resolves by suffix, never a fabricated year", () => {
      const scope = resolveTemporalScope("What happened in August?");
      expect(scope.level).toBe("month");
      expect(scope.summaryId).toBeNull();
      expect(scope.dateKeySuffix).toBe("-08");
    });

    test("month inside a sentence resolves", () => {
      expect(resolveTemporalScope("Tell me about December 2025.").summaryId).toBe("month_2025-12");
    });
  });

  describe("YEAR", () => {
    test("explicit year resolves", () => {
      const scope = resolveTemporalScope("What happened in 2025?");
      expect(scope.level).toBe("year");
      expect(scope.summaryId).toBe("year_2025");
      expect(scope.periodStart).toBe("2025-01-01T00:00:00.000Z");
    });

    test("year with preposition resolves", () => {
      expect(resolveTemporalScope("What was happening during 2026?").summaryId).toBe("year_2026");
      expect(resolveTemporalScope("What happened in the year 2024?").summaryId).toBe("year_2024");
    });

    test("impossible years never resolve", () => {
      expect(resolveTemporalScope("What happened in 1800?")).toBeNull();
    });
  });

  describe("priority and fallback", () => {
    test("most specific scope wins", () => {
      expect(resolveTemporalScope("In 2026 what happened on 2026-08-14?").level).toBe("day");
      expect(resolveTemporalScope("In 2026-W33 what happened?").level).toBe("week");
      expect(resolveTemporalScope("In August 2026 what happened?").level).toBe("month");
    });

    test("no temporal scope returns null — never a fabricated scope", () => {
      expect(resolveTemporalScope("What was happening with SHERLOCK?")).toBeNull();
      expect(resolveTemporalScope("")).toBeNull();
      expect(resolveTemporalScope("Why did the export fail?")).toBeNull();
    });

    test("deterministic: identical input -> identical scope", () => {
      expect(JSON.stringify(resolveTemporalScope("What happened in 2025?")))
        .toBe(JSON.stringify(resolveTemporalScope("What happened in 2025?")));
    });
  });
});
