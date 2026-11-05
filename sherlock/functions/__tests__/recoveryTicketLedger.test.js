const {
  TICKET_CAPACITY,
  ticketCapacity,
  ticketRequirements
} = require("../recoveryTicketLedger");

describe("Recovery Ticket ledger calculations", () => {
  test("centralizes 500 deliveries as a commercial unit", () => {
    expect(TICKET_CAPACITY).toBe(500);
    expect(ticketCapacity(1)).toBe(500);
    expect(ticketCapacity(2)).toBe(1000);
    expect(ticketCapacity(5)).toBe(2500);
  });

  test("calculates accumulated capacity and incremental next export", () => {
    expect(ticketRequirements({
      canonicalTotal: 2968, deliveredCount: 500, availableCapacity: 500
    })).toEqual({
      canonicalTotal: 2968,
      deliveredCount: 500,
      remainingArtifacts: 2468,
      availableCapacity: 500,
      nextExportSize: 500,
      additionalTicketsRequired: 4
    });
  });

  test("newly discovered artifacts enter the remaining pool", () => {
    const before = ticketRequirements({ canonicalTotal: 500, deliveredCount: 500, availableCapacity: 0 });
    const after = ticketRequirements({ canonicalTotal: 501, deliveredCount: 500, availableCapacity: 500 });
    expect(before.remainingArtifacts).toBe(0);
    expect(after.remainingArtifacts).toBe(1);
    expect(after.nextExportSize).toBe(1);
  });

  test("capacity never produces a numeric-offset selection assumption", () => {
    expect(ticketRequirements({
      canonicalTotal: 1000, deliveredCount: 900, availableCapacity: 1000
    }).nextExportSize).toBe(100);
  });
});
