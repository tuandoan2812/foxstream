# Automatic compatibility trials

The launcher records a context for both NSW1 and NSW2 before `Native.start`: title/program, every packed module build ID, pack version, CPU/Android, GPU vendor/device, numeric driver ID/version, driver capability facts, host/app/shader version, and a digest of the effective settings. This uses the existing readiness probe and pack build rows. It does not assume the NSW1 backend already fixes every unknown game.

## Player flow

Open a game's settings, **Game → Automatic compatibility**. The default is **diagnostics only**, even if a rule matches an error. After the game has run once, stop it and choose **Actions → Try a fix for this game on the next Play** to authorize one trial for that exact context. The request is consumed on that Play, including when no rule matches; it cannot silently authorize a later run. A changed build, driver or configuration does not inherit it. Old automatic-enable preferences are ignored.

A failed or inconclusive trial requires a new request; the next candidate never starts automatically. Three distinct candidates at most are tried per exact context. Only a setting explicitly confirmed correct may be reused automatically for that same context. **Use original settings: diagnostics only** cancels a pending request and removes the saved setting without editing the player's own preferences. There is no automatic restart loop.

Stop after at least 20 seconds of visible play, return to that entry, select **Actions**, and confirm that the picture **and gameplay** are correct. Frame progress alone never approves a fix. A short stop is inconclusive; another trial still needs another request. A previously confirmed setting survives a short clean run. A crash, device loss, reappearance of the targeted symptom, or explicit negative verdict rejects the setting; an interrupted trial is rejected before the next host start. A confirmed setting is also revoked after failure. Reset clears only this context's trial history, after the game has stopped.

The diagnostic report can be copied locally. It includes bounded shader keys and unsupported function names, rather than log paths or arbitrary environment contents. No report is uploaded or sent to a model. Existing full game logs and exit notices remain available.

## Rules and OTA

`android/app/src/main/res/raw/compat_rules.tsv` is a versioned, bounded data table, distributed through the existing APK signing/update workflow. No new remote fetch, signing scheme, source sync, provider or workflow is introduced. A malformed table disables trials as a whole; original settings remain in use. Rule contents are hashed: changed rules do not inherit the confirmation of old ones.

The first catalog contains only three diagnostic candidates, referring to `docs/env_switches.tsv`:

| Evidence from the previous matching run | Candidate | Scope |
| --- | --- | --- |
| Compute dispatches missed their asynchronous compile deadline | `DM_VK_CS_ASYNC=0` | Only if asynchronous compute was enabled |
| Graphics draws missed their pipeline deadline | `DM_VK_PSO_DROP=0` | Only if dependency-sensitive dropping was enabled |
| A pipeline allocation returned out-of-host-memory | `DM_VK_PSO_ASYNC=0` | Only if background compilation was enabled; experimental reduction in concurrent allocation pressure |

These are trials of documented conservative behavior, not proof of the cause of a particular game's wrong picture. A rule whose setting is already zero is not tried. Any explicit Advanced/env.txt/game environment setting wins; it is never silently overwritten. Two of the initial rules will therefore usually be diagnostic only, since their switches default to zero and manual overrides are protected. The third can replace the launcher's automatic background-compiler default when matching evidence exists. Unknown crashes, unknown opcodes and a black screen alone have **no automatic patch**.

Only the three whitelisted zero-valued switches are accepted. There is no downloaded code, address write, arbitrary environment assignment, cache deletion, profile mutation, driver installation or save manipulation. Adding actual game-code patches needs a separate reviewed implementation with exact Build IDs and expected-byte validation; this feature does not perform them.

## State and recovery

`filesDir/compatibility/` holds bounded Properties records keyed by SHA-256 context, one last-context pointer per title, and a cross-process lock. Atomic replacement and fsync persist transitions before host start. The settings digest includes paths only as hashed input, never as report fields. Rule overrides exist only in the new process environment; rollback means not applying them on the next start, without restoring or editing user preferences or saves.

The existing Activity log loop gathers bounded evidence and foreground frame-progress samples. Activity recreation keeps the session; background time and a long scheduling gap do not count as validation. Stop finalizes the record before the process exits. An unhandled process death leaves `running`; the next launch rejects that active rule before choosing anything else. Interrupted records are not labelled as a diagnosed native crash, because Android may have killed the process for another reason.

## Validation

`python -m unittest dm.tools.tests.test_android_compat_trials` compiles the pure-Java engine with warnings as errors and tests identity isolation, NSW1/NSW2 routing, rule parsing, unknown-case refusal, manual precedence, bounded attempts, interruption/crash rollback, negative visual verdicts, repeated symptoms, short/background runs, explicit confirmation and reuse. Android APK assembly checks lifecycle/UI/resource integration. Actual game trials require separate device validation; a successful build or JVM suite does not establish game compatibility.
