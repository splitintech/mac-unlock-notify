# mac-unlock-notify functional readiness audit

30 December 2026 · Reviewed `main` at [ff90445c2f](https://github.com/splitintech/mac-unlock-notify/commit/ff90445c2f9a3a3204640d68904fee26975c3386).

**The watcher can read macOS lock state. Slack delivery still needs a device and workspace acceptance run.**

A per-user macOS LaunchAgent runs a shell watcher. It reads local lock state and sends a webhook to a user-configured Slack destination. There is no shared application server.

## User workflows and backend coverage

| Workflow | Evidence at this revision | Remaining boundary |
| --- | --- | --- |
| Install and inspect | The installer and watcher help paths ran. The watcher queried the current Mac's state using a separate empty configuration directory. | The audit did not register a LaunchAgent, lock the user's Mac or install a webhook. |
| Notify after unlock | The watcher contains the transition and outbound delivery logic. CI exercised its repository checks. | Use an opted-in test Mac and Slack destination to verify one alert after sleep/unlock, restart behavior and delivery failure handling. |

## Verification record

| Check | Entry point | Observed result |
| --- | --- | --- |
| installer | `zsh install.sh --help` | Passed |
| read-state | `zsh bin/mac-unlock-notify --status` | Passed |
| watcher-help | `zsh bin/mac-unlock-notify --help` | Passed |

GitHub reported **success** on the reviewed commit.

- [check](https://github.com/splitintech/mac-unlock-notify/actions/runs/51591524401/job/159457807286) — success.

## Distribution and hosted evidence

GitHub listed no published release for this repository at the time of review. The source revision is identified above.

The [public engineering page](https://www.splitin.net/engineering/open-internal-tools/mac-unlock-notify) returned HTTP 200 with Vercel’s `react-request-ssr` response header and a heading in the original HTML. This checks the product page. The workflow results above describe the executable itself.

## Acceptance still open

Record one real lock/unlock transition with a received alert and confirm uninstall removes the dedicated LaunchAgent.

## Reviewed source

- [install.sh](https://github.com/splitintech/mac-unlock-notify/blob/ff90445c2f9a3a3204640d68904fee26975c3386/install.sh)
- [bin/mac-unlock-notify](https://github.com/splitintech/mac-unlock-notify/blob/ff90445c2f9a3a3204640d68904fee26975c3386/bin/mac-unlock-notify)
- [uninstall.sh](https://github.com/splitintech/mac-unlock-notify/blob/ff90445c2f9a3a3204640d68904fee26975c3386/uninstall.sh)
- [env.example](https://github.com/splitintech/mac-unlock-notify/blob/ff90445c2f9a3a3204640d68904fee26975c3386/env.example)
