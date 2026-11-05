export const appConfig = {
    projectId: "sherlock-xprize",
    privacyAcknowledgementKey: "sherlock_privacy_acknowledged"
};


export const tierConfig = {
    // Client-side recognition for your own admin/demo login.
    // This is okay for UI tier display, but real access control must still live in Firestore/Storage rules, custom claims, or a backend function.
    adminEmails: ["archepersona@gmail.com"],
    defaultTier: "free",
    previewItemsByTier: {
        free: 10,
        premium: 99999,
        admin: 999999
    }
};
