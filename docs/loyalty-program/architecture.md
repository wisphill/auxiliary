---
name: "eZRx+ Loyalty & Rewards Program"
type: architecture-spine
purpose: build-substrate
altitude: feature
paradigm: "Hexagonal / Clean Architecture (Go) + Direct SDK Integration + Scheduled ETL Jobs + Headless Rule Engine (Talon.One)"
scope: "eZRx+ B2B Loyalty, Vouchers, Gamification, and Multi-Market Omnichannel Promotions"
status: final
created: "2026-08-21"
updated: "2026-11-12"
binds:
  - FR-08
  - FR-09
  - FR-10
  - FR-12
  - FR-15
  - FR-16
  - FR-17
  - FR-18
  - FR-19
  - FR-20
  - FR-21
  - FR-22
  - FR-23
  - FR-24
  - FR-25
  - FR-26
  - FR-27
  - FR-28
  - FR-29
  - FR-30
  - FR-31
  - FR-32
  - FR-34
  - FR-35
  - FR-36
  - FR-37
  - FR-38
  - FR-39
  - FR-40
  - FR-41
  - FR-43
  - FR-45
  - FR-46
  - FR-47
  - FR-53
  - FR-54
  - FR-56
  - FR-57
  - NFR-P1
  - NFR-S5
  - NFR-SC3
sources:
  - "_bmad-output/planning-artifacts/2026-08-21-loyalty-program/prd.md"
  - "_bmad-output/planning-artifacts/2026-08-21-loyalty-program/product-brief.md"
companions:
  - "_bmad-output/planning-artifacts/2026-08-21-loyalty-program/solution-design.md"
---
# Architecture Spine — eZRx+ Loyalty & Rewards Program

## Design Paradigm

The architecture follows **Hexagonal / Clean Architecture (Go)** paired with a **GraphQL service boundary**, direct SDK integration, and scheduled ETL jobs (no message bus, no outbox) and a **Headless Rule Engine Gateway Pattern (Talon.One)**. Real-time Talon.One calls (sessions, sync on accept) live in `rewards-service`; the scheduled jobs (nightly account sync, attribute ETL) live in a **separate ETL service**, not in `rewards-service`. Both use the Talon.One Go SDK. `rewards-service` never calls SAP: every ERP-sourced value it needs (customers, prices, order and delivery status) is read from PostgreSQL.

Lifecycle notifications and behavioral analytics are **two separate, pre-existing channels, not new infrastructure**. `rewards-service` already has a `notification-engine` GraphQL client (`internal/platform/notificationengine/client.go`, implements `service.NotificationEngine`), used today for `SendRebateNotification` (`sendRebateNotification` mutation). This program extends that same client with a `SendLoyaltyNotification` method / `LoyaltyNotificationEvent` type, reusing the existing connection and auth (`notificationAuthToken`), rather than adding a second CleverTap client. `notification-engine` itself (a separate service) owns the actual CleverTap REST calls (`logic/clevertapNoti.go` → `util/clevertap.go`, REST to `sg1.api.clevertap.com`); `rewards-service` never talks to CleverTap directly. The frontend calls Mixpanel directly from the browser (`frontend/utils/mixpanelUtils.tsx`, `mixpanel-browser` SDK) for behavioral events, with no backend hop at all. See AD-5.

```
+-----------------------------------------------------------------------------------+
|                           Presentation Layer (Thin Client)                        |
|             Next.js 14 / React 18 Web BFF  |  Flutter 3.22+ Mobile App            |
|                     |                                                             |
|                     | mixpanel-browser SDK (direct, no backend hop)               |
+---------------------+---------------------------------------------------------------+
                       |                               |
                       v Mixpanel                      | GraphQL / REST
+-----------------------------------------------------------------------------------+
|                                 eZRx Core Backend                                 |
|                                                                                   |
|  +---------------+   +---------------+   +---------------+   +---------------+    |
|  | Cart Service  |-->| Order Service |-->| Rewards       |<--| Settlement    |    |
|  | (MOV &        |   | (order create,|   | Service       |   | Service       |    |
|  |  Waterfall)   |   |  completion   |   | (Talon.One    |   | (Seller       |    |
|  |               |   |  events)      |   |  SDK, RT only)|   |  Deductions)  |    |
|  +---------------+   +---------------+   +---------------+   +---------------+    |
|          |                   |                   |        \            |          |
|          | PostgreSQL        | PostgreSQL        | Postgres\ REST    | Postgres   |
|          v                   v                   v          v                     |
|  +---------------+   +---------------+   +---------------+  +------------------+  |
|  |   cart_db     |   |   order_db    |   |  rewards_db   |  | Notification      | |
|  +---------------+   +---------------+   +---------------+  | Engine            | |
+-----------------------------------------------------------------------------------+
                                         |                           ^      |
                                         v                           |      | REST
                                         |                   +---------------+
                                         |                   |  ETL Service  |
                                         |                   | (AD-8 Flow 2, |
                                         |                   |  AD-9 attrs)  |
                                         |                   +---------------+
                                         v Talon.One Go SDK (direct)   |
+-----------------------------------------------------------------------------------+
|                                External Integration Mesh                          |
|  +---------------------+   +---------------------+   +-------------------------+  |
|  |      Talon.One      |   |      CleverTap      |   |        Mixpanel         |  |
|  |  (Rules & Ledger)   |<--+ (via Notification   |   | (direct from FE, see    |  |
|  |                     |   |  Engine, see AD-5)  |   |  AD-5)                  |  |
+-----------------------------------------------------------------------------------+
```

SAP is out of scope for `rewards-service`: it reads ERP-sourced data from PostgreSQL rather than calling SAP directly.

### Layer Mapping & Boundaries

