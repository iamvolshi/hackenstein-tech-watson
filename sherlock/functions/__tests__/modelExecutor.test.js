const modelExecutor = require("../modelExecutor");

jest.mock("@google/genai", () => {
  const generateContent = jest.fn();
  return {
    GoogleGenAI: jest.fn().mockImplementation(() => ({ models: { generateContent } })),
    __generateContent: generateContent
  };
});

const { GoogleGenAI, __generateContent } = require("@google/genai");

function plan(overrides = {}) {
  return {
    decisionId: "costboss_test",
    provider: "google-cloud",
    model: "gemini-3.7-flash",
    strategy: "single_model",
    temperature: 0.3,
    maxOutputTokens: 1024,
    ...overrides
  };
}

describe("modelExecutor native Google Cloud routing", () => {
  beforeEach(() => {
    jest.clearAllMocks();
    global.fetch = jest.fn();
  });

  test("executes against native Google Cloud gemini-3.7-flash with Vertex config", async () => {
    __generateContent.mockResolvedValue({
      text: "checksum failure at 09:15",
      usageMetadata: { promptTokenCount: 10, candidatesTokenCount: 5, totalTokenCount: 15 }
    });

    const result = await modelExecutor.generate(
      plan({ purpose: "user_chat", agent: "sherlock" }),
      "What failed during the Meridian release?",
      { systemInstruction: "You are SHERLOCK." }
    );

    expect(result).toBe("checksum failure at 09:15");
    expect(__generateContent).toHaveBeenCalledTimes(1);
    expect(__generateContent.mock.calls[0][0].model).toBe("gemini-3.7-flash");
    expect(GoogleGenAI).toHaveBeenCalledWith(expect.objectContaining({
      vertexai: true,
      project: "sherlock-xprize",
      location: "global"
    }));
    expect(global.fetch).not.toHaveBeenCalled();
  });

  test("WATSON-tier plans also use gemini-3.7-flash (no OpenRouter ids)", async () => {
    __generateContent.mockResolvedValue({ text: "WATSON report body", usageMetadata: {} });

    const result = await modelExecutor.generate(
      plan({ purpose: "watson_report_generation", agent: "watson" }),
      "prompt"
    );

    expect(result).toBe("WATSON report body");
    expect(__generateContent.mock.calls[0][0].model).toBe("gemini-3.7-flash");
    expect(__generateContent.mock.calls[0][0].model).not.toContain("google/");
    expect(global.fetch).not.toHaveBeenCalled();
  });

  test("provider failures propagate visibly — no silent OpenRouter fallback", async () => {
    __generateContent.mockRejectedValue(new Error("Vertex API exploded"));

    await expect(modelExecutor.generate(plan({ purpose: "user_chat" }), "prompt"))
      .rejects.toThrow("Vertex API exploded");
    expect(global.fetch).not.toHaveBeenCalled();
  });

  test("Google errors are recorded safely in the llm call record", () => {
    const record = modelExecutor.modelCallRecord(
      plan({ observability: { investigationId: "inv", specialist: "sherlock", purpose: "synthesis", promptIdentifier: "synthesis_v1" } }),
      { provider: "google-cloud", model: "gemini-3.7-flash" },
      {
        attempt: 1,
        startedAtMs: 1000,
        completedAtMs: 1250,
        status: "complete",
        usage: { inputTokens: 10, outputTokens: 5, totalTokens: 15, costUsd: 0.002 }
      },
      "call_1"
    );

    expect(record).toEqual(expect.objectContaining({
      callId: "call_1",
      provider: "google-cloud",
      model: "gemini-3.7-flash",
      latencyMs: 250,
      totalTokens: 15,
      estimatedCostUsd: 0.002
    }));
    expect(record).not.toHaveProperty("prompt");
    expect(record).not.toHaveProperty("messages");
    expect(record).not.toHaveProperty("apiKey");
    expect(record).not.toHaveProperty("authorization");
  });

  test("deterministic strategies still refuse execution", async () => {
    await expect(modelExecutor.generate(plan({ strategy: "deny" }), "prompt"))
      .rejects.toThrow("deny");
    expect(__generateContent).not.toHaveBeenCalled();
  });
});
