# Weekly Discord Red-Folder News

A scheduled GitHub Actions job posts one compact economic-calendar card to Discord every Sunday at **12:00 Europe/Berlin** for the following Monday-to-Friday week. The owner's computer and Codex do not need to run after the cloud deployment has been activated and tested.

## Current deployment status

The public cloud repository is deployed. The Sunday-noon change was configured on 29 November 2026 with 65 local tests passing. The prior week was automatically delivered on Monday, 23 November at 15:10 Berlin, so exact-time delivery remains unreliable. The new Sunday timer has not yet demonstrated a scheduled delivery. At the original deployment, 57 tests passed on the standard GitHub Ubuntu runner. An actual cloud trial updated the existing Discord weekly card, and the Discord message was read back and verified: one embed, five day sections, four events. Encrypted remote state was verified with no unresolved reservation.

Investing.com returned HTTP 403 from the GitHub runner, while Forex Factory succeeded. The owner explicitly authorized automatic Forex Factory delivery during this access denial. ALLOW_FOREX_FACTORY_FALLBACK=true is enabled in the cloud workflow. The real updated-policy diagnostic passed: the current weekly Forex Factory feed was parsed, filtered and rendered into five day sections using the authorized fallback. A new cloud trial also updated the same existing next-week Discord card, verified by reading back its content and encrypted state. The next-week trial uses separately prepared data; the source diagnostic validates the current feed and does not claim future data has already been fetched.

