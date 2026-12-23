## 2026-12-22 — Show where deletion runs

The deletion template specifies Slave Instances as the only target. On a connected slave, Streaming Deletion Template uses the standard Frappe list with read-only records. Use Refresh from Master to update the list.

## 2026-12-23 — Attaching files no longer blocks saving

Uploading an image or file to a synced record no longer fails with "has been modified after you have opened it".

## 2026-12-22 — Slave history cleanup

System Managers can set retention in days on the master. Linked rules expire verified copies on participating slaves. Local-only templates cover unsynced history such as print jobs. Review linked documents before enabling permanent deletion.

## 2026-12-21 — Changed-field updates

You can now enable **Update Changed Fields Only** on each Streaming Rule. For example, a change to a POS Profile's Print Format can preserve the store's Receipt Printer. The checkbox starts unchecked. A changed child table is replaced in full.

## 2026-12-21 — Document save sync conflicts

Fixed sync conflicts caused by updates made during the same save, including ERPNext setting a new Customer's primary Contact.

## 2026-12-21 — System Settings streaming

RMS can publish System Settings from the master to a connected slave. Changes to each site's time zone, scheduler state and setup status stay local.

## 2026-12-21 — Time zones on paired stores

Update both peers before pairing a new Store. The new slave starts with the master's site time zone. On an existing slave, **Master Instance → Connection → Ping** reports a site time zone difference. The local Administrator can set a personal time zone in **My Settings**.

## 2026-12-21 — Ordered event delivery

Version 0.2.21 processes one event at a time in each direction for each peer. A delivery receipt means the receiver stored the event. Newer events wait until the receiver reports Success, Skipped or Ignored. Network interruptions, retry delays, failures and unavailable results hold that queue. The scheduler retries automatically.

Resolve the oldest error first. **Push Pending Events** can retry the oldest undelivered event immediately. For a delivered failure, correct the cause and use **Retry Now** on the receiving Capture Event. **Ignore** permanently skips that change and can leave later invoices or closings without required data. Review dependencies before using it.

Upgrade both peers and the RMS cashier session controller together. Draft POS closing links stay local until the session closes. Submitted POS Invoice updates preserve a blank tax currency when consolidation supplies the matching account currency. Existing pending captures drain in sequence. Review previously ignored or out-of-order changes separately.

## 2026-12-20 — Dispatch recovery

Version 0.2.20 checks the streaming retry schedule after setup, migration and during background delivery. Keep the Frappe scheduler and workers running. After a network outage, the next minute scan retries eligible events.

On a slave, System Managers can use **Dispatch Event → Push Pending Events** to queue an immediate push to connected, enabled masters. As of 0.2.21 it retries only the oldest outstanding dispatch for each peer, regardless of list filters. Delivered events with application errors need attention on the receiver.

## 2026-12-20 — Instance Keys and Streaming Rules

Version 0.2.19 separates credentials from service accounts. Run site migration on both peers. As Administrator, save an enabled Instance Key, then use **Show API Secret**. Creating, changing or revoking keys creates no User, Contact or role. The old User selector is hidden. Existing credentials stay valid subject to key status and legacy owner revocation.

Each installation provisions one non-interactive service identity during installation or migration. The engine derives its grants from enabled Streaming Rules. Native document checks still apply. Setup and pairing use this identity without asking for an execution user. Unused generated key logins are disabled when safe. Review previously active identities separately.

Configure DocType, branch, direction and conditions in **Streaming Rule**. Old connection rows and export selections cannot independently authorize a root record. Related records and required dependencies remain subject to their existing checks. Review queued events from legacy installations before upgrading because new deliveries require a published rule.

## 2026-12-20 — Store setup and local service accounts

Version 0.2.18 owns the Store wizard and branch copy. Upgrade both sites and remove the former consumer wizard hooks together. On a fresh Slave select an available Store and choose **Connect**. Review the master’s Streaming Rules, then use **Sync Branch** in Master Instance. This enables ongoing streaming and copies eligible reference and customer records. Shared rules can include records from other Stores. Use **Resume Branch Sync** for an interrupted copy.

