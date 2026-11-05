(function () {
  "use strict";

  var landerAuth = (window.SherlockLanderAuth && window.SherlockLanderAuth.createLanderAuthState())
    ? window.SherlockLanderAuth.createLanderAuthState()
    : null;
  if (!landerAuth) {
    // Safety fallback if the model script failed to load: never discard a
    // drop silently — gate on the legacy signed-in flag like the old lander.
    landerAuth = {
      getStatus: function () { return window.__sherlockSignedIn === true ? "authenticated" : "unauthenticated"; },
      receiveFile: function (file) { return window.__sherlockSignedIn === true ? { action: "ingest", file: file } : { action: "login", file: file }; },
      resolve: function () { return { action: "wait" }; },
      requestEnterWorkspace: function () { return window.__sherlockSignedIn === true ? { action: "enter" } : { action: "login" }; }
    };
  }
  window.__sherlockLanderAuthStatus = landerAuth.getStatus();

  function dispatchIngest(files) {
    window.dispatchEvent(new CustomEvent("sherlock:ingest-file", { detail: { files: files, source: "lander" } }));
  }

  // Live picker diagnostic trace (bounded, safe fields only — no file
  // contents, no credentials). Exposed for live-path debugging:
  //   window.__sherlockPickerTrace  (last 50 entries)
  //   console prefix SHERLOCK_PICKER_TRACE
  function pickerTrace(eventName, extra) {
    var entry = { event: eventName, t: Date.now() };
    if (extra) {
      for (var key in extra) {
        if (Object.prototype.hasOwnProperty.call(extra, key)) entry[key] = extra[key];
      }
    }
    if (!window.__sherlockPickerTrace) window.__sherlockPickerTrace = [];
    window.__sherlockPickerTrace.push(entry);
    if (window.__sherlockPickerTrace.length > 50) window.__sherlockPickerTrace.shift();
    try {
      console.info("SHERLOCK_PICKER_TRACE " + JSON.stringify(entry));
    } catch (_) {}
    return entry;
  }

  function stripDuplicateIds(root) {
    root.querySelectorAll("[id]").forEach(function (element) {
      element.removeAttribute("id");
    });
  }

  function setText(selector, text) {
    var element = document.querySelector(selector);
    if (element) element.textContent = text;
  }

  function loadWorkspaceExtensions() {
    if (window.__sherlockWorkspaceExtensionsLoaded) return;
    window.__sherlockWorkspaceExtensionsLoaded = true;

    import("/src/timelineLiveSync.js")
      .then(function (module) { module.initTimelineLiveSync(); })
      .catch(function (error) { console.error("TEMPUS live sync failed to load", error); });

    import("/src/globalSherlockDock.js")
      .then(function (module) { module.initGlobalSherlockDock(); })
      .catch(function (error) { console.error("Ask SHERLOCK dock failed to load", error); });

    import("/src/agentDecisionTerminal.js")
      .then(function (module) { module.initAgentDecisionTerminal(); })
      .catch(function (error) { console.error("Agent decision terminal failed to load", error); });
  }

  function enterWorkspace() {
    var decision = landerAuth.requestEnterWorkspace();
    if (decision.action === "login") {
      requestGoogleSignIn();
      return;
    }
    if (decision.action === "wait") {
      // Auth still resolving — the enter request is deferred until resolution.
      return;
    }
    exitLanding();
    var filesLink = document.querySelector('[data-workspace="ingestion"]');
    if (filesLink) filesLink.click();
    var workspace = document.getElementById("workspace-ingestion");
    if (workspace) workspace.scrollIntoView({ block: "start" });
  }

  function exitLanding() {
    document.body.classList.remove("sherlock-landing-active");
    var landing = document.getElementById("sherlock-public-landing");
    if (landing) landing.setAttribute("aria-hidden", "true");
  }

  function requestGoogleSignIn() {
    window.dispatchEvent(new CustomEvent("sherlock:google-signin"));
  }

  function returnToLanding() {
    var landing = document.getElementById("sherlock-public-landing");
    document.body.classList.add("sherlock-landing-active");
    document.body.classList.remove("sherlock-ask-dock-open");
    if (landing) landing.setAttribute("aria-hidden", "false");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // Immediate auth resolution: the lander listens for the auth state from
  // Firebase initialization and never guesses signed-out during the check.
  // A File received while signed out is PENDING INTENT: it survives login in
  // memory and is released only after authentication succeeds AND the case
  // context has settled (sherlock:case-context-ready), so it can never be
  // routed into a stale previous case.
  var postAuthFile = null;
  var caseContextReady = false;

  function continuePendingFile(file) {
    if (!file) return;
    pickerTrace("LANDER_PENDING_FILE_RELEASED", { name: file.name });
    // Fresh case context first: the workspace clears any stale previous case
    // before the shared ingestion entry runs, so the File lands in a fresh
    // case — never the case that was active before authentication.
    window.dispatchEvent(new CustomEvent("sherlock:lander-pending-file", { detail: { file: file } }));
    enterWorkspace();
  }

  window.addEventListener("sherlock:case-context-ready", function (event) {
    caseContextReady = true;
    pickerTrace("LANDER_CASE_CONTEXT_READY", {
      caseId: (event.detail && event.detail.caseId) || null
    });
    if (postAuthFile) {
      var file = postAuthFile;
      postAuthFile = null;
      continuePendingFile(file);
    }
  });

  window.addEventListener("sherlock:auth-state", function (event) {
    var status = event.detail && event.detail.status;
    if (!status) return;
    landerAuth.setStatus(status);
    if (status === "unauthenticated") {
      // A new login round begins: the settled-case signal from the previous
      // session must not bypass the fresh case-context wait.
      caseContextReady = false;
    }
    window.__sherlockLanderAuthStatus = status;
    window.__sherlockSignedIn = status === "authenticated";
    var resolved = landerAuth.resolve();
    if (resolved.action === "ingest") {
      var hasFile = Boolean(resolved.file);
      if (hasFile) {
        pickerTrace("LANDER_FILE_PENDING", { name: resolved.file.name, authStatus: status });
        postAuthFile = resolved.file;
      }
      if (hasFile && !caseContextReady) {
        // File-triggered continuation: release only after the case context
        // settles (sherlock:case-context-ready), never into a stale case.
        return;
      }
      if (hasFile) {
        var file = postAuthFile;
        postAuthFile = null;
        continuePendingFile(file);
      } else if (resolved.enterWorkspace) {
        enterWorkspace();
      }
    } else if (resolved.action === "login" && (resolved.file || resolved.enterWorkspace)) {
      // A retained pending File (or deferred workspace entry) means intent:
      // request the existing sign-in contract. The File stays pending.
      if (resolved.file) pickerTrace("LANDER_FILE_PENDING", { name: resolved.file.name, authStatus: status });
      requestGoogleSignIn();
    }
  });

  function wireHomeLogos() {
    document.querySelectorAll(".header-brand-logo, .landing-page-logo").forEach(function (logo) {
      if (logo.dataset.sitesHomeWired === "true") return;
      logo.dataset.sitesHomeWired = "true";
      logo.setAttribute("role", "button");
      logo.setAttribute("tabindex", "0");
      logo.setAttribute("aria-label", "Return to SHERLOCK home");
      logo.addEventListener("click", returnToLanding);
      logo.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          returnToLanding();
        }
      });
    });
  }

  function buildLanding() {
    if (document.getElementById("sherlock-public-landing")) return;

    var app = document.getElementById("app");
    var sourceHero = document.querySelector("#workspace-ingestion .case-hero");
    if (!app || !sourceHero) return;

    var landing = document.createElement("section");
    landing.id = "sherlock-public-landing";
    landing.className = "sherlock-public-landing";
    landing.setAttribute("aria-label", "SHERLOCK landing page");

    var header = document.createElement("header");
    header.className = "sherlock-landing-header";

    var logoLight = document.createElement("img");
    logoLight.className = "landing-page-logo";
    logoLight.src = "/images/logo_dark.png";
    logoLight.alt = "SHERLOCK — Find Your Work";
    logoLight.setAttribute("data-theme-logo", "light");
    logoLight.style.marginLeft = "64.5px";

    var logoDark = document.createElement("img");
    logoDark.className = "landing-page-logo";
    logoDark.src = "/images/logo_light.png";
    logoDark.alt = "SHERLOCK — Find Your Work";
    logoDark.setAttribute("data-theme-logo", "dark");
    logoDark.setAttribute("hidden", "");
    logoDark.style.marginLeft = "64.5px";

    var headerActions = document.createElement("div");
    headerActions.className = "sherlock-landing-actions";

    var signInButton = document.createElement("button");
    signInButton.type = "button";
    signInButton.className = "sherlock-landing-signin";
    signInButton.innerHTML = '<i class="fa-brands fa-google" aria-hidden="true"></i><span>Sign in with Google</span>';
    signInButton.addEventListener("click", requestGoogleSignIn);

    var openButton = document.createElement("button");
    openButton.type = "button";
    openButton.className = "sherlock-open-workspace";
    openButton.innerHTML = 'Open workspace <span aria-hidden="true">→</span>';
    openButton.addEventListener("click", enterWorkspace);

    headerActions.appendChild(signInButton);
    headerActions.appendChild(openButton);

    header.appendChild(logoLight);
    header.appendChild(logoDark);
    header.appendChild(headerActions);

    var hero = sourceHero.cloneNode(true);
    stripDuplicateIds(hero);
    hero.classList.add("sherlock-landing-hero");

    var upload = hero.querySelector(".case-hero-upload");
    if (upload) {
      // Lander picker input: FILE ACQUISITION ONLY. The selected File is
      // handed to the SAME lander auth gate as drag/drop
      // (landerAuth.receiveFile) and only then to the shared ingestion entry.
      // It never flows through the workspace #file-input, so the workspace
      // change listener can never double-process a lander selection.
      var landerInput = document.createElement("input");
      landerInput.type = "file";
      landerInput.id = "lander-file-input";
      landerInput.className = "hidden";
      landerInput.__pickerInstanceId = "lander-input-" + Date.now().toString(36);
      landerInput.setAttribute("accept", ".zip,.json,.txt,.md,.csv,image/*,application/pdf");
      landing.appendChild(landerInput);
      pickerTrace("LANDER_PICKER_INPUT_BOUND", { instance: landerInput.__pickerInstanceId, type: landerInput.type });

      upload.setAttribute("for", "lander-file-input");
      upload.addEventListener("click", function (event) {
        // The picker input is display:none, so native label activation is
        // ignored by browsers — activate it programmatically, exactly like
        // the workspace drop zone does with its own input. This call is
        // synchronous inside the trusted user click.
        pickerTrace("LANDER_PICKER_CONTROL_CLICK", {
          instance: landerInput.__pickerInstanceId,
          forAttr: upload.getAttribute("for"),
          authStatus: landerAuth.getStatus()
        });
        event.preventDefault();
        pickerTrace("LANDER_PICKER_INPUT_CLICK", { instance: landerInput.__pickerInstanceId });
        landerInput.click();
      });

      landerInput.addEventListener("change", function () {
        var instance = landerInput.__pickerInstanceId || "unknown";
        pickerTrace("LANDER_PICKER_CHANGE", { instance: instance });
        var files = landerInput.files || [];
        pickerTrace("LANDER_PICKER_FILE_COUNT", { count: files.length, instance: instance });
        var file = files[0];
        landerInput.value = ""; // same-file reselection must re-fire change
        if (!file) {
          pickerTrace("LANDER_PICKER_ERROR", { error: "change fired with no file", instance: instance });
          return;
        }
        pickerTrace("LANDER_PICKER_FILE_RECEIVED", {
          name: file.name,
          size: file.size,
          type: file.type,
          instance: instance,
          authStatus: landerAuth.getStatus()
        });
        var decision = landerAuth.receiveFile(file);
        pickerTrace("LANDER_AUTH_RECEIVE_FILE", {
          action: decision.action,
          authStatus: landerAuth.getStatus(),
          instance: instance
        });
        if (decision.action === "ingest") {
          pickerTrace("LANDER_INGEST_DISPATCHED", { instance: instance });
          dispatchIngest([file]);
          enterWorkspace();
        } else if (decision.action === "login") {
          pickerTrace("LANDER_LOGIN_REQUESTED", { instance: instance });
          window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "info", title: "Sign in required", message: "Sign in to add this evidence file.", duration: 5000 } }));
          requestGoogleSignIn();
        }
        // "hold": auth is still resolving — the file stays in the lander auth
        // held-file state and is dispatched by the auth-state handler when
        // resolution completes. Identical to the drop contract.
      });

      // Real OS drop: extract the actual File from the browser's DataTransfer
      // and route it into the SAME validated ingestion entry point as the
      // manual picker (sherlock:ingest-file -> app.js handleSelectedFile).
      // No synthetic event forwarding, no second ingestion implementation.
      ["dragenter", "dragover"].forEach(function (eventName) {
        upload.addEventListener(eventName, function (event) {
          event.preventDefault();
          upload.classList.add("drag-over");
        });
      });
      ["dragleave", "drop"].forEach(function (eventName) {
        upload.addEventListener(eventName, function (event) {
          event.preventDefault();
          upload.classList.remove("drag-over");
        });
      });
      upload.addEventListener("drop", function (event) {
        event.preventDefault();
        upload.classList.remove("drag-over");
        var dataTransfer = event.dataTransfer;
        if (!dataTransfer || !dataTransfer.files || !dataTransfer.files.length) {
          pickerTrace("LANDER_PICKER_ERROR", { error: "drop delivered no file" });
          window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "error", title: "No file received", message: "The browser did not deliver a file to the drop target. Try the file picker.", duration: 5000 } }));
          return;
        }
        if (dataTransfer.files.length > 1) {
          window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "info", title: "One file at a time", message: "The lander accepts one evidence file per drop. Add additional files from the workspace.", duration: 5000 } }));
        }
        var file = dataTransfer.files[0];
        pickerTrace("LANDER_DROP_FILE_RECEIVED", {
          name: file.name,
          size: file.size,
          type: file.type,
          authStatus: landerAuth.getStatus()
        });
        var decision = landerAuth.receiveFile(file);
        pickerTrace("LANDER_AUTH_RECEIVE_FILE", { action: decision.action, authStatus: landerAuth.getStatus() });
        if (decision.action === "ingest") {
          pickerTrace("LANDER_INGEST_DISPATCHED", { source: "drop" });
          dispatchIngest([file]);
          enterWorkspace();
        } else if (decision.action === "login") {
          pickerTrace("LANDER_LOGIN_REQUESTED", { source: "drop" });
          window.dispatchEvent(new CustomEvent("sherlock:notify", { detail: { type: "info", title: "Sign in required", message: "Sign in to add this evidence file.", duration: 5000 } }));
          requestGoogleSignIn();
        }
        // "hold": auth is still resolving — the file stays in memory and is
        // dispatched by the auth-state handler when resolution completes.
      });
    }

    landing.appendChild(header);
    landing.appendChild(hero);
    app.insertBefore(landing, app.firstChild);

    wireHomeLogos();
    document.body.classList.add("sherlock-landing-active");
  }

  window.sherlockEnterWorkspace = enterWorkspace;
  window.sherlockExitLanding = exitLanding;
  window.sherlockReturnHome = returnToLanding;

  loadWorkspaceExtensions();

  // Build immediately to ensure sherlock-landing-active is set before deferred module
  // scripts (e.g., app.js) can register onAuthStateChanged, which may resolve before
  // DOMContentLoaded and prematurely remove auth-pending — exposing the workspace.
  // The script tag is placed after #app in the HTML, so required nodes are available.
  document.addEventListener("DOMContentLoaded", buildLanding, { once: true });
  buildLanding();
})();