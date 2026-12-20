# Guest registration browser acceptance fixtures — task 261 / story 217

Date: 20 Dec 2026. Implemented by Tuvia Suchard with Codex assistance. These are real browser tests against the actual static frontend with mocked HTTP API and mocked Supabase SDK exports. They are not live Google OAuth, cloud persistence or full-system acceptance tests. They must not be described as all course system/integration requirements completed.

Common preconditions: fresh browser context, local static HTTP server, synthetic institution ID/name, intercepted API routes and SDK module, no real people, secrets or cloud access. By default a synthetic signed-in user has no existing profile. Each test starts independently; the browser context and local fixtures are discarded afterward. No shared data changes occur.

| Case | Additional precondition and steps | Expected result / postcondition |
| --- | --- | --- |
| G01 | Disable public auth configuration; open guest page | Registration unavailable; form hidden; retry visible |
| G02 | Signed out; open page, click Google login | Login visible; Google provider requested; form hidden |
| G03 | Enter name/phone, choose institution, submit | One payload without user_id; success message; form hidden and cleared |
| G04 | Leave required fields empty; click save | Browser validation prevents POST; form remains visible |
| G05 | Return 422 with phone field and private diagnostic; submit valid form | Safe field label shown; private diagnostic absent; save enabled |
| G06 | Fail first POST at network layer; submit, inspect values, submit again | Retry message; values retained; second request succeeds |
| G07 | Hold POST pending; submit, dispatch another submit, release response | Fields/save disabled; one POST only; success after release |
| G08 | Return 409 for POST; submit | Existing-profile message; form hidden; no overwrite attempt |
| G09 | Return registered=true on initial profile GET; open page | Existing-profile message; registration form hidden |
| G10 | Return empty institution list; open page | No invented institution; save disabled; retry visible |
| G11 | Return 401 on POST; submit | Session-expired message and Google login visible |
| G12 | Open with synthetic OAuth code and fail exchange | Safe auth error; code removed from URL; retry possible |
| G13 | Fill form; sign out | Local sign-out; login visible; private values cleared and form hidden |
| G14 | Open home page; click guest entry | Navigates to guest page and displays guest registration heading |

## Run

From the repository root, without reading or changing `.env`:

```powershell
docker build -t anywhereil-browser-tests -f tests/browser/Dockerfile .
docker run --rm --network none --shm-size=1g anywhereil-browser-tests
```

Optional local Chrome run (temporary, separate test profile):

```powershell
npm ci --ignore-scripts --prefix tests/browser
$env:PLAYWRIGHT_CHANNEL = 'chrome'
npm test --prefix tests/browser
```

Observed on 20 Dec 2026: all 14 tests passed with local Chrome and all 14 passed in the pinned official Playwright container without network. Current runner files were also rebuilt/rechecked before publication. Python contract tests and PostgreSQL migration/RLS assertions run separately; see `backend/test_guests.py` and `database/tests/guest_registration.sql`.

CI runs three jobs: backend unit/smoke tests, isolated schema assertions, and isolated browser fixtures. The CI database contains only synthetic data and minimal Supabase-like auth fixtures; the bootstrap is never suitable for a real Supabase project.

## Remaining live acceptance

An environment owner must provide an approved Supabase TEST project, review/apply the migration there, enable Google OAuth and allowed redirect URLs, provide only a publishable browser key, and maintain the institution list. Then verify actual login, token rejection, persistence, duplicate behavior and owner access. Do not run tests against shared personal data.

Azure Test Case work items/steps and links for these cases have not been created by this test runner. The table provides the steps and expected results for that follow-up, linked logically to story 217; do not claim they already exist in Test Plans. The full course requires system/integration evidence beyond these fixtures.