Administrator-owned keys and Store receivers use local service accounts. Their generated roles follow enabled rules and dependency requirements. Extra roles on these generated identities are removed during provisioning. Ordinary named accounts retain their own permission checks. Service Users and their Contacts are excluded from replication. Migration skips pending legacy service captures and preserves history. Review any service accounts already imported before disabling them.

## 2026-11-16 — Business target selection for installed apps

Version 0.2.17 lets an installed app provide connection targets. RMS presents
Store only, resolves its transport scope on the authenticated master, and shows
the connected Store in both peer forms. Plain ERPNext installations keep Branch
selection. Providers authorize their business resource before pairing; the native
pair identity, uniqueness, generation, replay and operational scope guards stay
in place. The Store provider manages its backing scope automatically and keeps
existing pair identities. New wire endpoints remain restricted to authenticated
streaming credentials; Desk link actions keep the existing operator checks.

## 2026-11-16 — Query branch ownership without displaying an error

Version 0.2.16 adds `can_operate_branch` for selector filtering. It returns a
boolean without calling frappe.throw or leaving a server message on successful
requests. `assert_local_branch_writer` uses the same decision and still rejects
operational calls to a paired Slave branch on the Master, or another branch on
a Slave. Pausing transport does not change ownership. RMS uses the query for
its POS/Kitchen selectors and local cashier-session checks.

## 2026-11-16 — Explicit Administrator password synchronization

Version 0.2.15 adds a separate password-only opt-in for Administrator. Enable
`arab_streaming_sync_administrator_password` with JSON value `1` in both sites'
site configuration, alongside the enabled shared User rule's Include Passwords.
The usual User condition may continue excluding Administrator and Guest. Only
the Administrator password is synchronized from Master to Slave; its profile,
roles, API credentials and integration identities remain local. The receiver
must advertise this capability before delivery. Changing the password invalidates
the Slave's Administrator sessions. Guest is always excluded.

New paired receivers are seeded with current eligible passwords after their
registration commits, so an unchanged password already delivered to another
Slave is also delivered to the new one. Seeding is addressed to that receiver
and is discarded if its pairing generation changed before the job runs.

Native consumer cancellation can also checkpoint an existing companion movement
against its original addressed Cancel event. Permissions, source-base conflict
checks, backlinks and native ledger reversal still run. This supports a parent
that must cancel its own movement while its active backlink would otherwise
block the movement's earlier event. No second movement is created.

## 2026-11-16 — Preserve verified native financial defaults and closing reference identity

Version 0.2.14 preserves an existing posted Item Group when an older source item
snapshot leaves that read-only classification empty for the same Item. Financial
fields still pass native update-after-submit checks. POS closing invoice-reference
rows retain their local IDs only when the invoice link and every other row value
are identical; changed amounts, dates or associations are not ignored. This allows
already-applied native closing dependencies to converge without overwriting a
newer state or weakening general conflict checks.

## 2026-11-16 — Apply native post-submit financial metadata narrowly

Version 0.2.13 handles Sales Invoice status and POS Invoice status/consolidated
invoice through a narrow adapter. The ordinary native financial save still checks
immutable accounting fields, links, permissions and amounts. Only validated native
status metadata is staged and then written through Document.db_set. Consolidation
links must reference a readable Sales Invoice in the same Company containing this
POS Invoice. No global ignore_update_after_submit flag is used and no ledger rows
are copied or reposted for a status-only update.

## 2026-11-16 — Keep localized tax rendering local

Version 0.2.12 excludes other_charges_calculation (native localized tax-breakup
HTML) from transaction snapshots. Actual tax rows, rates, totals and financial
controller validation remain unchanged. Legacy immutable events may still contain
the HTML; the local adapter discards only that derived display field. Prior local
checkpoint digests can be recognized including their old rendered field, without
accepting an unrelated business-data change. This prevents locale/currency-symbol
HTML differences from blocking native updates after submission.

