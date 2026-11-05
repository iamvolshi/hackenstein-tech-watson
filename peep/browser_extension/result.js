const STATE_LABELS = {
  completed: "Complete",
  blocked: "Blocked",
  unknown: "Unknown",
  error: "Error",
};

const stateElement = document.getElementById("state");
const exitCodeElement = document.getElementById("exit-code");
const errorElement = document.getElementById("error");
const reportElement = document.getElementById("report");

async function render() {
  const data = await chrome.storage.session.get(["peepResult"]);
  const result = data.peepResult;
  if (!result || typeof result !== "object") {
    stateElement.textContent = "Error";
    errorElement.textContent = "No PEEP result is available";
    return;
  }
  const status = result.status;
  stateElement.textContent = STATE_LABELS[status] || "Error";
  if (status === "error") {
    exitCodeElement.textContent = "";
    reportElement.textContent = "";
    errorElement.textContent = result.error || "";
    return;
  }
  exitCodeElement.textContent = "Exit code: " + result.exit_code;
  errorElement.textContent = "";
  reportElement.textContent = result.report || "";
}

render();