* **Presentation (FE/Mobile):** Presentation-only for loyalty UI (wallets, mission streaks, point sliders, error banners) — zero promotion evaluation or discount calculation logic. For analytics only, the frontend calls Mixpanel directly (`mixpanel-browser` SDK, `frontend/utils/mixpanelUtils.tsx`); this is the one exception to "frontend never calls a third party directly", scoped strictly to behavioral event tracking.
* **Orchestration Layer (`cart-service`):** Executes deterministic waterfall stacking, multi-bucket MOV net payable validation, and coordinates GraphQL session evaluation with `rewards-service`. It owns the Redis-backed estimated promotional-price cache used by PLP/PDP browsing (AD-11); cart and checkout still perform a fresh evaluation.
* **Order Service (`order-service`):** Owns order creation and the order/delivery status tables (`order_headers`, `order_items`) that AD-4 and AD-9 read. On order completion it calls `rewards-service` synchronously to finalize burned points (AD-1) and, on delivery confirmation, to trigger the pending→available transition (AD-4). See the Order Completion Sequence below and AD-10.
* **Domain Service (`rewards-service`):** A GraphQL (`gqlgen`) service for eZRx business operations and an authenticated inbound HTTP receiver for Talon.One lifecycle notifications (AD-12). It encapsulates the Talon.One SDK client, circuit breaker, point reservation state machine, point ledger, the on-accept account sync (AD-8 Flow 1), and the extended `notification-engine` GraphQL client call for CleverTap lifecycle events (AD-5).
* **ETL Service (separate from `rewards-service`):** Owns the scheduled jobs that push account and attribute data to Talon.One: nightly account sync (AD-8 Flow 2) and attribute ETL (AD-9), reading `order-service`'s tables directly (same Cloud SQL instance, read-only, no cross-service API call — see AD-9 Extract).
* **Settlement Engine (`settlement-service`):** Computes seller-funded voucher deductions during automated disbursement cycles and records the debit notes in PostgreSQL.
* **Notification Engine (`notification-engine`, existing service — reused, not built new):** Owns the actual CleverTap REST calls (`util/clevertap.go`: `Send`, `SendEvent`, `SendPush` to `sg1.api.clevertap.com`). `rewards-service` already calls it via an existing GraphQL client (`internal/platform/notificationengine/client.go`, today used only for `SendRebateNotification`); this program adds a loyalty event variant to that same client rather than building a second one. See AD-5.
* **Integration Channels:** Talon.One is called directly through its Go SDK and sends lifecycle notifications to the authenticated HTTP receiver in `rewards-service` (AD-12). CleverTap is reached only through `notification-engine` (AD-5), never directly from `rewards-service`. Mixpanel is reached only from the frontend (AD-5), never from the backend. No Pub/Sub or outbox is assumed for any of these. `rewards-service` does not call SAP; its ERP-sourced data comes from PostgreSQL. No third party reads or writes our databases directly: data leaves only through service APIs or jobs we own.
* **Legacy APL Loyalty Integration (`order-manager`, `payment-engine`) — Indonesia-only and excluded from Phase 1:** `order-manager/logic/aplOrderLoyalty.go` (`sendAplOrderForLoyaltyPoint`, triggered from `orderqueue_apl.go` on order completion) and `payment-engine/logic/aplPaymentLoyalty.go` (`SendAplPaymentForLoyaltyPoint`, triggered from `apl/trigger/trigger.go` on payment confirmation) POST order/payment point data to a legacy "APL Local API" (`LOCAL_API_URL_ENDPOINT`) only when `MARKET=ID` (`utils.IsIDMarket()`). This is a **different, pre-existing loyalty mechanism**, unrelated to Talon.One and outside the seven-market Phase-1 rollout. See AD-10 for the decision required before Indonesia can be enabled later.

---

## Invariants & Rules

```mermaid
graph TD
    UI[Frontend / Mobile Client] -->|1. Cart Mutation / Apply Coupon| CartSvc[Cart Service]
    CartSvc -->|2. GraphQL mutation: evaluateLoyaltyCart| LoyaltySvc[Rewards Service]
    LoyaltySvc -->|3. Talon.One SDK: UpdateCustomerSessionV2| TalonOne[Talon.One Rule Engine]
    TalonOne -->|4. Return Effects: Discount, Points, Vouchers| LoyaltySvc
    LoyaltySvc -->|5. Validated Effects| CartSvc
    CartSvc -->|6. Multi-Bucket MOV & Decree 81/123 Check| CartSvc
    CartSvc -->|7. Two-Phase Point Reservation| LoyaltySvc
    CartSvc -->|8. Submit Checkout| OrderSvc[Order Service]
    OrderSvc -->|9. Persist Order| DB[(PostgreSQL Cloud SQL)]
    OrderSvc -->|10. Order Created: Finalize Burned Points - AD-1, AD-10| LoyaltySvc
    OrderSvc -.->|11. Delivery Confirmation Received| DB
    DB -.->|12. Order / delivery status in order-service tables| LoyaltySvc
    LoyaltySvc -->|13. Transition Pro-Rata Pending -> Available via SDK| TalonOne
    DB -.->|14. Scheduled job in ETL Service reads order-service tables, pushes attributes via SDK - AD-9| TalonOne
    TalonOne -->|15. Scheduled/native notification or configured mission webhook - AD-12| LoyaltySvc
    LoyaltySvc -->|16. Canonical lifecycle event - AD-5| NotifEngine[Notification Engine]
    NotifEngine -->|17. REST send/event| CleverTap[CleverTap]
    UI -.->|18. Behavioral event, direct, no backend - AD-5| Mixpanel[Mixpanel]
```

### AD-1 — Headless Promotion & Points Computation Boundary with Two-Phase Reservation

* **Binds:** `FR-15`, `FR-16`, `FR-17`, `FR-18`, `FR-19`, `FR-20`, `FR-21`, `FR-22`, `FR-24`, `FR-26`, `FR-29`, `FR-30`, `FR-43`, `NFR-P1`, `NFR-S5`
* **Prevents:** Split-brain business logic, calculation discrepancies between platforms, and double-burn race conditions during concurrent checkouts.
* **Rule:** `[ADOPTED]` All coupon validation, customer tier qualification, spend mission progression, voucher eligibility, and point accrual/redemption calculations MUST execute exclusively inside Talon.One via `PUT /v2/customer_sessions/{sessionId}`, evaluated against the customer's B2B account profile (see AD-8). The eZRx Backend acts as an orchestration proxy; frontend applications are strictly presentation layers. (This boundary also covers voucher "Best Value" tagging, unavailable-voucher display, promo code input validation, Price Override compatibility, FIFO point deduction, balance/ledger display, and catalog reward redemption — FR-17, FR-18, FR-19, FR-20, FR-26, FR-29, FR-43 — since Talon.One is the single source of these computed effects.)
  To prevent concurrent double-burn race conditions across multiple tabs/devices, points redemption uses a **Two-Phase Reservation Pattern**: during checkout submission, the backend locks points in a `reserved_points` state in `LOYALTY_ACCOUNT` with PostgreSQL optimistic locking (`version`). If order creation succeeds, points are finalized (`burned`); if order creation fails, reservation is released immediately.

### AD-2 — Strict Hierarchical Multi-Bucket Minimum Order Value (MOV) & Dynamic Burn Ceiling