## 2026-11-16 — Recover native User contact row normalization safely

Version 0.2.11 accepts an otherwise identical User Contact whose only differences
are generated phone/email child row IDs. All actual values, user identity, link
ownership and other fields must still match; real content conflicts remain blocked.
Password fetch authorization also checks the current pairing generation, and an
unchanged password hash replay leaves existing receiver sessions intact. Queued
User contact replay requires its persisted connection to remain linked.

## 2026-11-16 — Invalidate provisioned permissions after commit

Version 0.2.10 clears provisioned DocType/user permission caches again after the
permission transaction commits. Concurrent workers can otherwise cache the old
committed metadata during policy publication even though the new grants are
visible in the database. Immediate local invalidation is retained. No broader
roles or permission bypasses are granted.

## 2026-11-16 — Capture native db_set and explicit consumer SQL updates

Version 0.2.9 captures transferable changes made through Document.db_set using
before_change/on_change, retaining the original document and transactional source
fence. Unchanged values and the normal save/on_change sequence do not create
extra dispatches; local-only fields do not activate ownership checks. Consumers
that deliberately use raw SQL can call outbox.notify_persisted_change(before_doc)
after their authorized write and before commit. Arbitrary external SQL writes do
not generate model events. The notifier does not grant business write authority.

## 2026-11-16 — Opt-in central User passwords and transaction identity fixes

Version 0.2.8 adds Master-to-Slave User password synchronization when the User
rule's Include Passwords option is enabled. Both peers must be upgraded. Password
changes create ordinary addressed Dispatch/Capture Events containing only an opaque
version reference. Hashes are stored encrypted in protected versions and fetched
only for the addressed event over the existing verified, authenticated transport.
Plaintext passwords, API keys, reset tokens and sessions are never replicated.
Administrator, Guest and integration identities remain excluded. Receiving a new
password clears that user's Slave sessions. Native User saves are captured
immediately; a bounded agent scan also detects native password-reset/Auth updates.

Native fixed transaction counters without a naming_series field now include
Branch and writer partitions. This prevents POS Opening/Closing identity clashes;
existing records and immutable failed events are not renamed or overwritten.
Queued native User contact maintenance restores its origin from persisted replica
state, suppresses echo and checkpoints its local normalization. Posted flags cannot
establish this authority.

## 2026-11-16 — Branch writer guard for interactive applications

Version 0.2.7 exposes `ownership.assert_local_branch_writer(branch)` for consuming
applications. A paired Master cannot operate that Slave's branch; a Slave can
operate only its paired branch. Pausing transport or disabling a peer does not
transfer branch ownership. Unlinking does. This guard does not grant replay
permissions or change rule configuration. Consumers must call it at their
interactive operation boundary. User passwords remain local under the current
protocol; a password-only change intentionally emits no business Dispatch Event.

## 2026-11-15 — Preserve built-in identity references locally

Version 0.2.6 retains Links to Administrator and Guest without freezing their
protected User records as dependencies. Every Frappe site already has these
identities; ordinary users still follow the configured dependency behavior.
This avoids demanding access to the protected Administrator record during a
business snapshot. Source business permissions and native target validation stay
in effect.

## 2026-11-15 — Batch internal export snapshot artifacts

Version 0.2.5 writes the internal Streaming Snapshot Item artifacts in small
batches under the existing system-write context. Business documents still pass
ordinary source read checks and native receiving controllers. Canonical payloads,
file/protected references, identities, digests and the enclosing transaction remain
unchanged. Resolve each row's rule once while the source policy fence is held.
This reduces snapshot preparation overhead without extending its work budgets.

## 2026-11-15 — Avoid exporting preserved receiver definitions again

Before the first export request, a copy run freezes the existing receiver names
for Preserve Existing rows. The master applies them only as additional exclusions
inside the already-authorized selection; Update rows cannot use this exclusion.
The baseline is persisted before the request, remains unchanged on Continue and
does not count as an operator configuration edit. Source graph traversal allows
up to the same 10,000-record scale as roots while retaining depth, byte and time
bounds. Company scaffolds still receive their full Update snapshots.

