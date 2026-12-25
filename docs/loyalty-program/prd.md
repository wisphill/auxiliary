---
title: "eZRx+ Loyalty & Rewards Program — Product Requirements Document (PRD)"
status: complete
created: 2026-06-08
updated: 2026-09-30
version: 2.4
author: "JHChoo / Pankaj Bishnoi (Product Management, eZRx)"
deliveryStrategy: single-phase
markets:
  - MY
  - VN
  - TH
  - SG
  - PH
  - KH
  - TW
classification:
  projectType: saas_b2b
  domain: healthcare
  complexity: high
  projectContext: brownfield
inputDocuments:
  - source-documents/2026-09-30-initial-loyalty-prd.md
  - source-documents/2026-09-30-loyalty-program-add-ons-sow.md
  - _bmad-output/planning-artifacts/2026-08-21-loyalty-program/architecture.md
  - _bmad-output/planning-artifacts/2026-08-21-loyalty-program/product-brief.md
---

# Product Requirements Document (PRD): eZRx+ Loyalty & Rewards Program (Single-Phase Consolidated Baseline)

## 1. Executive Summary & Strategic Objectives

### 1.1 Executive Summary
The **eZRx+ Loyalty & Rewards Program** establishes an enterprise-grade B2B customer engagement, promotion, and rewards ecosystem across the eZRx+ platform (Web and Mobile App). Operating as a headless, API-first architecture powered by **Talon.One** (rule, voucher, points, and gamification engine) alongside **SAP S/4HANA** (pricing conditions, tax compliance, and financial settlement), **CleverTap** (lifecycle communications), and **Mixpanel** (behavioral analytics), the platform transforms transactional purchasing into an active, habit-forming marketplace experience.

This PRD consolidates the **Initial Loyalty PRD** and the **Loyalty Program Add-ons Statement of Work (SOW)** into a unified, **single-phase delivery package**. The initiative launches simultaneously as a single cutover across **7 designated operating markets**: **Malaysia (MY), Vietnam (VN), Thailand (TH), Singapore (SG), Philippines (PH), Cambodia (KH), and Taiwan (TW)**.

### 1.2 Core Boundaries & Scope Principles
* **Market Scope:** Strictly bounded to the 7 defined operating markets: **MY, VN, TH, SG, PH, KH, and TW**. All current markets in scope are **post-payment markets**.
* **Prepaid Order Exclusion:** Prepaid Normal orders (e.g., Korea / KR market) are explicitly **OUT OF SCOPE**.
* **Ordering Module Scope:** The customer-facing purchasing scope is centered strictly on the **Ordering module** (catalog browsing with estimated prices, homepage voucher discovery & opt-in, cart page voucher application, and checkout points-as-cash redemption & order placement).
* **Return & Payment Module Boundaries:**
  * Applying vouchers or redeeming points within Return Request workflows or Payment gateways is strictly **OUT OF SCOPE** (users cannot apply vouchers or redeem points in these modules).
  * However, **backend lifecycle hooks are strictly IN SCOPE**:
    * **Payment Hook:** Awarding and transitioning pending points to available/credited status upon SAP payment confirmation.
    * **Return Hook:** Automated deduction and clawback of loyalty points upon order cancellation or return (via status updates from SAP to eZRx, forwarded to Talon.One), including driving balances negative when spent.
* **Voucher Application Boundary (Cart Page Only):** Vouchers can **ONLY be applied on the Cart page**. The checkout page displays the summary of applied discounts but does not support searching, selecting, or inputting vouchers.
* **Voucher Stacking Limit:** **Maximum 1 voucher at a time** can be applied to an order.
* **Voucher Types:** Two voucher types are supported: **Cash Voucher** (fixed cash value discount) and **Discount Voucher** (percentage or tiered discount). In both cases, the calculated discount amount is applied to the **Subtotal** and transmitted to SAP.
* **Price Override Compatibility:** In scenarios where line items have a **Price Override**, the system **still allows** eligible voucher discounts to be applied against the Subtotal.
* **Cart Points Earned Preview:** The Cart page explicitly displays **how many points the user will get when they place this order**.
* **MOV Calculation:** Minimum Order Value (MOV) is calculated **after applying the voucher** (for both cash and discount vouchers).
* **Direct Points-as-Cash Subtotal Deduction (No Voucher Intermediary):** Customers can apply active loyalty points as a direct cash discount during checkout with customizable point inputs or a "Use Max" option. Points subtract **directly from the Subtotal** and instantly update the order summary. There is no need to convert points into a voucher; used points are simply deducted from the ledger upon order completion.
* **Engine Ownership Boundary (Talon.One Scope):** Campaign management, rule builder configuration, budget caps, campaign cloning, and multi-tenant market isolation are part of **Talon.One's native scope**. eZRx only consumes backend evaluation logic and effects from Talon.One via API; eZRx does **not** manage campaigns, rules, or the core promotion engine within eZRx.
* **Omnichannel Notification Channels:** CleverTap automated lifecycle notifications are strictly restricted to **Push and Email**.
* **Product Catalog Synchronization:** Product catalog data is synchronized to Talon.One without prescribing a specific integration mechanism (batch ETL vs. real-time API), as the technical integration method is not yet finalized.
* **Point Issuance & Lifecycle Hooks:**
  * **Pending State:** Points are awarded right after order creation but remain in `Pending` state until **Payment completion confirmation is received on Invoice status** (applicable to both post-paid orders with digital payments and post-paid orders without digital payments / offline credit).
  * **Digital Payment Flag to Talon.One:** The system explicitly passes information to Talon.One indicating whether the payment mode is **digital or offline**, allowing Talon.One rules to award bonus points or multipliers for digital payments.
  * **Cancelled Orders:** The system immediately deducts `Pending` points upon order cancellation.
  * **Returned Orders:** Points are deducted on a **Pro-rata basis** based on returned line items. If points were already credited and spent, the customer's point balance is permitted to go into a **Negative** state (recovered against future order accruals).
  * **Exchange Orders:** The system deducts the points of the previous item and awards the points of the new item, passing the **previous order item / order ID** to Talon.One.

