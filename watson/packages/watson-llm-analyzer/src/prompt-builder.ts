import { createHash } from 'node:crypto';
import type { EvidenceItem } from '@archetron/watson-investigations';

export const PROMPT_TEMPLATE_ID = 'watson-evidence-analysis';
export const PROMPT_TEMPLATE_VERSION = '1.0';

const SYSTEM_PROMPT = 'You are an evidence analysis engine. Analyze the following evidence and produce a structured JSON conclusion with claims, citations, and confidence scores.';

const USER_PROMPT_TEMPLATE = `Analyze the evidence below and return a JSON object with this exact structure:
{
  "summary": "Human-readable summary of findings",
  "confidence": 0.0-1.0,
  "claims": [
    {
      "text": "The claim statement",
      "status": "supported|unsupported|conflicting",
      "confidence": 0.0-1.0,
      "supportingEvidence": [
        { "evidenceId": "ID of the evidence that supports this claim", "offsetStart": 0, "offsetEnd": 0 }
      ]
    }
  ]
}

Evidence (sorted by ID):`;

export function buildPrompt(evidence: readonly EvidenceItem[]): { systemPrompt: string; userPrompt: string; promptHash: string } {
  const sorted = [...evidence].sort((a, b) => a.id.localeCompare(b.id));

  const items = sorted.map((e, i) => {
    const truncated = e.content.length > 2000 ? e.content.substring(0, 2000) + '...[truncated]' : e.content;
    return `\n[${i + 1}] ID: ${e.id}\n   Source: ${e.source}\n   Content: ${truncated}`;
  });

  const userPrompt = USER_PROMPT_TEMPLATE + items.join('') + '\n\nReturn ONLY valid JSON. No markdown, no code fences, no explanation.';
  const hashInput = SYSTEM_PROMPT + '||' + userPrompt;
  const promptHash = 'sha256:' + createHash('sha256').update(hashInput, 'utf-8').digest('hex');

  return { systemPrompt: SYSTEM_PROMPT, userPrompt, promptHash };
}