* **Binds:** `FR-25`, `FR-31`, `FR-32`
* **Prevents:** Subsidized orders where vouchers/points drive net order value below statutory or Sales Org MOV thresholds, and sub-order split rejections in mixed 1P/3P carts.
* **Rule:** `[ADOPTED]` The system must enforce Option B (Strict Net Floor) across both global cart and individual vendor sub-buckets:

  $$
  \text{Net Payable}_{\text{bucket}} = \text{Gross}_{\text{bucket}} - \text{Schemes}_{\text{bucket}} - \text{Vouchers}_{\text{bucket}} - \text{Points}_{\text{apportioned}} \ge \text{MOV}_{\text{bucket}}
  $$

  The cart engine and checkout API MUST dynamically clamp the maximum allowed points burn:

  $$
  \text{Max Burn Points} = \min\left(\text{User Balance},\; \left\lfloor \frac{\text{Gross Subtotal} \times \text{Policy Cap \%}}{\text{Point Monetary Value}} \right\rfloor,\; \min_{b \in \text{Buckets}}\left( \left\lfloor \frac{\text{Gross}_b - \text{Vouchers}_b - \text{MOV}_b}{\text{Point Value} \times \text{Weight}_b} \right\rfloor \right)\right)
  $$

  If any voucher application causes $\text{Net Payable}_{\text{bucket}} < \text{MOV}_{\text{bucket}}$, the GraphQL mutation MUST return `ERR_VOUCHER_BREACHES_MOV` in `errors[].extensions.code`, together with the specific vendor bucket shortfall required to qualify.

### AD-3 — Deterministic Promotional Stacking Waterfall & Vietnam Decree 81/123 Compliance

* **Binds:** `FR-34`, `FR-35`, `FR-56`
* **Prevents:** Stacking order ambiguity, negative invoice line items, and non-compliance with Vietnam Decree 81 (50% max promotional cap) and Decree 123 (itemized VAT invoice requirements).
* **Rule:** `[ADOPTED]` Stacking strictly follows the 5-step sequence:

  1. Base Master / Contract Price (read from PostgreSQL)
  2. Volume / Contract Trade Schemes (read from PostgreSQL)
  3. Seller / Brand Voucher (Maximum 1, sponsored by Principal/Seller)
  4. Platform Voucher (Maximum 1, sponsored by eZRx+)
  5. Points Burn (Applied against remaining net payable)

  Cumulative discounts on any SKU MUST NOT exceed 50% of the reference master price per Vietnam Decree 81/2018/ND-CP. For Vietnam (Sales Orgs 3001, 3050, 3070), order-level discounts MUST be proportionally apportioned across eligible line items prior to order creation, stored as separate voucher and points discount lines in PostgreSQL, using **Banker's Rounding (Half-Even)**, allocating residual remainder minor units (cents/dong) to the highest-value line item to guarantee zero ERP balance drift.

### AD-4 — Points State Lifecycle & Itemized Partial Delivery Transition (Pending vs. Available)

* **Binds:** `FR-23`, `FR-27`
* **Prevents:** Point arbitrage / fraud and premature point leakage during partial deliveries or dockside rejections.
* **Rule:** `[ADOPTED]` Points earned on order submission MUST be credited in a `Pending` state in Talon.One (`awardPendingPoints`). Points transition to `Available` (`activatePendingPoints`) on a **pro-rata line-item basis** once the delivered quantity per line item shows in the order tables in PostgreSQL (read by the ETL Service job; no SAP call). If an order suffers partial cancellation or dockside return, pending points associated with undelivered items are permanently revoked; burned points allocated to returned items are refunded to the customer balance. If available points are clawed back and balance is insufficient, negative balance is permitted and recovered against future accruals.

### AD-5 — Canonical Lifecycle Notifications & Behavioral Analytics (Talon.One, CleverTap & Mixpanel)

* **Binds:** `FR-28`, `FR-53`, `FR-57`
* **Prevents:** Polling latency, duplicate lifecycle notifications from synchronous API effects and asynchronous deliveries, tight coupling between core transactional paths and marketing tools, and analytics event dropping.
* **Rule:** `[ADOPTED]` CleverTap and Mixpanel are two separate, pre-existing channels; this program reuses both as-is rather than building new infrastructure.
  * **CleverTap (lifecycle notifications):** `rewards-service` receives the canonical notification delivery through AD-12, maps the accepted payload to `LoyaltyNotificationEvent`, then calls `notification-engine` through its **existing GraphQL client** (`internal/platform/notificationengine/client.go`, which implements `service.NotificationEngine` and today exposes only `SendRebateNotification`). This program adds a `SendLoyaltyNotification(ctx, LoyaltyNotificationEvent)` method to that same client/interface — same connection, same `notificationAuthToken` auth, same `Async: true` pattern — rather than building a parallel client. `notification-engine` itself is the only service that calls the real CleverTap REST API (`util/clevertap.go` → `sg1.api.clevertap.com`); `rewards-service` never does.
  * **Canonical source by event:** `points_expiring` T-30/T-7 uses Talon.One scheduled loyalty notifications; `tier_upgraded` uses the Talon.One tier notification; and `mission_milestone` uses a Talon.One rule webhook configured for that milestone. For these events, Talon.One session-evaluation responses remain the source for cart/UI state but MUST NOT directly call `SendLoyaltyNotification`; notifications are emitted only from the accepted AD-12 delivery, preventing duplicate push/email.
  * **Mixpanel (behavioral analytics):** Loyalty behavioral events (cohort lift, mission funnels, discount cannibalization, breakage velocity, 3P marketplace halo effect) are tracked **client-side only**, from the frontend, using the existing `mixpanel-browser` integration (`frontend/utils/mixpanelUtils.tsx`, `track()`). No backend service calls Mixpanel for this program; `rewards-service` has no Mixpanel adapter. New loyalty-specific event names/properties are added to `frontend/constants/mixpanelConst` following the existing convention, fired at the same UI moments the loyalty FR/NFRs describe (wallet view, mission progress, voucher claim, points burn).
  * **Implication:** `rewards-service` needs a `LoyaltyNotificationEvent` type and a `SendLoyaltyNotification` method added to its **existing** `notification-engine` client (not a new client/adapter), plus the AD-12 receiver and delivery-deduplication store, but needs no Mixpanel code at all.

### AD-6 — Resilience & Dual-Mode Circuit Breaker Fallback Policy (Fail-Closed vs. Fail-Open)

* **Binds:** `FR-36`, `NFR-SC3`
* **Prevents:** Silent overcharging during promotion engine outages or blocking critical pharmaceutical checkout.
* **Rule:** `[ADOPTED]` Calls to Talon.One session endpoints MUST be wrapped in a Circuit Breaker (`sony/gobreaker/v2` in Go) configured with a 500ms timeout threshold, opening after 5 consecutive failures.
  * **Fail-Closed for Redemptions/Vouchers:** If the circuit is OPEN during checkout when a buyer has applied vouchers or burned points, the system MUST NOT silently remove discounts and charge full price. The GraphQL mutation MUST return `ERR_LOYALTY_SERVICE_DEGRADED` in `errors[].extensions.code`, prompting the user to retry or proceed with explicit confirmation.
  * **Fail-Open for Accruals:** If the circuit is OPEN during order placement without discounts, standard checkout proceeds uninterrupted; the order is already persisted in the order tables, and accrual for it is recovered by the scheduled job in the ETL Service (AD-9) once Talon.One is reachable. No outbox table is used.

