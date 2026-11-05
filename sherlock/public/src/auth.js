import { doc, getDoc, serverTimestamp, setDoc } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-firestore.js";
import { onAuthStateChanged, signInWithPopup, signOut } from "https://www.gstatic.com/firebasejs/10.8.0/firebase-auth.js";
import { auth, db, googleProvider } from "./firebaseClient.js";
import { resolveTier, tierLabel } from "./tiers.js";

let authInFlight = false;

function firstName(displayName, fallback = "User") {
    if (!displayName) return fallback;
    return displayName.split(" ").filter(Boolean)[0] || fallback;
}

function syncHeaderThemeSelector() {
    const stored = (function() { try { return localStorage.getItem("sherlock-theme"); } catch (_) { return null; } })() || "system";
    const headerSel = document.getElementById("header-theme-selector");
    if (headerSel) {
        headerSel.querySelectorAll("[data-theme]").forEach(function(el) {
            el.classList.toggle("active", el.getAttribute("data-theme") === stored);
        });
    }
    const profileSel = document.getElementById("profile-theme-options");
    if (profileSel) {
        profileSel.querySelectorAll("[data-theme]").forEach(function(el) {
            el.classList.toggle("active", el.getAttribute("data-theme") === stored);
        });
    }
}

function applyTheme(theme) {
    var effective = theme;
    if (theme === "system") {
        effective = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }
    document.documentElement.setAttribute("data-theme", effective);
    try { localStorage.setItem("sherlock-theme", theme); } catch (_) {}
    document.documentElement.classList.add("transitioning");
    setTimeout(function() { document.documentElement.classList.remove("transitioning"); }, 400);
    syncHeaderThemeSelector();
}

function closeProfileDropdown() {
    const dropdown = document.getElementById("profile-dropdown");
    const btn = document.getElementById("profile-btn");
    if (dropdown) dropdown.classList.add("hidden");
    if (btn) btn.setAttribute("aria-expanded", "false");
}

function toggleProfileDropdown() {
    const dropdown = document.getElementById("profile-dropdown");
    const btn = document.getElementById("profile-btn");
    if (!dropdown) return;
    const opening = dropdown.classList.contains("hidden");
    dropdown.classList.toggle("hidden", !opening);
    if (btn) btn.setAttribute("aria-expanded", String(opening));
}

function updateProfileDropdown(user, tierInfo) {
    const nameEl = document.getElementById("profile-display-name");
    const emailEl = document.getElementById("profile-email");
    const tierLabelEl = document.getElementById("profile-tier-label");
    const adminSection = document.getElementById("profile-admin-section");
    const adminDivider = document.getElementById("profile-admin-divider");
    const loginBtn = document.getElementById("profile-login-btn");
    const signoutBtn = document.getElementById("profile-signout-btn");
    const profileBtn = document.getElementById("profile-btn");
    const avatarEl = document.getElementById("profile-avatar");
    const avatarFallback = document.getElementById("profile-avatar-fallback");
    const presenceDot = document.getElementById("profile-presence-dot");

    const profileDeleteDataBtn = document.getElementById("profile-delete-data-btn");

    if (!user) {
        if (nameEl) nameEl.textContent = "Signed out";
        if (emailEl) emailEl.textContent = "";
        if (tierLabelEl) tierLabelEl.textContent = "";
        if (adminSection) adminSection.classList.add("hidden");
        if (adminDivider) adminDivider.classList.add("hidden");
        if (loginBtn) loginBtn.classList.remove("hidden");
        if (signoutBtn) signoutBtn.classList.add("hidden");
        if (profileDeleteDataBtn) profileDeleteDataBtn.classList.add("hidden");
        if (profileBtn) {
            profileBtn.innerHTML = '<i class="fa-regular fa-circle-user"></i>';
            profileBtn.classList.remove("profile-btn--authenticated");
        }
        if (avatarEl) {
            avatarEl.hidden = true;
            avatarEl.src = "";
        }
        if (avatarFallback) avatarFallback.classList.remove("hidden");
        if (presenceDot) presenceDot.classList.add("hidden");
        return;
    }

    if (profileDeleteDataBtn) profileDeleteDataBtn.classList.remove("hidden");

    if (nameEl) nameEl.textContent = user.displayName || user.email || "User";
    if (emailEl) emailEl.textContent = user.email || "";
    if (loginBtn) loginBtn.classList.add("hidden");
    if (signoutBtn) signoutBtn.classList.remove("hidden");

    if (profileBtn) {
        if (user.photoURL) {
            profileBtn.replaceChildren();
            const img = document.createElement("img");
            try {
                const parsed = new URL(user.photoURL);
                if (!["http:", "https:"].includes(parsed.protocol)) throw new Error("Invalid protocol");
                img.src = user.photoURL;
            } catch (_) {
                img.src = "";
            }
            img.alt = "";
            img.className = "profile-btn-avatar";
            profileBtn.append(img);
        } else {
            profileBtn.innerHTML = '<i class="fa-solid fa-circle-check" style="color:var(--color-verified)"></i>';
        }
        profileBtn.classList.add("profile-btn--authenticated");
        profileBtn.title = firstName(user.displayName);
    }

    if (avatarEl) {
        if (user.photoURL) {
            avatarEl.src = user.photoURL;
            avatarEl.hidden = false;
            if (avatarFallback) avatarFallback.classList.add("hidden");
        } else {
            avatarEl.hidden = true;
            avatarEl.src = "";
            if (avatarFallback) avatarFallback.classList.remove("hidden");
        }
    }

    if (presenceDot) {
        presenceDot.classList.remove("hidden");
    }

    // Sync header theme selector active state
    syncHeaderThemeSelector();

    if (tierInfo && tierLabelEl && adminSection && adminDivider) {
        const label = `${tierLabel(tierInfo.tier)} · ${tierInfo.maxPreviewItems.toLocaleString()} items`;
        tierLabelEl.textContent = label;
        if (tierInfo.tier === "admin" || tierInfo.tier === "premium") {
            adminSection.classList.remove("hidden");
            adminDivider.classList.remove("hidden");
        } else {
            adminSection.classList.add("hidden");
            adminDivider.classList.add("hidden");
        }
    }
}