---

## 2. Target Personas & Core User Journeys

### 2.1 B2B Buyer (Pharmacist, Clinic Purchaser, Hospital Procurement Lead)
* **Profile:** Orders pharmaceuticals and medical supplies weekly or bi-weekly. Highly margin-sensitive, prioritizes prompt fulfillment, and values transparent financial reconciliation.
* **Journey (Ordering Module Scope):**
  1. **Discovery & Opt-In:** Logs into eZRx+ (Web or Mobile App). Enrolls via registration T&Cs or clicks "Explore your benefits" on the top navigation bar. Discovers active vouchers directly on the **Homepage Loyalty Voucher Section**.
  2. **Catalog Browsing & Estimated Price:** Browses commercial products; PDP and PLP display server-side estimated prices factoring in the auto-applied best eligible voucher. Ineligible items (Gimmicks, Samples, Covid products) clearly indicate promotional exclusion.
  3. **Cart Assembly & Voucher Application (Cart Page Only):** Navigates to the **Cart page** (the exclusive module for voucher application).
     * The Cart page displays a live preview: **"You will earn [X] points on this order."**
     * The buyer can apply **maximum 1 voucher at a time** (either a Cash Voucher or a Discount Voucher).
     * The system tags the highest-saving eligible voucher as **"Best Value"** and auto-applies it, while unavailable vouchers are displayed as greyed-out with disabled buttons and clear qualification reasons (e.g., minimum spend shortfall).
     * The buyer can manually enter a promo code or select a different voucher in the Cart voucher drawer.
     * If products in the cart have a **Price Override**, the voucher discount is still permitted to apply against the Subtotal.
     * The cart automatically evaluates whole-cart voucher distribution proportionally across multi-seller sub-orders (excluding sample/gimmick items).
     * After applying the voucher, the system recalculates the Net Subtotal and validates that it meets or exceeds the MOV. If below MOV, a top-up shortfall banner is displayed.
  4. **MOV Guardrail & Points Redemption (Checkout):** Navigates from Cart to Checkout. In Checkout, the buyer views the applied voucher summary and applies active points as a **direct cash discount** against the Subtotal (using custom point input or "Use Max"). The discount directly reduces the Subtotal with no voucher conversion required. The UI dynamically clamps point redemption so that post-discount net payable meets MOV.
  5. **Order Submission & Itemized Confirmation:** Submits order. The order confirmation screen and **Buyer Order Confirmation Email** display an itemized financial summary detailing subtotals, applied voucher code, redeemed points cash value, shipping, grand total, and pending points earned.
  6. **Points Activation & Gamification:** Points are initially in `Pending` state. Once SAP transmits payment completion confirmation on the invoice status, points transition from `Pending` to `Available`. If paid digitally, the buyer receives bonus points as configured in Talon.One.

### 2.2 3P Marketplace Seller & Principal Brand Manager
* **Profile:** Commercial category lead driving SKU market share, launching new therapeutic lines, and co-funding promotions.
* **Journey:**
  1. **Campaign Creation:** Configures targeted brand vouchers or point multipliers with defined budget caps, SKU scopes, and customer tier eligibility natively in Talon.One.
  2. **Order Notification:** Receives an updated **Seller Order Confirmation Email** for each transaction, itemizing gross subtotal, applied voucher deductions, and final payable amount with a direct link to the Seller Portal.
  3. **Performance Monitoring:** Accesses the **Seller Promotion History Dashboard** to filter and track real-time campaign performance—total discount amounts, order counts, average discount costs, and line-item transaction logs.
  4. **Financial Reconciliation:** Downloads the **Exportable Financial Reconciliation Report (CSV)** to audit platform disbursements against internal ERP accounting, verifying net payouts after voucher deductions and return/clawback adjustments.

