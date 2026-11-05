importScripts("https://www.gstatic.com/firebasejs/10.8.0/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/10.8.0/firebase-messaging-compat.js");

firebase.initializeApp({
  apiKey: "REDACTED-IN-SCRIBE-USE-YOUR-OWN-PROJECT",
  authDomain: "sherlock-xprize.firebaseapp.com",
  projectId: "sherlock-xprize",
  messagingSenderId: "621733676533",
  appId: "1:621733676533:web:ba4f26ca934952c85fccbc"
});

firebase.messaging();

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const target = event.notification?.data?.FCM_MSG?.notification?.click_action
    || event.notification?.data?.FCM_MSG?.data?.url
    || "/app?view=reports";
  event.waitUntil(clients.openWindow(target));
});