### AD-7 — 3P Marketplace Seller Co-Funding, Budget Authority & Settlement Engine Deduction

* **Binds:** `FR-45`, `FR-46`, `FR-47`
* **Prevents:** Budget overruns, double-deductions during remittance runs, and seller statement disputes.
* **Rule:** `[ADOPTED]` Talon.One is the **sole real-time authority** for campaign budget caps (`budget_cap` and `current_spend`). Seller voucher redemptions are recorded in `SELLER_PROMOTIONAL_LEDGER` during order placement. The Settlement Service computes seller disbursements based on **Gross Order GMV** and deducts verified seller-funded voucher portions (`seller_funding_share_pct` $\times$ `voucher_discount`), recording the debit notes against the seller's statement of account in PostgreSQL.

### AD-8 — B2B Account Profile Sync (customer_code → Talon.One, with `all` expansion)

* **Binds:** `FR-08`, `FR-09`, `FR-10`, `FR-12`, `FR-54`
* **Prevents:** Rules evaluated against the wrong entity (a user instead of a customer), a 68k-item wildcard being stored as one profile, and duplicate or missing profiles.
* **Rule:** `[ADOPTED]` The Talon.One customer profile is the **B2B account**, one per `(salesOrg, customer_code)`, with `integrationId = <MARKET>-ACCOUNT-<salesOrg>-<customerCode>` (leading zeros stripped). Users are **not** profiles; they are a list attribute `users` on the account, together with `salesOrg` and `customerCode`. Points, tiers and missions belong to the account and are shared by all its users.
  * **Wildcard `all`:** a user whose `customer_code` is `all` is expanded to every customer of that `salesOrg` from the customer master in PostgreSQL (`customerinformation`, ship-to `WE`, excluding deleted/blocked). `all` is never sent to Talon.One. UAT has about 68,000 customers, so expansion must be batched. A user with `all` is listed in the `users` of every account in that sales org.
  * **Users list:** an account's `users` = users with that customer code explicitly ∪ users with `all` in that sales org. It does not depend on who accepted T&C first.
  * **Flow 1 (on accept):** the logged-in user's accounts are built; accounts already synced are skipped; the rest are sent in batches of at most 1000 via `POST /v2/customer_profiles?silent=yes` (`silent` skips the Rule Engine). An account is marked synced only after Talon.One accepts it.
  * **Flow 2 (nightly job, runs in the ETL Service):** rebuild all accounts and resend only those that are new or whose sorted-`users` hash changed.
  * **Errors:** 400/401/403/404 are permanent, fail immediately. 409/429/5xx/timeout are temporary, retried in the background (3–10 times, max 15 min, configurable) while the user's sync status is `PROCESSING` → `SUCCESS` or `FAILED`.
  * **Idempotency:** the same `integrationId` upserts, never duplicates.

### AD-9 — ETL Sync of Rule Attributes to Talon.One

* **Binds:** `FR-37`, `FR-38`, `FR-39`, `FR-40`, `FR-41`
* **Prevents:** Talon.One rules (missions, tiers, onboarding bonuses) evaluating on attributes that Talon.One cannot know, and third parties reading our databases to obtain them.
* **Rule:** `[PROPOSED - source TBC]` Talon.One cannot see eZRx order or onboarding data, so the **ETL Service** (not `rewards-service`) runs scheduled jobs that compute attributes and push them to the account profile (AD-8) through the Talon.One SDK (`UpdateCustomerProfilesV2`, batch ≤1000, `silent=yes`). Talon.One and any other third party never connect to our databases.
  * **Attributes (account level):** `onboardedDate`, `acquisitionType`, `ezrxOrderCount`, `monthlySpendBaseline`.
  * **Extract:** per AD-10, the ETL Service reads `order_headers` and `order_items` directly from `order-service`'s tables (same PostgreSQL instance, read-only) — no cross-service API call. Onboarding data is read from its owning service's tables the same way. Whether `ezrxOrderCount` should instead be counted inside Talon.One from session events, avoiding this read path entirely, remains open; see Open Items.
  * **Transform:** per `(salesOrg, customerCode)` account, with the same `integrationId` as AD-8. `all` is already expanded; counts and spend are per account, not per user.
  * **Load:** delta only, the same hash/skip idea as AD-8: resend an account only when an attribute value changed. A failed batch is retried by the next run, so no outbox is needed.
  * **Schedule:** nightly, after the AD-8 account sync, because attributes can only be set on profiles that exist. Runs as a scheduled job of the ETL Service.
  * **Errors:** same classification as AD-8 (400/401/403/404 permanent; 409/429/5xx/timeout temporary).

### AD-10 — Order Completion Trigger & Legacy APL Phase-1 Exclusion

