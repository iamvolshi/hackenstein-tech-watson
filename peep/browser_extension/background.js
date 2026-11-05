const NATIVE_HOST_NAME = "com.archetron.peep";

function readSelection() {
  const selection = globalThis.getSelection();
  return selection === null ? "" : selection.toString();
}

async function loadBuilder() {
  const data = await chrome.storage.local.get(["builder"]);
  return data.builder;
}

function isConfigured(builder) {
  return typeof builder === "string" && builder.length > 0;
}

function setBadge(text) {
  chrome.action.setBadgeText({ text: text });
}

function setTitle(title) {
  chrome.action.setTitle({ title: title });
}

function errorResult(message) {
  return {
    status: "error",
    completed: false,
    blocked: false,
    exit_code: null,
    report: "",
    error: message,
  };
}

function normalizePayload(payload) {
  if (payload === null || typeof payload !== "object") {
    return errorResult("Invalid response from PEEP native host");
  }
  if (typeof payload.error === "string") {
    return errorResult(payload.error);
  }
  if (
    typeof payload.completed !== "boolean" ||
    typeof payload.blocked !== "boolean" ||
    typeof payload.exit_code !== "number" ||
    typeof payload.report !== "string"
  ) {
    return errorResult("Invalid response from PEEP native host");
  }
  if (payload.completed === true) {
    return {
      status: "completed",
      completed: true,
      blocked: payload.blocked,
      exit_code: payload.exit_code,
      report: payload.report,
    };
  }
  if (payload.blocked === true) {
    return {
      status: "blocked",
      completed: false,
      blocked: true,
      exit_code: payload.exit_code,
      report: payload.report,
    };
  }
  return {
    status: "unknown",
    completed: false,
    blocked: false,
    exit_code: payload.exit_code,
    report: payload.report,
  };
}

async function storeResult(result) {
  await chrome.storage.session.set({ peepResult: result });
}

async function openResultPage() {
  await chrome.tabs.create({ url: chrome.runtime.getURL("result.html") });
}

async function readSelectedContract(tabId) {
  const results = await chrome.scripting.executeScript({
    target: { tabId: tabId },
    func: readSelection,
  });
  if (
    results === null ||
    results.length === 0 ||
    typeof results[0].result !== "string"
  ) {
    throw new Error("selection-failed");
  }
  return results[0].result;
}

function applyStatus(status) {
  switch (status) {
    case "completed":
      setBadge("DONE");
      setTitle("PEEP build complete");
      break;
    case "blocked":
      setBadge("BLOCK");
      setTitle("PEEP build blocked");
      break;
    case "unknown":
      setBadge("?");
      setTitle("PEEP build returned an unknown result");
      break;
    case "error":
      setBadge("ERR");
      setTitle("PEEP build failed");
      break;
  }
}

async function sendToNativeHost(builder, contract) {
  let response;
  try {
    response = await chrome.runtime.sendNativeMessage(NATIVE_HOST_NAME, {
      builder: builder,
      contract: contract,
    });
  } catch (error) {
    return errorResult("PEEP native host unavailable");
  }
  if (chrome.runtime.lastError) {
    return errorResult("PEEP native host unavailable");
  }
  return normalizePayload(response);
}

async function activate(tab) {
  const builder = await loadBuilder();
  if (!isConfigured(builder)) {
    setBadge("SET");
    await chrome.runtime.openOptionsPage();
    return;
  }
  let contract;
  try {
    contract = await readSelectedContract(tab.id);
  } catch (error) {
    const result = errorResult("Unable to read the selected contract");
    await storeResult(result);
    applyStatus("error");
    await openResultPage();
    return;
  }
  if (contract.length === 0) {
    setBadge("NONE");
    setTitle("Select a build contract before activating PEEP");
    return;
  }
  setBadge("RUN");
  setTitle("PEEP build running");
  const result = await sendToNativeHost(builder, contract);
  await storeResult(result);
  applyStatus(result.status);
  await openResultPage();
}

chrome.action.onClicked.addListener((tab) => {
  activate(tab);
});