## 2026-11-15 — Packaged app images during synchronization

Version 0.2.3 accepts `/assets/<installed-app>/...` images after validating that
the path stays inside the app's public directory and the file exists. The receiver
checks its own installed copy and retains the URL; no File upload record or
network download is needed for images shipped in the app release. Uploaded-file
hash transfer and verified HTTPS references keep their existing behavior.
Traversal, unknown apps, missing files and symlinks outside public stay rejected.

## 2026-11-15 — Administrator-owned Instance Keys

Instance Keys may now be owned by Administrator. A dedicated enabled identity is
created automatically for each such key, with the existing rule-scoped execution
permissions. Wire authentication and pairing use that identity; credentials remain
limited to the explicit streaming wire methods. Guest owners and disabled users
remain rejected. Existing non-Administrator keys retain their owner identity.

## 2026-11-15 — Arab Streaming is available in RMS

Installed Arab Streaming on the RMS site and made its workspace available in Management. The requested installation chain is Frappe, ERPNext, Arab Streaming, then RMS. Verified the site's startup/catalog reads and preserved existing business records. No connection, execution key, branch selection or data rule was created; synchronization becomes an operational configuration step after the intended master/branch arrangement is supplied.

## 2026-10-30 — Contacts and addresses now follow customer changes

Deployed the linked-record fix to both sites and repaired the existing missed associations. Contacts/addresses added after the customer, subsequent edits, removed links and normal deletion/renaming now enter the synchronization workflow automatically, including multiple non-primary contacts. Fixed the circular dependency failure and false conflict checkpoints. Shared links and independent local edits retain their safeguards. All 88 automated tests passed, and a temporary live customer completed automatic add/edit/delete verification and cleanup.

## 2026-10-29 — Import button and simpler upload flow

Fixed the client busy state that kept Import Customers disabled after successful validation: use native async/await with try/finally around Frappe's jQuery-style request promises. Removed the separate Validate action and confirmation dialog; uploads validate automatically and Import directly starts the reviewed job. Default changes trigger automatic revalidation. Moved detailed field guidance into an expandable section. A client regression harness verifies ready-state enablement, actual click dispatch, success display and control recovery with Frappe-style thenables. Node syntax check passed. Backend validation, atomicity, duplicate protection and background bulk processing are unchanged.

## 2026-10-29 — Bulk customer import

Added the master Customer Import Tool with original Excel template download, private upload, validation, three phone contacts and two addresses. Removed the initial 500-row restriction at the user's request. Validation and import now run in background jobs. Eight isolated tests pass, including creation of 501 customers in one import.

# Arab-ERP Streaming updates

## User synchronization — 2026-10-29

User records can be selected in Streaming Rules and copied in either configured direction, using Shared scope for centrally shared accounts. Missing linked Users are included in new immutable dependency manifests and fetched through the existing dependency path. Normal User validation and installed Role references apply; this does not publish Role definitions or User Permission records.

User identity, enabled state, profile fields and role assignments are synchronized. Passwords, API credentials, password-reset tokens, social login identities, mailbox settings and login/session history stay local. Synchronization sends no welcome email. Existing target credentials remain unchanged. Existing failed events retain their original frozen manifests; an older missing User must be copied separately before retrying that event.

## Branch fields and shared references — 2026-10-29

A Branch Link field can exist on a Shared reference DocType without changing its routing. When fetching a dependency from an enabled Shared rule for the paired Branch, the reference stays Shared even if that rule's normal event direction is the reverse direction. Ordinary root events still require their configured direction; Branch-scoped dependencies still require the authenticated Branch.

For existing Branch-scoped records, fill the configured Branch before previewing a copy. Adding the field does not backfill historical records. Submitted records may need an administrator to assign the initial Branch without reopening the transaction.

## Copy existing records in either direction — 2026-10-29

