# Configurable external notification adapters

`notification_providers.py` implements real SMTP and Meta WhatsApp Cloud API
transports. `send_notifications.py` is a separate operator-only batch worker.
Neither is called by the normal development scheduler, HTTP simulation endpoint,
compose startup, importing the module, or constructing a transport. No actual
messages were sent during implementation or verification.

The existing default `delivery_service.process_outbox()` remains a simulator and
rejects real transports. Real delivery has its own tracking table and cannot turn
a simulated delivery into evidence that an external provider accepted a message.

## Configuration and activation

No `.env` files are loaded and no credentials are generated or stored in source.
An authorized operator supplies settings through a protected process environment
or deployment secret injection. Both gates must be explicit:

- `NOTIFICATION_SEND_MODE=enabled`
- `DEMO_MODE=false` (missing is also blocked)

`APP_PUBLIC_URL` must be an HTTPS origin, without credentials, arbitrary paths,
query strings, fragments or a nonstandard port. This is the application link
included in messages; the worker never forwards arbitrary links or stored bodies.

From `backend/`, the default command performs configuration checks only:

```powershell
python send_notifications.py --channel email
python send_notifications.py --channel whatsapp
```

Even after configuration succeeds, a real batch additionally requires the
operator's explicit `--send` flag. `--limit` defaults to 25 and is bounded to
1–100. This command is intentionally absent from compose, CI and normal startup.
Do not add it to the demonstration environment. The worker requires an existing
`APP_DB_PATH` initialized by the current application; it never creates or seeds
the application database. Inspect/reconcile queued jobs before enabling a live
batch: existing outbox history is eligible if all verification and consent checks
pass. The worker skips disabled users and reserved synthetic email domains.

## SMTP

Required environment settings:

| Setting | Meaning |
| --- | --- |
| `SMTP_HOST` | Operator-controlled SMTP hostname; no URL/userinfo |
| `SMTP_USERNAME`, `SMTP_PASSWORD` | Provider credentials injected privately |
| `SMTP_FROM` | Plain sender mailbox, without display-name/header content |
| `SMTP_SECURITY` | Exactly `ssl` or `starttls` |
| `SMTP_PORT` | Optional: 465 for `ssl`, 587 for `starttls`; other ports rejected |

