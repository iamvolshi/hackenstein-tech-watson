import type { Investigation } from '@archetron/watson-investigations';
import { InvestigationStatus } from '@archetron/watson-investigations';

export function displayInvestigation(inv: Investigation): void {
  console.log(`\nStatus`);
  console.log();
  console.log(statusLabel(inv.status));

  console.log(`\nEvidence`);
  console.log();
  if (inv.evidence.length === 0) {
    console.log('(none)');
  } else {
    for (let i = 0; i < inv.evidence.length; i++) {
      const e = inv.evidence[i] as { id: string; investigationId: unknown; source: string; content: string; timestamp: number };
      console.log(`[${i + 1}] ${e.content}`);
    }
  }

  if (inv.claims && inv.claims.length > 0) {
    console.log(`\nClaims`);
    console.log();
    for (const claim of inv.claims) {
      console.log(`\u2713 ${claim.text}`);
    }
  }

  if (inv.citations && inv.citations.length > 0) {
    console.log(`\nCitations`);
    console.log();
    for (const citation of inv.citations) {
      const evidence = inv.evidence.find((e) => e.id === citation.evidenceReference.evidenceId);
      if (evidence) {
        console.log(`  Claim references evidence "${evidence.content}"`);
      }
    }
  }

  if (inv.result) {
    console.log(`\nSummary`);
    console.log();
    console.log(`  ${inv.result.summary}`);

    console.log(`\nConfidence`);
    console.log();
    console.log(`  ${inv.result.confidence.toFixed(2)}`);
  }

  console.log();
}

export function displayHealth(status: string, checkCount: number): void {
  console.log(`\nOverall Status`);
  console.log();
  console.log(`  ${status}`);
  console.log();
  console.log(`Registered checks: ${checkCount}`);
  console.log();
}

function statusLabel(status: InvestigationStatus): string {
  switch (status) {
    case InvestigationStatus.Created: return '  Created';
    case InvestigationStatus.Ready: return '  Ready';
    case InvestigationStatus.Running: return '  Running';
    case InvestigationStatus.Completed: return '  Completed';
    case InvestigationStatus.Failed: return '  Failed';
    case InvestigationStatus.Cancelled: return '  Cancelled';
  }
}
