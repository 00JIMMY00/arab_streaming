## 2026-12-22 — Slave history cleanup

Require fresh master authorization for each batch. Dispatch history can expire, so verify each synced snapshot against the paired master checkpoint and surviving target. Local-only templates must have no Streaming Rule. Delete parent and owned children locally to prevent lifecycle hooks from sending remote deletes. This leaves independent links and ledger records untouched and can leave dangling references.

## 2026-12-21 — Changed-field updates

Capture the opt-in setting with each rule revision. Treat absent settings as disabled. Use the event's changed top-level fields, including whole child tables, with the source winning for each changed field. Preserve the full source and persisted local snapshots for subsequent conflict checks. Require source continuity while allowing local edits in this mode.

## 2026-12-21 — Streaming capture during a document save

Fold database writes made during a save into its persisted snapshot and use the version from before the save as the update base. Preserve the early Create event on insert so later events can reference the record. Any post-insert update starts from that Create snapshot. Standalone writes retain their own capture.

## 2026-12-21 — Copy selected rows from a Master Instance

Use the checkpointed snapshot workflow for the Slave's copy table so row filters and per-row options apply, and the Master Instance stores the run's status and progress. A resumed copy uses its original row selection. A repeat copy on a previously bootstrapped connection uses the current inbound duplicate policy and skips first-time Store setup.

## 2026-12-21 — Pull existing records from the Slave

Allow a System Manager on either site to start a copy for a connected peer in either direction permitted by the published rule. Use paired source requests for preview, start, progress and run control. The source enforces its outbound rule and pairing scope and stores the run, so a Slave operator can manage the run from the Slave Desk.

## 2026-12-21 — System Settings streaming

Allow System Settings as an explicit singleton exception. Use Shared scope and Master to Slave direction. Keep the site's time zone, scheduler state and setup status local so a settings copy preserves the site's operating state.

## 2026-12-21 — Time zone at Store pairing

Initialize the new slave's system and Administrator time zones from the authenticated Store pairing before Desk setup completes. An established slave keeps its system time zone because existing timestamps were written using that zone. Report differences during Ping. Keep the built-in profiles editable under native User permissions and retain the separate password-only opt-in.

## 2026-12-21 — Ordered delivery per peer and direction

The oldest unresolved sequence blocks delivery and application across document types. Select the head before evaluating backoff. A forced push can accelerate that head only. Source sequences can have gaps because routing is selective. Never infer success from a cursor or receipt. Trade batch throughput for a single outstanding application and verify its result before advancing. The receiver prompts the sender to recheck after commit, with scheduled polling for recovery.

RMS withholds the optional draft closing link in both current and previous Closing snapshots so the next base digest still matches. Preserve historical blank POS tax currency only on the same row and account when ERPNext confirms the effective currency. Retain native submitted-document validation.

## 2026-12-20 — Dispatch recovery

When a timezone change puts the streaming cron baseline in the future, enqueue the enabled job through Frappe so a real execution restores its schedule. Respect scheduler pauses. Share the peer lock and receipt handling between automatic and manual pushes. Advance by sequence within a pass to avoid repeatedly forcing a rejected event.

## 2026-12-20

Arab Streaming owns pairing and initial copy. A Store provider opts into the wizard. Retain existing paired site configuration and wire fields to avoid relinking.

Keep generated execution identities local. Publishing service users or their Contacts can transfer unrelated privileges and block initial copy on a service dependency. Derive role grants from rule direction and dependency needs, retaining native controller checks. Existing named operator accounts keep their independent permission constraints.

## 2026-12-20 — Site execution identity

Separate credentials from execution to avoid creating a User and Contact on each key save. Provision the non-interactive site executor at installation or migration, never from a key or an authentication request. Keep the legacy key owner for revocation checks only. The same peer, branch and direction rules apply regardless of the owner. Retain native ERPNext permissions and validation under a generated role. Remove legacy runtime selection paths that granted access without an enabled rule.
