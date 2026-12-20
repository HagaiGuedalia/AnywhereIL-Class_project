# Guest screen — task 260

Depends on task 259 / PR #8 and task 258 / PR #7. Open `/guest.html` from the existing home-page guest button after rebuilding the frontend image. No secret or local environment file was copied into frontend assets.

The screen is Hebrew RTL with accessible labels, required name/phone/institution, optional remaining fields, status announcements and retry. The institution list comes from the API with pagination, rendered as plain text. No list is invented when the API returns none. Empty lists disable submission. Existing profiles are detected before displaying the form. Submission is disabled while waiting, values are preserved for retry, and success clears/hides private fields.

Google sign-in uses pinned official `@supabase/supabase-js` 2.120.1 from jsDelivr, with PKCE. Configuration is fetched from `/auth/config`; the SDK is loaded only when enabled. The provider and allowed redirect URL (`http://localhost:3000/guest.html` for the approved local test setup) must first be configured by the environment owner. Session credentials are handled by the SDK; profile data is not written to browser storage. OAuth authorization codes/errors are removed from the address after processing. [Official OAuth documentation](https://supabase.com/docs/reference/javascript/auth-signinwithoauth).

The interface reports registration unavailable until the backend has an explicit HTTPS Supabase URL and separate publishable key. It does not expose a manual token field, fake identity or bypass. The pinned CDN is an additional runtime dependency; an SDK load failure produces a retryable message. Live Google login and a migrated Supabase test environment still need environment-owner setup and verification. No hosting-request UI is claimed by a successful registration.