### 2.3 Market Admin & Regional Super Admin
* **Profile:** Commercial operations manager administering market-specific promotional budgets, fraud controls, and campaign rules.
* **Journey:**
  1. **Rule Administration (Talon.One Scope):** Configures voucher campaigns and budget caps in Talon.One's native Rule Builder across the 7 isolated per-market applications.
  2. **Risk & Account Management:** Flags compromised or abusive accounts, triggering instant suspension of point earning, spending, and pending redemptions. Deactivates accounts on Talon.One, triggering automated ledger freezes in eZRx+.
  3. **Cross-Market Reporting:** Regional super admins review cross-market redemption velocity, clone high-performing campaign templates across the 7 countries in Talon.One, and export behavioral telemetry to Mixpanel.

### 2.4 Finance Controller & Operations Lead
* **Profile:** Responsible for monthly accounting close, promotional tax compliance, and ERP ledger reconciliation.
* **Journey:**
  1. Audits monthly voucher redemptions, points liabilities, and breakage reports.
  2. Reconciles SAP S/4HANA pricing condition records (`ZV01` for vouchers, `ZP01` for points burn) with Talon.One transaction ledgers.
  3. Verifies statutory tax compliance (e.g., Vietnam Decree 81 50% discount cap and Decree 123 itemized VAT invoice apportionment).

---

## 3. Scope & Core Promotional Rules

### 3.1 Single-Phase Delivery Strategy & Market Scope
This initiative is delivered as a **single comprehensive phase** covering Web and Mobile App across strictly **7 designated operating markets**:
* **Markets:** Malaysia (**MY**), Vietnam (**VN**), Thailand (**TH**), Singapore (**SG**), Philippines (**PH**), Cambodia (**KH**), and Taiwan (**TW**).
* **Post-Payment Alignment:** All 7 launch markets operate on post-payment terms. Prepaid normal orders (e.g., KR market) are explicitly excluded from scope.
* **Localization:** Multi-currency, multi-language translation, and market-specific sales organization configurations for all 7 markets are delivered at launch cutover.

### 3.2 Module Scope & System Boundaries
* **Ordering Module (IN SCOPE):**
  * Homepage Loyalty Voucher Section & Opt-in navigation.
  * Product Catalog (PLP, PDP, Search) with Estimated Price Display & Product Type Restriction gating.
  * **Cart Page (EXCLUSIVE VOUCHER APPLICATION POINT):** All browsing, searching, selection, auto-applying, and manual code entry of vouchers occurs **exclusively on the Cart page**.
  * **Points Preview on Cart:** Cart page explicitly displays the total points the user will earn upon placing the order.
  * Checkout Module: Displays applied voucher summary, provides points-as-cash direct subtotal redemption (input & "Use Max"), validates dynamic burn ceilings, enforces strict MOV, and finalizes orders.
  * Order Confirmation & Buyer/Seller Email Notifications.
* **Return & Payment Modules (OUT OF SCOPE for UI / Promotions):**
  * Applying vouchers or redeeming points within Return Request workflows or Payment gateways is strictly **OUT OF SCOPE** (users cannot apply vouchers or redeem points in these modules).
* **Backend Lifecycle Hooks (IN SCOPE):**
  * **Payment Confirmation Hook:** Backend consumption of payment completion confirmation on invoice status to transition points from `Pending` to `Available`.
  * **Return / Refund / Exchange Hook:** Backend consumption of SAP/eReturns events to calculate and execute proportional point clawbacks on returns/cancellations, including driving customer point balances negative when previously spent, and handling exchange order point adjustments with previous order item/ID linkage.

### 3.3 Product Types Restriction
The loyalty program strictly restricts promotional benefits based on product classification:
* **Eligible Product Types:** Commercial Products, Combo Scheme Products, and Bundle Products. These products are fully eligible for voucher discounts, point earning accruals, points-as-cash redemptions, and estimated price calculations.
* **Excluded Product Types:** Gimmick Products, Sample Products, and Covid-related Products. These products **must NOT** be counted toward points earning, cannot be discounted via vouchers or points, and are strictly excluded from minimum spend qualifying calculations.

### 3.4 Multi-Seller Whole-Cart Discount Distribution
In multi-seller checkout scenarios:
* Whole-cart platform vouchers and redeemed loyalty points are **proportionally distributed** across qualifying sub-orders based on the relative commercial value of each sub-order.
* Excluded items (e.g., samples, gimmicks) are filtered out prior to apportionment to guarantee accurate seller payout settlement, transparent order confirmations, and pristine Seller Portal financial reconciliation.