To pull from the master using the connection's copy table, open **Master Instance → Copy Existing Records** on the slave. Save the rows and their filters, check the rows you want, then click **Copy Existing Records**. With no rows checked, confirm whether to copy all saved rows. Follow **Existing Records Copy Progress** on the **Connection** tab. **Skip If Exists** preserves existing destination records for that row. Each selected DocType needs an inbound Streaming Rule for the connected Branch.

The **Streaming Rule** form can also start a copy in either direction allowed by that rule. Run a copy again whenever needed after the previous run finishes.

**Preserve existing records** is the default. **Follow rule** uses the rule's configured duplicate policy, including Update when explicitly selected there. Recent runs and an **Open Copy Run** link show progress on the source site. **Complete** requires confirmed receiver outcomes; queueing alone is Waiting. Inspect Copy Events for failures and retry the existing capture after correcting the cause. Resume continues a failed source scan; Stop stops scheduling more records, while already queued events continue.

Records are processed in small batches through the existing delivery engine. Source documents are read as their batch runs and are not re-saved just to trigger sync. Saved Branch/conditions and normal business validation apply. Copying does not create missing POS sessions automatically or fix a failed invoice validation.

## Event status and retry — 2026-10-29

- **Delivered**: the other site stored the event; application is still pending or its result is unavailable.
- **Applied**: every destination confirmed successful application. **Failed**: a receiver rejected application; open the event to read its error. Skipped/ignored/partial outcomes stay explicit.
- On a failed **Dispatch Event**, use **Refresh Receiver Status**, inspect the receiver error or **Open Receiver Event**, then **Retry on Receiver** after fixing the cause.
- On the receiving **Capture Event**, use the primary **Retry Now** action. It requeues the same event immediately; normal automatic retries also continue with backoff.
- Retry does not repair missing setup, change a frozen snapshot, bypass validation, or duplicate an invoice. The page shows when receiver status was last checked; refresh after a retry to see the result.

## 2026-10-28 — Customer setup check resolved

Matched the missing Customer custom Branch field on the slave. The server-side configuration check now returns Ready. Direction remains Master to Slave; no Customer records were copied by this repair.

## 2026-10-27 — Customer selector fixed

Fixed premature candidate pagination that hid Customer and other valid business DocTypes. Verified Customer and Customer Group appear in the actual master rule dropdown; a focused isolated search regression passes. Reload the form and select Customer. No new rule was saved and no Customer records were copied by this fix.

## 2026-10-27 — Essential dynamic release 0.2.0

Implemented metadata-driven Streaming Rules, three directions, Branch accounting/inventory dimensions and routing, generic lifecycle execution, authenticated peer push and one-second agents. Connection screens now show central rules instead of editable outgoing child tables. Verified 46 isolated tests plus real HTTPS child/file/Both/invoice lifecycle checks. Ten Branch recipient routes and forged-Branch rejection passed. The user explicitly narrowed the immediate delivery to essentials; the broader load/fault/bootstrap certification is not a completion claim. Deployed version 0.2.0 and completed migrations on both current servers. Supervised agents are active. New UOMs were automatically created successfully in both directions; UOM is configured Both/Shared without name filters for the test Branch. Sales Invoice is selectable and its test-Branch Both configuration passes Test Configuration. Live business invoice posting remains to be tested with compatible prerequisites. See PROGRESS.md for observed evidence.


## 2026-10-27 — Dynamic multi-branch plan replaces fixed catalog expansion

The user clarified the intended workflow: choose business DocType, direction and branch scope in the app; ten or more branches exchange their own transactions with one master; background delivery takes seconds under normal conditions. Current fixed selectors, minute polling and catalog-only execution do not deliver this. Branch is paired on connections but not enforced on business routing, and no Branch accounting dimension is configured on the current sites.

Prepared docs/DYNAMIC_BRANCH_SYNC_PLAN.md with eight implementation gates and concrete generic-document, invoice/ledger, ten-branch isolation, latency and recovery tests. No runtime behavior changed in this planning turn. The prior catalog tests and live results are retained as partial evidence, not multi-branch completion.

