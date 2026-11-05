# Investigation completion notifications

Completion delivery is coordinated by an idempotent event on the investigation document. The coordinator runs when either the investigation root or `synthesis/latest` changes, and creates the event only when the investigation status is `complete` and the report exists.

Delivery channels:

- Reports badge and report deep-link: always available to the investigation owner.
- Browser push: opt-in; Firebase Cloud Messaging token registration occurs after browser permission is granted.
- Email: opt-in; delivery uses the Resend API.

## Deployment configuration

Before deploying the notification functions, configure the email provider secret:

```text
firebase functions:secrets:set RESEND_API_KEY
```

Set `SHERLOCK_EMAIL_FROM` in the Functions runtime environment to a sender on a verified Resend domain. The development fallback is Resend's onboarding sender and is not intended for general production delivery.

Firebase Cloud Messaging must have Web Push enabled for the project. Browsers that do not support push, or users who deny permission, continue to receive the in-app Reports badge without errors.

No notification is created for failed, cancelled, or report-less investigations. Existing completed investigations are not backfilled automatically; the coordinator handles new completion writes after deployment.