### 3.5 Cart Page Promotional Rules & Voucher Governance
* **Application Location:** Vouchers can **ONLY be applied on the Cart page**.
* **Maximum 1 Voucher:** A buyer can apply **maximum 1 voucher at a time** per order (either a Cash Voucher or a Discount Voucher). Stacking multiple vouchers together is not permitted.
* **Voucher Types:**
  1. **Cash Voucher:** Provides a fixed cash monetary discount (e.g., $10 off).
  2. **Discount Voucher:** Provides a percentage or tiered discount (e.g., 5% off).
  * In both cases, the calculated discount amount applies directly to the **Subtotal** and is shared with SAP for pricing condition mapping.
* **Price Override Scenarios:** If an item or cart has a **Price Override** (e.g., special customer pricing), the system **still allows** eligible voucher discounts to be applied against the Subtotal.
* **MOV Calculated Post-Voucher:** For both cash vouchers and discount vouchers, **MOV is calculated after applying the voucher**. The resulting Net Subtotal must meet or exceed the MOV threshold. If below MOV, application is blocked and a top-up shortfall banner is displayed.
* **Points Earned Display:** The Cart page dynamically calculates and displays: *"You will earn [X] points on this order."*

### 3.6 Direct Points-as-Cash Redemption (No Voucher Intermediary)
* **Direct Subtotal Deduction:** During checkout, customers can apply active loyalty points as a **direct cash discount** against the Subtotal. Points subtract directly from the Subtotal, instantly updating the order summary.
* **No Voucher Generation:** Applying points does **NOT** generate or require a voucher intermediary. Points are directly consumed from the customer's balance upon order completion.
* **User Controls:** The checkout UI provides customizable point numeric input fields, quick-select increments, and a "Use Max" button.
* **Dynamic Burn Clamping:** Point redemption is dynamically clamped:
  $$\text{Max Points Burn} = \min\left(\text{Available Balance},\; \frac{\text{Post-Discount Subtotal}}{\text{Point Value}},\; \frac{\text{Gross Subtotal} - \text{Voucher} - \text{MOV}}{\text{Point Value}}\right)$$

### 3.7 Loyalty Point Issuance & Lifecycle Governance
* **Post-Paid Normal Orders:** Points are awarded immediately after order placement in a `Pending` state.
* **Pending to Available Transition:** Points remain `Pending` until **Payment completion confirmation is received on Invoice status**. This rule applies uniformly to:
  * Post-paid orders having digital payments.
  * Post-paid orders not having digital payments (offline payments / credit terms).
* **Digital Payment Signaling to Talon.One:** The system passes `payment_mode: "digital" | "offline"` to Talon.One. Talon.One can evaluate rules awarding more points / multipliers for digital payments.
* **Cancelled Orders:** For post-payment markets (all 7 markets in scope), the system immediately deducts `Pending` points upon order cancellation.
* **Returned Orders (Pro-Rata Clawback & Negative Balance):** Points are deducted on a **Pro-rata basis** corresponding to returned line items. If the customer has already spent the awarded points, their point balance is permitted to go **Negative**, which will be automatically recovered against future point accruals.
* **Exchange Orders:** When an exchange order occurs, the system deducts the points associated with the previous item and awards points for the new item. The system passes the **previous order item / order ID** to Talon.One for cross-referencing and ledger adjustment.
* **Prepaid Orders:** Prepaid normal orders (e.g., KR market) are explicitly out of scope.

---

## 4. Functional Requirements

### 4.1 Pillar 1 — Loyalty Enrollment, Consent & Risk Lifecycle Management

* **FR-01: New Customer Registration Opt-In**  
  The system shall enable new B2B customers in the 7 target markets to opt into the loyalty program via updated Terms & Conditions during the registration workflow on Web and Mobile App.
* **FR-02: Existing Customer Opt-In & Navigation Entry**  
  The system shall allow existing customers to explicitly enroll in the loyalty program from Account Settings and via an "Explore your benefits" entry point prominently displayed on the top navigation bar.
* **FR-03: Consent Status Visibility**  
  The system shall allow enrolled members to view their active consent status and program terms at any time within their account profile.
* **FR-04: Member Opt-Out & Data Deletion**  
  The system shall provide an opt-out mechanism that freezes the member's loyalty point ledger, revokes access to loyalty features, initiates data deletion per local PDPA regulations, and supports seamless re-enrollment (restoring historical ledger state).
* **FR-05: Non-Enrolled Customer Gating**  
  The system shall restrict loyalty program features (voucher wallet, points earning, points redemption, missions, rewards catalog) to enrolled members, displaying informational teasers to non-enrolled users.
* **FR-06: Fraudulent Account Suspension**  
  The system shall immediately suspend point earning, points spending, and pending redemptions when an account is flagged as fraudulent or high-risk by administrators. When a suspended user attempts to access loyalty features, the system shall present a generic support contact prompt (*`"Your loyalty account requires assistance. Please contact Customer Support."`*).
