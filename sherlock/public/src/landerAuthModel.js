/* ============================================
   SHERLOCK lander auth state — pure model.
   Auth resolution is NOT a guess: the lander
   distinguishes resolving / authenticated /
   unauthenticated, and never treats an
   unresolved check as signed-out.

   FILE INTENT IS PRESERVED THROUGH LOGIN:
   A File received while auth is resolving OR
   unauthenticated becomes pending intent. It
   lives in memory only, is never uploaded
   before authentication, and is released
   (exactly once) only after authentication
   succeeds. Firebase resolving to
   unauthenticated NEVER discards the File.
     authenticated   -> ingest immediately
     resolving       -> hold (pending)
     unauthenticated -> retain + login flow
   ============================================ */
(function (global) {
  "use strict";

  var AUTH_RESOLVING = "resolving";
  var AUTH_AUTHENTICATED = "authenticated";
  var AUTH_UNAUTHENTICATED = "unauthenticated";

  function createLanderAuthState() {
    var status = AUTH_RESOLVING;
    var pendingFile = null;
    var pendingEnterWorkspace = false;

    return {
      getStatus: function () { return status; },
      getPendingFile: function () { return pendingFile; },
      hasPendingFile: function () { return pendingFile !== null && pendingFile !== undefined; },
      setStatus: function (next) {
        if (next !== AUTH_AUTHENTICATED && next !== AUTH_UNAUTHENTICATED) {
          status = AUTH_RESOLVING;
        } else {
          status = next;
        }
        return status;
      },
      /**
       * A file arrives from the lander drop target or manual picker.
       * Returns { action: "ingest"|"hold"|"login", file }.
       * - authenticated: ingest immediately (no pending intent).
       * - resolving: the file is held as pending intent.
       * - unauthenticated: the file is RETAINED as pending intent and the
       *   login contract is requested — it must survive authentication.
       */
      receiveFile: function (file) {
        if (status === AUTH_AUTHENTICATED) return { action: "ingest", file: file };
        pendingFile = file;
        if (status === AUTH_UNAUTHENTICATED) return { action: "login", file: file };
        return { action: "hold", file: file };
      },
      /**
       * Called when the auth-state event resolves the status.
       * Returns { action: "ingest"|"login"|"wait", file?, enterWorkspace? }.
       * The pending File is CONSUMED (atomically) only on an authenticated
       * ingest; on unauthenticated it stays pending so the login transition
       * preserves intent. Repeated authenticated callbacks therefore release
       * the File at most once.
       */
      resolve: function () {
        var enter = pendingEnterWorkspace;
        pendingEnterWorkspace = false;
        if (status === AUTH_AUTHENTICATED) {
          var file = pendingFile;
          pendingFile = null;
          return { action: "ingest", file: file, enterWorkspace: enter };
        }
        if (status === AUTH_UNAUTHENTICATED) {
          return { action: "login", file: pendingFile, enterWorkspace: enter };
        }
        return { action: "wait" };
      },
      /**
       * ATOMIC release of pending file intent. Returns the File and clears
       * the slot — used by the continuation coordinator so one File intent
       * produces at most one ingestion dispatch.
       */
      consumePendingFile: function () {
        var file = pendingFile;
        pendingFile = null;
        return file;
      },
      clearPendingFile: function () {
        pendingFile = null;
      },
      /**
       * The user asked to enter the workspace while auth is unresolved or
       * signed out. Preserve that intent through login; the auth-state
       * resolver will open the workspace after authentication succeeds.
       */
      requestEnterWorkspace: function () {
        if (status === AUTH_AUTHENTICATED) return { action: "enter" };
        pendingEnterWorkspace = true;
        if (status === AUTH_UNAUTHENTICATED) return { action: "login" };
        return { action: "wait" };
      }
    };
  }

  var api = {
    AUTH_RESOLVING: AUTH_RESOLVING,
    AUTH_AUTHENTICATED: AUTH_AUTHENTICATED,
    AUTH_UNAUTHENTICATED: AUTH_UNAUTHENTICATED,
    createLanderAuthState: createLanderAuthState
  };

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  } else {
    global.SherlockLanderAuth = api;
  }
})(typeof window !== "undefined" ? window : globalThis);
