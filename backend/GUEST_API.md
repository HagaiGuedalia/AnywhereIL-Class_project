# Guest registration API — task 259

Depends on the schema in task 258 / PR #7. Test implementation approved by the user on 20 Dec 2026; no cloud migration or OAuth provider setup performed.

All private endpoints require `Authorization: Bearer <Supabase access token>`. Each request verifies the token with Supabase Auth using `auth.get_user(token)`. The submitted payload cannot choose the owner's ID. Tokens are never logged. Verification uses the official SDK, not local decoding of unverified tokens. [Supabase get_user reference](https://supabase.com/docs/reference/python/auth-getuser).

| Endpoint | Response |
| --- | --- |
| `GET /auth/config` | `enabled: false` unless separate HTTPS URL and `SUPABASE_PUBLISHABLE_KEY` are configured; otherwise public URL/key only |
| `GET /institutions?offset=0&limit=100` | active institution IDs/names with stable ordering and `has_more`; limit 1–100 |
| `GET /guests/profile` | whether the authenticated user already has a profile, without returning private fields |
| `POST /guests/profile` | 201 with `registered: true`; 409 if a profile already exists |

POST fields: `full_name`, `phone`, `institution_id` (UUID) required; `gender`, `religious_observance`, `allergies`, `about_me` optional. See schema documentation for bounds. Whitespace is trimmed and common phone separators are removed. Unknown fields, including `user_id`, are rejected. Validation errors do not echo private field values. Invalid/inactive institutions are rejected before insertion; the schema trigger protects the concurrent-deactivation case too.

401 means missing/invalid authentication; 422 invalid fields/institution; 409 existing profile; 503 dependency failure. Configuration of the backend's server URL/key is still required. No fallback identity, fake institution list, local bearer bypass, automatic migration or arbitrary user lookup is provided.

The browser public key must be configured separately as `SUPABASE_PUBLISHABLE_KEY` in an approved TEST environment. Only `sb_publishable_...` keys are exposed. Never use SUPABASE_KEY or a server secret for that setting. No local .env was read or modified during implementation. Live Google OAuth, redirects, managed institution data and migration execution require the environment owner.

Run isolated tests: `python -m unittest discover -v -p "test_*.py"` inside the backend container. The tests use mocked Supabase Auth/database clients and synthetic values, not live accounts. They do not prove a live Google login or complete the entire product.
