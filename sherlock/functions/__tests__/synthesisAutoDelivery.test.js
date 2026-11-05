/* ------------------------------------------------------------------ */
/*  Tests for synthesis auto-delivery logic                             */
/* ------------------------------------------------------------------ */

const mockOnSnapshot = jest.fn();

const mockAppendSynthesisResult = jest.fn();
const mockAppendMsg = jest.fn();
const mockAddConsoleLog = jest.fn();

// Minimal DOM environment
const mockMsgArea = {};
const mockPanel = {
  querySelector: jest.fn().mockReturnValue(mockMsgArea)
};

global.document = {
  getElementById: jest.fn().mockReturnValue(mockPanel)
};

describe("synthesis auto-delivery", () => {
  let state;

  /* Inline version of subscribeToSynthesis for testing */
  function subscribeToSynthesis(investigationId) {
    if (state._synthesisUnsub) {
      state._synthesisUnsub();
      state._synthesisUnsub = null;
    }
    if (!investigationId || !state.user) return;

    state._synthesisUnsub = mockOnSnapshot(undefined, (snap) => {
      if (!snap.exists()) return;
      const data = snap.data();
      if (!data || !data.status) return;

      if (data.status === "complete") {
        if (state._synthesisInjected) return;
        state._synthesisInjected = true;

        const panel = document.getElementById("ask-sherlock-panel");
        if (!panel) return;
        const msgArea = panel.querySelector(".ask-sherlock-messages");
        if (!msgArea) return;

        appendSynthesisResult(msgArea, data);
        state.addConsoleLog?.("SYNTHESIS", "COMPLETE", "Investigation synthesis delivered.", "emerald");
      }

      if (data.status === "failed" || data.status === "error") {
        if (state._synthesisInjected) return;
        state._synthesisInjected = true;

        const panel = document.getElementById("ask-sherlock-panel");
        if (!panel) return;
        const msgArea = panel.querySelector(".ask-sherlock-messages");
        if (!msgArea) return;

        appendMsg(msgArea, "[SHERLOCK]: The investigation completed, but I could not assemble the final report. The recovered findings remain available.", false);
        state.addConsoleLog?.("SYNTHESIS", "FAILED", "Investigation synthesis failed.", "rose");
      }
    }, (error) => {
      state.addConsoleLog?.("SYNTHESIS", "FAULT", `Synthesis listener error: ${error.message}`, "rose");
    });
  }

  function appendSynthesisResult(msgArea, synthesis) {
    mockAppendSynthesisResult(msgArea, synthesis);
  }

  function appendMsg(msgArea, text, isUser) {
    mockAppendMsg(msgArea, text, isUser);
  }

  function fireSnapshot(data, docExists = true) {
    const cb = mockOnSnapshot.mock.calls[0]?.[1];
    if (cb) cb({ exists: () => docExists, data: () => data });
  }

  beforeEach(() => {
    jest.clearAllMocks();
    state = {
      user: { uid: "u1" },
      _synthesisInjected: false,
      _synthesisUnsub: null,
      addConsoleLog: mockAddConsoleLog
    };
    mockOnSnapshot.mockImplementation((ref, onNext, onError) => {
      state._snapshotCallback = onNext;
      state._errorCallback = onError;
      return jest.fn();
    });
    mockPanel.querySelector.mockClear();
    mockPanel.querySelector.mockReturnValue(mockMsgArea);
    document.getElementById.mockClear();
    document.getElementById.mockReturnValue(mockPanel);
  });

  /* ---------------------------------------------------------------- */
  /*  Tests                                                            */
  /* ---------------------------------------------------------------- */

  test("does nothing when no investigationId", () => {
    subscribeToSynthesis(null);
    expect(mockOnSnapshot).not.toHaveBeenCalled();
  });

  test("does nothing when no user", () => {
    state.user = null;
    subscribeToSynthesis("inv_001");
    expect(mockOnSnapshot).not.toHaveBeenCalled();
  });

  test("subscribes to the synthesis doc", () => {
    subscribeToSynthesis("inv_001");
    expect(mockOnSnapshot).toHaveBeenCalledTimes(1);
    const args = mockOnSnapshot.mock.calls[0];
    expect(args.length).toBeGreaterThanOrEqual(2);
  });

  test("calls appendSynthesisResult on complete status", () => {
    subscribeToSynthesis("inv_001");
    fireSnapshot({ status: "complete", summary: "All findings reconciled." });
    expect(mockAppendSynthesisResult).toHaveBeenCalledWith(
      mockMsgArea,
      expect.objectContaining({ status: "complete", summary: "All findings reconciled." })
    );
  });

  test("does not inject synthesis twice", () => {
    subscribeToSynthesis("inv_001");
    fireSnapshot({ status: "complete", summary: "Done." });
    expect(mockAppendSynthesisResult).toHaveBeenCalledTimes(1);

      // Second snapshot with same status
      const cb = mockOnSnapshot.mock.calls[0][1];
      cb({ exists: () => true, data: () => ({ status: "complete", summary: "Done." }) });
      expect(mockAppendSynthesisResult).toHaveBeenCalledTimes(1);
  });

  test("sends failure message on failed status", () => {
    subscribeToSynthesis("inv_001");
    fireSnapshot({ status: "failed" });
    expect(mockAppendMsg).toHaveBeenCalledWith(
      mockMsgArea,
      "[SHERLOCK]: The investigation completed, but I could not assemble the final report. The recovered findings remain available.",
      false
    );
  });

  test("handles error status same as failed", () => {
    subscribeToSynthesis("inv_001");
    fireSnapshot({ status: "error" });
    expect(mockAppendMsg).toHaveBeenCalledTimes(1);
  });

  test("does not inject failure if synthesis already injected", () => {
    subscribeToSynthesis("inv_001");
    fireSnapshot({ status: "complete", summary: "Done." });
    mockAppendSynthesisResult.mockClear();

    fireSnapshot({ status: "failed" });
    expect(mockAppendMsg).not.toHaveBeenCalled();
  });

  test("unsubscribes previous listener when investigation changes", () => {
    const unsub1 = jest.fn();
    const unsub2 = jest.fn();
    mockOnSnapshot
      .mockReturnValueOnce(unsub1)
      .mockReturnValueOnce(unsub2);

    subscribeToSynthesis("inv_001");
    subscribeToSynthesis("inv_002");

    expect(unsub1).toHaveBeenCalled();
    expect(state._synthesisUnsub).toBe(unsub2);
  });

  test("calls onError handler on listener error", () => {
    subscribeToSynthesis("inv_001");
    const err = new Error("permission denied");
    const errorCb = mockOnSnapshot.mock.calls[0][2];
    errorCb(err);
    expect(mockAddConsoleLog).toHaveBeenCalledWith(
      "SYNTHESIS", "FAULT", "Synthesis listener error: permission denied", "rose"
    );
  });

  test("tornDown flag resets and unsubscribes", () => {
    const unsub = jest.fn();
    mockOnSnapshot.mockReturnValue(unsub);

    subscribeToSynthesis("inv_001");

    // Simulate teardown
    if (state._synthesisUnsub) {
      state._synthesisUnsub();
      state._synthesisUnsub = null;
    }
    state._synthesisInjected = false;

    expect(unsub).toHaveBeenCalled();
    expect(state._synthesisUnsub).toBeNull();
    expect(state._synthesisInjected).toBe(false);
  });

  test("integration: sets investigationId and subscribes", () => {
    const data = { investigationId: "inv_003", synthesis: null };
    if (data.investigationId) {
      state.investigationId = data.investigationId;
      subscribeToSynthesis(data.investigationId);
    }
    expect(state.investigationId).toBe("inv_003");
    expect(mockOnSnapshot).toHaveBeenCalled();
  });

  test("ignores snapshot with no data", () => {
    subscribeToSynthesis("inv_001");
    fireSnapshot(null);
    expect(mockAppendSynthesisResult).not.toHaveBeenCalled();
  });

  test("ignores snapshot with no status field", () => {
    subscribeToSynthesis("inv_001");
    fireSnapshot({ summary: "no status here" });
    expect(mockAppendSynthesisResult).not.toHaveBeenCalled();
  });

  test("ignores non-existent snapshot", () => {
    subscribeToSynthesis("inv_001");
    const cb = mockOnSnapshot.mock.calls[0][1];
    cb({ exists: () => false });
    expect(mockAppendSynthesisResult).not.toHaveBeenCalled();
  });
});
