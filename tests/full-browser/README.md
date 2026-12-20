# Full application browser integration suite

This suite targets the **actual fullfrontend/fullbackend services and their SQLite database**, rather than mocked API responses. It is separate from the older `tests/browser` guest form suite. Every run creates uniquely named synthetic users under `example.test`; it uses the explicit development-only seeded admin solely for approval/report flows. Never point it at production or shared user data. No external network credentials are needed.

Start the local services from the repository root:

```powershell
docker compose -p anywhereil-full -f compose.development.yml up -d --build
```

Run against the browser on your computer with Node 20+ and Chromium installed for Playwright 1.66.1:

```powershell
cd tests/full-browser
npm ci --ignore-scripts
$env:BASE_URL='http://127.0.0.1:3001'
npm test
```

Or build the pinned browser image and run it on the Compose network (replace the network name with the one reported by `docker network ls`):

```powershell
docker build -f tests/full-browser/Dockerfile -t anywhereil-full-browser .
docker run --rm --network anywhereil-full_default -e BASE_URL=http://fullfrontend anywhereil-full-browser
```

The services must explicitly permit `http://fullfrontend` in APP_ALLOWED_ORIGINS for the containerized browser. Routine recordings/screenshots are disabled; `capture.cjs` explicitly captures only the public home and a freshly created synthetic guest dashboard for the user guide. The suite uses one worker for predictable workflow sequencing; it makes no API mocks. Real API requests are used for isolated fixture setup and assertions; user-facing flows are driven in Chromium. Test request dates are computed as future Fridays, and unique accounts avoid dependencies on prior runs. Test records remain in the development SQLite volume so persistence can be inspected. Remove only the explicitly development volume when a fresh demonstration is desired.

A successful run verifies the listed browser workflows. It does not certify live Google/Supabase, email/WhatsApp delivery, hosted deployment, a live OpenAI account/model, or acceptance by the course instructor. External notification delivery remains an in-app development outbox, and AI tests assert truthful local_rules operation unless a separately authorized environment is configured.
