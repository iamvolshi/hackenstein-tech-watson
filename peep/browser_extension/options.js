const BUILDER_NAMES = [
  "opencode",
  "codex",
  "claude",
  "gemini",
  "cursor",
  "aider",
  "amp",
];

const builderSelect = document.getElementById("builder");
const saveButton = document.getElementById("save");
const statusElement = document.getElementById("status");

function showStatus(message) {
  statusElement.textContent = message;
}

async function loadBuilder() {
  const data = await chrome.storage.local.get(["builder"]);
  const saved = data.builder;
  if (typeof saved === "string" && BUILDER_NAMES.includes(saved)) {
    builderSelect.value = saved;
  }
}

async function saveConfiguration() {
  const builder = builderSelect.value;
  if (!BUILDER_NAMES.includes(builder)) {
    showStatus("Builder is required");
    return;
  }
  await chrome.storage.local.set({ builder: builder });
  showStatus("Saved");
}

loadBuilder();
saveButton.addEventListener("click", saveConfiguration);
