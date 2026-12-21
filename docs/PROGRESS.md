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
