# Customer host

The free DNS name trial-lam3i.172-238-105-230.sslip.io points directly to the server IPv4 address. It depends on that IP and the public DNS provider. Caddy issues and renews its certificate. No tunnel is used. Only the exact public paths in Trial.caddy proxy to the loopback customer app on port 9450. The HTTPS admin hostname admin-lam3i.172-238-105-230.sslip.io forwards only owner pages and actions to 127.0.0.1:9452. The independent private console on port 9451 is never proxied. The owner process uses a private persistent auth directory and shares only customer storage and the read-only Google integration with the existing owner console. admin_https.sh provisions the dedicated HTTPS process.

Only GET and HEAD landing pages and template downloads with exclusively recognized tracking keys have their query cleared. Other parameters, POST actions and APIs retain existing validation. The owner template route still requires a valid session.

The system Caddyfile remains unchanged. A per-user cron entry tagged lam3i-trial-host runs the installed copy of ensure.py in ~/.local/share/lam3i-trial-ingress once per minute. It adds a missing host via the loopback-only Caddy API using an ETag and checks existing routes stayed identical. A reload of the shared system configuration may leave the trial unavailable for up to a minute. It intentionally does not rewrite an existing hostname. For intentional shutdown, disable the tagged cron entry first, then remove only this host from the active configuration.

December 17, 2026 verification found a trusted Let's Encrypt YE1 certificate with the correct hostname, HTTP 308 redirect to HTTPS, and HTTPS 404 for /admin. Recheck with curl against /healthz after the app starts. A 502 indicates the backend is offline.