## 2026-10-27 — Item can now be configured and synchronized

Implemented and deployed Item catalog support to both servers, including UOM conversions, barcodes, Brand and variant/template/attribute dependencies. Item is already saved in the master connection's Send to Slave table with blank Conditions, so future master Item saves queue automatically. The old generic adapter error now lists the supported types; connection selectors suggest only implemented types.

Verified a selected existing Item through initial copy and a new Item through automatic background delivery. All 35 isolated tests pass. Item creation helpers do not create stock ledgers or independent prices on the receiver. Images/files, price replication, stock quantities and broader financial/transaction adapters remain unfinished. Older Items require an explicit initial-copy selection; adding an outgoing rule affects future saves.

## 2026-10-27 — Working UOM/Item Group synchronization on both servers

Deployed reference-data connection, copy and background event processing to the master and the contabo1 slave. Link/Ping, initial Sync/Continue, Fetch/Execute and event retry/ignore actions now exist. Initial copy completed at 100% for the selected test scope, including the user's testuom. That UOM is present on the slave.

Removed the master UOM name filter that previously excluded new names. Future master UOM saves now queue automatically for this slave. A new UOM and an update made after bootstrap both arrived successfully through background processing without manual Sync/Fetch. Reverse UOM and Item Group scopes remain named tests. Form tabs now say Send to Slave, Send to Master and Copy Existing Records; table help explains blank Conditions versus named filters. See docs/USER_GUIDE.md for click steps.

The latest isolated suite passed all 30 tests. Financial/stock adapters, files/secrets/series bootstrap, complete fault/load acceptance and some recovery/configuration actions remain under development. This delivery is the reference-data phase; 100% copy means the selected rows finished, not that every site record or app feature is synchronized. Earlier entries below are historical.

## 2026-10-27 — Foundation implementation

The app now has its core connection, configuration and event schemas, plus protected durable state. Settings and Branch participation are explicit. Instance Keys use generated 15-character credentials, encrypted Password storage and Administrator-only create/delete/reveal guards, including Frappe's generic password endpoint.

Fresh installation, repeated migrations and all 23 focused tests passed on each of two isolated ERPNext v15 sites. The working master has not been migrated or configured, and no services have been restarted. Sharing the source checkout does not mean the new schemas have been deployed to the master.

Synchronization remains under development. Authentication, Link/Ping, initial copy, both event directions, business adapters and real separate-server acceptance remain pending. No business data has been synchronized by this implementation.

## 2026-10-27 — Instance Key credential display

Added an Administrator-only **Show API Secret** button to saved Instance Key forms. It displays the Access Key and API Secret in a temporary dialog, clears the secret on close, and uses the existing protected server method. No credential regeneration or permission change is involved.


## 2026-11-15 — RMS prepared for future branch connections

Prepared 58 editable RMS rules (41 master-to-branch, 12 branch-to-master and 5 bidirectional), connected its three Store definitions to Branch identities, and supplied 46 initial-copy suggestions for a new branch. Transport, site role, peers and credentials remain unconfigured. Arabic documentation includes every setting's 1/0 meaning and a comparison of 103 reference document types. The reference source was read only; RMS implementation is independent.

Application routing preserves branch ownership without adding fields to every transaction. Replica checks retain original POS states/rounding and prevent duplicate waste/expense movements or invoice consolidation. Security approvals, print queues and generated records stay local. Verified 127 focused read-only/mocked tests, 138 operational scope checks, rule directions/idempotence, unchanged business/ledger counts and the current RMS site's HTTPS health. A real branch connection and two-site financial acceptance have not been tested.

## 2026-11-15 — RMS first-run dependency support

Arab Streaming 0.2.1 includes the existing RMS routing compatibility changes and
an optional-link deferral hook for authenticated consumer bootstrap. Optional
cyclic Store references are restored inside the item transaction with normal
validation. The RMS app supplies the role-selection/connection UI and company
bootstrap; installing the engine alone does not activate a site or pair a branch.
