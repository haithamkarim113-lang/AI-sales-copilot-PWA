# Private staging restoration

## Phase 1 — 2026-12-16

Online SQLite snapshot encrypted with AES-256-GCM. Separate owner-only recovery key on the same host. Decrypted into memory-backed storage and verified equality, integrity, foreign keys and node credential references. SHA-256 of ciphertext is 6391874f46c7d401713e33e0765e61bbbd81c2303a1444dc27e69d6c518316fa.

Three unpublished workflows (13, 2 and 20 nodes), five credential records, two empty staging tables. Connector IDs match local SQLite. Independent trial export, off-host key custody and provider authorization remain outstanding. No claim of Cloud completeness. Never commit backup material.

## Recovery comparison

The December 10 SQLite copy and the encrypted snapshot have identical node definitions and connections for the MVP and Sheets test. Keep both. The older database contains six workflow history entries versus three in the newer one. Neither older database inspected contained the two staging tables. All five credentials decrypted offline. Token presence does not demonstrate current authorization. No prior independent trial inventory or table export was located. Do not close the trial based on this evidence alone.

## Phases 2 and 3

The build reads the original root HTML, manifest and artwork. It excludes the legacy login and Cloud webhook code. Serve only generated files. The generated PWA has five original questions, Arabic free text, reset, copy, logout, a root manifest, resized mobile icons and a service worker restricted to public shell assets. The original source remains unchanged.

prepare.py requires hash-matched copies of the staging sources. It preserves auth, session checks, origin and host guards, CSP, signed requests and replay controls. The web service needs the generated assets mounted read-only under /ui and the candidate gateway module in the web, gateway and runner environments. No deployment configuration has been changed. The new conversation action clears local messages and ignores stale responses. The MVP has no connected chat memory.

## Phase 4

workflow.py creates an unpublished six-node chat workflow from the archived MVP. The sheet is unbound and header authentication has no assigned credential. The old password path and Gmail are excluded. Disposable n8n 2.49.9 imported it with networking disabled. No real workflow was activated or executed.

The default runner stays synthetic. Before any live testing, verify the approved test sheet, pin its Leads tab and the approved subject, provision a dedicated runner header credential and review a private transport. The existing networkless runner cannot directly use HTTPS. The optional adapter requires an approved private HTTPS route via an isolated transport component. Never grant the browser direct n8n access. Keep the second tenant synthetic. Validate Sheets authorization, Groq responses, actual isolation and timeouts with approved test data before requesting release approval.

## Phase 5

Passed synthetic checks using a temporary SQLite auth database, the current auth source and in-process web, gateway and runner calls. Checked unauthenticated access, wrong origin and host, invalid login, extra tenant fields, oversized input, signature failure, replay, logout, expiration, tenant separation, request quota, response size and subject-bound adapter payload. Provider replies were simulated.

Mobile Chromium 160 at 390 by 844 passed all five original prompts, Arabic free text, secure HttpOnly Strict cookie handling, text-only rendering, reset, logout and offline login shell. Tests used a temporary loopback HTTPS certificate with browser trust checks bypassed for the fixture only. Real device installation, real TLS, mounted Unix sockets and external integrations were not exercised.

## Reproduce in a new private scratch directory

Use Python 3.12 with cryptography, Pillow, Flask, waitress, argon2-cffi, PyJWT and Playwright with Chromium. Do not run backup.py to test recovery. Provide the existing encrypted file as SNAPSHOT and a fresh private directory as QA. Place reviewed auth.py, gateway.py and serve.py copies under "$QA/base". Keep generated private files outside Git.

```sh
python deploy/restore/verify.py "$SNAPSHOT"
python deploy/restore/build.py "$QA/ui"
python deploy/restore/prepare.py "$QA/base" "$QA/candidate"
python deploy/restore/workflow.py "$SNAPSHOT" "$QA/unbound.json"
python deploy/restore/test_candidate.py "$QA"
python deploy/restore/test_candidate.py "$QA" --mobile
```

## Rollback

No cutover has occurred. The current release, images, mounts and authentication database remain authoritative. Discarding the separate candidate has no effect on staging. Before a future switch, record immutable image IDs and the active release path, retain the previous mounts and preserve the auth store. If checks fail, disconnect the candidate runner, disable only its new workflow, restore the previous browser release and image references and verify login, logout and both demo accounts. Retire only the candidate service worker and its named cache on the same origin. Do not restore an old n8n database over the live service.
