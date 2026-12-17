# LAM3I customer trial · Issue #2

[Customer sign-in](https://trial-lam3i.172-238-105-230.sslip.io/) · [Excel template](https://trial-lam3i.172-238-105-230.sslip.io/template.xlsx) · [Acceptance evidence](ACCEPTANCE.md)

## Owner access over HTTPS

Open [owner sign-in](https://admin-lam3i.172-238-105-230.sslip.io/) on desktop or mobile. The owner account is separate from all customer accounts. Only the owner can enroll, using the private server-issued setup code.

1. Once, open the file `~/.local/share/lam3i-trial/auth/SETUP.txt` privately in the existing remote workspace. Do not copy it to GitHub or messaging apps.
2. Select **First-time owner setup**, enter the code and choose **Continue**.
3. In an authenticator app, add a time-based account using the displayed key. Use six digits, a 30-second period and SHA-1. Set the owner email and a unique password of at least 15 characters. Enter the current authenticator code and select **Activate account**. Complete this within ten minutes of selecting Continue.
4. Sign out and verify a fresh login using a new authenticator code. Future sign-ins need only email, password and the current code. Enrollment cannot replace an existing account. The setup file is deleted on successful activation.

Owner sessions expire after 15 minutes idle or one hour total. Each MFA code works once. Six failed attempts from one address in five minutes trigger throttling. Keep the authenticator and password private. The SSH service stays available for fallback. No customer accounts or imports need to be recreated.

## Private fallback

In local Windows PowerShell, run the following and enter the existing SSH alias.

```powershell
$server = Read-Host 'VS Code SSH alias'
ssh.exe -t -o ExitOnForwardFailure=yes -L 127.0.0.1:9451:127.0.0.1:9451 $server 'python3 ~/.local/share/lam3i-trial/owner.py'
```

With the SSH session open, visit http://lam3i-owner.localhost:9451/ in Edge or Chrome. Enter the one-use code shown locally within five minutes. A new code replaces the previous unused code. The owner session lasts one hour. Sign out and close the tunnel with Ctrl+C when finished. Do not send customers the owner command, code, grant, or screenshots of passwords.

## Onboard a customer

1. Choose **Create customer** with a distinct company name and first user email. Save the generated password now. The console displays it once. **Add user** gives another email access to the same customer dataset. Use a separate customer for each independent business.
2. Use **Import file** for a UTF-8 CSV or Excel .xlsx with the template headers. For Google Sheets, privately share only the intended workbook as Viewer with the existing authorized Google reader, paste the URL or ID and choose **Import from Sheets**. The tab must be named Leads. Use a dedicated sheet per customer.
3. Choose **Replace all rows** for an authoritative snapshot. **Update by Lead ID** replaces the whole matching row and adds new IDs. IDs ignore case. Missing IDs in an update leave existing records intact. Duplicate IDs within an import reject the whole batch. A failed import keeps the previous data.
4. Confirm the customer name, source, count and UTC update time. Reimport to refresh. The service uses the last successful import, without background reads. A retained Google mapping can be refreshed after a file upload. If Google authorization expires, use Excel or CSV immediately.
5. Give that customer's user the sign-in link and deliver the generated password privately. Customer sessions last 15 minutes. A data import, clearing data, deactivation or password reset invalidates affected sessions. Reset creates a new password. Activation does not restore an old session.
6. To remove an import and its mapping, open **Delete data or customer**, type the exact customer name and choose **Clear data and mapping**. **Delete customer and users** also removes all logins for that customer. Neither operation alters the original spreadsheet or source files.

## Schema and limits

Preserve all twelve headers in order. Required values are Lead ID, Lead Name, Stage, Deal Value (EGP), Assigned Rep and Last Contact Date. Enter whole nonnegative EGP and dates YYYY-MM-DD. Supported stages are New, Qualified, Proposal Sent, Negotiation, Follow Up, Closed Won and Closed Lost. Use plain values without formulas. No need to fill phone, email or notes. File limit 2 MiB. Maximum 2,000 leads per customer.

The five buttons use local calculations and unsent drafts. Overdue is a proxy for lack of contact because the template has no due date. Yesterday is uncertain without a time. The display lists up to ten oldest overdue deals and six top reps. Free text can look up IDs, stages, names and reps locally. Other questions send masked text and aggregate counts/values to Groq via the existing isolated n8n workflow. Masking cannot catch every identifier in user-written text. Ask users to avoid personal or confidential details in free text. If inference fails a labeled local summary is available. The model has a shared eight-call per minute cap. Customer chat allows 24 messages per minute per customer and 100 total. Login limits are 12 per minute per source and 60 total.

## Deployment

The public site and the two owner services run as separate unprivileged containers with restart policies, capped resources and distinct networks. Only the owner services mount Google credentials and write customer data. The customer process reads the SQLite store and has only webhook access to the existing demo engine. Private state is in ~/.local/share/lam3i-trial. The service depends on the existing demo n8n webhook, Google reader and Groq account. Keep those running. See ingress/README.md for certificate and hostname persistence. This free hostname depends on the server IP and sslip.io. No scheduled runtime expiry.

start.sh records initial container provisioning for the prepared local directories. The UI was copied from the installed demo and dependencies installed under deps with openpyxl 3.1.5, defusedxml 0.7.1 and cryptography 51.0.1 for the app image. Do not run start.sh against a live install. Run tests only with synthetic records. The live acceptance test starts an owner session, so it must run when the owner is signed out.
