const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");

function read(relPath) {
  return fs.readFileSync(path.join(ROOT, relPath), "utf8");
}

function countOccurrences(source, needle) {
  return source.split(needle).length - 1;
}

describe("Chronos completion navigation", () => {
  test("Return action exits the overlay and activates Evidence", () => {
    const overlaySource = read("public/src/chronosImportOverlay.js");
    const appSource = read("public/src/app.js");

    expect(overlaySource).toContain("onReturnMissionControl");
    expect(overlaySource).toContain("closeTo(() => onReturnMissionControl?.())");
    expect(overlaySource).not.toContain('root.querySelector(\'[data-action="return"]\').addEventListener("click", hide)');
    expect(appSource).toContain('onReturnMissionControl: () => {');
    expect(appSource).toContain('switchToWorkspace("evidence");');
    expect(appSource).toContain('switchToTab("evidence", "evidence-view");');
  });

  test("legacy Enter Pocket Watch callback exits the overlay and activates TIMELINE", () => {
    const overlaySource = read("public/src/chronosImportOverlay.js");
    const appSource = read("public/src/app.js");

    expect(overlaySource).toContain("onEnterPocketWatch");
    expect(overlaySource).toContain("closeTo(() => onViewResults?.() || onEnterPocketWatch?.())");
    expect(overlaySource).not.toContain("enterButton.addEventListener(\"click\", () => { hide(); onEnterPocketWatch?.(); })");
    expect(appSource).toContain('onEnterPocketWatch: () => switchToWorkspace("timeline")');
  });

  test("completion exit restores focus and leaves no legacy full-screen backdrop catcher", () => {
    const overlaySource = read("public/src/chronosImportOverlay.js");
    const cssSource = read("public/styles/chronos.css");

    expect(overlaySource).toContain("function closeTo(afterClose)");
    expect(overlaySource).toContain("activeOperationId = null");
    expect(overlaySource).toContain("visibleOperationId = null");
    expect(overlaySource).toContain('root.classList.add("hidden")');
    expect(overlaySource).toContain('target.focus({ preventScroll: true })');
    expect(overlaySource).toContain("previousFocus = null");
    expect(cssSource).toContain(".chronos-import.is-minimized .chronos-import-backdrop { display: none; }");
    expect(cssSource).toContain(".chronos-import.is-minimized { pointer-events: none;");
    expect(cssSource).toContain(".chronos-import.is-exiting { pointer-events: none;");
  });

  test("view activation updates nav by click and focuses the destination pane", () => {
    const appSource = read("public/src/app.js");

    expect(appSource).toContain("function activateWorkspaceView(targetId)");
    expect(appSource).toContain("navButton.click()");
    expect(appSource).toContain('pane.setAttribute("tabindex", "-1")');
    expect(appSource).toContain("pane.focus({ preventScroll: true })");
  });

  test("completion button listeners are registered once by the overlay initializer", () => {
    const overlaySource = read("public/src/chronosImportOverlay.js");

    expect(countOccurrences(overlaySource, '[data-action="return"]')).toBe(1);
    expect(countOccurrences(overlaySource, 'enterButton.addEventListener("click"')).toBe(1);
  });

  test("source and public mirrors stay synchronized", () => {
    expect(read("src/chronosImportOverlay.js")).toBe(read("public/src/chronosImportOverlay.js"));
    expect(read("src/app.js")).toBe(read("public/src/app.js"));
    expect(read("src/styles.css")).toBe(read("public/styles.css"));
    expect(read("src/styles/chronos.css")).toBe(read("public/styles/chronos.css"));
  });
});