SSL mode uses `SMTP_SSL` from the first connection byte. STARTTLS upgrades before
authentication and fails if the server does not support it. Both use certificate
and hostname verification, TLS 1.2 or later, and fixed 10-second socket timeouts.
SMTP debugging is never enabled. These behaviors follow the standard library's
[SMTP/TLS interfaces](https://docs.python.org/3/library/smtplib.html).

The worker additionally requires trusted verification evidence in the user's
server-side profile: `email_verified: true` and `email_verified_address` exactly
equal to the current account email. The public profile API cannot set these
fields. A real identity/email verification integration must establish this
evidence; an administrator must not invent verification to make a demo pass.

Email content uses fixed Hebrew text selected by a known event, an application
link and an unsubscribe confirmation link. It excludes stored free-text bodies,
private names and full addresses. All messages include a capability scoped to the
recipient for disabling optional email/reminders; critical updates remain enabled.

Successful SMTP acceptance returns `status: Sent`, `simulation: false` and a
tracking `provider_id` containing the generated Message-ID. SMTP does not expose a
universal provider-assigned queue ID through `send_message`; this Message-ID is
our correlation identifier. Acceptance is not proof of delivery to the inbox.

## WhatsApp Business templates

Required environment settings:

| Setting | Meaning |
| --- | --- |
| `WHATSAPP_API_VERSION` | An operator-selected supported Graph version, e.g. `vNN.0`; no default |
| `WHATSAPP_PHONE_NUMBER_ID` | Numeric sender phone-number ID owned by the business |
| `WHATSAPP_ACCESS_TOKEN` | Privately injected authorized Meta token |
| `WHATSAPP_TEMPLATE_NAME` | Approved generic utility template name |
| `WHATSAPP_TEMPLATE_LANGUAGE` | Approved language code, such as `he` |
| `WHATSAPP_TEMPLATE_APPROVED=true` | Operator confirmation that the exact template/language is approved |

Approval is not inferred or fabricated: Meta still validates the template when
called. The owner must configure a template with no dynamic components whose
approved text directs the recipient to the HTTPS application. The adapter sends
only that template name/language and the verified recipient number. It never
sends an arbitrary body, name, address, media URL or dynamic private parameters.

The adapter posts JSON to the fixed origin `https://graph.facebook.com`, using
the configured version and numeric phone-number ID followed by `/messages`, with
Bearer authorization and `type: template`. Redirects and environment proxy
forwarding are disabled; TLS is verified, timeout is 10 seconds, and responses
are size bounded. This follows the official
[Meta message endpoint](https://developers.facebook.com/documentation/business-messaging/whatsapp/reference/whatsapp-business-phone-number/message-api)
and Meta's [template request example](https://www.postman.com/meta/whatsapp-business-platform/request/o65u5m5/send-message-template-text).

The recipient must have an E.164 number, trusted `phone_verified: true`, and
`phone_verified_number` exactly matching the current account phone; the owner
must also have opted into WhatsApp in stored preferences. Changing the phone
therefore invalidates old verification automatically at the worker boundary.
The development UI cannot manufacture verification evidence. Real verified SMS
or identity-provider integration and documented consent collection remain owner
configuration/acceptance tasks, consistent with the project's requirement and
[WhatsApp's business messaging policy](https://whatsappbusiness.com/policy/).

A successful response must contain a bounded `wamid` identifier. It returns
`Sent` with this `provider_id`, never `Delivered`. Genuine delivery requires
separately authenticated status webhooks; Meta documents these as separate
[message status notifications](https://www.postman.com/meta/whatsapp-business-platform/request/rgtfq23/message-status-update-notifications).

## Worker integrity and safe failures

`real_delivery_attempts` stores only outbox IDs, state, attempts, timestamps,
safe error codes and provider correlation IDs. Claims use short SQLite write
transactions; the worker releases the lock before network operations. Concurrent
workers cannot claim the same eligible job. Each send rechecks the environment
gates; blocked configuration fails before any jobs are claimed.

States are `processing`, `sent`, `blocked`, `retry`, `failed` and `uncertain`.
Known transient rejections retry with exponential delay, up to three attempts.
Authentication/configuration/consent failures are blocked. A timeout, connection
loss after possible acceptance, malformed success response or expired send claim
is `uncertain` and is not automatically replayed. An authorized operator must
reconcile such cases against provider records before considering a retry. There
is no claim of exactly-once delivery across a provider/database crash boundary.

Before sending, the worker rechecks current channel/reminder preferences.
Critical acceptance/cancellation email may override optional email opt-out;
WhatsApp always requires explicit opt-in and current verified phone evidence.
Failed WhatsApp can queue a deduplicated email fallback when email is enabled or
the update is critical, and that fallback must pass email verification too.

Provider exceptions and response bodies are never logged or returned. The CLI
prints aggregate state counts and fixed error codes only, without recipients,
tokens, credentials, stored message bodies or full addresses. HTTP error
responses are closed without reading their body. `real_delivery_report(conn)`
provides safe operational state metadata; the existing simulation admin screen
continues to label simulation results honestly.

## Verification and remaining manual work

```powershell
python -m unittest -v test_notification_providers
```

All 26 provider/worker tests use mocked SMTP/HTTPS operations and prohibit socket
connections. They cover activation gates, certificate verification, STARTTLS
ordering, private-content minimization, header/endpoint validation, phone/email
verification, opt-in, fixed templates, safe provider errors, retries, concurrent
claims, ambiguous outcomes, preference changes, fallback and deletion cleanup.

The authorized owner still needs actual provider credentials, a sender domain,
SPF/DKIM/DMARC/provider setup, verified recipient flows, an approved Meta template,
live provider acceptance tests and authenticated delivery/bounce webhooks. None
were silently enabled or represented as completed by the local tests.
