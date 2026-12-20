## 2026-12-20 — Instance Key lifecycle

Removed per-key users and manual execution user selection. Added a site executor migration and required published rules for root copies and events. Local verification passed 87 tests, including credential lifecycle, unchanged account and role counts, rule selection and event receipts. Confirmed key authentication and Store access after rebinding the development master. Deployment verification on the slave is pending.

## 2026-12-20

Moved Store onboarding and manual copy into Arab Streaming. Added service identity isolation, direction-aware role provisioning and compatibility for older snapshots. Local verification passed 71 focused tests, JavaScript syntax checks and Python lint.

Deployed 0.2.18 to the development master and slave. The same 71 focused tests passed on the slave. Confirmed the existing pairing and completed copy, live ping, rule publication, service account exclusion and clean delivery status. Verified the Sync Branch confirmation with a temporary browser-only form state. No fresh installation or new live copy was run.

GitHub CI for a3916f9 stopped before tests because the runner could not install mariadb-client-10.6. The preceding commit also failed during the MariaDB client installation. Updating the CI environment remains separate work.