* **FR-07: Talon.One Deactivated Account Processing**  
  When an administrator sets a customer's status to deactivated on Talon.One, the system shall receive the webhook event, automatically freeze the customer's point ledger in eZRx+, and revoke all access to loyalty features across Web and Mobile App.

---

### 4.2 Pillar 2 — Card-Based Account Model (B2B Hierarchy)

* **FR-08: Organization-Level Loyalty Card Assignment**  
  The system shall assign a single loyalty card (holding the shared points ledger, tier status, and voucher wallet) to each enrolled healthcare organization (clinic, pharmacy, hospital account), identified by the eZRx `soldTo` customer code.
* **FR-09: Multi-User Organization Linking**  
  The system shall support linking multiple individual user accounts belonging to the same organization to the shared organization loyalty card.
* **FR-10: Shared Pool Contribution**  
  All qualifying orders placed by any linked user within the organization shall contribute points to the shared organization loyalty card balance.
* **FR-11: User-Level Redemption Permissions**  
  The system shall enforce configurable role-based redemption permissions, allowing administrators to restrict points-as-cash redemption and catalog reward redemptions to authorized purchasing managers while allowing standard ordering staff to earn points.
* **FR-12: Shared Ledger & Tier Transparency**  
  All linked users shall have real-time visibility into the organization's shared point balance, transaction history (with user attribution per transaction), and tier status across Web and Mobile App.

---

### 4.3 Pillar 3 — Voucher & Coupon Engine (Cart Page Application)

* **FR-13: Homepage Loyalty Voucher Section**  
  The system shall display a dedicated Loyalty Voucher Section on the eZRx+ homepage, allowing enrolled users to browse, filter, sort, claim available vouchers, and redeem points for vouchers directly from the homepage.
* **FR-14: Buyer Voucher Wallet & Cart-Only Application Rule**  
  The system shall provide a centralized Voucher Wallet accessible via buyer profile and the **Cart page**. The system shall strictly restrict voucher search, selection, and application to the **Cart page** only; the Checkout page shall display applied voucher savings in the order summary but shall NOT support voucher selection or code entry.
* **FR-15: Multi-Condition Voucher Eligibility & Targeting**  
  The system shall evaluate voucher eligibility in real time via Talon.One based on Sales Org (MY, VN, TH, SG, PH, KH, TW), Customer Group/Hierarchy, Product Attributes (Category, Brand, Principal, SKU Whitelist/Blacklist), and Payment Terms.
* **FR-16: Maximum 1 Voucher at a Time & Voucher Types**  
  The system shall enforce that **maximum 1 voucher at a time** can be applied on the Cart page. The system shall support two voucher types:
  1. **Cash Voucher:** Deducts a fixed monetary discount amount.
  2. **Discount Voucher:** Deducts a percentage or tiered discount amount.
  In both cases, the discount amount is deducted from the **Subtotal** and transmitted to SAP for pricing condition mapping.
* **FR-17: "Best Value" Voucher Auto-Tagging on Cart Page**  
  During cart review on the Cart page, the system shall automatically identify and tag the eligible voucher providing the highest monetary discount as **"Best Value"**, pre-selecting it by default (respecting the 1-voucher limit) while allowing manual override or removal.
* **FR-18: Unavailable Voucher Display on Cart Page**  
  The system shall display ineligible vouchers in the Cart page voucher drawer as greyed-out with disabled selection buttons, accompanied by clear inline explanatory text indicating why the voucher is unavailable (e.g., minimum spend shortfall, missing required brand SKU).
* **FR-19: Manual Promo Code Input on Cart Page**  
  The system shall provide a manual promo code input field exclusively on the **Cart page** with real-time validation against Talon.One, providing instant error feedback for invalid, expired, or out-of-budget codes.
* **FR-20: Price Override Voucher Compatibility**  
  In cases where items in the cart have a Price Override applied, the system shall **still allow** eligible voucher discounts to be applied against the Subtotal.
* **FR-20a: Order Cancellation Voucher Lifecycle**  
  In the event of a full order cancellation prior to delivery, the system shall automatically restore single-use vouchers back to the buyer's wallet. In partial returns, applied vouchers are considered consumed, and credit notes reflect net paid prices.

---

### 4.4 Pillar 4 — Loyalty Points Engine (Issuance, Burn, FIFO, Clawbacks & Exchanges)

* **FR-21: Real-Time Point Accrual (Ordering Module Post-Paid Scope)**  
  The system shall calculate points accrual on qualifying spend within the Ordering module (Commercial, Combo Scheme, and Bundle products only; strictly excluding Gimmicks, Samples, and Covid items) for post-paid orders across the 7 target markets. Prepaid normal orders (e.g., KR market) are explicitly excluded from accrual.
* **FR-22: Digital Payment Mode Signaling to Talon.One**  
  During order checkout and placement, the system shall capture whether the payment method is digital or offline and pass `payment_mode: "digital" | "offline"` to Talon.One, enabling Talon.One rules to award bonus points or multipliers for digital payment adoption.
