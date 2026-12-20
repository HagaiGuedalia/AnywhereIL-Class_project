# Optional Google sign-in for the full development application

The bridge is implemented in `google_auth.py` and included by `full_main.py`.
It is **disabled by default** and never loads dotenv files. Existing Google/Supabase
code for the older guest-only application remains separate.

An authorized TEST environment owner must configure `FULL_AUTH_GOOGLE_ENABLED=true`,
`SUPABASE_TEST_URL` and a dedicated `SUPABASE_TEST_PUBLISHABLE_KEY` through a private
runtime configuration. Only HTTPS project URLs ending in `.supabase.co` and explicit
`sb_publishable_` keys are accepted; server/service keys and the shared application's
variables are never fallback values. These settings are not present in the default
Compose file. Never put their real values in Git or the browser source.

Configure the Google provider in the approved Supabase TEST project and allow this
application callback: `http://localhost:3001/?google_callback=1#google-callback`.
The identity provider's OAuth callback must be the callback URL supplied by that
Supabase project. Review the [official PKCE guide](https://supabase.com/docs/guides/auth/sessions/pkce-flow)
and the project's provider settings rather than substituting a shared production URL.

The browser loads the pinned official Supabase SDK only after an explicit Google
action or a same-tab pending callback. PKCE/session material lives temporarily in
sessionStorage under an application prefix; it is cleared after exchange, cancellation
or rejection. The server calls Supabase `get_user`, checks confirmed Google identity
evidence and maps its issuer/subject to a local user. The browser never decides identity
from decoded token claims. Application access uses the normal HttpOnly cookie.

First sign-in asks for the missing role/profile/consent, validates institutions and
invitation consumption, and creates a guest or pending host. It cannot create admins.
An email match alone returns409 and never links an existing local account. An explicit
`POST /api/auth/google/link` requires the existing local cookie, password and verified
matching Google identity. That linking endpoint is available for a reviewed integration;
the default UI does not silently invoke it.

Google-only accounts can delete the local account from Profile by authenticating with
the same Google identity again and explicitly confirming deletion. The delete endpoint
requires both the current local cookie and recent matching provider evidence. It does
not delete the Google account. Ordinary local accounts retain password-confirmed deletion.

Seventeen backend tests mock only the Supabase boundary and verify identity evidence,
configuration gating, consent, roles, email-collision behavior, explicit linking,
concurrent registration, disabled users, invitations and deletion. A real-browser check
verifies disabled configuration makes no external request and rejects/clears a callback.
No live Google login, provider account configuration or cloud write was performed.
Live acceptance with an authorized TEST account remains required.
