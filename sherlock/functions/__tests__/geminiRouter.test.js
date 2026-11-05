const {
  GOOGLE_CLOUD_PROJECT,
  GOOGLE_CLOUD_LOCATION,
  SHERLOCK_GEMINI_MODEL,
  WATSON_GEMINI_MODEL,
  geminiAvailable,
  modelFor,
  generateGemini
} = require("../geminiRouter");

jest.mock("@google/genai", () => {
  const generateContent = jest.fn();
  return {
    GoogleGenAI: jest.fn().mockImplementation(() => ({ models: { generateContent } })),
    __generateContent: generateContent
  };
});

const { GoogleGenAI, __generateContent } = require("@google/genai");

describe("geminiRouter (native Google Cloud)", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });
  afterEach(() => {
    delete process.env.SHERLOCK_GEMINI_MODEL;
    delete process.env.WATSON_GEMINI_MODEL;
    delete process.env.GOOGLE_CLOUD_LOCATION;
  });

  test("model constants default to native gemini-3.7-flash (not OpenRouter ids)", () => {
    expect(SHERLOCK_GEMINI_MODEL).toBe("gemini-3.7-flash");
    expect(WATSON_GEMINI_MODEL).toBe("gemini-3.7-flash");
    expect(SHERLOCK_GEMINI_MODEL).not.toContain("google/");
  });

  test("modelFor maps base chat and WATSON paths to gemini-3.7-flash", () => {
    expect(modelFor({ purpose: "user_chat", agent: "sherlock" })).toBe("gemini-3.7-flash");
    expect(modelFor({ purpose: "watson_report" })).toBe("gemini-3.7-flash");
    expect(modelFor({ purpose: "report_generation", agent: "watson" })).toBe("gemini-3.7-flash");
    expect(modelFor({ agent: "watson" })).toBe("gemini-3.7-flash");
  });

  test("provider is always available via runtime identity — no API key required", () => {
    delete process.env.GEMINI_API_KEY;
    expect(geminiAvailable()).toBe(true);
  });

  test("generateGemini runs native Vertex AI with project/location and gemini-3.7-flash", async () => {
    __generateContent.mockResolvedValue({
      text: "checksum failure at 09:15",
      usageMetadata: { promptTokenCount: 10, candidatesTokenCount: 5, totalTokenCount: 15 }
    });

    const result = await generateGemini(
      { purpose: "user_chat", agent: "sherlock", temperature: 0.2, maxOutputTokens: 256 },
      "What failed?",
      { systemInstruction: "Answer only from evidence." }
    );

    expect(GoogleGenAI).toHaveBeenCalledWith(expect.objectContaining({
      vertexai: true,
      project: GOOGLE_CLOUD_PROJECT,
      location: GOOGLE_CLOUD_LOCATION
    }));
    expect(__generateContent).toHaveBeenCalledTimes(1);
    const call = __generateContent.mock.calls[0][0];
    expect(call.model).toBe("gemini-3.7-flash");
    expect(call.contents).toBe("What failed?");
    expect(call.config.temperature).toBe(0.2);
    expect(call.config.maxOutputTokens).toBe(256);
    expect(call.config.systemInstruction).toBe("Answer only from evidence.");
    expect(result.text).toBe("checksum failure at 09:15");
    expect(result.provider).toBe("google-cloud");
    expect(result.model).toBe("gemini-3.7-flash");
    expect(result.usage.inputTokens).toBe(10);
  });

  test("generateGemini maps WATSON plans to gemini-3.7-flash", async () => {
    __generateContent.mockResolvedValue({ text: "deep report" });
    const result = await generateGemini({ purpose: "watson_report" }, "report");
    expect(__generateContent.mock.calls[0][0].model).toBe("gemini-3.7-flash");
    expect(result.model).toBe("gemini-3.7-flash");
    expect(result.provider).toBe("google-cloud");
  });

  test("native invocation errors propagate (no fallback)", async () => {
    __generateContent.mockRejectedValue(new Error("Vertex AI unavailable"));
    await expect(generateGemini({ purpose: "user_chat" }, "hi")).rejects.toThrow("Vertex AI unavailable");
  });
});
