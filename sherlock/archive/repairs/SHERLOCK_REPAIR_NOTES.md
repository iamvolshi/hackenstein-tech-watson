# SHERLOCK Repair Notes

## Diagnosis

The pasted file was not a clean component edit. It was a full-page rewrite wrapped in prose, with Firebase/auth/storage logic, UI layout, navigation, modal behavior, tier handling, and upload rendering all fused into one HTML file.

## Where it went wrong

1. **Full-page regeneration for a small UI change**
   - The requested change appears to have been the upload progress component.
   - The answer regenerated the whole page, increasing the chance of unrelated breakage.

2. **One giant file**
   - HTML, CSS, Firebase boot, auth, upload logic, console rendering, navigation, modal behavior, and tier logic were all inside one document.
   - This makes future edits fragile because every small change risks touching unrelated code.

3. **Broken modular Firebase sign-out**
   - The pasted code used `auth.signOut()`.
   - In the modular Firebase SDK, sign-out should be imported and called as `signOut(auth)`.

4. **Admin/tier intent was real, but it was in the wrong layer**
   - The pasted code wrote `tier: "premium"` and `max_preview_items: 99999` from the browser client.
   - The intent was to recognize an admin or premium login, not to randomly grant premium access.
   - The rebuilt version preserves tier recognition in `src/tiers.js` and `src/config.js`.
   - For the user's admin/demo login, `archepersona@gmail.com` resolves to `ADMIN` with a `999999` preview cap in the client UI.
   - Real paid/admin enforcement still needs to live in Firestore/Storage rules, Firebase custom claims, or a backend function. Client tier values are display/session hints, not a secure authority boundary.

5. **Unsafe file-name rendering**
   - The uploaded file name was inserted directly into `innerHTML`.
   - File names should be written with `textContent` to avoid HTML injection problems.

6. **Fake browse behavior**
   - The UI said “browse local vaults,” but there was no `<input type="file">` wired to that text.
   - Only drag-and-drop worked.

7. **Dynamic Tailwind class construction**
   - The console logger built classes like `bg-${type}-950/40` and `text-${type}-400` dynamically.
   - Tailwind class generation is more reliable when class names are static or handled by CSS mappings.

8. **Weak data ownership boundary**
   - Storage was user-scoped, but source metadata was written to `projects/{projectId}/sources`.
   - The rebuilt version writes source records under `users/{uid}/projects/{projectId}/sources`.

9. **Unused or underused records**
   - A Firestore job was created, but the old version barely used the job reference after creation.
   - The rebuilt version updates job state to `uploaded` or `failed`.

## What the rebuilt version does

- Keeps the SHERLOCK dashboard feel.
- Splits code by responsibility.
- Adds a real file input.
- Keeps upload progress full-width and visually strong.
- Fixes sign-out.
- Preserves admin/tier login handling without letting the browser self-write authority fields.
- Uses safer DOM rendering for uploaded file names and error text.
- Scopes source records to the authenticated user.
- Adds mobile responsiveness.

## Tier/access model in this build

```text
src/config.js      Defines tier caps and the admin email allowlist for client/demo recognition
src/tiers.js       Resolves free / premium / admin for the signed-in user
src/auth.js        Reads the existing Firestore profile, resolves tier, updates the UI badge, and writes only safe heartbeat fields
```

The client recognizes:

```text
archepersona@gmail.com -> ADMIN -> 999999 preview items
premium profile tier   -> PREMIUM -> 99999 preview items
otherwise              -> FREE -> 10 preview items
```

Do not rely on this alone for security. For production, promote the same tier decision to one of these:

```text
Firebase Auth custom claims
Cloud Function that writes tier after Stripe/payment/admin verification
Firestore rules that prevent users from writing their own tier/maxPreview fields
Storage rules that enforce user-owned paths
```


## Modal failure hotfix

The modal was stuck because `src/auth.js` contained two malformed template literals in console logging lines. Since `src/app.js` imports `auth.js`, that syntax error stopped the entire module from running before the modal click handler was registered.

Fixed lines:

```js
addConsoleLog("AUTH", "VERIFIED", `Connected as ${user.displayName || user.email || "Google user"}.`, "emerald");
addConsoleLog("TIER", "RESOLVED", `${tierLabel(tierInfo.tier)} access via ${tierInfo.source}.`, tierInfo.tier === "admin" ? "cyan" : "emerald");
```

Also added a small inline fallback script in `index.html` that closes and remembers the modal independently of the Firebase/app module. This prevents one unrelated JavaScript error from trapping the user behind the welcome screen again.

## Best next step

Keep the root app as the single source of truth, then wire any backend processor to listen for either:

```text
jobs/{jobId}
```

or, if you want stricter user scoping:

```text
users/{uid}/jobs/{jobId}
```

For the current build, the global `jobs` collection is preserved because backend workers often listen to top-level queues, but each job carries `ownerId` and `projectId`.