* **FR-23: Point Lifecycle — Pending to Available on Invoice Payment**  
  For all post-paid orders (both digital payment and offline payment), points awarded upon order placement shall be recorded in a `Pending` state. The system shall transition points from `Pending` to `Available` only upon receiving **Payment completion confirmation on Invoice status** from SAP/payment gateway.
* **FR-24: Points-as-Cash Direct Checkout Redemption (Subtotal Deduction)**  
  The system shall allow customers to apply active loyalty points as a **direct cash discount during checkout**—with customizable point inputs or a "Use Max" option; instantly updating the order summary and deducting used points upon order completion. Points subtract directly from the Subtotal with no need to convert points into a voucher.
* **FR-25: Dynamic Point Burn Ceiling & Validation Feedback**  
  The system shall provide real-time validation during points redemption, preventing input exceeding available balances, capping redemptions at the post-discount order total, enforcing MOV floors, and displaying inline validation errors.
* **FR-26: First-In-First-Out (FIFO) Points Deduction**  
  The system shall automatically deduct points using FIFO logic during redemption (both for checkout direct cash discounts and catalog reward redemptions), consuming the customer's oldest active points first to minimize expiration risk.
* **FR-27: Point Deductions for Order Cancellations, Returns & Exchanges**  
  The system shall execute point deductions based on order lifecycle events:
  1. **Cancelled Orders:** Deduct `Pending` points immediately upon order cancellation.
  2. **Returned Orders:** Deduct points on a **Pro-rata basis** corresponding to returned line items. If points were already credited and spent, the customer's point balance is permitted to go **Negative**, recovered against future order accruals.
  3. **Exchange Orders:** Deduct points for the previous returned item and award points for the new replacement item, passing the **previous order item / order ID** to Talon.One for ledger reconciliation.
* **FR-28: Point Expiry Policy & Notification Workflows**  
  Points shall expire on a rolling 12-month basis (or campaign-specific override). Talon.One shall emit automated webhooks to CleverTap to trigger urgency notifications at T-30 days and T-7 days prior to expiration.
* **FR-29: Point Balance Display & Audit Transaction Log**  
  The system shall display total credited, pending, and expiring points on Web and Mobile App, accompanied by an itemized transaction ledger logging all credit, debit, clawback, and expiration events.

---

### 4.5 Pillar 5 — Checkout Promotion Module & Pricing Integration

* **FR-30: Real-Time Cart Evaluation & Points Preview on Cart Page**  
  The eZRx Backend shall call Talon.One on cart updates to evaluate line items, customer attributes, and applied coupons, returning calculated discounts, applied effects, and projected points earnings. The Cart page shall explicitly display: **"You will earn [X] points on this order."**
* **FR-31: Strict MOV Enforcement Post-Voucher Application**  
  The Cart and Checkout modules shall enforce the strict net floor MOV calculated **after applying the voucher** (both cash and discount vouchers) to the Subtotal. If applied discounts breach the threshold, the system blocks checkout progression and renders a prominent banner stating the exact shortfall amount needed to qualify.
* **FR-32: Multi-Seller Whole-Cart Discount Distribution**  
  The checkout engine shall allocate whole-cart platform discounts and redeemed points cash values proportionally across seller sub-orders, excluding non-commercial items (samples, gimmicks) to ensure accurate sub-order invoicing.
* **FR-33: Product Estimated Price Display**  
  The system shall display estimated promotional prices on product listing pages (PLP), product detail pages (PDP), and homepage modules, calculating estimates server-side with a cache TTL $\le 2\text{ minutes}$.
* **FR-34: Additive Stacking with Wholesale Rebates**  
  The pricing engine shall apply loyalty vouchers and points-as-cash discounts additively on top of SAP/Vistex volume trade schemes without mutual exclusion.
* **FR-35: Order Discount Metadata Persistence**  
  Every completed order shall persist comprehensive loyalty metadata (voucher code, voucher discount amount, voucher sponsor, points burned, points cash value, points earned, campaign IDs) for ERP and reporting reconciliation.
* **FR-36: Circuit Breaker Graceful Degradation**  
  If the loyalty engine is unreachable or response time exceeds 500ms, the circuit breaker shall activate: voucher and point redemptions fail-closed with HTTP 503 retry prompts, while standard orders proceed fail-open with points accruals queued for asynchronous replay.

---

### 4.6 Pillar 6 — Loyalty Tiers, Missions & Rewards Catalog

* **FR-37: 4-Tier Loyalty Hierarchy**  
  The system shall maintain a 4-tier loyalty hierarchy (Bronze, Silver, Gold, Platinum) evaluated on rolling 12-month qualifying spend per Sales Org currency across the 7 markets.
