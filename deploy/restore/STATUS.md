# Private staging restoration

## Owner-approved restoration baseline — December 16, 2026

The owner confirmed that the original n8n Cloud account has had no changes since the backup was provided. The owner selected the verified local encrypted snapshot identified below as the restoration baseline and waived further Cloud reconciliation. Independent reconciliation against the original Cloud workspace was not performed. The no-change statement comes from the owner.

Restoration, integration, testing and browser acceptance proceed independently of the trial account and its expiration. The isolated candidate uses self-hosted n8n and the approved synthetic dataset. This decision does not authorize a staging cutover, production activation, customer access or email delivery.


## Phase 1 — 2026-12-16

Online SQLite snapshot encrypted with AES-256-GCM. Separate owner-only recovery key on the same host. Decrypted into memory-backed storage and verified equality, integrity, foreign keys and node credential references. SHA-256 of ciphertext is 6391874f46c7d401713e33e0765e61bbbd81c2303a1444dc27e69d6c518316fa.

Three unpublished workflows (13, 2 and 20 nodes), five credential records, two empty staging tables. Connector IDs match local SQLite. At this checkpoint provider authorization had not yet been tested. Off-host key custody remains unverified. Never commit backup material.

## Recovery comparison

The December 10 SQLite copy and the encrypted snapshot have identical node definitions and connections for the MVP and Sheets test. Keep both. The older database contains six workflow history entries versus three in the newer one. Neither older database inspected contained the two staging tables. All five credentials decrypted offline. Token presence does not demonstrate current authorization. No prior independent trial inventory or table export was located.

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

## Synthetic acceptance update — December 16, 2026

This supersedes the earlier unbound preview. Only the approved synthetic Leads tab is bound. OAuth refresh, exact Sheets A1:L25 comparison and Groq chatbot connectivity returned HTTP 200. No email node or live customer mapping. The separate temporary n8n instance uses the pinned 2.49.9 image, a memory-backed database and only the two provider credentials plus a new internal header key. No ports are published for this instance. Its single QA webhook is active only there. The original instances remain unchanged.

The HTTPS listener is bound to loopback. Owner-only Unix sockets carry browser service, gateway, auth, runner and n8n calls. The signed request guard and authenticated subject select the tenant. The demo-b path never invokes the provider. The n8n gate compares all 24 records with the approved snapshot before inference. Changes require review and a new approved snapshot. The workflow sends a minimized precomputed representation of the approved data to Groq. Four numerical prompts render checked values locally after n8n succeeds. The model generates the draft and free text. Dataset and credentials stay outside Git.

The first rapid sequence reached the provider's 8,000 token/minute limit. Smaller prompt-specific contexts and paced testing resolved it in the final run. The first team narrative contradicted its numbers. Deterministic rankings corrected that error. Rapid free-form requests may still hit provider limits. No conclusion about real tenant data or all possible model replies follows from these checks.

Final mobile Chromium run over loopback HTTPS with a pinned certificate key, December 16 UTC. Six HTTP 200 responses. Verified 17 open leads over 24 hours with one ambiguous prior-day contact, 19 open deals worth EGP 1,425,000, rep 1 leading total and rep 2 leading won value, an unsent draft for the highest open deal at EGP 120,000, and free text reporting 24 total deals worth EGP 2,100,000. Delay is a follow-up proxy because due dates are absent. Secure cookies, invalid internal key rejection, unauthenticated access rejection, forged tenant rejection, demo-b fixture separation and logout passed. Browser checks use temporary credentials, never the existing staging accounts.

The candidate is temporary. Its user unit has a 23-hour limit and the QA container has a 24-hour limit. For early rollback stop only the candidate user unit and remove only the acceptance container after verifying its dedicated IPC mount. No staging switch is required. The connected inventory still matches the self-hosted IDs. The owner closed the Cloud comparison requirement as recorded above.