Deployment evidence: [57 Linux tests](https://github.com/VendettaDashboard/discord-news-bot/actions/runs/43431323990), [successful live fallback diagnostic](https://github.com/VendettaDashboard/discord-news-bot/actions/runs/43431389215), [actual Discord cloud trial](https://github.com/VendettaDashboard/discord-news-bot/actions/runs/43431393963). On Monday, 16 November 2026, no native schedule event had appeared before investigation at 10:45 Europe/Berlin. The current week's four events were delivered by manual cloud recovery at 10:46 and verified against the current source. [Verified recovery run](https://github.com/VendettaDashboard/discord-news-bot/actions/runs/43842671124). The timer has been reconfigured and reactivated; two observation windows still showed no native schedule event. The temporary verification trigger was removed and the owner has chosen to continue the GitHub-only investigation.

## Calendar rules

Eight currencies: USD, EUR, GBP, JPY, CHF, CAD, AUD, NZD. The default profile includes CPI, actual central-bank rate decisions and official US Nonfarm Payrolls only. National EUR releases, unemployment rates, ADP, speeches, statements and minutes are excluded. At the owner's request of 22 November 2026, CPI means only the regular nationwide headline release for each currency (EUR: Euro Zone only). Regional CPI such as Tokyo, BOJ Core CPI and standalone Core, Trimmed, Median, Common or other derived series are excluded. MoM/YoY and final/flash variants of the regular release are merged, preferring YoY; excluded series never substitute for a missing headline release. Actual rate decisions and NFP are unchanged. Unknown CPI labels fail closed.

Investing.com and Forex Factory are attempted on every unsent weekly run. When both are reachable, they are compared and corrected Investing timestamps have priority. Dates are converted to Europe/Berlin, including daylight-saving changes. Different CPI measurement variants are recorded rather than compared as the same measure. Unresolved date or event-coverage differences stop publication.

The owner-authorized exception applies only when Investing returns HTTP 403 and Forex Factory provides a valid, current full-week feed. The job then uses Forex Factory and records forex_factory_fallback rather than claiming a successful two-source comparison. Other Investing failures, malformed calendars, stale feeds and missing Forex Factory data still block. Empty news days are rendered only after a valid calendar was obtained. Standalone installations default to the strict policy unless ALLOW_FOREX_FACTORY_FALLBACK=true is explicitly set.

**Known source limitation:** Investing.com currently blocks direct requests with HTTP 403 on both the local PC and GitHub. The approved Forex Factory fallback handles this specific denial. It cannot guarantee delivery if Forex Factory is unavailable or has not yet updated its weekly feed. An inaccessible calendar is never reported as a successful two-source check.

## One-message design

One Discord message contains one embed with five vertically arranged day sections. English date headings, compact aligned columns and a muted red accent are used. Columns remain Time, Currency, Event, Forecast, Previous, Impact. Days with no matching events show “No news”.

## GitHub setup

The weekly workflow uses standard Ubuntu runners and UTC triggers on Sunday at 10:00 and 11:00 UTC, covering 12:00 Europe/Berlin in summer and winter. The Berlin-time guard rejects Sunday runs before noon. Retries at minutes 07, 27 and 47 from 10:00 through 22:00 UTC run on Sunday only. A Sunday event delayed until Monday still targets the same Monday-to-Friday week; Tuesday and later automatic attempts are rejected. There is no regular Monday cron trigger. One confirmed production week is skipped before any source fetch or Discord call. The source fetch, calendar validation, publisher and encrypted state all use the same week selection. Preview state remains separate. The source feed must already contain that exact week; stale data never becomes an empty calendar.

GitHub can delay or drop scheduled events. The 23 November automatic delivery was confirmed at 15:10 Berlin rather than the former 06:00 target. Switching to Sunday noon is not proof of timely delivery. During the 16 November registration incident, UTC reconfiguration, reactivation, a standard Git push and a minimal diagnostic were tried; the diagnostic was removed. The owner-authorized evidence remains in the [open matching Actions discussion](https://github.com/community/community/discussions/212519#discussioncomment-19652240). The initial standalone API discussion was closed under the community UI-template rule. No external scheduler is configured.

For a public repository, standard GitHub-hosted runner execution is free. This workflow does not upload Actions artifacts, allocate caches, or use larger runners. Private repositories consume the account's included allowance; a zero-spend limit must be confirmed before enabling paid-account execution. Public scheduled workflows can be disabled by GitHub after 60 days without repository activity.

Required Actions secrets:

- DISCORD_TOKEN: the bot token.
- CHANNEL_ID and GUILD_ID: destination IDs.
- STATE_KEY: a Fernet encryption key generated once and retained.
- PREVIEW_PAYLOAD: optional, recently verified calendar for the separate next-week trial.
- INITIAL_PREVIEW_STATE: optional, existing trial state so the cloud test updates the same card.

Never publish .env, raw delivery state, logs, local account files or credentials. The bot token and destination IDs are supplied through GitHub Secrets. The only remote delivery-state file contains authenticated ciphertext; its encryption key remains a secret. The GITHUB_TOKEN provided by each Actions run writes that state and is not stored in the code.

The workflow requires repository Contents write permission for the encrypted state. It does not need admin privileges on Discord, only View Channel, Send Messages and Embed Links in its destination.

## Commands and tests

```bash
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests -v
python -B cloud_run.py --mode check
```

The workflow can be triggered manually with check, trial or send. check reads public sources only. trial uses separate prepared preview data and state. send is allowed from Sunday 12:00 Berlin through the end of Monday as delayed-start recovery and requires either the two-source check or the explicitly enabled HTTP-403 fallback.

The former long-running local bot can still be started with bot.py. Slash commands require that live connection. The scheduled cloud job does not keep the bot continuously online, and those commands are not continuously served while the PC is off.

## Delivery guarantees and recovery

A repository-wide workflow concurrency group serializes cloud runs. An encrypted durable reservation is saved before any Discord send, then replaced with the confirmed message state. Re-runs skip confirmed weeks. If a crash occurs after a reservation and the outcome is unclear, another message is not sent automatically; the recorded reservation requires review. Preview and production use separate slots.

Do not erase or regenerate STATE_KEY while encrypted state exists, and do not clear a delivery reservation blindly. Resolve the actual Discord message first to avoid duplicates. Local posting has been stopped for the cloud handoff. LOCAL_SCHEDULE_ENABLED=false in the owner's ignored local .env prevents automatic local posting after an accidental restart. Its default is true for standalone local installations. The cloud publisher does not use this local scheduling switch.

## Relevant files

- cloud_run.py: bounded single-run entry point.
- cloud_state.py: encrypted GitHub state with conflict checking.
- calendar_sources.py: direct sources and cross-check.
- calendar_core.py: filters, timezone validation, layout and portable lock.
- bot.py: shared delivery and optional local live bot.
- .github/workflows/weekly-news.yml: scheduled cloud execution.
- .github/workflows/tests.yml: separate Linux test job without real secrets.
- tests/: calendar, delivery, cloud-state and cloud-run tests.

Official references:
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- https://docs.github.com/en/billing/concepts/product-billing/github-actions
- https://docs.github.com/en/rest/actions/secrets

The scheduler registration is refreshed through a standard Git push during the 16 November recovery. An active flag alone is not treated as proof of automatic delivery.