* **Binds:** `FR-21`, `FR-27`
* **Prevents:** A customer being double-rewarded by two independent loyalty systems (legacy APL + Talon.One) for the same order, and `order-service` having no defined contract for when/how it notifies `rewards-service`.
* **Rule:** `[ADOPTED]` `order-service` is the single source of order and delivery-status truth (`order_headers`, `order_items`) for this program. On order completion, `order-service` calls `rewards-service` synchronously (same transaction boundary as AD-1's finalize-burn step) to finalize reserved points; it does not call Talon.One directly. On delivery confirmation, delivery status lands in `order-service`'s own tables, which both `rewards-service` (AD-4 real-time check) and the ETL Service (AD-9 nightly read) read from — no cross-service API call is required for the ETL extract, since both services share the same PostgreSQL instance and `order-service` owns the schema.
  * **Legacy APL Phase-1 exclusion `[ADOPTED]`:** `order-manager/logic/aplOrderLoyalty.go` and `payment-engine/logic/aplPaymentLoyalty.go` call the legacy "APL Local API" only for Indonesia (`MARKET=ID`, guarded by `utils.IsIDMarket()`). Indonesia is not one of the seven Phase-1 launch markets (MY, VN, TH, SG, PH, KH, TW), so the APL path remains unchanged and is outside this Talon.One rollout. No APL migration or coexistence behavior is implemented for Phase 1. If Indonesia is added to loyalty scope later, a migration-or-coexistence decision that prevents double accrual MUST be approved before Talon.One is enabled there.

### AD-11 — Redis Estimated Promotional-Price Cache for PLP/PDP

* **Binds:** `FR-33`, `NFR-P3`, `NFR-SC1`
* **Prevents:** A Talon.One call per displayed SKU during catalog browsing, which would make the PLP/PDP latency target and peak browse load unattainable.
* **Rule:** `[ADOPTED]` `cart-service` MUST serve PLP/PDP estimated promotional prices through a Redis cache. The cache key MUST include the market, sales organization, resolved B2B account, SKU, and every price/eligibility input that can change the estimate (including quantity where applicable); a SKU-only cache key is prohibited. Entries have a TTL of at most 120 seconds. On a cache miss, `cart-service` evaluates the estimate through the existing GraphQL `rewards-service` boundary, stores the result, and returns it. Cached estimates MUST be returned within 500 ms; a cache miss may call Talon.One once for that key. This cache is advisory for browsing only: cart updates and checkout MUST always perform a fresh Talon.One evaluation and MUST NOT rely on a PLP/PDP cache entry for final pricing, vouchers, or point burn.

### AD-12 — Talon.One Inbound Lifecycle Notification Receiver

* **Binds:** `FR-07`, `FR-28`, `FR-38`, `FR-40`, `FR-41`, `FR-53`
* **Prevents:** Missed scheduled lifecycle notifications, duplicate Push/Email from API-response and webhook paths, and unauthenticated or replayed external deliveries.
* **Rule:** `[ADOPTED]` `rewards-service` exposes `POST /api/webhooks/talonone/loyalty-notifications` as an external inbound HTTP endpoint. This is an integration exception to the service's GraphQL API boundary; eZRx clients and internal business operations continue to use GraphQL. The endpoint receives Talon.One loyalty notifications and configured rule webhooks, including scheduled `points_expiring` notifications at T-30/T-7, tier-upgrade notifications, and a rule-configured `mission_milestone` webhook.
  * **Talon.One configuration:** In Talon.One, `points_expiring` T-30/T-7 and `tier_upgraded` are configured as native **Loyalty Notifications** for the relevant loyalty program; each defines the endpoint URL and custom authentication header. `mission_milestone` is configured as a generic **Webhook** in Account → Tools → Webhooks, then invoked as an effect in the corresponding mission rule; it uses the configured credentials/headers and carries Talon.One's generated `X-UUID` header. Each delivery type targets the same eZRx endpoint. Test deliveries in Talon.One MUST be exercised before enabling a market.
  * **Authentication and validation:** The receiver MUST require the credential and/or custom header configured for the Talon.One delivery, validate its payload schema and Application/market context, and reject invalid requests without calling downstream systems. It MUST NOT assume a Talon.One-native webhook signature unless the configured Talon.One contract supplies one.
  * **Idempotency:** For generic Talon.One webhooks, the generated `X-UUID` header is the delivery idempotency key. Native Loyalty Notifications must be deduplicated using a deterministic receipt key derived from their normalized payload because a Talon.One-generated delivery ID is not assumed by this architecture. Before notifying downstream systems, the receiver MUST durably record the accepted delivery and replay-safely acknowledge duplicates. It MUST additionally derive a business-event key (account integration ID, notification type, loyalty program/subledger, and transaction, session, achievement, or expiry-window reference) to prevent semantically identical notifications with different delivery identifiers.
  * **Processing:** After successful authentication and deduplication, the receiver maps the payload to `LoyaltyNotificationEvent` and calls `SendLoyaltyNotification`. A 2xx acknowledgement is returned only after the delivery has been safely recorded, so Talon.One retries do not create duplicate lifecycle messages.
  * **FR-07 account deactivation:** Freezing the local loyalty ledger on a Talon.One admin deactivation requires a vendor-confirmed outbound event/payload contract. Until that contract is confirmed, the receiver MUST NOT infer deactivation from unrelated notifications; FR-07 remains a delivery-contract open item. If such an authenticated event is confirmed, its handler MUST freeze `LOYALTY_ACCOUNT` before it emits any notification and must block earning, redemption, and pending redemptions thereafter.

### Open Items

* `notification-engine`'s exact API/queue contract for `rewards-service` to call for CleverTap lifecycle events (AD-5) — confirm whether it is a direct REST call, an internal queue, or a new endpoint needs adding to `notification-engine`. Delivery status for AD-4 is read from PostgreSQL; confirm which table and how fresh it is.
* Exact Mixpanel event names/properties for the loyalty FRs, and whether `mixpanelConst` needs a new loyalty section (AD-5) — product/analytics owner to confirm naming, not an architecture decision.
* ETL Service and `rewards-service` both write account profiles to Talon.One: confirm they share one `integrationId` format and the same sync-tracking table (`loyalty_account_sync`), and who owns it.
* Whether `ezrxOrderCount` (AD-9) is counted in Talon.One from session events or computed by the ETL from `order-service` tables (the ETL path is the current default per AD-10; confirm no session-event double count).
* Which of local Postgres or Talon.One is the source of truth for point balances (the ERD keeps a local balance and ledger while AD-1 puts calculation in Talon.One).
* Effect names in the flow (`burnPoints`, `awardPending`, `awardPendingPoints`, `activatePendingPoints`) must be matched to the real Talon.One effects configured in the rules.
* **FR-07 Talon.One account-deactivation contract:** confirm that Talon.One can send an authenticated outbound deactivation notification, including its event type, payload, delivery identifier, credential/header mechanism, and retry behavior. Until confirmed, local-ledger freezing cannot be implemented from an inbound Talon.One delivery.

---

## Consistency Conventions

| Concern                             | Convention                                                                                                                                                                                                                                                                                                                                                                       |
| ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Naming Conventions**        | Go packages in `kebab-case` or single words (`loyalty`, `cart`, `pricing`). Database tables/columns in `snake_case`. Talon.One attributes in `camelCase` (e.g., `salesOrg`, `customerTier`, `grossTotal`).                                                                                                                                                     |
| **Data & Formats**            | Primary keys: UUIDv7 generated in Go application layer (`uuid_generate_v7()`). Monetary amounts: `NUMERIC(15, 2)` / integer minor units with explicit ISO-4217 currency code. Timestamps: ISO-8601 UTC (`YYYY-MM-DDTHH:MM:SSZ`).                                                                                                                                           |
| **Idempotency & Concurrency** | Cart mutation and points redemption endpoints require `X-Idempotency-Key: {cartId}_{version}` to eliminate race conditions. Optimistic locking on `LOYALTY_ACCOUNT.version`.                                                                                                                                                                                                 |
| **Error Handling**            | GraphQL errors use `errors[].extensions.code`. Specific loyalty error codes: `ERR_VOUCHER_EXPIRED`, `ERR_VOUCHER_BREACHES_MOV`, `ERR_INSUFFICIENT_POINTS`, `ERR_LOYALTY_SERVICE_DEGRADED`.                                                                                                                                                                     |
| **API Envelope & Auth**       | `rewards-service` exposes GraphQL over HTTPS; loyalty operations are queries/mutations in `loyalty.graphqls`, not REST endpoints. Internal GraphQL calls use `common-lib/jwt` with `Authorization: Bearer V2 <token>`: forward `user.Token(ctx)` when preserving user context, or use `jwt.GetSystemBearerToken` for worker/service actions. A user may hold several customer codes, including the wildcard `all`, so the customer code is resolved per request from the user's `userSalesOrganisationList`, not read from a single JWT claim. |
| **Inbound Talon.One Notifications** | `POST /api/webhooks/talonone/loyalty-notifications` is the sole external HTTP exception. Authenticate with Talon.One-configured credentials/headers; deduplicate generic webhooks by `X-UUID`, native Loyalty Notifications by deterministic receipt key, and all events by business-event key. Persist acceptance before returning 2xx, then route only accepted lifecycle events through `notification-engine`. |
| **Ledger Auditability**       | Append-only point transactions (`POINT_TRANSACTION_LEDGER`). No hard updates to historical balance lines.                                                                                                                                                                                                                                                                      |

---

## Stack

| Name                       | Pinned Version                            | Role / Purpose                                                                                                                               |
| -------------------------- | ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| **Go**               | `1.24.11`                               | `rewards-service` baseline on `develop`; core backend services use compatible Go versions                                |
| **PostgreSQL**       | `16.x (Cloud SQL)`                      | Transactional Datastore, Append-only Ledgers                                                                                                 |
| **Redis**            | `7.2.x (Cloud Memorystore)`             | Distributed locking (Redlock for concurrency), cart session cache, and AD-11 PLP/PDP estimated promotional-price cache                                                                            |
| **Talon.One Go SDK** | `github.com/talon-one/talon-one-go-sdk` | Direct client used by `rewards-service` (sessions, sync on accept) and the ETL Service (scheduled profile and attribute upserts)           |
| **Talon.One**        | `Integration API v2 (Enterprise SaaS)`  | Headless Rule Engine, Points Ledger, Tier Engine, Mission Tracking                                                                           |
| **CleverTap**        | `REST API (sg1.api.clevertap.com)`      | Lifecycle Notifications (Push, Email), called only via the existing `notification-engine` service — not directly from `rewards-service` |
| **mixpanel-browser** | existing frontend dependency              | Client-side Behavioral Analytics, called only from the frontend (`frontend/utils/mixpanelUtils.tsx`) — no backend Mixpanel adapter        |
| **Next.js / React**  | `14.2 / 18.3`                           | Web Frontend Presentation Layer                                                                                                              |
| **TypeScript**       | `5.5+`                                  | Frontend Type Safety                                                                                                                         |
| **Flutter**          | `3.22+`                                 | Mobile Application (iOS / Android)                                                                                                           |
| **gobreaker**        | `v2.0.0`                                | Circuit Breaker with Go 1.22 generic typing (`sony/gobreaker/v2`)                                                                          |
| **google/uuid**      | `v1.6.0+`                               | Application-level UUIDv7 generation                                                                                                          |

---

## Structural Seed

### 1. Cart & Checkout Evaluation Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Buyer as B2B Buyer (Web/App)
    participant Cart as Cart Service (eZRx Backend)
    participant Order as Order Service
    participant Loyalty as Rewards Service
    participant Talon as Talon.One Engine
    participant Notification as Notification Engine
    participant DB as PostgreSQL / Redis

    Buyer->>Cart: Apply Voucher / Adjust Points Slider (X-Idempotency-Key)
    Cart->>DB: Fetch Active Cart, Customer Tier, & Sales Org Rules
    Cart->>Loyalty: GraphQL mutation evaluateLoyaltyCart (Cart Items, Vouchers, Points, Account integrationId)
  
    rect rgb(240, 248, 255)
        Note over Loyalty,Talon: Headless Rule & Stacking Evaluation
        Loyalty->>Talon: PUT /v2/customer_sessions/{sessionId}
        Talon-->>Loyalty: Return Effects: [setDiscount, acceptCoupon, burnPoints, awardPending]
    end

    Loyalty-->>Cart: Evaluated Discounts & Points Conversion
  
    rect rgb(255, 245, 238)
        Note over Cart: Multi-Bucket MOV & Decree 81 Verification
        Cart->>Cart: Check Net Payable >= Sales Org & Vendor MOV
        alt Net Payable < MOV
            Cart-->>Buyer: GraphQL error ERR_VOUCHER_BREACHES_MOV (Shortfall required)
        else Net Payable >= MOV
            Cart->>DB: Save Cart State with Loyalty Breakdown
            Cart-->>Buyer: GraphQL result: Updated Cart (Itemized Savings, Net Total, Pending Points)
        end
    end

    Buyer->>Cart: Submit Checkout Order
    Cart->>Loyalty: Reserve Points (Two-Phase Lock)
    Loyalty->>DB: Update LOYALTY_ACCOUNT (reserved_points, version++)
    Cart->>Order: Submit Order (Cart Items, Loyalty Breakdown)
    Order->>DB: Write Order (order_headers, order_items)
    Order->>Loyalty: Order Completed: Finalize Burned Points (AD-10)
    Loyalty->>DB: Transition reserved -> burned
    Order-->>Cart: Order Confirmed
    Cart-->>Buyer: Order Success Banner

    Note over Order,Loyalty: Later, on delivery confirmation (async, AD-4 / AD-10)
    Order->>DB: Update order_items delivered_qty
    Loyalty->>DB: Read delivery status from order-service tables
    Loyalty->>Talon: Transition Pending -> Available (pro-rata)

    Note over Talon,Notification: Scheduled/native lifecycle notification (AD-5 / AD-12)
    Talon->>Loyalty: POST /api/webhooks/talonone/loyalty-notifications (configured authentication)
    Loyalty->>DB: Persist delivery and deduplicate by X-UUID or receipt key + business-event key
    Loyalty->>Notification: SendLoyaltyNotification(accepted event only)
    Notification-->>Loyalty: Accepted asynchronously
```

---

### 2. Core Entity ERD (PostgreSQL)

```mermaid
erDiagram
    CUSTOMER ||--o{ LOYALTY_ACCOUNT : owns
    LOYALTY_ACCOUNT ||--o{ POINT_TRANSACTION_LEDGER : records
    LOYALTY_ACCOUNT ||--o{ VOUCHER_WALLET : holds
    LOYALTY_ACCOUNT ||--o{ TALONONE_NOTIFICATION_DELIVERY : receives
    CUSTOMER ||--o{ ORDER_LOYALTY_SNAPSHOT : captures
    SELLER_CAMPAIGN ||--o{ SELLER_PROMOTIONAL_LEDGER : generates
    ORDER_LOYALTY_SNAPSHOT ||--o{ SELLER_PROMOTIONAL_LEDGER : links

    LOYALTY_ACCOUNT {
        uuid id PK
        string integration_id UK "MARKET-ACCOUNT-salesOrg-customerCode"
        string customer_code "unique with sales_org; never 'all'"
        string sales_org
        string current_tier
        numeric available_points
        numeric pending_points
        numeric reserved_points
        numeric lifetime_points
        int version
        timestamp tier_valid_until
        timestamp created_at
        timestamp updated_at
    }

    POINT_TRANSACTION_LEDGER {
        uuid id PK
        uuid loyalty_account_id FK
        string order_id "cross-service reference to order-service order_headers.id, not a DB-level FK (separate database)"
        string transaction_type
        numeric point_amount
        numeric balance_after
        timestamp expiry_date
        timestamp created_at
    }

    VOUCHER_WALLET {
        uuid id PK
        uuid loyalty_account_id FK
        string talon_coupon_code
        string voucher_type
        numeric discount_value
        numeric min_spend_mov
        timestamp valid_from
        timestamp valid_until
        string status
    }

    ORDER_LOYALTY_SNAPSHOT {
        uuid id PK
        string order_id UK "cross-service reference to order-service order_headers.id, not a DB-level FK (separate database per AD-10)"
        uuid loyalty_account_id FK
        string sales_org
        numeric gross_subtotal
        numeric seller_voucher_discount
        numeric platform_voucher_discount
        numeric points_discount_value
        numeric points_burned
        numeric pending_points_awarded
        numeric points_activated
        numeric final_net_payable
        jsonb line_item_apportionment
        timestamp created_at
    }

    SELLER_CAMPAIGN {
        uuid id PK
        string seller_id
        string sales_org
        string campaign_name
        numeric budget_cap
        numeric current_spend
        numeric seller_funding_share_pct
        timestamp start_date
        timestamp end_date
        string status
    }

    SELLER_PROMOTIONAL_LEDGER {
        uuid id PK
        uuid seller_campaign_id FK
        uuid order_snapshot_id FK
        string seller_id
        numeric seller_deduction_amount
        string settlement_cycle_id
        timestamp created_at
    }

    LOYALTY_ACCOUNT_SYNC {
        string integration_id PK
        string users_hash "sha256 of sorted users; skip if unchanged"
        timestamp synced_at
    }

    TALONONE_NOTIFICATION_DELIVERY {
        string delivery_key PK "X-UUID for generic webhook; derived receipt key for native notification"
        uuid loyalty_account_id FK
        string notification_type
        string business_event_key UK
        jsonb payload
        timestamp received_at
        timestamp processed_at
    }
```

---

### 3. Source Tree Scaffold

This tree matches the **actual** `rewards-service` repo layout on the `develop` branch (not `main`, which is behind). The service already has a real bounded-context structure for the **rebate** module — `domain/<context>/{model.go, repository.go, mocks/}`, `application/service/<usecase>.go`, `platform/database/postgres/<repo>.go`, `platform/notificationengine/client.go` — and this program follows the same shape for a new `loyalty` bounded context, rather than introducing a different `usecase`/`adapter` layering. Items marked `[existing]` are already in the repo; items marked `[new]` are what this program adds. `go.mod` on `develop` still has **no Talon.One SDK and no `gobreaker`** dependency — AD-1/AD-6/AD-8 require adding both.

```text
rewards-service/                              # dev.azure.com/.../rewards-service.git (develop branch)
  cmd/
    server/
      main.go                                 # [existing] GraphQL entry point
    worker/
      main.go                                 # [existing] run-to-completion job binary; AD-8 Flow 1 background retry plugs in here
  internal/
    config/
      config.go                                # [existing] Server{ServiceName,Port,JWTSecret,NotificationEngineGraphQL}, DB{...} — add TalonOne{APIKey,BaseURL} [new]
    database/
      database.go                              # [existing] DB connection bootstrap, used by cmd/server and cmd/worker
    domain/
      core/
        model.go                               # [existing] shared domain primitives (money, pagination, etc.) — reuse, do not duplicate
      rebatecustomer/ , rebateprogram/ , ...    # [existing] rebate bounded contexts — not touched by this program
      loyalty/                                  # [new] — this program's bounded context, same shape as rebate* above
        model.go                                # LoyaltyAccount, PointTransaction, Voucher aggregates; reservation & tier state (AD-1, AD-2, AD-4)
        repository.go                           # Repository interface (PostgreSQL)
        mocks/repository.go                     # mockgen output, same convention as rebate* contexts
      loyaltysync/                               # [new] — AD-8 B2B account profile sync bounded context
        model.go                                # Account sync state, users-hash (LOYALTY_ACCOUNT_SYNC)
        repository.go                           # Sync-tracking repository interface
        mocks/repository.go
      talononenotification/                      # [new] — AD-12 inbound delivery/deduplication bounded context
        model.go                                # Talon.One X-UUID delivery, business-event key, processing state
        repository.go                           # Durable delivery/idempotency repository interface
        mocks/repository.go
    application/
      service/
        rebate_*.go                             # [existing] rebate use cases — not touched
        transactor.go                           # [existing] Transactor interface (WithinTransaction) — loyalty services reuse this, do not add a second transaction abstraction
        notification_client.go                  # [existing] NotificationEngine interface + RebateNotificationEvent — extend with a LoyaltyNotificationEvent variant [new] rather than a parallel client
        loyalty_evaluate_cart.go                 # [new] Orchestrates session evaluation with Talon.One (AD-1)
        loyalty_reserve_points.go                # [new] Two-phase reservation & optimistic lock (AD-1, AD-2)
        loyalty_finalize_burn.go                 # [new] Transitions reserved -> burned points; called by order-service on order completion (AD-10)
        loyalty_process_delivery_confirmation.go # [new] Itemized pro-rata pending -> available points, reading order-service delivery status (AD-4, no SAP call)
        loyalty_process_talonone_notification.go # [new] Authenticate, deduplicate, map and route an accepted AD-12 delivery
        loyalty_sync_customer_accounts.go        # [new] AD-8 Flow 1: expand `all`, build accounts, skip synced, batch upsert (on accept)
      cron/
        programstatus/ , rebatesnapshot/          # [existing] rebate cron jobs run via cmd/worker job-type dispatch
        loyaltyaccountsync/                       # [new] AD-8 Flow 2 nightly reconciliation, if owned by rewards-service rather than the separate ETL Service — see Open Items
    graph/
      schema/
        rebate*.graphqls                          # [existing] rebate module schemas
        loyalty.graphqls                          # [new] loyalty wallet, mission, voucher, points-burn queries/mutations for FE/mobile BFF
      generated/generated.go                      # [existing] gqlgen output — regenerated via `make generate` once loyalty.graphqls is added
      model/models_gen.go                          # [existing] gqlgen-generated models — extended once loyalty.graphqls is added
      resolver/
        resolver.go                                # [existing] DI root composing all resolvers
        rebate*.resolvers.go                        # [existing]
        loyalty.resolvers.go                        # [new] resolvers for evaluate-cart-session, reserve/finalize points, wallet queries — call into internal/application/service
    platform/
      database/
        postgres/
          rebate_*.go                              # [existing] rebate repository implementations
          loyalty_repository.go                    # [new] implements domain/loyalty.Repository
          loyalty_sync_repository.go               # [new] implements domain/loyaltysync.Repository (loyalty_account_sync table)
          talonone_notification_repository.go      # [new] implements durable delivery/receipt and business-event deduplication (AD-12)
        template/                                   # [existing] report/template queries — not touched
      notificationengine/
        client.go                                  # [existing] GraphQL client to notification-engine, implements service.NotificationEngine (currently only SendRebateNotification) — add SendLoyaltyNotification [new] for AD-5 CleverTap lifecycle events, same client/connection
      talonone/                                     # [new] — does not exist on develop; required for AD-1, AD-6, AD-8
        client.go                                   # Talon.One Go SDK client wrapper (AD-1)
        mapper.go                                   # Maps eZRx payloads to Talon.One session
        profile_client.go                           # Batch upsert of B2B account profiles (<=1000, silent=yes) (AD-8)
        circuit_breaker.go                          # Gobreaker v2 dual-mode wrapper (Fail-Closed/Open) (AD-6) — add github.com/sony/gobreaker/v2 to go.mod
    transport/
      http/
        healthcheck/healthcheck.go                  # [existing] GET /api/healthcheck/readiness
        talononewebhook/handler.go                   # [new] POST /api/webhooks/talonone/loyalty-notifications; external inbound exception to GraphQL (AD-12)
    util/
      money.go , date.go , pagination.go , ...       # [existing] shared helpers — reuse for loyalty money/date handling, do not duplicate
  go.mod                                              # [existing] add: talon-one Go SDK, github.com/sony/gobreaker/v2 — neither present today
```

---

## Capability → Architecture Map

| Capability / Area                                                                                                                           | Lives in                                                                                                                                                                       | Governed by                            |
| ------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------- |
| **Voucher Wallet & Cart-Page Stacking (FR-15 to FR-20, FR-26, FR-34)**                                                                | `cart-service/calculate_waterfall.go`, Talon.One                                                                                                                             | `AD-1`, `AD-2`, `AD-3`           |
| **PLP/PDP Estimated Promotional Price (FR-33)**                                                                                       | `cart-service`, Redis estimated-price cache, `rewards-service` GraphQL evaluation on cache miss                                                                              | `AD-11`                              |
| **Strict Multi-Bucket MOV & Burn Ceiling (FR-25, FR-31, FR-32)**                                                                      | `cart-service/apply_voucher.go`                                                                                                                                              | `AD-2`                               |
| **Two-Phase Points Burn (FR-21, FR-22, FR-24)**                                                                                       | `rewards-service/internal/application/service/loyalty_reserve_points.go`                                                                                                     | `AD-1`, `AD-2`                     |
| **Itemized Pro-Rata Accrual & Pending→Available (FR-23, FR-27)**                                                                     | `rewards-service/internal/application/service/loyalty_process_delivery_confirmation.go`                                                                                      | `AD-4`                               |
| **Order Completion Trigger & Legacy APL Phase-1 Exclusion (FR-21, FR-27)**                                                         | `order-service` (order/delivery tables); `order-manager/logic/aplOrderLoyalty.go` and `payment-engine/logic/aplPaymentLoyalty.go` remain legacy Indonesia-only paths, outside Phase 1                    | `AD-10`                              |
| **Tier Engine & Missions (FR-37 to FR-41)**                                                                                           | Talon.One, `rewards-service`, ETL Service                                                                                                                                    | `AD-1`, `AD-5`, `AD-8`, `AD-9` |
| **B2B Account Profile Sync on accept (FR-08, FR-09, FR-10, FR-54)**                                                                   | `rewards-service/internal/application/service/loyalty_sync_customer_accounts.go`, `internal/platform/talonone/profile_client.go`                                           | `AD-8`                               |
| **Nightly account sync (AD-8 Flow 2)**                                                                                                | ETL Service job                                                                                                                                                                | `AD-8`                               |
| **ETL: tier/mission attributes to Talon.One (onboardedDate, acquisitionType, ezrxOrderCount, monthlySpendBaseline) (FR-37 to FR-41)** | ETL Service job, reading `order-service` tables directly                                                                                                                     | `AD-9`, `AD-10`                    |
| **Seller Portal & Settlement (FR-45 to FR-47)**                                                                                       | `settlement-service/`, `SELLER_PROMOTIONAL_LEDGER`                                                                                                                         | `AD-7`                               |
| **CleverTap Lifecycle Notifications (FR-28, FR-53)**                                                                                  | `rewards-service/internal/platform/notificationengine/client.go` (existing, extended) → `notification-engine` service (`logic/clevertapNoti.go`, `util/clevertap.go`) | `AD-5`                               |
| **Talon.One Inbound Lifecycle Notifications (FR-28, FR-38, FR-40, FR-41, FR-53)**                                                    | `rewards-service/internal/transport/http/talononewebhook/handler.go`, `TALONONE_NOTIFICATION_DELIVERY`, `loyalty_process_talonone_notification.go` | `AD-5`, `AD-12`                     |
| **Mixpanel Behavioral Analytics (FR-57)**                                                                                             | Frontend only: `frontend/utils/mixpanelUtils.tsx`, `frontend/constants/mixpanelConst` — no backend code                                                                   | `AD-5`                               |
| **Dual-Mode Circuit Breaker (FR-36)**                                                                                                 | `rewards-service/internal/platform/talonone/circuit_breaker.go`                                                                                                              | `AD-6`                               |

---

## Deferred

| Deferred Item                                              | Reason for Deferral                                                                                         |
| ---------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| **AR Gamified In-Store Missions**                    | Future phase exploration; current focus is core digital ordering streaks and transactional missions.        |
| **Cross-Principal Consolidated Points Coalition**    | Commercial alignment across competing pharma principals deferred to Phase 2.                                |
| **Dynamic ML-Driven Personalized Point Burn Ratios** | Fixed conversion ratios established per Sales Org for launch transparency; dynamic pricing models deferred. |
