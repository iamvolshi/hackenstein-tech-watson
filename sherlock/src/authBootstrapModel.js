const PRIVACY_ACKNOWLEDGEMENT_KEY = "sherlock_privacy_acknowledged";

let privacyDismissalWatcherInstalled = false;

function dismissWelcomeModalIfPrivacyAccepted(key, value) {
  if (key !== PRIVACY_ACKNOWLEDGEMENT_KEY || String(value) !== "true") return;
  if (typeof document === "undefined") return;
  const modal = document.getElementById("welcome-modal");
  if (!modal) return;
  modal.classList.add("hidden");
  modal.setAttribute("aria-hidden", "true");
}

function readStoredPrivacyAcknowledgement(storage) {
  try {
    return storage.getItem(PRIVACY_ACKNOWLEDGEMENT_KEY);
  } catch {
    return null;
  }
}

function welcomeModalStillVisible() {
  if (typeof document === "undefined") return false;
  const modal = document.getElementById("welcome-modal");
  return Boolean(modal && !modal.classList.contains("hidden"));
}

export function installPrivacyAcknowledgementDismissal() {
  if (privacyDismissalWatcherInstalled || typeof window === "undefined") return;
  privacyDismissalWatcherInstalled = true;

  try {
    const storage = window.localStorage;
    if (!storage) return;

    if (!storage.__sherlockPrivacyDismissalInstalled) {
      const originalSetItem = storage.setItem.bind(storage);
      storage.setItem = (key, value) => {
        const result = originalSetItem(key, value);
        dismissWelcomeModalIfPrivacyAccepted(key, value);
        return result;
      };
      Object.defineProperty(storage, "__sherlockPrivacyDismissalInstalled", {
        value: true,
        configurable: true
      });
    }

    dismissWelcomeModalIfPrivacyAccepted(PRIVACY_ACKNOWLEDGEMENT_KEY, readStoredPrivacyAcknowledgement(storage));
    const interval = window.setInterval(() => {
      dismissWelcomeModalIfPrivacyAccepted(PRIVACY_ACKNOWLEDGEMENT_KEY, readStoredPrivacyAcknowledgement(storage));
      if (!welcomeModalStillVisible()) window.clearInterval(interval);
    }, 50);
  } catch {
    // Local storage can be unavailable in hardened browser contexts.
  }
}

installPrivacyAcknowledgementDismissal();

export function welcomeModalState({ authResolved, user, privacyAccepted }) {
  if (!authResolved) return { pending: true, visible: false };
  return {
    pending: false,
    visible: !privacyAccepted
  };
}
