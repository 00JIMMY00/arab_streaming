## 2026-12-22 — Slave history cleanup

Version 0.2.23 adds master-owned Streaming Deletion Templates. The daily slave job requests branch-specific plans and batch approval through the authenticated policies API. Upgrade both peers and migrate before use.

## 2026-12-21 — Changed-field updates

The master publishes **Update Changed Fields Only** per Streaming Rule. The receiver uses the captured rule revision and source change list for existing records. Full-document updates are the default.

# Arab Streaming

Frappe v15 and ERPNext run the authenticated streaming engine. The develop branch supplies Store onboarding, peer authentication, managed execution roles, rule publication, initial copy and event processing. An installed Store target provider supplies business selection and default reference types. Plain ERPNext retains its native setup flow. Deploy matching engine versions on both sites before enabling the updated consumer.

As of 0.2.19, a single local Website User with interactive login blocked supports each installation. Its name derives from the installation ID. Instance Keys authenticate the dedicated wire API. The peer pairing and published Streaming Rules govern synchronization. Site migration binds existing peers to the local service identity without rotating keys.

As of 0.2.21, each direction of a peer connection has one ordered event queue. Both push and pull wait for confirmed receiver application or an explicit skip. The authenticated events.resume endpoint requests a fresh result check. The scheduled worker recovers missed notifications. Controllers can implement streaming_local_links to keep optional links local while their targets are drafts.

Either connected site can initiate a rule-based copy. The source site validates the pairing and its outbound rule, stores the Copy Run, and delivers the records through its ordered event queue.