* **FR-38: Automated Progression & Grace Periods**  
  The system shall automatically upgrade member tiers in real time upon reaching spend thresholds and manage annual tier re-qualification with a 30-day grace period.
* **FR-39: Tier Benefits Engine**  
  The system shall grant tier-specific benefits including point multipliers ($1.0\times$ to $1.5\times$), tier-exclusive voucher drops, and priority customer service routing for top tiers.
* **FR-40: Gamified Mission Discovery & Streaks**  
  Enrolled members shall have access to gamified missions in the Loyalty Hub, including milestone spend challenges, multi-week ordering streaks, and cross-seller discovery quests.
* **FR-41: Real-Time Mission Progress & Reward Crediting**  
  The Loyalty Hub shall display real-time progress indicators for active missions and automatically credit bonus points or vouchers upon mission completion.
* **FR-42: Rewards Catalog Browsing**  
  Enrolled members shall be able to browse a rewards catalog featuring platform vouchers, seller coupons, and 3rd-party rewards, complete with point cost, validity, and affordability status.
* **FR-43: Points-to-Reward Catalog Redemption**  
  The system shall allow members to exchange active points for catalog rewards, deducting points via FIFO logic, issuing the voucher directly to the member's wallet, and updating balances in real time.

---

### 4.7 Pillar 7 — Admin & Seller Portal Operations (Talon.One Scope Delineation)

* **FR-44: EZ Rx Admin Portal Order Summary Loyalty Visibility**  
  The Admin Portal order and item detail screens shall display full loyalty data, including vouchers applied, discount sources, points burned, and points earned.
* **FR-45: Seller Portal Order Summary Loyalty Visibility**  
  The Seller Portal order detail screens shall surface itemized loyalty financial data, displaying gross subtotal, seller voucher deductions, platform voucher allocations, and net seller payable.
* **FR-46: Seller Promotion History Dashboard**  
  The Seller Portal shall provide sellers with an aggregated dashboard featuring dynamic filters by date range and campaign name to monitor total promotional discount amounts, qualifying order counts, average discount costs, and detailed line-item transaction histories. (Data retrieved from eZRx; no direct integration between Seller Portal and Talon.One).
* **FR-47: Seller Exportable Financial Reconciliation Report**  
  The Seller Portal shall generate downloadable CSV reports for selected date ranges, containing detailed order metadata, discount breakdowns, and return/clawback adjustments, enabling sellers to reconcile platform payouts with internal ERP systems. (Data retrieved from eZRx; no direct integration between Seller Portal and Talon.One).
* **FR-48: Campaign Management Rule Builder (Talon.One Native Scope)**  
  *(Note: Part of Talon.One scope. eZRx only consumes backend logic from it and does not manage campaigns, rules, or the core engine on eZRx.)*  
  Administrators configure promotion campaigns, multi-level budget caps (global, daily, per-customer), and campaign schedules directly within Talon.One's native Rule Builder.
* **FR-49: Regional Campaign Cloning & Analytics (Talon.One Native Scope)**  
  *(Note: Part of Talon.One scope. eZRx only consumes backend logic from it.)*  
  Regional super admins evaluate campaign performance and clone campaign templates across the 7 market applications within Talon.One.
* **FR-50: Multi-Tenant RBAC & Market Isolation (Talon.One Native Scope)**  
  *(Note: Part of Talon.One scope. eZRx only consumes backend logic from it.)*  
  Role-based access control and tenant isolation are enforced natively within Talon.One to restrict market admins to their assigned market Application.

---

### 4.8 Pillar 8 — Omnichannel Notifications & Email Updates (Push & Email Only)

* **FR-51: Buyer Order Confirmation Email Financial Summary**  
  The system shall update the buyer order confirmation email template to include an itemized financial summary detailing gross subtotals, applied voucher code, redeemed points cash value, shipping fees, net total payment, and a loyalty summary showing pending points earned on the order.
* **FR-52: Seller Order Confirmation Email Financial Summary**  
  The system shall update the seller order confirmation email template to include an itemized financial summary detailing initial subtotals, applied discount amounts, and grand net totals, accompanied by a direct action button linking to the Seller Portal order details page.
* **FR-53: CleverTap Automated Lifecycle Notifications (Push & Email Only)**  
  Talon.One shall emit real-time webhook events to CleverTap to trigger automated omnichannel notifications strictly via **Push and Email** (SMS and Zalo ZNS are excluded) for point accruals, pending point activations, T-30d/T-7d expiration warnings, tier upgrades, and mission milestone achievements.

---

### 4.9 Pillar 9 — Master Data Sync & Analytics Pipelines

* **FR-54: Customer Master Data Synchronization**  
  The system shall synchronize customer accounts from SAP/eZRx to Talon.One across the 7 markets using the B2B account identifier `<MARKET>-ACCOUNT-<salesOrg>-<customerCode>` as the unique `integrationId` (with leading zeros removed from `customerCode`, e.g., `MY-ACCOUNT-3001-31234`), syncing attributes (market, account type, license, tier, consent).
