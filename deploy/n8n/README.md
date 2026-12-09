# LAM3I self-hosted n8n

This Compose project uses n8n Community 2.49.9, SQLite and a persistent volume. Its only host port is bound to IPv4 loopback. Keep the original workflow export outside version control. It contains a live spreadsheet identifier, a configured Gmail recipient, and credential references. Use the export from the separately supplied archive.

## Install on the existing server

1. Check Ubuntu, CPU, memory, disk, Docker and Compose versions, running services, Docker networks, listeners and how the current Caddy instance loads its configuration. Record the current health of Odoo and the other services. Pick an unused loopback port and a dedicated hostname with DNS pointed at this server.
2. Copy this directory to a dedicated deployment directory on the server. Run `umask 077`, copy `.env.example` to `.env` and set the hostname and port. Generate a persistent key securely with `openssl rand -hex 32` and store it only in the restricted environment file and backup. Keep the same key across restarts and restores.
3. Run `docker compose config --quiet` and `docker compose up -d --wait`. Check `/healthz/readiness` on the bound loopback port. Check that the firewall and Docker publish no public n8n port.
4. For host-based Caddy, add a separate site through its existing include mechanism:

   ```caddyfile
   n8n.example.com {
       reverse_proxy 127.0.0.1:5678
   }
   ```

   Use the real hostname and selected loopback port. If Caddy is containerized, use a Compose override to connect n8n and Caddy to the existing proxy network and proxy to n8n by its network alias. Container-local loopback does not reach the host listener. Keep `N8N_PROXY_HOPS=1` only if Caddy is the single reverse proxy. Validate the complete Caddy config using its existing deployment procedure before gracefully reloading it. Compare the other services against their baseline after the reload.
5. Visit the new HTTPS hostname and create the owner account. Import the supplied JSON as an unpublished workflow and confirm there is no production webhook registered for it. Rebind **Get Users** and **Read User Leads** to the authorized Google Sheets credential and **Groq Chat Model** to the Groq API credential. Use the OAuth redirect URL shown by the self-hosted credential in Google Cloud. Use only credential access needed for the registry and tenant sheets. **Send a message1** references a Gmail credential in a disconnected branch and is unnecessary for the webhook.
6. Use the Webhook node’s test URL with test accounts and test data. Before going live, test valid and invalid login, sheet selection, both tenant directions, Groq output, and consecutive chat requests with the same session ID. Check HTTPS and browser CORS preflight and responses for the GitHub Pages origin. Confirm that JSON response shapes are compatible with the frontend. Keep the workflow unpublished if tenant isolation fails. The export has no AI memory connection, so the existing frontend's session ID does not by itself provide conversational memory.
7. After backend tests pass, publish the workflow and repeat the checks on `https://<n8n-host>/webhook/sales-copilot-chat` with test accounts. Keep the frontend on its current endpoint until cutover is approved. To stage the switch, set `WEBHOOK_URL` in a staging copy of `index.html` to that exact HTTPS URL and retest against the staging page. Deploy the Pages change only after approval.

## Backup and rollback

Take a backup before importing or upgrading. Keep the restricted `.env` and the SQLite data backup encrypted and access-controlled. Stop only the LAM3I n8n service for a consistent copy, then copy the data directory out of the stopped container and restart the service:

```sh
umask 077
backup="backups/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$backup/data"
cp .env "$backup/"
docker compose stop n8n
docker compose cp n8n:/home/node/.n8n/. "$backup/data/"
docker compose up -d --wait
```

Check that the copy contains a nonempty SQLite database, then test restoration separately. Restore into a separate Compose project and fresh volume, using the original encryption key and a different unused loopback port. Keep restored workflows unpublished and isolated from production services during rehearsal. Preserve the live volume until recovery is verified.

For frontend rollback, revert the commit that sets the new webhook URL and redeploy GitHub Pages. For server rollback, unpublish LAM3I and roll back only the added Caddy site after validating the configuration. Stop only the LAM3I service if needed. Keep its volume and backups.

## Security findings for the next sprint

- The workflow compares plaintext passwords from the central sheet and returns the password in the field named `token`. The frontend stores both values in localStorage. Move credential verification and session issuance to a server-side identity flow.
- The request includes client-supplied sheet identifiers. The current workflow selects the sheet and tab from the authenticated registry row. Keep that server-side ownership check and verify it in production with authorized test tenants.
- The webhook is public. CORS controls browser access and does not authenticate requests. Assess rate limits, credential-guessing defenses, and restricting access to the editor.
- Disable persistent execution payloads for this deployment. Avoid real customer credentials and data in manual executions, screenshots, or shared logs.

## Migration verification

| Check | Result | Scope |
| --- | --- | --- |
| n8n startup, readiness and restart | Pass | Isolated Cloud Compose project, version 2.49.9 |
| Exported node compatibility | Pass | All 13 nodes have their specified versions in the pinned image. |
| Import and persistence | Pass | Original workflow imported unpublished as `oxv1LzJobYSfuh1y` in the local instance. Linode will assign its own ID. |
| Backup copy and SQLite integrity | Pass | Local backup of the isolated project |
| Valid and invalid login, sheet selection, tenant isolation in both directions, JSON compatibility | Pass with synthetic data | Local n8n ran the existing authentication and webhook branches. Fixtures replaced Google Sheets and Groq. |
| Browser CORS and session ID reuse | Pass with synthetic data | Chromium exercised the staged endpoint override against the local fixture. This verifies the session ID sent by the frontend. |
| Production Google Sheets OAuth, Groq, tenant isolation and HTTPS/CORS | Blocked | Requires access to Linode, credential authorization, a confirmed hostname and authorized tests for two tenants. |
| Odoo and other service health | Blocked | Requires Linode access to establish a baseline and compare health after deployment. |

On Linode, record the workflow ID after import. The export filename identifies the source as `ySMczYcArxPFKX04`; that ID is absent from the JSON. The production webhook will be `https://<confirmed-host>/webhook/sales-copilot-chat`.
