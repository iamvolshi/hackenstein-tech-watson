/**
 * Shared realistic evidence fixtures for SHERLOCK investigation tests.
 *
 * These fixtures represent evidence from multiple conversations across dates,
 * with identifiable speakers, reply markers, file refs, URLs, and structure.
 */

function fullEvidenceSet() {
  return [
    {
      evidenceId: "conv_lords_001",
      fileName: "conversation-lords-2026-03-10.txt",
      mimeType: "text/plain",
      uploadedAt: "2026-03-10T14:30:00Z",
      lastModified: "2026-03-10T14:35:00Z",
      fileSize: 3200,
      charCount: 3100,
      wordCount: 520,
      lineCount: 42,
      extractedContent: [
        "**Alice:** Hey team, anyone know what's happening with the Lords project?",
        "**Bob:** Darren mentioned it last week in the planning sync.",
        "",
        "> In reply to: Alice's question about Lords timeline",
        "",
        "**Darren:** The Lords integration is moving to phase 2. We need the new API gateway before we can proceed. I filed a ticket at https://bugs.example.com/lords-234",
        "",
        "**Carol:** I have the gateway spec saved in C:\\Projects\\Lords\\gateway_spec_v2.pdf",
        "",
        "**Darren:** Perfect. Also check the shared drive for the updated config — lords-config-v2.yaml has the new endpoints.",
        "",
        "**Alice:** Thanks Darren. What about the migration from the old system?",
        "",
        "**Darren:** Good question. The legacy system at https://legacy.example.com/lords needs to stay running until June. Dave's team is handling the data migration — see file:///network/share/migration-plan-v3.xlsx",
        "",
        "**Bob:** I've got concerns about the timeline. The gateway team is swamped.",
        "",
        "**Darren:** I know. Let me check with them and update the thread by Friday.",
        "```",
        "Related ticket: https://tickets.example.com/gateway-567",
        "```"
      ].join("\n"),
      contentPreview: "**Alice:** Hey team, anyone know what's happening with the Lords project?\n**Bob:** Darren mentioned it last week in the planning sync.\n"
    },
    {
      evidenceId: "conv_gateway_002",
      fileName: "conversation-gateway-2026-03-12.txt",
      mimeType: "text/plain",
      uploadedAt: "2026-03-12T09:15:00Z",
      lastModified: "2026-03-12T09:20:00Z",
      fileSize: 2800,
      charCount: 2700,
      wordCount: 450,
      lineCount: 35,
      extractedContent: [
        "# Gateway Team Sync — March 12",
        "",
        "**Darren:** Status update on the new API gateway. We're targeting March 20 for the internal release.",
        "",
        "> Forwarded from: Alice on Lords thread",
        "",
        "**Frank:** The rate limiter module is done. Testing starts tomorrow.",
        "```javascript",
        "const rateLimit = require('ratelimit');",
        "app.use(rateLimit({ windowMs: 60000 }));",
        "```",
        "",
        "**Grace:** I've got the auth middleware wired up. Docs at https://docs.example.com/gateway/auth",
        "",
        "**Darren:** Make sure Carol reviews the spec at C:\\Projects\\Lords\\gateway_spec_v2.pdf before we lock it.",
        "",
        "**Frank:** Will do. Also, the old gateway at https://legacy.example.com/gateway needs the SSL cert refreshed by April 1.",
        "",
        "**Darren:** Noted. The Lords migration depends on this gateway delivering on time.",
        "",
        "**Grace:** Understood. I'll prioritize the auth module for the Lords connection.",
        ""
      ].join("\n"),
      contentPreview: "# Gateway Team Sync — March 12\n\n**Darren:** Status update on the new API gateway.\n"
    },
    {
      evidenceId: "conv_migration_003",
      fileName: "conversation-migration-2026-04-05.txt",
      mimeType: "text/plain",
      uploadedAt: "2026-04-05T11:00:00Z",
      lastModified: "2026-04-05T11:05:00Z",
      fileSize: 1500,
      charCount: 1400,
      wordCount: 230,
      lineCount: 20,
      extractedContent: [
        "**Darren:** Quick update — Lords data migration is at 80%. Dave's team crushed it.",
        "",
        "**Dave:** Thanks! We hit a snag with the old format but the script at C:\\Scripts\\migration\\convert-v1-to-v2.py handled it.",
        "",
        "**Darren:** The API gateway went live March 22, so we're on track for the May 1 Lords launch.",
        "",
        "> Originally posted by Alice: What about the remaining legacy dependencies?",
        "",
        "**Darren:** The legacy system at https://legacy.example.com/lords will be decommissioned June 15. Bob is managing the cutover.",
        "",
        "**Bob:** Confirmed. I'll send the cutover plan by end of week.",
        "```",
        "Cutover steps: 1) freeze legacy writes, 2) sync final batch, 3) verify parity, 4) flip DNS",
        "```"
      ].join("\n"),
      contentPreview: "**Darren:** Quick update — Lords data migration is at 80%. Dave's team crushed it.\n"
    },
    {
      evidenceId: "log_smith_checksum_004",
      fileName: "integrity-log-smith-2026-03-15.log",
      mimeType: "application/log",
      uploadedAt: "2026-03-15T22:00:00Z",
      lastModified: "2026-03-15T22:01:00Z",
      fileSize: 800,
      charCount: 750,
      wordCount: 120,
      lineCount: 12,
      extractedContent: [
        "[2026-03-15 22:00:00] INTEGRITY_CHECK_STARTED",
        "[2026-03-15 22:00:01] checksum conv_lords_001 = abc123 DEF",
        "[2026-03-15 22:00:02] checksum conv_gateway_002 = abc123 DEF",
        "[2026-03-15 22:00:03] checksum conv_migration_003 = def456 ABC",
        "[2026-03-15 22:00:04] INTEGRITY_CHECK_COMPLETE",
        "",
        "https://internal.example.com/integrity/dashboard"
      ].join("\n"),
      contentPreview: "[2026-03-15 22:00:00] INTEGRITY_CHECK_STARTED\n"
    },
    {
      evidenceId: "report_lords_summary_005",
      fileName: "report-lords-summary-2026-04-10.pdf",
      mimeType: "application/pdf",
      uploadedAt: "2026-04-10T16:00:00Z",
      lastModified: "2026-04-10T16:30:00Z",
      fileSize: 50000,
      charCount: 12000,
      wordCount: 2000,
      lineCount: 400,
      extractedContent: [
        "# Lords Project Summary",
        "",
        "Prepared by Darren, April 10 2026",
        "",
        "## Overview",
        "The Lords integration project spans three phases across Q1-Q2 2026.",
        "",
        "## Phase 1 (Complete — March 8)",
        "Initial discovery and requirements gathering. Stakeholders: Alice, Bob, Carol.",
        "",
        "## Phase 2 (Complete — March 28)",
        "API gateway implementation (team: Frank, Grace, Darren). Gateway live March 22.",
        "",
        "## Phase 3 (In Progress — Target May 1)",
        "Full migration and legacy decommission. Migration at 80% as of April 5.",
        "",
        "## Key Decisions",
        "- Gateway spec review by Carol: C:\\Projects\\Lords\\gateway_spec_v2.pdf",
        "- Legacy decommission June 15: https://legacy.example.com/lords",
        "- Cutover managed by Bob",
        "",
        "## Risks",
        "- Gateway team capacity (Frank flagged bandwidth concerns)",
        "- SSL cert refresh on legacy gateway by April 1",
        "- Data format conversion edge cases (Dave's team handling)",
        "",
        "## References",
        "- Migration plan: file:///network/share/migration-plan-v3.xlsx",
        "- Bug tracker: https://bugs.example.com/lords-234",
        "- Gateway auth docs: https://docs.example.com/gateway/auth",
        "",
        "```json",
        '{"project": "Lords", "status": "on_track", "completion_pct": 80}',
        "```"
      ].join("\n"),
      contentPreview: "# Lords Project Summary\n\nPrepared by Darren, April 10 2026\n"
    }
  ];
}

