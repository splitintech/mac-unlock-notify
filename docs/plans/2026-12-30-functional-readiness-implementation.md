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

### Release check results

- The required macOS `check` job ran the four watcher cases and passed the real LaunchAgent install, restart, uninstall, reinstall and purge steps on a hosted Mac at `8644e92`. The action pins below require another run of the same job on the updated pull request head. [Hosted macOS result](https://github.com/splitintech/mac-unlock-notify/actions/runs/52844584684/job/163586514915)
- The native dependency-review job at `8644e92` received HTTP 403 from GitHub's dependency comparison API. The repository SBOM endpoint returned HTTP 404. The native job and its high-severity failure threshold are still configured. The repository administrator owns confirming Dependency Graph eligibility and rerunning native review after enabling it where supported. [Dependency review job](https://github.com/splitintech/mac-unlock-notify/actions/runs/52844584672/job/163586512846) · [GitHub dependency graph settings](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/enable-dependency-graph)

### Independent dependency comparison on 30 December

The installed app uses macOS tools and the Python standard library. The repository baseline `c0285d3` and the implementation contain no package-manager manifest. The compared external dependencies are the two Actions used by the workflows. The audit resolved the existing major tags and the candidate release tags to full commits, downloaded `action.yml`, `package.json` and `package-lock.json` into separate empty directories, and ran `npm audit --omit=dev --ignore-scripts --registry=https://registry.npmjs.org --json --audit-level=high` against each declaration and lockfile. This uses the official npm registry's available advisories without installing the upstream packages. The review also inspected the Actions' shipped bundles and the dependency-review source map. [npm audit documentation](https://docs.npmjs.com/cli/commands/npm-audit/)

| Workflow dependency | Exact comparison | Production-declared lockfile results |
| --- | --- | --- |
| `actions/checkout` | [`v4` (`11d5960`)](https://github.com/actions/checkout/tree/11d5960a326750d5838078e36cf38b85af677262) to [`v6.1.0` (`d23441a`)](https://github.com/actions/checkout/tree/d23441a48e516b6c34aea4fa41551a30e30af803) | Node 20 to Node 24. All 32 package paths retain their exact versions and integrity entries. The audit reported two high package findings in both builds, for `undici` 5.29.0 and `@fastify/busboy` 2.1.1. The distribution contains both packages. |
| `actions/dependency-review-action` | [`v4` (`2031cfc`)](https://github.com/actions/dependency-review-action/tree/2031cfc080254a8a887f58cffee85186f0e49e48) to [`v5.0.1` (`bbc44d1`)](https://github.com/actions/dependency-review-action/tree/bbc44d14a204704ccc493733616cd1e93a0321ec) | Node 20 to Node 24. Package paths decreased from 502 to 495. The audit reported 11 high and two critical package findings before the upgrade and three high and one critical afterward. The shipped source map includes `undici` 6.29.0 and `zod` 3.24.1. The other two flags, `http-cache-semantics` 4.1.1 and `cross-spawn` 7.0.6, are in the production-declared lockfile and do not appear in the Linux job's action source map. |

Dependency Review changes five direct versions. The shipped source map includes `ansi-styles` (6.2.1 → 6.2.3), `semver` (7.7.4 → 7.8.6), `spdx-expression-parse` (4.0.0 → 5.0.0) and `yaml` (2.8.1 → 2.9.1). The source map contains no `ts-jest` modules (29.4.1 → 29.4.15). None of those five direct updates added a high or critical advisory. Both Actions still have high findings in their bundles. The public GitHub Advisory Database query for the two Action package names returned no Action-level advisories at the time of the comparison. [Dependency Review bundle source map](https://github.com/actions/dependency-review-action/blob/bbc44d14a204704ccc493733616cd1e93a0321ec/dist/index.js.map) · [GitHub Advisory Database](https://github.com/advisories)

The initially tested checkout `v7.0.1` (`3d3c42e`) removes the `busboy` package and upgrades five remaining direct dependencies. Its `undici` 6.27.0 adds two high advisory IDs absent from the baseline. Checkout is pinned to the official Node 24 `v6.1.0` release. Both selected Actions retain pre-existing high advisories and the lockfile comparison shows zero added high or critical advisory IDs. The audit still exits nonzero at the high-severity threshold. [Checkout v7.0.1](https://github.com/actions/checkout/tree/3d3c42e5aac5ba805825da76410c181273ba90b1) · [GHSA-rfgv-xxqx-mfg5](https://github.com/advisories/GHSA-rfgv-xxqx-mfg5) · [GHSA-xjj6-f33q-929c](https://github.com/advisories/GHSA-xjj6-f33q-929c)

The utility maintainer owns checking subsequent official Action releases for bundled fixes, repeating the package and advisory comparison against the pinned versions, and rerunning the required Mac job before a release. Track checkout's `undici` and `busboy` findings and Dependency Review's `undici` and `zod` findings with the upstream dependencies. The lockfile-only findings remain visible in the audit. [undici advisory](https://github.com/advisories/GHSA-qrxm-fqhp-jwvm) · [busboy advisory](https://github.com/advisories/GHSA-x8mw-p69m-v3mx) · [Zod advisory](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) · [http-cache-semantics advisory](https://github.com/advisories/GHSA-f27v-pv5m-c5g6) · [cross-spawn advisory](https://github.com/advisories/GHSA-ghv9-86vm-4v8m)
