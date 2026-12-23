## 2026-12-22 — Use the native slave template list

Replaced the custom table with standard Frappe records on the slave. The daily job and Refresh from Master update the list. Cleanup still requests live batch approval. Python lint and JavaScript syntax passed locally.

## 2026-12-23 — Fix "modified after you have opened it" on attach (0.2.24)

The File `on_update` hook saved the attached document again, so the open form's next save was rejected. An unchanged save publishes no event, so the hook is removed. Attachment fields still stream when the document itself is saved. Reproduced on a local master site before the change and verified fixed after it.

## 2026-12-22 — Show active policies on the slave template list

Added a read-only view to the Streaming Deletion Template list on slaves. It reads the same live master policy as the Master Instance dialog. The master retains the standard editable list. JavaScript syntax, Python lint, and the list rendering test passed locally.

## 2026-12-22 — Show slave deletion policies

Clarified Sync Direction and the slave-only deletion target on the master forms. Added a read-only view of current master authorizations on the slave Master Instance form. All 44 focused tests passed locally. Verified the view returns the seven-day plan with a mocked paired response and rejects calls on a master. Checked both edited JavaScript files and the Streaming Rule JSON. Pulled 0bc18c5 on x1, reloaded the Streaming Rule metadata and refreshed the web workers. HTTPS ping and all 44 focused tests passed on x1. The live paired response returned the seven-day Print Dispatch Job policy. A JavaScript check using that response rendered the policy as Authorized in the slave dialog. GitHub Actions run 51081245011 stopped during MariaDB client installation before tests.

## 2026-12-22 — Slave history cleanup

Added templates, the optional Streaming Rule link, daily batch cleanup and authenticated master checks. The development master migration completed. All 44 focused tests passed locally, along with Python lint on the edited engine files and the Streaming Rule JavaScript syntax check. Verified a rule link in a rolled-back transaction. All 50 sampled slave POS Invoice snapshots matched paired master checkpoints with existing targets. No invoice policy was enabled. Pulled Arab Streaming 3f812db and RMS 4a75192 onto the development slave and migrated. Verified the paired master returned only the print template. A rolled-back test expired an old Submitted job and preserved recent, Printing and Failed jobs. All 56 existing jobs remained. Recycled slave workers and web processes, checked both HTTPS pings and verified a successful long-queue run. The first slave test run had a mocked document lookup error and the repeat passed all 44 tests. Isolated the clock from the mocked lookup. GitHub Actions run 51073281191 failed during MariaDB client installation before tests. No production rollout or million-row load test.

## 2026-12-21 — Changed-field updates

Added the per-rule checkbox and set RMS rule defaults to full-document updates. All 55 focused engine, bootstrap selection and RMS policy tests passed locally. Ruff passed for the edited engine files. An in-memory trial on the development slave found a missing Print Format. With a temporary dependency, only the profile's print format changed. Verified rollback. Deployed Arab Streaming edfc967 and RMS f5cfbc4 to the development master and slave. Both migrations completed. Recycled web processes and workers, checked HTTPS ping on both sites and verified the checkbox defaults to unchecked with zero rules opted in.

## 2026-12-21 — Document saves with database writes

Capture the final persisted snapshot when a document save also writes fields through `db_set()`. Added regression tests for an existing record and for writes during insert, and retained coverage for standalone `db_set()`. All 42 focused engine and RMS policy tests passed locally. A broader run passed 58 of 59 tests. The remaining related-record test failed ERPNext's primary Contact link validation with both the previous and updated capture hooks.

Pulled the fix on the development Slave and recycled its web process and workers. All 42 focused tests passed there. A native Customer insert produced one Create and one Update with the Create snapshot as its base. The check rolled back the test record and events. The Slave's HTTPS ping passed after the reload.

## 2026-12-21 — Copy from the Master Instance table

Changed the Slave's **Copy Existing Records** button to start a copy from the checked rows in its saved table, or all saved rows after confirmation. The button opens **Connection** and refreshes the existing copy progress, status and row counts. Resume uses the original selection. Repeat copies preserve first-run setup state and honor the row's filters and the inbound rule's duplicate policy.

Deployed to the development Master and Slave and verified the form metadata and HTTPS health checks. Twelve focused Python tests passed. A JavaScript test verified both selection paths and the switch to the Connection tab. On `8om95193hj`, the saved System Settings row queued at 0%, reached 99% while processing, and completed at 100%. The live test preserved the existing record and left the saved selection and System Settings values unchanged.

## 2026-12-21 — Pull existing records from the Slave

Enabled Master-to-Slave copies from the Slave Desk. The Slave's Master Instance opens enabled inbound rules, and the copy dialog uses the paired Master for preview, start, progress and resume. Deployed matching changes to `retail-dev3-master` and `retail-dev3-slave`, refreshed the form metadata and checked both HTTPS endpoints.

Two focused routing tests and JavaScript syntax checks passed. On the development pair, the Slave rejected an out-of-scope Branch and the Master rejected a pull for the Slave-to-Master POS Invoice rule. A System Settings copy started on the Slave, completed with one record preserved, and left the Slave's settings unchanged. The Slave reported the run's progress and completion.