function evidenceWithoutExtractedContent() {
  return {
    evidenceId: "conv_minimal_006",
    fileName: "note.txt",
    mimeType: "text/plain",
    uploadedAt: "2026-04-01T08:00:00Z",
    fileSize: 50,
    charCount: 45,
    wordCount: 8,
    lineCount: 2,
    contentPreview: "Quick note about Lords.\nDarren mentioned it.",
    extractedContent: null
  };
}

function evidenceExceeding100K() {
  const longBody = "A".repeat(150000);
  return {
    evidenceId: "large_artifact_007",
    fileName: "large-dump.bin",
    mimeType: "application/octet-stream",
    uploadedAt: "2026-04-01T08:00:00Z",
    fileSize: 200000,
    charCount: 150000,
    wordCount: 150000,
    lineCount: 1,
    extractedContent: longBody,
    contentPreview: longBody.slice(0, 1000)
  };
}

function evidenceNoTimestamps() {
  return {
    evidenceId: "untimed_008",
    fileName: "orphan-note.txt",
    mimeType: "text/plain",
    charCount: 120,
    wordCount: 20,
    lineCount: 3,
    extractedContent: "Some text without dates or timestamps.\nNo structure here.\nNo references.",
    contentPreview: "Some text without dates or timestamps.\n"
  };
}

