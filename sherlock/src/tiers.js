import { tierConfig } from "./config.js";

const VALID_TIERS = new Set(["free", "premium", "admin"]);

function normalizeEmail(email) {
    return String(email || "").trim().toLowerCase();
}

function normalizeTier(tier) {
    const value = String(tier || "").trim().toLowerCase();
    return VALID_TIERS.has(value) ? value : null;
}

export function resolveTier({ user, profileData = null }) {
    const email = normalizeEmail(user?.email);
    const adminEmails = new Set((tierConfig.adminEmails || []).map(normalizeEmail));

    if (email && adminEmails.has(email)) {
        return {
            tier: "admin",
            maxPreviewItems: tierConfig.previewItemsByTier.admin,
            source: "admin-email"
        };
    }

    const storedTier = normalizeTier(profileData?.tier);
    if (storedTier) {
        return {
            tier: storedTier,
            maxPreviewItems: tierConfig.previewItemsByTier[storedTier] || tierConfig.previewItemsByTier.free,
            source: "profile"
        };
    }

    return {
        tier: tierConfig.defaultTier,
        maxPreviewItems: tierConfig.previewItemsByTier[tierConfig.defaultTier] || tierConfig.previewItemsByTier.free,
        source: "default"
    };
}

export function tierLabel(tier) {
    if (tier === "admin") return "ADMIN";
    if (tier === "premium") return "PREMIUM";
    return "FREE";
}