## 2026-12-21 — Copy Existing Records direction on the Slave

The Slave now links to the same Streaming Rule on the Master when its connected Branch permits a Master-to-Slave copy. Rules that also permit Slave-to-Master keep that direction in the local dialog. A missing eligible Branch has its own message.

Deployed to `retail-dev3-slave`. Verified the live options for 42 Master-to-Slave rules, five bidirectional rules and 14 Slave-to-Master rules. JavaScript checks covered the Master link, the bidirectional dialog and the missing-Branch message. Master-side previews succeeded for UOM, System Settings and Customer Group. No copy run was started.

## 2026-12-21 — Master Instance form save

Fixed Master Instance saves that rejected an unchanged connection timestamp sent by Desk as text. Two focused tests passed on the development master's bench. Reproduced the error on the reported connection on `retail-dev3-slave`, applied the guard fix there, and recycled its web process. The Desk save handler then accepted a DocType selection change with the existing timestamps and still rejected an edit to the managed timestamp. Both sites passed their HTTPS health checks.

The master-to-slave copy previews matched 239 UOM records and one System Settings record. Start Copy queued each run inside a transaction. The save checks and copy runs were rolled back before dispatch. No business records were copied.

## 2026-12-21 — System Settings streaming

Added singleton support for System Settings and the RMS master default. Applied the engine changes on the development master and slave. The connected slave returned Ready for the published rule. The RMS policy suite passed 34 tests. The broader copy suite reported fixture cleanup errors against the live development site. No live System Settings values were copied.

## 2026-12-21 — Time zones on paired stores

Verified the development master used Africa/Cairo for the site and Administrator. The development slave used UTC for the site and Asia/Kolkata for Administrator. The Store wizard now initializes a fresh slave from its linked master, and Ping shows a difference for established sites. The local built-in User profiles can be saved under native Frappe permissions.

Thirty-three focused tests passed on both development hosts, including first link, resumed setup and ordinary User ownership. Python lint and format checks and JavaScript syntax checks passed locally.

Deployed 0.2.22 to the development pair and set the slave Administrator profile to Africa/Cairo through the native User save path. Verified the slave boot time zones, authenticated Ping from the slave to the master, both HTTPS health checks and the unchanged timestamp fields of the reported POS closing. The established slave remains on UTC for transaction timestamps. No fresh live pairing or password rotation was performed.

## 2026-12-21 — Ordered delivery and POS closing recovery

Changed dispatch selection, intake, execution and receiver feedback to enforce per-peer ordering. Added POS tax currency handling and the optional controller link projection. Installed working-tree changes on both development sites. Replayed two approved ignored updates through normal validation, confirmed all four consolidated invoice links and the submitted closing, and left the draft link ignored. The completed cashier session generated a new event that applied automatically. The branch-to-master queue had 31 successes and one ignore.

Ruff passed for the changed engine files. Ran 90 focused tests on each development site. The slave run isolated authentication and foundation fixtures from live ownership rules in the test process because those fixtures create local Users. No production deployment, sustained throughput measurement or fresh initial copy was performed.

## 2026-12-20 — Dispatch recovery

Added recovery for future streaming job timestamps and a slave list action to push pending events. Local checks passed 84 focused tests and JavaScript syntax validation. On the development slave, running the existing future-dated job restored automatic ticks and delivered four queued events. Three applied and one linked to a draft POS closing failed receiver validation. Both development sites are running 0.2.20 from 53bba26. Verified 84 tests on each site, a subsequent automatic tick, a successful browser request and completed worker on the empty queue. A rolled-back database check confirmed manual selection of delayed rows and exclusion after cursor advancement. GitHub Actions stopped during MariaDB client installation before tests.

## 2026-12-20 — Instance Key lifecycle

Removed per-key users and manual execution user selection. Added a site executor migration and required published rules for root copies and events. Local verification passed 87 tests, including credential lifecycle, unchanged account and role counts, rule selection and event receipts. Confirmed key authentication and Store access after rebinding the development master. Both development sites migrated to 0.2.19. The same 87 tests passed on the slave. A temporary key allowed Store discovery over HTTPS from the slave and was rejected after disabling. Removed the test key and verified unchanged User, Contact, role, permission and dispatch counts. Confirmed the master’s new key form has no visible user selector. The slave remains unpaired for manual setup. No new end-to-end business copy was run.

GitHub Actions for ca4fe78 stopped at the MariaDB client installation step before running tests.

## 2026-12-20

Moved Store onboarding and manual copy into Arab Streaming. Added service identity isolation, direction-aware role provisioning and compatibility for older snapshots. Local verification passed 71 focused tests, JavaScript syntax checks and Python lint.

Deployed 0.2.18 to the development master and slave. The same 71 focused tests passed on the slave. Confirmed the existing pairing and completed copy, live ping, rule publication, service account exclusion and clean delivery status. Verified the Sync Branch confirmation with a temporary browser-only form state. No fresh installation or new live copy was run.

GitHub CI for a3916f9 stopped before tests because the runner could not install mariadb-client-10.6. The preceding commit also failed during the MariaDB client installation. Updating the CI environment remains separate work.