async function readExistingProfile(user) {
    const ref = doc(db, "users", user.uid);
    const snap = await getDoc(ref);
    return snap.exists() ? snap.data() : null;
}

function dispatchLanderAuthState(status) {
    window.dispatchEvent(new CustomEvent("sherlock:auth-state", { detail: { status } }));
}

function dispatchLanderCaseContextReady(user) {
    window.dispatchEvent(new CustomEvent("sherlock:case-context-ready", {
        detail: { userId: user?.uid || null }
    }));
}

export function initAuth({ state, loginBtn, tierBadge, premiumGate, addConsoleLog, onSessionChanged }) {
    // The lander must know auth is resolving, never assume signed-out.
    dispatchLanderAuthState("resolving");

    // Profile dropdown wiring
    const profileBtn = document.getElementById("profile-btn");
    const profileDropdown = document.getElementById("profile-dropdown");
    const profileLoginBtn = document.getElementById("profile-login-btn");
    const profileSignoutBtn = document.getElementById("profile-signout-btn");

    if (profileBtn && profileDropdown) {
        profileBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            toggleProfileDropdown();
        });
        document.addEventListener("click", (e) => {
            if (!profileDropdown?.contains(e.target) && e.target !== profileBtn) {
                closeProfileDropdown();
            }
        });
    }

    // Theme wiring in header and dropdown
    function onThemeClick(e) {
        var opt = e.target.closest("[data-theme]");
        if (!opt) return;
        var theme = opt.getAttribute("data-theme");
        if (!theme) return;
        applyTheme(theme);
    }

    const headerThemeSelector = document.getElementById("header-theme-selector");
    if (headerThemeSelector) {
        headerThemeSelector.addEventListener("click", onThemeClick);
    }

    const themeOptions = document.getElementById("profile-theme-options");
    if (themeOptions) {
        themeOptions.addEventListener("click", onThemeClick);
    }

    syncHeaderThemeSelector();

    if (profileLoginBtn) {
        profileLoginBtn.addEventListener("click", async (e) => {
            e.preventDefault();
            if (authInFlight) return;
            try {
                authInFlight = true;
                addConsoleLog("AUTH", "PENDING", "Opening authentication...", "cyan");
                await signInWithPopup(auth, googleProvider);
            } catch (error) {
                addConsoleLog("AUTH", "REJECTED", error.message, "rose");
            } finally {
                authInFlight = false;
                closeProfileDropdown();
            }
        });
    }

    if (profileSignoutBtn) {
        profileSignoutBtn.addEventListener("click", async (e) => {
            e.preventDefault();
            if (authInFlight) return;
            try {
                authInFlight = true;
                addConsoleLog("AUTH", "PENDING", "Disconnecting session...", "slate");
                await signOut(auth);
            } catch (error) {
                addConsoleLog("AUTH", "REJECTED", error.message, "rose");
            } finally {
                authInFlight = false;
                closeProfileDropdown();
            }
        });
    }

    const profileDeleteDataBtn = document.getElementById("profile-delete-data-btn");
    if (profileDeleteDataBtn) {
        profileDeleteDataBtn.addEventListener("click", (e) => {
            e.preventDefault();
            closeProfileDropdown();
            if (typeof window.confirmDeleteAllData === "function") {
                window.confirmDeleteAllData();
            }
        });
    }

    // Keep existing loginBtn for backward compatibility (e.g., welcome modal)
    if (loginBtn) {
        loginBtn.addEventListener("click", async (event) => {
            event.preventDefault();
            if (authInFlight) return;
            try {
                authInFlight = true;
                if (auth.currentUser) {
                    addConsoleLog("AUTH", "PENDING", "Disconnecting session...", "slate");
                    await signOut(auth);
                    return;
                }
                addConsoleLog("AUTH", "PENDING", "Opening authentication...", "cyan");
                await signInWithPopup(auth, googleProvider);
            } catch (error) {
                addConsoleLog("AUTH", "REJECTED", error.message, "rose");
            } finally {
                authInFlight = false;
            }
        });
    }

    onAuthStateChanged(auth, async (user) => {
        if (!user) {
            state.currentUserId = null;
            state.currentUserEmail = null;
            state.userTier = "free";
            state.maxPreviewItems = 10;
            updateProfileDropdown(null, null);
            clearTierBadge(tierBadge);
            updatePremiumGate({ premiumGate, tier: "free", maxPreviewItems: 10 });
            addConsoleLog("AUTH", "DISCONNECTED", "No active Google session.", "slate");
            dispatchLanderAuthState("unauthenticated");
            onSessionChanged?.(null);
            return;
        }

        state.currentUserId = user.uid;
        state.currentUserEmail = user.email || null;
        dispatchLanderAuthState("authenticated");

        try {
            const profileData = await readExistingProfile(user);
            const tierInfo = resolveTier({ user, profileData });

            state.userTier = tierInfo.tier;
            state.maxPreviewItems = tierInfo.maxPreviewItems;

            updateProfileDropdown(user, tierInfo);
            setTierBadge(tierBadge, tierInfo.tier, tierInfo.maxPreviewItems);
            updatePremiumGate({ premiumGate, tier: tierInfo.tier, maxPreviewItems: tierInfo.maxPreviewItems });
            onSessionChanged?.(user, tierInfo);
            dispatchLanderCaseContextReady(user);

            addConsoleLog("AUTH", "VERIFIED", `Connected as ${user.displayName || user.email || "Google user"}.`, "emerald");
            addConsoleLog("TIER", "RESOLVED", `${tierLabel(tierInfo.tier)} access via ${tierInfo.source}.`, tierInfo.tier === "admin" ? "cyan" : "emerald");

            await setDoc(doc(db, "users", user.uid), {
                uid: user.uid,
                displayName: user.displayName || null,
                email: user.email || null,
                lastSeenAt: serverTimestamp()
            }, { merge: true });

            addConsoleLog("PROFILE", "SYNCED", "User profile heartbeat saved.", "emerald");
        } catch (error) {
            addConsoleLog("PROFILE", "FAULT", `${error.message}. Using fallback tier.`, "rose");

            state.userTier = "free";
            state.maxPreviewItems = 10;

            const fallbackTier = { tier: "free", maxPreviewItems: 10, source: "fallback" };
            updateProfileDropdown(user, fallbackTier);
            setTierBadge(tierBadge, "free", 10);
            updatePremiumGate({ premiumGate, tier: "free", maxPreviewItems: 10 });
            addConsoleLog("PROFILE", "FALLBACK", "Profile unavailable. Continuing with free tier.", "amber");
            onSessionChanged?.(user, fallbackTier);
            dispatchLanderCaseContextReady(user);
        }
    });
}

