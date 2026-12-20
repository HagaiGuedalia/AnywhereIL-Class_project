# Executable full-system checks

All 24 Playwright tests use actual development services and the persistent SQLite store. Synthetic fixtures are created via the actual API; user-facing actions use Chromium. No core API response is mocked.

| Test | Verified behavior |
|---|---|
|01|Anonymous private/admin access and cross-origin mutations are rejected.|
|02|Guest roles cannot escalate, read/cancel another guest's request or use admin/host APIs.|
|03|Pending hosts cannot fetch matches or accept a request.|
|04|Accepted ownership and capacity are enforced across independent authenticated accounts; cancellation releases capacity.|
|05|The city map omits contact/private fields; feedback before hosting is rejected.|
|06|Hebrew RTL public navigation fits a 360 px viewport.|
|07|Invalid login, valid login, HttpOnly/SameSite session and logout revocation.|
|08|Guest registration, institution and session persistence.|
|09|Host registration waits for real admin approval through the user interface.|
|10|Profile updates survive reload and HTML-shaped names remain inert text.|
|11|Guest creates a request with multiple cities, meals and sleeping, then cancels; persistence is checked.|
|12|Missing meals show a usable error and create no partial request.|
|13|Host accepts a specific match; host schedule and guest status agree after reload.|
|14|Hidden matches persist only for that host.|
|15|Notification read state and channel preferences persist; development delivery is labeled.|
|16|Guest support request, admin reply/resolution and guest reply visibility.|
|17|Approved host map cards show coarse city and omit contact fields.|
|18|The configured actual local AI provider returns useful guidance and an honest model/rules limitation.|
|19|Admin institution creation, persistence, scoped CSV and audit log.|
|20|Account deletion requires the password and revokes the session.|
|21|Axe scans 31 public, guest, host and admin routes, gating zero critical/serious findings.|
|22|Five primary pages render under 3 s in a defined 360 px mobile 4G/CPU emulation.|
|23|Registration fields and submit are reachable with Tab and show focus.|
|24|Disabled Google makes no external calls and rejects/clears callback credentials.|

The separate Python load probe measures 200 distinct authenticated virtual users and 400 API reads, preserving wall and Server-Timing measurements. AI unit tests mock only the external OpenAI boundary; the local classifier is genuinely trained/executed and evaluated on separate synthetic paraphrases. No live cloud API or paid inference is tested.

These checks do not replace instructor acceptance, manual NVDA/VoiceOver and keyboard review of every state, physical-device/network testing, production load/soak tests, external identity/notification setup or a security assessment. Reload checks demonstrate database-backed state across browser reads; separate backend persistence/backup tests cover storage/recovery.
