# HTTPS owner and shared links · 17 December 2026 UTC

Independent Globalping GET probes in the US and UK used desktop Chrome and mobile Android user agents. Each row lists clean desktop, clean mobile, tracked desktop and tracked mobile measurement IDs. All 12 returned HTTP 200. The tracked requests used utm_source and utm_medium. Public measurement results are available under https://api.globalping.io/v1/measurements/ followed by the ID.

| Link | Clean desktop | Clean mobile | Tracked desktop | Tracked mobile |
|---|---|---|---|---|
| Customer | 2respCKQ3S3MGiejX00021hbf | 2zRGlJ0gw2E4AkWfL00021hbf | 2Ohq4Rdxfqq8JIyo400021hbf | 2pADFJjLtlegUFDUf00021hbf |
| Admin | 2oTtzjJttMNcVSvAR00021hbf | 2ImCyotW5CmRwFwAF00021hbf | 2m1N2OwY24e1K7NCF00021hbf | 29n2SbNBg8LsSe1b700021hbf |
| Excel | 2UsNGCJvuY4zTiUEp00021hbf | 2aR5qcQdhtpsfdhG000021hbf | 21RSd15Cy8nNyeLXJ00021hbf | 2vOlAhbJfsQ8yUmqD00021hbf |

Each Excel response returned a 6,945-byte attachment. All four probe bodies matched the workbook after the probe's text decoding. Independently of the probes, check_links.py ran on the server in Chromium desktop and Pixel 7 emulation. All four downloads matched the original bytes and opened with the twelve expected headers. Login controls rendered. Unauthenticated owner template and actions were denied. Cross-origin actions were rejected. A mixed functional and tracking query retained its normal rejection.

An isolated disposable account test exercised enrollment, Argon2id verification, TOTP replay rejection, persistence across application reload, secure cookies, logout and rate limiting. No test administrator was created on the live service. Live activation requires the owner's private email, password and authenticator.

## Original trial verification · 17 December 2026 UTC

The final run completed at approximately 13:01 UTC. All tests used synthetic data. No shared or default customer passwords were provisioned.

| Check | Result |
|---|---|
| Public customer host | HTTP 308 to HTTPS. Trusted TLS verification, sign-in page, health and Excel download returned HTTP 200. Public /admin, /manage and /owner.py returned 404. |
| Owner flow | One-time sign-in, creation via browser forms, activation, deactivation, password reset and revocation passed. |
| Google | Live refresh and reader access succeeded. Imported the approved 24 records. Second customer assignment of the same sheet was rejected. |
| File import | Created a separate customer via CSV, updated the same ID twice via Excel, verified one record remained. Validation tests covered formulas, malformed values, duplicates, limits and rollback on invalid import. |
| Customer A | Google import. Five Arabic buttons and one Arabic free-text Groq question passed in mobile Chromium. Total EGP 2,100,000, highest open draft DEMO-019. |
| Customer B | Excel update. All six responses passed independently. Total EGP 75,231, highest draft UNIQUE-B. |
| Isolation | Both sessions rejected unauthenticated chat and attempts to select the other customer's actual tenant ID. No other tenant's marker in outputs. Secure, HttpOnly, SameSite Strict cookies. Reset/deactivation invalidated existing sessions without affecting the other tenant. |
| Cleanup | Cleared data, removed both synthetic customers and checked zero remaining users, customers and datasets. |
| Unit suite | Eight tests passed for imports, filtering, local Arabic answers and model prompt minimization. |

The browser exercised the public DNS hostname with normal certificate verification from the server. An independent external web fetch was unavailable. No Windows tunnel or off-network client was independently verified. Persistent policies and cron were checked without rebooting the shared host. The owner page retains no-referrer, requires an exact origin and a custom request header, and uses a hash-pinned form script.

The public template SHA-256 matched the deployed file, b26b05b80d9e047d71946e39997020e374309882c3b5d9de0c5d12267a3fb07e.
