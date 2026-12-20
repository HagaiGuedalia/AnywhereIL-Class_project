# Local performance and accessibility evidence

`tests/full-browser/accessibility.spec.cjs` runs axe-core 4.10.2 against 31 rendered public, guest, host and admin screens with WCAG 2 A/AA and WCAG 2.1 AA rules. It gates zero **critical and serious** findings, including AA contrast. A separate keyboard-only test traverses registration controls and checks visible focus. An axe pass does not replace screen-reader, Hebrew reading-order or manual accessibility review.

`tests/full-browser/quality.spec.cjs` also measures five primary screens at 360×844px, with cache disabled, 150 ms simulated latency, 1.6 Mbps download, 750 Kbps upload and 4× CPU slowdown in Chromium. It gates under 3 seconds from cold navigation until the expected page content appears. This is an explicitly defined emulation, not a physical 4G measurement.

The standard-library load harness creates **200 distinct synthetic authenticated guest accounts**, then synchronizes 200 virtual users to request their own profile and requests from the actual persistent API. Setup/password hashing is excluded from its measured, read-only workload. It fails when fewer than 95% of measured responses both succeed and finish below 500 ms. It refuses nonlocal hosts and requires explicit development/demo flags. It does not read .env or use external credentials.

```powershell
python tests/quality/load_development.py --base-url http://127.0.0.1:3001 --users 200 --output artifacts/full-load.json
```

The JSON result records the environment, user/account/sample counts, median, p95, success count, fast-success percentage and limitations. Report the actual result even if it fails. The probe is a local development read workload; it does **not** prove the same limit on 4G, production, writes/authentication, sustained traffic or a hosted deployment. Browser navigation/render time needs separate representative network/device measurement. All synthetic load accounts stay in the development database for reproducibility; do not run against real users or delete shared data.
