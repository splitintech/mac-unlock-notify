# mac-unlock-notify implementation and acceptance plan

30 December 2026 · Proposed work · [Functional readiness audit](https://github.com/splitintech/mac-unlock-notify/blob/47858ad485b0b25b1c5eb70801a2c2dfa783c176/docs/audits/2026-12-30-functional-readiness.md) · [Planning baseline](https://github.com/splitintech/mac-unlock-notify/commit/47858ad485b0b25b1c5eb70801a2c2dfa783c176).

**Starting point.** The watcher can read macOS lock state. Slack delivery still needs a device and workspace acceptance run.

**Accountable roles.** The macOS utility maintainer owns transition handling and installation. A device owner and test Slack workspace owner validate receipt.

**Prepare before starting.** Use a dedicated consenting macOS account, disposable Slack webhook and test channel, and a known LaunchAgent installation state. Keep the webhook URL in the local configuration only.

## Remaining audit items

| Audited workflow | Open work recorded in the audit | Steps |
| --- | --- | --- |
| Install and inspect | The audit did not register a LaunchAgent, lock the user's Mac or install a webhook. | 1, 2, 4 |
| Notify after unlock | Use an opted-in test Mac and Slack destination to verify one alert after sleep/unlock, restart behavior and delivery failure handling. | 2, 3, 4 |

## Implementation sequence

### 1. Observe the baseline

Run watcher help and a lock-state query. Inspect the plist/install paths and webhook settings, and record the macOS and shell versions. Use a controlled receiver to count outbound attempts before connecting the test webhook.

**Acceptance.** Idle polling and startup have a documented notification count and the test harness can distinguish a new unlock from a repeated observation.

### 2. Exercise physical transitions

Install the LaunchAgent in the test account. Lock, unlock, sleep, wake and unlock again. Restart the watcher and log out/in. Correlate OS event times with webhook attempt and receipt times.

**Acceptance.** Each documented unlock produces exactly the intended alert. Remaining unlocked, restarting, and sleeping do not create spurious alerts.

### 3. Qualify delivery and failures

Use the real test Slack channel for one transition, then use the local receiver to simulate network loss or an unsuccessful HTTP response. Check event handling against the documented retry policy and fix duplicate or lost-state behavior found.

**Acceptance.** A redacted Slack receipt corresponds to the physical event. Recovery from a failed delivery has a visible outcome and no storm of delayed alerts.

### 4. Uninstall and recheck

Run the documented uninstall procedure on that account. Check the launch service, file locations and another lock/unlock. Record any retained user configuration and required cleanup.

**Acceptance.** The watcher is unloaded, another transition emits no notification, and a clean reinstall can restore the tested behavior.

## Release check to repair

The required macOS `check` job passed on the [planning pull request](https://github.com/splitintech/mac-unlock-notify/pull/5). The separate [dependency-review job](https://github.com/splitintech/mac-unlock-notify/actions/runs/52817637303/job/163495025658) stopped because dependency review was unavailable for the repository. The job also reported that its Node 20 actions ran under Node 24.

Before the next release, the repository administrator should check dependency graph availability and configuration. If the project uses dependency review, enable its supported prerequisites, select compatible action versions and rerun it on a test pull request. If the project intentionally runs without this optional service, record that decision and describe the coverage the required macOS workflow provides.

**Release evidence.** Link one completed dependency comparison or the maintainer’s documented decision and the actual required-check result. The physical unlock and Slack delivery still need their own test receipt.

## Verification

- Check supported watcher flags. `zsh bin/mac-unlock-notify --help`.
- Read current lock state on the test Mac. `zsh bin/mac-unlock-notify --status`.
- Verify the installation entry point. `zsh install.sh --help`.

## Recovery and handoff

Unload the test agent and revoke the disposable webhook if it emits duplicates or targets the wrong destination. Record only event timing/status and a redacted receipt.

## Source and test references

- [install.sh](https://github.com/splitintech/mac-unlock-notify/blob/47858ad485b0b25b1c5eb70801a2c2dfa783c176/install.sh)
- [bin/mac-unlock-notify](https://github.com/splitintech/mac-unlock-notify/blob/47858ad485b0b25b1c5eb70801a2c2dfa783c176/bin/mac-unlock-notify)
- [uninstall.sh](https://github.com/splitintech/mac-unlock-notify/blob/47858ad485b0b25b1c5eb70801a2c2dfa783c176/uninstall.sh)
- [env.example](https://github.com/splitintech/mac-unlock-notify/blob/47858ad485b0b25b1c5eb70801a2c2dfa783c176/env.example)

## Implementation and qualification on 30 December

| Step | Implemented and measured | Owner acceptance |
| --- | --- | --- |
| 1. Observe the baseline | The former watcher reported unlocked when the registry reader failed. It now identifies the current user's foreground session and reports an unavailable reading with exit 2. On macOS 27.2.1 with zsh 5.9 the restricted reader returned unknown and the real macOS registry returned unlocked. A valid unlocked session can omit the lock property. | A device owner can compare the status command with the visible login window. |
| 2. Exercise transitions | The actual watcher loop made two loopback delivery attempts for two observed unlocks. Repeated unlocked readings, startup, restart and a gap in readable samples produced no extra attempts. A separate run observed the documented five-second debounce policy. | Lock, sleep/wake, unlock and log back in on a designated physical Mac. Record the event and receipt times. |
| 3. Qualify delivery | A controlled HTTP receiver accepted an unlock, returned HTTP 503 on another, and simulated a lost acknowledgement. Each failed or ambiguous event logged an unconfirmed delivery once. The next distinct unlock could still succeed. The HTTP client has bounded connection and total timeouts. | A test Slack channel owner records a real notification for a physical transition. |
| 4. Uninstall and recheck | The workflow installs the real LaunchAgent into a disposable macOS account, tests the installed command with loopback only, restarts the service, removes it, reinstalls with the retained configuration and purges it. It verifies the final service state and file permissions. | Confirm the physical lock/unlock after uninstall produces no Slack message on the designated Mac. |

The installer accepts an explicitly selected loopback test receiver. The normal Slack setup still accepts the Slack incoming-webhook URL. To repeat the synthetic checks use `python3 tests/test_watcher.py`. Use `--disposable-user` only in a dedicated graphical account without an existing installation.

The project ships shell and Python standard-library code and has no package-manager dependency manifest. The two GitHub Actions dependencies move to Node 24 implementations for checkout and dependency review. The optional native dependency comparison still requires GitHub Dependency Graph. The repository SBOM endpoint returned HTTP 404 during the baseline check. [GitHub dependency graph settings](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/enable-dependency-graph)