function setTierBadge(tierBadge, tier, maxPreviewItems) {
    if (!tierBadge) return;
    tierBadge.textContent = `${tierLabel(tier)} | ${maxPreviewItems.toLocaleString()} preview items`;
    tierBadge.classList.remove("hidden", "tier-free", "tier-premium", "tier-admin");
    tierBadge.classList.add(`tier-${tier}`);
}

function clearTierBadge(tierBadge) {
    if (!tierBadge) return;
    tierBadge.textContent = "SIGNED OUT";
    tierBadge.classList.remove("tier-free", "tier-premium", "tier-admin");
    tierBadge.classList.add("hidden");
}

function updatePremiumGate({ premiumGate, tier, maxPreviewItems }) {
    if (!premiumGate) return;

    const icon = premiumGate.querySelector("i");
    const title = premiumGate.querySelector("h4");
    const body = premiumGate.querySelector("p");

    if (tier === "admin") {
        if (icon) icon.className = "fa-solid fa-lock-open text-sm";
        if (title) title.textContent = "Admin Chronology Access Active";
        if (body) body.textContent = `Your admin login is recognized for this client session. Preview cap: ${maxPreviewItems.toLocaleString()} records. Backend processing still needs to enforce the same authority boundary.`;
        premiumGate.classList.add("admin-unlocked");
        return;
    }

    if (tier === "premium") {
        if (icon) icon.className = "fa-solid fa-unlock text-sm";
        if (title) title.textContent = "Premium Chronology Access Active";
        if (body) body.textContent = `Your premium tier is recognized for this client session. Preview cap: ${maxPreviewItems.toLocaleString()} records.`;
        premiumGate.classList.add("admin-unlocked");
        return;
    }

    if (icon) icon.className = "fa-solid fa-lock text-sm";
    if (title) title.textContent = "Additional Records Await Processing";
    if (body) body.textContent = "The extraction pipeline can reveal chronological log indexes, export JSON tracking nodes, and activate deep case discovery filters once backend processing is connected.";
    premiumGate.classList.remove("admin-unlocked");
}