function evidenceMalformedTimestamps() {
  return {
    evidenceId: "bad_ts_009",
    fileName: "broken-timestamps.log",
    mimeType: "text/plain",
    uploadedAt: "not-a-date",
    lastModified: "also-not-valid",
    fileSize: 100,
    charCount: 90,
    wordCount: 15,
    lineCount: 2,
    extractedContent: "no useful content",
    contentPreview: "no useful content"
  };
}

function evidenceNoStructure() {
  return {
    evidenceId: "no_structure_010",
    fileName: "binary-blob.dat",
    mimeType: "application/octet-stream",
    uploadedAt: "2026-03-20T12:00:00Z",
    fileSize: 60,
    charCount: 50,
    wordCount: 0,
    lineCount: 1,
    extractedContent: "0xDEADBEEF 0xCAFEBABE 0xDECAFBAD",
    contentPreview: "0xDEADBEEF 0xCAFEBABE 0xDECAFBAD"
  };
}

function unrelatedEvidenceSet() {
  return [
    {
      evidenceId: "doc_word_011",
      fileName: "financial-report-q1.docx",
      mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      uploadedAt: "2026-04-01T08:00:00Z",
      charCount: 200,
      wordCount: 30,
      lineCount: 5,
      extractedContent: "Q1 financial report for unrelated project.",
      contentPreview: "Q1 financial report for unrelated project."
    },
    {
      evidenceId: "img_012",
      fileName: "screenshot.png",
      mimeType: "image/png",
      uploadedAt: "2026-04-01T09:00:00Z",
      charCount: 0,
      wordCount: 0,
      lineCount: 0,
      extractedContent: "",
      contentPreview: ""
    },
    {
      evidenceId: "audio_013",
      fileName: "meeting-recording.mp3",
      mimeType: "audio/mpeg",
      uploadedAt: "2026-04-01T10:00:00Z",
      charCount: 0,
      wordCount: 0,
      lineCount: 0,
      extractedContent: "",
      contentPreview: ""
    }
  ];
}

module.exports = {
  fullEvidenceSet,
  evidenceWithoutExtractedContent,
  evidenceExceeding100K,
  evidenceNoTimestamps,
  evidenceMalformedTimestamps,
  evidenceNoStructure,
  unrelatedEvidenceSet
};