* **FR-55: Product Master Catalog Synchronization (Integration Method Agnostic)**  
  The system shall synchronize product catalog data (product category, brand, therapeutic area, sales org, and promotional eligibility flags) to Talon.One. The specific integration mechanism is left open as the technical delivery method has not yet been finalized.
* **FR-56: SAP S/4HANA Pricing Condition Mapping**  
  The system shall map finalized discounts to SAP pricing condition types (`ZV01` for Vouchers, `ZP01` for Points Burn). For Vietnam (Decree 123), order discounts shall be apportioned proportionally across line items using Half-Even rounding.
* **FR-57: Mixpanel Strategic Telemetry Pipeline**  
  The system shall stream structured loyalty events to Mixpanel, capturing: Member Enrolled, Member Opted Out, Order Completed (Member), Points Issued, Points Redeemed, Voucher Issued, Voucher Applied, Voucher Expired, Mission Progressed, Mission Completed, Reward Catalog Viewed, Reward Redeemed, Adoption Rate, and Cross-Sale / Up-Sale GMV uplift.

---

## 5. Non-Functional Requirements (NFRs)

### 5.1 Performance & Latency
* **NFR-P1 (Cart Evaluation Latency):** Cart session evaluation on the Cart page must complete within $< 1.0\text{ second}$ end-to-end; Talon.One Integration API round-trip latency must remain $< 50\text{ ms}$ (p99).
* **NFR-P2 (Points Query Latency):** Point balance queries across Web and Mobile App must return within $< 500\text{ ms}$.
* **NFR-P3 (Estimated Price Cache):** Estimated price display on PDP/PLP must load within $< 500\text{ ms}$ via server-side caching with cache refresh $\le 2\text{ minutes}$.
* **NFR-P4 (UI Overhead):** Loyalty frontend components must not increase base page load times by more than $200\text{ ms}$.

### 5.2 Security & Data Governance
* **NFR-S1 (Transport Encryption):** All API communication between eZRx+, Talon.One, SAP, and client apps must enforce TLS 1.2+ encryption.
* **NFR-S2 (Credential Management):** Vendor API keys must be secured in GCP Secret Manager with 90-day automated rotation schedules.
* **NFR-S3 (Coupon Cryptography):** Generated promo codes must be cryptographically random, non-sequential, and non-guessable ($\ge 8$ alphanumeric characters).
* **NFR-S4 (Data Privacy Compliance):** Customer data and notification consent workflows must comply with regional privacy regulations across the 7 markets (SG PDPA, MY PDPA, TH PDPA, PH DPA, VN Decree 13, Taiwan PDPA, Cambodia provisions).
* **NFR-S5 (Immutable Ledgers):** Point transaction ledgers in PostgreSQL and Talon.One must be strictly append-only; historical transaction records cannot be updated or deleted.

### 5.3 Scalability & Availability
* **NFR-SC1 (Concurrency & Throughput):** The loyalty engine must support up to 5,000 requests per second during peak flash-sale campaigns across the 7 launch markets.
* **NFR-SC2 (High Availability SLA):** The loyalty evaluation service must maintain an uptime of $\ge 99.95\%$.
* **NFR-SC3 (Resilience & Outage Recovery):** In the event of a total loyalty engine outage, core checkout must complete without interruption; points earned during outages must be queued and credited retroactively within 1 hour of service recovery.

### 5.4 Localization & Market Customization
* **NFR-L1 (Multi-Currency & Formatting):** The system must support native currency rendering and localized decimal conventions across the 7 operating markets (MYR, SGD, VND, THB, PHP, KHR, TWD).
* **NFR-L2 (Multilingual UI & Notifications):** User interfaces and email templates must support full localization across 7 primary launch languages (English, Bahasa Malaysia, Thai, Vietnamese, Traditional Chinese, Tagalog, Khmer).
* **NFR-L3 (Timezone Compliance):** Campaign scheduling, voucher validity windows, and rolling point expiration rules must evaluate against local market timezones across the 7 countries.

---

## 6. Multi-Market Launch Governance

### 6.1 Single-Phase Simultaneous Regional Enablement (7 Markets)
The loyalty program launches simultaneously across **MY, VN, TH, SG, PH, KH, and TW** as a unified single-phase delivery. Market-specific sales organizations, currency conversion rates, product category mappings, and localized email templates shall be configured and verified prior to regional cutover.

### 6.2 Financial Settlement & Liability Reconciliation
* Monthly reconciliation between Talon.One unredeemed points liability ledgers and SAP General Ledger accounts shall be conducted to record points breakage and financial reserves.
* Seller co-funded voucher deductions shall be reconciled automatically during bi-weekly/monthly disbursement runs, linking generated SAP debit notes with Seller Portal financial reconciliation reports.
