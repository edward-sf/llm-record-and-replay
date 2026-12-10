## Summary
<!-- Briefly describe what this PR changes and why. -->

## Linked Issue
<!-- Use `Closes #<number>` for the sub-issue this PR completes, or `Refs #<number>` if a later PR will complete it. -->
Closes #

## Type of Change
- [ ] `feat` — New feature or capability
- [ ] `fix` — Bug fix
- [ ] `docs` — Documentation only
- [ ] `refactor` — Code change without behavior change
- [ ] `test` — Tests or fixtures
- [ ] `ci` / `chore` — Tooling, CI, or repo maintenance
- [ ] `security` — Security hardening or vulnerability fix

## Testing & Verification
<!-- Describe how you tested these changes (unit tests, integration tests, manual verification). -->
- [ ] Added/updated automated tests
- [ ] Verified locally

## Project Invariants (check all that apply)
- [ ] Replay-only mode still blocks the network and fails on an unmatched request (invariant 1)
- [ ] Every cassette write passes through the redacting serializer (invariant 2)
- [ ] Replay does not depend on the clock, randomness or ordering (invariant 3)
- [ ] The matcher still compares the whole JSON body (invariant 4)
- [ ] Assertions and the diff call no model API and download nothing (invariant 5)
- [ ] Cassettes load safely and existing ones still replay (invariant 6)
- [ ] No secrets or real personal data in code, cassettes, fixtures or logs (invariant 7)
- [ ] N/A (docs or chore only)
