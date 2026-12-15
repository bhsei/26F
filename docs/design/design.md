# CampusShare: Architecture and Design Description

| | |
|---|---|
| **Project** | CampusShare (Team 26F) |
| **Document** | Architecture and design description |
| **Version** | v1.2.0 (consolidated with the 2026-12-15 testing package) |
| **Date** | 2026-12-15 |
| **Author** | Sandra Masiwa (system design and documentation) |
| **Team** | Turay Edward Joe (backend and business logic), Amanda Nancy Skaikay (requirements analysis and usability review), Sandra Masiwa (system design and documentation) |
| **Standard followed** | ISO/IEC/IEEE 42010:2022 (architecture description), structure adapted for a course project |
| **Baseline** | GitHub `main` at [`9c463d3b13345e421a805fa6f7fc832863be76b5`](https://github.com/bhsei/26F/commit/9c463d3b13345e421a805fa6f7fc832863be76b5), plus the accompanying dispute-review changes. The testing package references `main` at `18df083` (2026-12-09) for code inspection; the demonstrated build is not on GitHub (OBS-01) |
| **Location** | `docs/design/design.md` |
| **Related documents** | [`SRS4.0.md`](../requirements/SRS4.0.md) v0.5.0, [`user-roles-and-permissions.md`](../requirements/user-roles-and-permissions.md), `docs/testing/` (2026-12-15 testing package) |

## Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| v0.1 | 2026-10-22 | Sandra Masiwa | First draft from the first prototype (`app.py`, commit `2403816`) |
| v1.0 | 2026-11-24 | Sandra Masiwa | Rewritten for the current `main`: module structure, ten tables, meetup, inspection and handover workflow, simulated QR payment, damage disputes, administrator role, retention and backup scripts, updated security analysis, decisions and route inventory. Completed to the ISO/IEC/IEEE 42010 elements: documentation roadmap (1.4), viewpoint definitions (2.1), element and interface catalogs (4.6), correspondences between views (4.7), consistency statement (4.8), and a glossary (Appendix B) |
| v1.1 draft | 2026-12-02 | Team 26F | Address architecture review findings in GitHub issue #11 |
| **v1.2.0** | **2026-12-15** | **Team 26F** | **Consolidates the 2026-12-15 testing package (`docs/testing/`) and SRS v0.5.0: adds §4.9 test architecture and evidence linkage; updates §4.3 value sets to match the SRS v0.5.0 Declared/Refund Declared/Revised/Cancelled/Upheld states; adds Expired listing status; aligns §4.4 with the rolling-window lockout, two-step deposit refund, owner-only revise/cancel dispute authority, and full 48-hour settlement rule; updates §5.5 control statuses against the traceability matrix; adds §8.2 verification status per requirement (VE/VE-p/VT/AH/IN/NV) and the 8 uncovered requirements; records OBS-01 build-traceability gap and DEF-01; records test coverage (43 manual cases, 118 automated tests, 6-run partial re-run); corrects §8 totals; adds §9 items 13 to 15** |

## Table of contents

1. [Introduction](#1-introduction)
2. [Stakeholders and concerns](#2-stakeholders-and-concerns)
3. [Architecture overview](#3-architecture-overview)
4. [Architectural views](#4-architectural-views)
5. [Security and trust design](#5-security-and-trust-design)
6. [Design decisions and rationale](#6-design-decisions-and-rationale)
7. [Future architecture (proposed)](#7-future-architecture-proposed)
8. [Traceability to the SRS](#8-traceability-to-the-srs)
9. [Limitations and known issues](#9-limitations-and-known-issues)
10. [Appendix A: Route inventory](#appendix-a-route-inventory)
11. [Appendix B: Glossary](#appendix-b-glossary)

---

## 1. Introduction

### 1.1 Purpose

This document describes the architecture and design of CampusShare, a web application where Beihang University students lend and borrow equipment. It explains how the system is organized, why, where its trust boundaries lie, and how each part meets the requirements in the SRS.

### 1.2 Scope

It covers the application, its database, its scheduled scripts, and its runtime environment, including the remote course demonstration in §4.5. It does not cover the physical hand-over of items, which happens between students in person, or real payment, which is out of scope (the payment is simulated and the project is for academic purposes only).

### 1.3 Reading guide

- Statements marked **(code)** come from reading the source on `main` at `18df083` (or the baseline commit where noted).
- Statements marked **(test)** are confirmed by an automated test.
- Statements marked **(evidence)** are confirmed by screenshot evidence in `docs/testing/evidence/`.
- Statements marked **(proposed)** describe something that does not exist yet.
- IDs such as `FR-MTG-03` and `SEC-12` refer to the [SRS](../requirements/SRS4.0.md) v0.5.0.
- Verification status codes (VE, VE-p, VT, AH, IN, NV) are defined in §8.2 and in `REQUIREMENT_TRACEABILITY_MATRIX.md`.

### 1.4 Documentation roadmap

| If you want to... | Read | Section |
|---|---|---|
| Understand the system in five minutes | Overview and context view | 3, 4.1 |
| Review how the code is organized | Logical view, element catalog | 4.2, 4.6 |
| Check what is stored | Data view | 4.3 |
| Follow a workflow or a status change | Process view | 4.4 |
| Run or deploy it | Deployment view, interface catalog | 4.5, 4.6.2 |
| Judge the security | Security and trust design | 5 |
| Find why a choice was made | Design decisions | 6 |
| Check a requirement is covered | Traceability, correspondences | 8, 4.7 |
| See how the system is tested | Test architecture | 4.9 |
| Look up a route or a term | Appendices | A, B |

Each view in section 4 states which concerns it answers, lists its notations, and is tied to the other views in section 4.7.

---

## 2. Stakeholders and concerns

| Stakeholder | Concerns |
|---|---|
| Owner students | Easy listing, safe handling of items, fair damage and late-fee decisions, correct deposits |
| Borrower students | Finding items, clear prices and dates, protection from unfair charges, reminders |
| Administrator | Removing abusive listings or users, deciding disputes, seeing what happened |
| Development team | Code that is easy to change, test, and run on any laptop |
| Instructor and peer-review teams | Documentation that matches the running system and can be checked |
| Beihang University | Only genuine students use the service; student data is protected |

### 2.1 Viewpoint definitions

Each viewpoint fixes the concerns it frames, the kinds of model it uses, and the notation. A view in section 4 is one application of a viewpoint to CampusShare.

| Viewpoint | Concerns it frames | Main stakeholders | Model kinds | Notation | View |
|---|---|---|---|---|---|
| Context | What is inside the system and what it talks to | All | System boundary, external parties | Mermaid flowchart | 4.1 |
| Logical | How the code is divided and who depends on whom | Developers, reviewers | Components, responsibilities, dependencies | Mermaid flowchart, tables | 4.2, 4.6 |
| Data | What is stored, how it relates, and which values are allowed | Developers, reviewers, administrator | Entities, relationships, value sets | Mermaid ER diagram, tables | 4.3 |
| Process | How workflows run and how rental status changes | Owners, borrowers, developers | Sequences, state machines, flows | Mermaid sequence, state and flow diagrams | 4.4 |
| Deployment | Where the parts run, how they are configured and scheduled | Developers, instructor | Nodes, files, variables, schedules | Mermaid flowchart, tables | 4.5 |
| Security and trust | Assets, trust boundaries, threats, controls | Administrator, university, reviewers | Trust boundaries, STRIDE table, control list | Mermaid flowchart, tables | 5 |
| Test | How requirements are verified and what evidence exists | Instructor, reviewers, developers | Test inventory, coverage summary, traceability | Tables, links to `docs/testing/` | 4.9, 8.2 |

Conventions: boxes are components or stores, arrows show the direction of a request or data flow, requirement IDs such as `FR-MTG-03` link a model element to the [SRS](../requirements/SRS4.0.md), and "(code)", "(test)", "(evidence)", and "(proposed)" mark the evidence for a statement (section 1.3).

---

## 3. Architecture overview

CampusShare is a **monolithic, server-rendered web application** **(code)**:

- **Flask** receives browser requests, runs the logic, and returns HTML from **Jinja2 templates** (27 files in `templates/`). Static files are in `static/`. One `render_template_string` call exists in `/qr-payment/demo-preview` with context variables and remains auto-escaped (SEC-15, SRS-10).
- **SQLite** holds all data in one file, `campusshare.db`, created by `init_db()` on first start. Every connection comes from `database.connect_database`, which turns on foreign keys.
- **Sessions** are Flask signed cookies (HttpOnly, SameSite Lax, 30 minutes idle).
- **Flask-WTF** adds a CSRF token to every state-changing form.
- Every route opens its own database connection, runs parameterized SQL, and closes it. Multi-step changes use `BEGIN IMMEDIATE` so SQLite allows one writer at a time.

The code is split into small modules, but the routes are still in one file:

| File | Responsibility | Size |
|---|---|---|
| `app.py` | Configuration, security settings, HTTPS hooks, schema (`init_db`), error pages, unread-count context processors, start-up | about 810 lines |
| `campusshare_routes.py` | Every route, plus validation, pricing, and rental-state logic | about 5,350 lines (the testing package measures about 5,874 lines at `18df083`) |
| `database.py` | `connect_database` with `PRAGMA foreign_keys = ON` | 8 lines |
| `email_utils.py` | SMTP sending (verification, reset, notification emails) | |
| `notification_utils.py` | `create_notification`: in-app row, plus email if the user opted in | |
| `rental_reminders.py` | Scheduled script: reminder one day before the end date; cancels eligible unpaid requests | |
| `retention_cleanup.py` | Manual script: preview or apply data retention rules | |
| `database_backup.py` | Script: consistent SQLite backup; evidence backup includes referenced condition photos | |
| `install_*.ps1` | Windows scheduled tasks for reminders and backups | |
| `performance_test.py` | In-process benchmark (1,000 listings, 50 workers) | |
| `tests/` | 118 automated test methods in 5 files (at `18df083`) | see §4.9 |

**Start-up wiring (code).** `app.py` creates the Flask object, then imports `campusshare_routes` near the end, which registers the routes on that object. The routes module imports `app` back. When `app.py` is run directly, it first registers itself as module `app` so both files share one Flask instance (`test_running_app_py_registers_routes_on_the_server_instance`). `FLASK_SECRET_KEY` is required; the application refuses to start without it (SEC-04).

The cost of this layout is that logic, data access, and presentation choices sit together in one large file. Section 7 proposes a split.

---

## 4. Architectural views

### 4.1 Context view

```mermaid
flowchart LR
    O[Owner student] --> W[CampusShare web application]
    B[Borrower student] --> W
    V[Visitor, not logged in] --> W
    A[Administrator] --> W
    subgraph CS[CampusShare system]
    W --> D[(SQLite database file)]
    W --> F[(Photos on disk)]
    S[Scheduled scripts: reminders, backups] --> D
    end
    W -->|SMTP| E[Email service]
```

Users reach the application through a browser. The simulated QR payment is served by the application itself and is not an external system. The only external system is an SMTP mail service, configured at deployment (FR-EXT-03).

### 4.2 Logical view: components

```mermaid
flowchart TB
    BR[Browser] --> APP
    subgraph APP["Flask application: app.py and campusshare_routes.py"]
        ACC[Accounts and sessions]
        ADM[Administration]
        LST[Listings]
        DSC[Discovery]
        RNT[Rental workflow]
        PAY[Simulated payment, deposit, return, damage]
        REP[Ratings and reviews]
        MSG[Messages and notifications]
        DSH[Dashboard and my pages]
    end
    RNT --> MSG
    PAY --> RNT
    ADM --> PAY
    DSH --> RNT
    APP --> TPL[Templates and static files]
    APP --> DB[(campusshare.db)]
    APP --> PH[(Photos on disk)]
    APP --> MAIL[email_utils and notification_utils]
    SCH[rental_reminders, database_backup, retention_cleanup] --> DB
```

| Component | Responsibility | Main routes |
|---|---|---|
| Accounts and sessions | Register with email confirmation, log in with rolling-window lockout, log out, reset password, delete account | `/register`, `/login`, `/verify-email/<token>`, `/resend-verification`, `/logout`, `/forgot-password`, `/reset-password/<token>`, `/account/delete` |
| Administration | Remove listings, suspend or restore users, see open disputes, decide unreturned-item reviews | `/admin`, `/admin/listings/<id>/remove`, `/admin/users/<id>/suspension`, `/admin/rentals/<id>/unreturned-decision` |
| Listings | Create, edit, delete, photo upload, hourly window | `/list-item`, `/edit-listing/<id>`, `/delete-listing/<id>`, `/my-listings` |
| Discovery | Browse, search, filter, paginate, detail page | `/`, `/browse`, `/equipment/<id>` |
| Rental workflow | Request, owner reject, meetup, pickup photo, inspection, approve, handover, unreturned-item review | `/request-equipment/<id>`, `/requests/<id>/schedule-meetup`, `.../confirm-meetup`, `/rentals/<id>/inspection-photo`, `.../verify-inspection`, `.../reject-inspection`, `/requests/<id>/approve`, `.../reject`, `/rentals/<id>/ready-for-handover`, `/requests/<id>/confirm-handover`, `/rentals/<id>/unreturned-evidence` |
| Payment, deposit, return, damage | QR payment, deposit Held, return, late fee, damage report, dispute, settlement, refund | `/qr-payment/...`, `/requests/<id>/confirm-rental-payment`, `/rentals/<id>/report-deposit`, `/confirm-deposit/<id>`, `/requests/<id>/complete`, `/pay-late-fee/<id>`, `/damage-status/<id>/<condition>`, `/damage-dispute/<id>`, `/damage-dispute/<id>/resolve`, `/settle-damage/<id>`, `/refund-deposit/<id>`, `/rentals/<id>/confirm-refund` |
| Ratings | Two-way reviews after completion | `/rate/<id>`, `/my-reviews` |
| Messages and notifications | Direct messages, notification list, email preference | `/chat/<id>`, `/messages`, `/delete-message/<id>`, `/students`, `/notifications...` |
| Dashboard and lists | Per-user summaries | `/dashboard`, `/my-rentals`, `/requests` |

The full route list is in Appendix A.

### 4.3 Data view

```mermaid
erDiagram
    users ||--o{ equipment : owns
    users ||--o{ borrowing_requests : borrows
    equipment ||--o{ borrowing_requests : "is requested in"
    borrowing_requests ||--o{ rental_condition_photos : has
    borrowing_requests ||--o{ ratings : "is rated in"
    borrowing_requests ||--o{ rental_reminders : triggers
    users ||--o{ messages : sends
    users ||--o{ messages : receives
    users ||--o{ rental_condition_photos : uploads
    users ||--o{ ratings : receives
    login_attempts {
        TEXT email
    }
    verification_email_attempts {
        TEXT email
    }
    users ||--o{ notifications : receives
    users ||--o{ ratings : gives
```

| Table | Key contents |
|---|---|
| `users` | name, unique email and student ID, password hash, `email_verified`, `role` (`user` or `admin`), `suspended`, `deleted_at`, `notification_emails_enabled` |
| `equipment` | owner, name, category, description, condition, sharing type, price and unit (day or hour), deposit, availability dates, pickup and return times, location, `image_path`, `is_removed` |
| `borrowing_requests` | equipment, borrower, dates and times, saved unit price and total, `status`, meetup fields (time, place, status, both inspection confirmations, rejection reason), `payment_status`, `deposit_status`, late fee and its status, damage status, report, charge and time, dispute status, reason and resolution, borrower-ready and handover times |
| `rental_condition_photos` | request, uploader, stage (`pickup` or `return`), path, time |
| `ratings` | request, rater, rated user, rating 1 to 5, comment; unique per request and rater |
| `messages` | sender, receiver, text, read flag, time |
| `notifications` | user, message, link, read flag, time |
| `rental_reminders` | request and reminder type (primary key stops duplicates) |
| `login_attempts`, `verification_email_attempts` | email, IP address, time (throttling) |

All foreign keys are enforced (NFR-REL-01, tests). `add_missing_columns` adds new columns to an older database on start-up, which keeps old files working without a migration tool.

**Schema reference.** These columns come from a fresh database initialized using the baseline commit above. Startup adds missing columns on legacy databases. The code has no numbered schema migration ledger. Monetary fields use SQLite REAL, with CNY amounts displayed to two places for the demonstration. The prototype does not enforce fixed-point or database-level cent rounding. Route and SQL transition guards enforce the lifecycle values shown below.

**`equipment` columns**

| Column | Type | Null rule | Default | Key |
|---|---|---|---|---|
| `id` | `INTEGER` | Required | - | Primary key |
| `owner_id` | `INTEGER` | Required | - | FK to users.id |
| `item_name` | `TEXT` | Required | - | - |
| `category` | `TEXT` | Required | - | - |
| `description` | `TEXT` | Required | - | - |
| `condition` | `TEXT` | Required | - | - |
| `sharing_type` | `TEXT` | Required | - | - |
| `price` | `REAL` | Nullable | 0 | - |
| `deposit` | `REAL` | Nullable | 0 | - |
| `available_from` | `TEXT` | Required | - | - |
| `available_until` | `TEXT` | Required | - | - |
| `location` | `TEXT` | Required | - | - |
| `image_path` | `TEXT` | Nullable | - | - |
| `price_unit` | `TEXT` | Required | 'day' | - |
| `pickup_time_start` | `TEXT` | Nullable | - | - |
| `return_time_end` | `TEXT` | Nullable | - | - |
| `is_removed` | `INTEGER` | Required | 0 | - |

**`borrowing_requests` columns**

| Column | Type | Null rule | Default | Key |
|---|---|---|---|---|
| `id` | `INTEGER` | Required | - | Primary key |
| `equipment_id` | `INTEGER` | Required | - | FK to equipment.id |
| `borrower_id` | `INTEGER` | Required | - | FK to users.id |
| `start_date` | `TEXT` | Required | - | - |
| `end_date` | `TEXT` | Required | - | - |
| `payment_status` | `TEXT` | Required | 'Unpaid' | - |
| `deposit_status` | `TEXT` | Required | 'Pending' | - |
| `total_price` | `REAL` | Nullable | 0 | - |
| `start_time` | `TEXT` | Nullable | - | - |
| `end_time` | `TEXT` | Nullable | - | - |
| `price_unit` | `TEXT` | Required | 'day' | - |
| `unit_price` | `REAL` | Nullable | - | - |
| `late_fee` | `REAL` | Nullable | 0 | - |
| `late_fee_status` | `TEXT` | Required | 'Unpaid' | - |
| `damage_status` | `TEXT` | Required | 'Not Checked' | - |
| `damage_report` | `TEXT` | Nullable | '' | - |
| `damage_charge` | `REAL` | Nullable | 0 | - |
| `damage_reported_at` | `TEXT` | Nullable | - | - |
| `damage_dispute_status` | `TEXT` | Required | 'Not Disputed' | - |
| `damage_dispute_reason` | `TEXT` | Required | '' | - |
| `damage_dispute_resolution` | `TEXT` | Required | '' | - |
| `status` | `TEXT` | Required | 'Pending' | - |
| `meetup_at` | `TEXT` | Nullable | - | - |
| `meetup_location` | `TEXT` | Nullable | - | - |
| `meetup_status` | `TEXT` | Required | 'Not Scheduled' | - |
| `meetup_proposed_at` | `TEXT` | Nullable | - | - |
| `meetup_confirmed_at` | `TEXT` | Nullable | - | - |
| `meetup_owner_verified_at` | `TEXT` | Nullable | - | - |
| `meetup_borrower_verified_at` | `TEXT` | Nullable | - | - |
| `inspection_rejected_by` | `INTEGER` | Nullable | - | - |
| `inspection_rejection_reason` | `TEXT` | Required | '' | - |
| `inspection_rejected_at` | `TEXT` | Nullable | - | - |
| `awaiting_handover` | `INTEGER` | Required | 0 | - |
| `borrower_ready_at` | `TEXT` | Nullable | - | - |
| `handed_over_at` | `TEXT` | Nullable | - | - |

**Value sets (code; aligned with SRS v0.5.0 §3.5).**

| Field | Values |
|---|---|
| Request `status` | Pending, Approved, Rejected, Cancelled, Overdue, Completed, Lost |
| Listing status (derived) | Available, Pending, Booked, **Expired** (availability end date passed) |
| `payment_status` | Unpaid, **Declared**, Paid, **Refund Declared**, Refunded |
| `deposit_status` | Pending, **Declared**, Held, **Refund Declared**, Refunded, Settlement Refund Declared, Settled |
| `meetup_status` | Not Scheduled, Proposed, Confirmed |
| `damage_status` | Not Checked, Good Condition, Damaged |
| `damage_dispute_status` | Not Disputed, Pending, **Upheld**, **Revised**, **Cancelled** |
| `damage_dispute_resolution` | Revised (with new amount), Cancelled, Upheld (administrator only) |
| `late_fee_status` | Unpaid, Declared, Paid |

The request `status` holds seven values. The finer stages of a rental are held in the other columns, so a rental's stage is the combination of columns, not one field.

*v1.2.0 note (resolves SRS-04, SRS-05, SRS-08):* the SRS v0.4.1 value sets listed only Unpaid/Paid for payment and Pending/Held/Refunded/Settled for deposit; the **Declared**, **Refund Declared**, **Settlement Refund Declared**, and **Expired** values above match the implementation and SRS v0.5.0. The payment flow is borrower **Declared** → owner **Paid**; the deposit flow is borrower **Declared** → owner **Held** before approval; the refund flow is owner **Refund Declared** → borrower **Refunded**. Only an administrator may set **Upheld**; an owner may set only **Revised** or **Cancelled**.

**Files outside the database.** Listing photos are in `static/uploads/` and are public. Pickup condition photos are in `instance/inspection_photos/` and are served only by `/inspection-photos/<id>` to the borrower and owner, or to an administrator while the dispute is pending, with `Cache-Control: private, no-store`. Return photos are uploaded privately by the owner after return and before condition is recorded. Backups go to `backups/`; the evidence backup includes referenced condition photos (`test_evidence_backup_includes_only_referenced_photos`), while listing photos are not in the backup (NFR-REL-02, SRS-13).

### 4.4 Process view

#### 4.4.1 Registration and login

```mermaid
sequenceDiagram
    actor U as Visitor
    participant A as CampusShare
    participant M as Email service
    U->>A: Register (name, @buaa.edu.cn email, student ID, password)
    A->>A: Check email ending, password rules, uniqueness
    A->>M: Send verification link (valid 24 hours)
    U->>A: Open link and confirm
    A->>A: Set email_verified
    U->>A: Log in
    A->>A: Refuse if unverified, suspended, or 5 failed attempts within a rolling 15-minute window
    A-->>U: Session cookie (30 minutes idle)
```

*v1.2.0 note (resolves SRS-14):* the lockout is a **rolling 15-minute window** counted from the oldest stored failure for that email, not a fixed 15 minutes from the 6th attempt; a refused (locked) attempt is not stored. See `SEC-07` and observation OBS-02.

#### 4.4.2 Main borrowing flow

The full sequence with requirement IDs is in the SRS v0.5.0 §4.2. The design view of it:

```mermaid
sequenceDiagram
    actor B as Borrower
    participant S as CampusShare
    actor O as Owner
    B->>S: Request item (overlap check and insert in one transaction)
    S-->>O: Notification
    O->>S: Schedule meetup
    B->>S: Confirm meetup
    Note over B,O: Meet and inspect in person
    B->>S: Upload pickup photo
    B->>S: Verify inspection
    O->>S: Verify inspection
    B->>S: Declare rental fee payment (simulated QR, link valid 10 minutes)
    S->>S: payment_status = Declared
    O->>S: Confirm rental fee receipt
    S->>S: payment_status = Paid
    B->>S: Declare deposit transfer
    S->>S: deposit_status = Declared
    O->>S: Mark deposit Held
    S->>S: deposit_status = Held
    O->>S: Approve (status becomes Approved)
    B->>S: Ready for handover
    O->>S: Confirm handover
    O->>S: Mark returned (status becomes Completed)
    O->>S: Record Good Condition or Damaged
    S-->>B: Owner declares refund (Refund Declared), borrower confirms (Refunded)
    Note over S,B: or 48-hour damage review; charge settled after 48 hours from report
```

Each step is an HTTP POST that checks, inside one transaction, that the actor is the right person and that the request is in the right state. A step in the wrong order is refused with HTTP 409 (test: approval before deposit, return and handover before approval).

*v1.2.0 note (resolves SRS-01 to SRS-04, SRS-06):* the borrower's payment **declaration** and the owner's **confirmation** are separate steps (FR-PAY-01); the deposit passes through **Declared** before **Held** (FR-PAY-02); settlement waits the full 48 hours from the damage report (FR-PAY-07); the refund is a two-step record (FR-PAY-06). AT-01 and AT-02 provide partial evidence; the **Declared** state and the owner's **Held** confirmation were confirmed by code inspection only (`qr_payment_confirm`, `confirm_rental_payment_receipt`, `report-deposit`, `confirm-deposit`).

#### 4.4.3 Return, damage, and dispute

```mermaid
flowchart TD
    C[Owner marks returned: Completed] --> LF{Returned late?}
    LF -- yes --> LATE[Late fee recorded separately; borrower can declare it Paid, owner confirms]
    LF -- no --> COND
    LATE --> COND{Condition}
    COND -- Good Condition --> REF[Owner declares refund: Refund Declared]
    REF --> REFC[Borrower confirms receipt: Refunded]
    COND -- Damaged --> REP[Report and charge within the deposit]
    REP --> WIN{Borrower disputes within 48 hours?}
    WIN -- no --> SET[Owner can settle after 48 hours from report]
    WIN -- yes --> DEC[Owner: revise downward or cancel only. Independent administrator: uphold, revise, or cancel]
    DEC --> SET
    SET --> REM[Owner records remaining deposit refund: Refund Declared, then borrower Refunded]
```

A cancelled dispute allows a refund but not a settlement (test). Only an independent administrator can uphold a disputed charge (FR-PAY-08, FR-ADM-03; SRS-05).

*v1.2.0 note (resolves SRS-05, SRS-06):* the v1.1 flow allowed the owner to "revise or uphold"; the implementation (tested by `test_owner_cannot_uphold_but_can_cancel_a_disputed_damage_charge`) restricts the owner to revise or cancel. Settlement waits 48 hours from the report even after a resolved dispute (TC-25).

#### 4.4.4 Rental lifecycle and settlement

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Rejected: owner rejects, inspection rejected, or owner rejects after payment (refund)
    Pending --> Approved: meetup confirmed, both verified, fee Paid, deposit Held
    Approved --> Overdue: end date and time passed
    Approved --> Completed: owner marks returned after handover
    Overdue --> Completed: owner marks returned, late fee applied
    Overdue --> Lost: independent administrator decides after review
    Overdue --> Approved: administrator extends return date
    Lost --> [*]: any remaining simulated refund confirmed
    Pending --> Cancelled: borrower cancels before payment
    Cancelled --> [*]
    Rejected --> [*]
    Completed --> Settlement: fees, damage and deposit tracked separately
    Settlement --> Closed: no outstanding balances or dispute (derived)
    Closed --> [*]
```

**Overdue marking (code).** `mark_overdue_rentals` runs as a `before_request` hook, so every web request first moves due rentals from Approved to Overdue and creates the overdue notice. There is no background process for it. The cost is that the change appears on the first request after the deadline. A rental waiting for handover is never marked Overdue (test).

**Waiting stages and settlement.** The following conditions describe the current flow and its gaps. Closed is a derived outcome in the diagram, with Completed retained in the database.

| Stage | Actor, action and exit | Gap |
|---|---|---|
| Pending request | Owner rejects through `/requests/<id>/reject` or continues to meetup | Borrower can cancel an unpaid request before any deposit is held; the scheduled job expires unpaid requests once the rental window has begun |
| Proposed meetup | Owner proposes through `schedule-meetup`; borrower confirms through `confirm-meetup` | No automatic timeout or notification on expiry |
| Inspection and payment | Owner uploads pickup evidence; both parties verify; borrower declares rental fee; owner confirms receipt; borrower declares deposit; owner marks Held | A party can stall; rejection after payment records the fee refund and records a refund awaiting borrower confirmation for a Held deposit |
| Approved, awaiting handover | Borrower marks ready; owner confirms handover | Unhanded rentals do not enter Overdue |
| Active or Overdue | Owner records return through `/requests/<id>/complete`; overdue marking requires handover and an elapsed due time | An unreturned rental can enter administrator review and close as Lost |
| Completed, settling | Borrower may declare a late-fee payment or dispute damage. The owner initiates settlement and deposit refund manually after applicable checks | No automatic refund or escalation when the owner stops acting |

The scheduled reminder job cancels eligible unpaid requests and notifies both parties. Expiry uses the UTC+8 start time for hourly rentals and the start date for daily rentals. The administrator dashboard flags paid rentals with missing handover after their end date and returns at least seven calendar days overdue. At seven calendar days overdue in UTC+8, the first app request opens an unreturned-item review, records a 48-hour response deadline, and notifies both students. Opening the review leaves any Held deposit unchanged.

**Unreturned-item decisions.** Both students can submit or update a private text statement during the 48-hour window. An independent administrator can see both statements and record a reasoned decision after the deadline. The administrator can extend the due date within availability, close a return the owner has recorded, or mark an overdue rental Lost. A simulated loss charge cannot exceed the held deposit. The owner reports any remaining refund and the borrower confirms receipt. An insufficient-evidence case stays open. An extension can lead to a fresh review if the new date becomes overdue by seven days.

**Dispute authority.** The owner may cancel or lower a charge. Only an administrator who is neither party to the rental can uphold it. The owner and borrower retain photo access; administrators can open evidence while the dispute is pending. The owner can upload private return photos after recording the return and before recording the condition. The first request at or after 48 hours from filing cancels an unresolved charge and notifies both parties. The owner still records the deposit refund. Existing pending disputes without a filing timestamp receive a fresh review window on upgrade.

**Simulated transfers.** The borrower reports rental fees, deposits and late fees, and the owner confirms receipt. The owner reports refunds for full or partial deposits and rejected rentals, and the borrower confirms receipt. A damage settlement with no balance to refund completes immediately. Existing Paid, Held, Refunded and Settled records keep their status. CampusShare records the participants' acknowledgements without moving money.

**Late fees (current code).** Dates andYou're right — the v1.2.0 draft I sent cut off mid-§4.4.4 ("**Late fees (current code).** Dates and"). That was a truncation on my side, not intentional. Here's the rest of the document from that point, plus the new §4.9 and the updated §5, §8, §9 and appendices.

---

**Late fees (current code).** Dates and return times use UTC+8. For a daily rental, late days are the positive difference between local calendar dates. For an hourly rental, any positive elapsed fraction of 24 hours rounds up to a late day. Both paths multiply the count by the stored unit price, so a 30-minute delay on an hourly rental priced at CNY 5 per hour produces a simulated CNY 5 late fee. This is the current calculation. A product decision is needed before changing it. Damage is capped by the deposit; excess damage is outside the implemented flow. An unpaid late fee is tracked separately and does not block the good-condition deposit refund route.

**SQLite contention.** The overdue hook opens a write transaction with `BEGIN IMMEDIATE` and a 30-second busy timeout, even when no rental is due. This is registered as an application-wide request hook, including requests to Flask's static route. The hook rolls back and re-raises database errors, which reach the generic server-error handler.

*v1.2.0 note (new):* neither the overdue hook nor the `BEGIN IMMEDIATE` contention behaviour is load-tested by the 2026-12-15 testing package; the design describes them, and the concurrency overlap check (`test_only_one_simultaneous_overlapping_request_is_saved`) exercises one transaction path only.

### 4.5 Deployment view

```mermaid
flowchart LR
    BR[Browser] -->|HTTP, local| APP[python app.py on 127.0.0.1:5000]
    APP --> DB[(campusshare.db)]
    APP --> UP[static/uploads]
    APP --> IP[instance/inspection_photos]
    APP -->|SMTP| MAIL[Mail service]
    TS[Windows Task Scheduler] --> REM[rental_reminders.py]
    TS --> BK[database_backup.py]
    REM --> DB
    BK --> DB
```

**Configuration (environment variables).**

| Variable | Purpose | Required |
|---|---|---|
| `FLASK_SECRET_KEY` | Signs cookies and tokens | Yes; the application will not start without it |
| `CAMPUSSHARE_ADMIN_EMAILS` | Comma-separated administrator emails | No |
| `CAMPUSSHARE_SMTP_HOST`, `_FROM`, `_PORT`, `_USERNAME`, `_PASSWORD`, `_SECURITY` | Mail service (`starttls` or `ssl`) | For real email |
| `CAMPUSSHARE_ENV` | Meant to switch on HTTPS redirect and HSTS | Not effective (see 9) |

**How to run.** Create a virtual environment, install `requirements.txt` (Flask, Flask-WTF, qrcode with Pillow), set `FLASK_SECRET_KEY`, run `python app.py`, open `http://127.0.0.1:5000`. The built-in server is for local use only. Tests run with `python -m unittest discover -s tests -v`.

**Scheduling.** Scripts for Windows Task Scheduler exist. On macOS and Linux the team must schedule `rental_reminders.py` (daily) and `database_backup.py` (daily) with cron. `retention_cleanup.py` is run by hand; it shows a preview unless `--apply` is given. Scheduled execution has no recorded verification (FR-EXT-06, NFR-REL-02 — testing package traceability matrix).

**Remote course demonstration.** One Windows host runs Flask with debug disabled on loopback. The ngrok agent on that host forwards a public HTTPS endpoint to port 5000. Owners, borrowers and administrators use separate browser sessions on the same endpoint. Verification, reset and QR links are generated from the request origin through Flask `url_for(..., _external=True)`; initiate these flows through the public HTTPS origin and check the emitted links from a second device before the demonstration. The public hostname must be kept in sync with the active tunnel. Flask still enforces session and CSRF checks. HTTPS terminates at ngrok. The current code checks `app.config["CAMPUSSHARE_ENV"]` for redirect and HSTS, but does not load that setting from the environment or configure trusted proxy headers. Production HTTPS controls remain Partial (SEC-12).

**Performance evidence (Partial).** NFR-PERF-01 proposes p95 within 2 seconds for browse/search with 1,000 listings and 50 simultaneous users. SRS v0.5.0 reports 0.88 s on Windows and 1.37 s on Linux using the Flask test client, which runs request hooks. The testing package records that these are in-process only, with no real-network or ngrok latency (`AUTOMATED_TEST_REPORT.md` §6).

**Test environment as recorded (testing package, §2 of `TEST_EXECUTION_REPORT.md`).** Application access via ngrok HTTPS; desktop Safari on macOS; mobile Safari on iPhone; Responsive Design Mode 360 × 800 CSS px, 2x; accounts Amanda Nancy Skaikay (owner), Turay Edward Joe (borrower/owner), Eli Full (second borrower). **Not recorded:** build commit, browser versions, server OS, Python and SQLite versions. The tested build contains UI code not on GitHub (OBS-01); repository `main` at `18df083` was used for code inspection only.

### 4.6 Element catalog

#### 4.6.1 Components

| Component | Responsibilities | Provides | Uses | Main data |
|---|---|---|---|---|
| Accounts and sessions | Register, confirm email, log in with rolling-window lockout, log out, reset password, delete account | Web pages and forms (I-01) | `email_utils` (I-02), database | `users`, `login_attempts`, `verification_email_attempts` |
| Administration | Remove listings, suspend users, decide disputes and unreturned-item reviews | Admin pages (I-01) | Notifications, database | `users` (role, suspended), `equipment` (removed), disputes and reviews in `borrowing_requests` |
| Listings | Create, edit, delete listings; photo upload; hourly window | Listing forms (I-01) | File system (I-05), database | `equipment`, `static/uploads` |
| Discovery | Browse, search, filter, paginate, show details | Public pages (I-01) | Database | `equipment`, derived availability (incl. Expired) |
| Rental workflow | Request, meetup, pickup photo, inspection, approval, handover, unreturned-item review | Rental pages and actions (I-01) | Notifications, file system (I-05), database | `borrowing_requests`, `rental_condition_photos` |
| Payment, deposit, return, damage | Simulated QR payment, deposit, return, late fee, damage report, dispute, settlement, refund | Payment pages (I-01), signed links (I-03) | Notifications, database | `borrowing_requests` |
| Ratings | Two-way reviews, average rating | Review pages (I-01) | Database | `ratings` |
| Messages and notifications | Direct messages, in-app notices, optional email | Message and notice pages (I-01) | `notification_utils`, `email_utils` (I-02) | `messages`, `notifications` |
| Scheduled scripts | Return reminders, backups, retention cleanup | Command line (I-06) | Database, notifications | `rental_reminders`, whole database |

#### 4.6.2 Interfaces

| ID | Interface | Parties | Protocol and form | Trust and protection | SRS |
|---|---|---|---|---|---|
| I-01 | Web interface | Browser and application | HTTP forms and HTML pages | Signed session cookie, CSRF token, server-side checks | SEC-05, SEC-06, SEC-08 |
| I-02 | Email | Application and SMTP service | SMTP with STARTTLS or SSL, credentials from environment | Failures are logged and never block the action | FR-EXT-03 |
| I-03 | Signed links | Email or QR code and application | URL with a signed, time-limited token (verification, reset, QR payment) | Secret key; QR links valid 10 minutes; reset links single use | SEC-11, FR-EXT-07 |
| I-04 | Database | Application and scripts and SQLite file | `sqlite3` with foreign keys on | Parameterized SQL | SEC-10, NFR-REL-01 |
| I-05 | File storage | Application and disk | Public `static/uploads`; private `instance/inspection_photos` | Content-type and size checks; private photo access for parties and administrators reviewing a pending dispute; owner return photos private | FR-LST-07, FR-MTG-05 |
| I-06 | Scheduler | Operating system and scripts | Command line (`rental_reminders.py`, `database_backup.py`, `retention_cleanup.py`) | Run by the machine owner | FR-EXT-06, FR-DAT-02 |
| I-07 | Logs | Application and log output | Text lines | Tokens and credentials redacted | SEC-14, SEC-16 |

### 4.7 Correspondences between views

| Component (4.2) | Tables (4.3) | Processes (4.4) | Runs as (4.5) | Security (5) | SRS area (8) |
|---|---|---|---|---|---|
| Accounts and sessions | `users`, `login_attempts`, `verification_email_attempts` | 4.4.1 | Web process | Spoofing controls, throttling | Accounts |
| Administration | `users`, `equipment`, `borrowing_requests` | 4.4.3 | Web process | Role from allowlist | Administration |
| Listings | `equipment` | | Web process, `static/uploads` | Upload checks | Listings |
| Discovery | `equipment` | | Web process | Names only for other users | Browse |
| Rental workflow | `borrowing_requests`, `rental_condition_photos` | 4.4.2, 4.4.4 | Web process, private photo folder | State and actor checks | Requests, meetup |
| Payment, deposit, return, damage | `borrowing_requests` | 4.4.2, 4.4.3, 4.4.4 | Web process | Signed QR link, ownership checks | Payment |
| Ratings | `ratings` | 4.4.2 | Web process | One review per rater and rental | Ratings |
| Messages and notifications | `messages`, `notifications` | | Web process, SMTP | Sender-only deletion | Messages, notifications |
| Scheduled scripts | `rental_reminders`, all tables | | Task Scheduler or cron | Run locally | Reminders, retention |
| Test suite | (none — tests the above) | 4.9 | CI not configured | Not applicable | Verification |

### 4.8 Consistency statement

The reference for these checks is the baseline commit above, with `18df083` used for testing-package code inspection. Section 8 records evidence and exceptions.

| Rule | Check |
|---|---|
| Every route in Appendix A belongs to one component in 4.2 | Appendix A is the route inventory; route paths are defined in `campusshare_routes.py`. |
| Every table in 4.3 has an owning component in 4.6 and a row in 4.7 | Ten tables in `init_db`; all appear in 4.7. |
| Status values in 4.3, the state machine in 4.4.4, and the SRS v0.5.0 are the same | Seven request statuses; the other lifecycle state is carried in the payment, deposit, meetup, damage, dispute, and late-fee columns (4.3, 4.4.4). Value sets reconciled with SRS v0.5.0 §3.5. |
| The workflow in 4.4.2 matches the SRS v0.5.0 | See 4.4.2 and the verification evidence in SRS §5.5. |
| Traceability identifies evidence and known gaps | 107 requirements have design mappings. Verification status per requirement is recorded in §8.2 using the testing-package codes. |

Known inconsistencies:
1. The application does not read the HTTPS production switch described in section 4.5 (section 9, item 1).
2. The tested build contains code not on GitHub (OBS-01). The design describes the code at the baseline commit; the demonstrated behaviour comes from that build plus inspection.
3. DEF-01: the QR page says the deposit is confirmed "after rental approval", but FR-REQ-07 and FR-PAY-02 hold the deposit before approval. The design follows the code; the UI text is the defect.

*v1.2.0 note:* the v1.1 consistency statement reported 67 Met / 19 Partial / 21 Unverified. The testing package's traceability matrix reports a different distribution (20 VE, 15 VE-p, 22 VT, 37 AH, 5 IN, 8 NV). The two are not directly comparable (the design's "Met/Partial/Unverified" uses different definitions), so §8.2 now reports both the SRS Status and the testing verification code, and the design totals are derived from the requirement rows below. **The team must decide which convention is authoritative for the design document.**

### 4.9 Test architecture and evidence linkage (new in v1.2.0)

The testing documentation lives in `docs/testing/` and is the authoritative record for test design, execution, results, and evidence. This section states how the design relates to it and what the design does not itself verify.

**Test levels and where each lives**

| Level | Where | Count / scope | Design elements exercised |
|---|---|---|---|
| Automated unit / integration (in-process Flask test client) | `tests/*.py` | 118 test methods (108 + 4 + 3 + 2 + 1) at `18df083` | Routes, validation, pricing, state transitions, database constraints, backup, email utilities |
| Automated concurrency | `test_only_one_simultaneous_overlapping_request_is_saved` | 1 (ThreadPoolExecutor + Barrier) | `BEGIN IMMEDIATE` overlap check |
| Performance benchmark (not part of the suite) | `performance_test.py` | 1 script | Browse/search handling time, in-process only |
| Manual acceptance (SRS) | `TEST_CASES.md` TC-01 to TC-32 | 32 | Lifecycle, security, UX, deployment |
| Additional acceptance | `TEST_CASES.md` AT-01 to AT-11 | 11 | Workflows with no SRS acceptance case |
| Code inspection | `AUTOMATED_TEST_REPORT.md`, traceability matrix | per requirement | Module structure, schema, escaping, parameterized SQL, binding |

**What the design view maps to**

| Design view | Covered by | Not covered |
|---|---|---|
| 4.1 Context | FR-EXT-01 to FR-EXT-07 mapping | SMTP real delivery (mocked; TC-31 partial); scheduler execution |
| 4.2 Components | Unit/integration tests; `AUTOMATED_TEST_REPORT.md` §2 inventory | No per-component coverage measurement (AUT-01); one large routes/test file noted (AUT-02) |
| 4.3 Data | Foreign-key, migration, rollback, backup tests; state values in TC-25/26/AT-01/02 | Restore-from-backup; retention cleanup on files/logs/backups |
| 4.4 Process | Lifecycle transitions, damage/dispute, handover, unreturned-item tests and TC/AT evidence | Overdue `before_request` hook and `BEGIN IMMEDIATE` contention under load |
| 4.5 Deployment | ngrok HTTPS demo recorded; loopback binding inspected; 360px viewport TC-17 | Build commit, versions, production HTTPS switch (SEC-12), scheduled execution (FR-EXT-06), real-network performance |
| 5 Security | SEC-01 to SEC-16 mapped; many tested or inspected | SEC-08/SEC-09 completeness; no penetration test; allowlist mailbox ownership |

**Evidence linkage**
- Requirement → test → evidence mapping: `REQUIREMENT_TRACEABILITY_MATRIX.md` (107 IDs) and SRS v0.5.0 §5.4/§5.5.
- Evidence files: `docs/testing/evidence/README.md` (36 files indexed).
- Automated inventory and limitations: `AUTOMATED_TEST_REPORT.md`.
- Known gaps in both directions: traceability matrix §5.1 (8 requirements with no coverage) and §5.2 (automated tests not mapped to an active requirement).
- Build traceability: OBS-01 (`TEST_EXECUTION_REPORT.md` §2 and §4.4) — the demonstrated build is not on GitHub; the repository commit is used for inspection only.

**Design-to-test traceability (summary)**

| Design element | Representative tests / evidence |
|---|---|
| Accounts and sessions | `test_registration_requires_verification_before_login`, `test_login_throttles_repeated_failures_and_clears_after_success`, TC-02, TC-11, TC-12 |
| Listings | `test_listing_photo_upload_rejects_fake_image_content`, `test_listing_cannot_be_edited_during_active_rental`, TC-03, TC-29 |
| Discovery | `test_browse_paginates_and_keeps_search_filters`, AT-08, TC-17 |
| Rental workflow | `test_borrower_request_approval_and_demo_payment`, `test_handover_roles_and_replay_are_enforced`, `test_only_one_simultaneous_overlapping_request_is_saved`, TC-06, TC-21, TC-22, TC-24, AT-10 |
| Payment, deposit, damage | `test_deposit_requires_paid_pending_request_and_can_only_be_held_once`, `test_owner_cannot_uphold_but_can_cancel_a_disputed_damage_charge`, `test_damage_charge_cannot_be_settled_before_48_hour_review_window`, TC-18, TC-25, TC-26, AT-01, AT-02, AT-04, AT-05 |
| Administration | `test_administrator_can_resolve_open_damage_dispute`, `test_admin_suspension_ends_existing_sessions_and_blocks_login`, AT-03 (evidence missing), AT-11 (notification only) |
| Security | `test_short_password_and_missing_csrf_token_are_rejected`, `test_login_session_timeout_and_cookie_security_attributes`, `test_production_redirects_http_to_https_and_adds_hsts`, `test_exception_and_access_logs_do_not_expose_tokens`, TC-11, TC-12, TC-13 |
| Backup and retention | `test_backup_is_a_valid_copy_of_the_source_database`, `test_evidence_backup_includes_only_referenced_photos`, `test_retention_cleanup_applies_only_eligible_rows` |

**Open items arising from the testing package (v1.2.0)**
1. Reconcile the design's status convention with the testing matrix (§4.8).
2. Close the build-traceability gap OBS-01 by pushing the demonstrated code and recording its commit.
3. Record scheduled execution evidence for FR-EXT-06 / NFR-REL-02.
4. Add a restore-from-backup test.
5. Add direct evidence for FR-ADM-03 (administrator resolving a dispute).
6. Fix DEF-01 and retest AT-01.
7. Decide on the 8 uncovered requirements.

---

## 5. Security and trust design

### 5.1 Assets

| Asset | Why it matters |
|---|---|
| Accounts and sessions | Control of an account means control of its listings, rentals, and messages |
| Personal data: name, email, student ID | Privacy of real students |
| Rental, deposit, and damage records | Basis of money-related decisions between students |
| Pickup photos | Evidence in a damage dispute |
| Messages | Private conversations |
| Secret key | Signs cookies, verification, reset, and payment tokens |

### 5.2 Trust boundaries

```mermaid
flowchart LR
    subgraph UNT["Untrusted"]
        U1[Student browser]
        U2[Visitor or attacker]
    end
    subgraph SRV["Trusted server zone"]
        APP[Flask application]
        DB[(SQLite)]
        FS[(Photos on disk)]
        LOG[Logs]
    end
    subgraph EXT["External"]
        MAIL[Mail service]
    end
    U1 -->|requests and cookie| APP
    U2 -->|requests| APP
    APP --> DB
    APP --> FS
    APP --> LOG
    APP --> MAIL
```

Everything from a browser (form fields, URL parts, cookies, uploaded files) is untrusted. The server is the only place where rules are enforced; a disabled button or date picker is not a control.

### 5.3 Threat analysis (STRIDE)

| Threat | Scenario | Control now in place | SRS | Residual risk |
|---|---|---|---|---|
| **Spoofing** | Registering with a made-up university email | Verification link sent to the address, valid 24 hours | SEC-01 | Student ID is not checked against any source |
| **Spoofing** | Forged cookie or token | Secret key from the environment; signed, time-limited tokens | SEC-04 | Anyone holding the key can forge tokens |
| **Spoofing** | Password guessing | 8 to 128 characters, common-password list, lockout on 5 failures within a rolling 15-minute window | SEC-02, SEC-07 | Lockout can be used to annoy one account |
| **Tampering** | Forged form posted from another site | CSRF token on all state-changing requests; logout is POST only | SEC-05 | None known |
| **Tampering** | Calling routes out of order | Each route checks the actor and the state in its SQL; invalid transitions return 409 | SEC-08, FR-REQ-08 | Checks are per route, with no central guard; some are tested only manually |
| **Tampering** | Borrower marks own rental Paid | Borrower declares through a signed, time-limited QR link; the owner confirms receipt | FR-EXT-07 | The signature protects token integrity. The owner confirms the borrower's declaration before Paid; no external processor verifies payment. |
| **Tampering** | Uploading a script as a photo | Type checked by file content, 5 MB limit, image re-encoded | FR-LST-07 | None known |
| **Repudiation** | An owner denies a charge or a borrower a payment | Security events logged without secrets; dispute outcomes stored | SEC-16 | Two-party acknowledgements establish the recorded workflow state; no payment gateway verifies transfers. Plain-file log retention is not automated. |
| **Information disclosure** | Reading other users' emails or IDs | Other users see names only | SEC-13 | None known |
| **Information disclosure** | Tokens in logs | Redaction filter for verification, reset, and payment links; exceptions logged by type only | SEC-14 | Tested for tokens, not for every field |
| **Information disclosure** | Learning which emails exist | Same response for known and unknown emails | SEC-11 | None known |
| **Information disclosure** | Reading someone's pickup photos | Served to the parties or administrators during a pending dispute, with private no-store caching | FR-MTG-05 | Return-photo upload remains open |
| **Information disclosure** | Script injection through user text | Template auto-escaping, no `safe` filter; one `render_template_string` in `/qr-payment/demo-preview` with context variables, still auto-escaped | SEC-15 | None known (SRS-10 corrected) |
| **Denial of service** | Heavy load or large uploads | 5 MB request limit; resend and login throttles; in-process benchmark (see 4.5) | NFR-PERF-01 | SQLite single writer; no real-network test |
| **Elevation of privilege** | Acting on another user's rental | Ownership checks (see Tampering) | SEC-08 | As above |
| **Elevation of privilege** | Becoming administrator | The allowlist controls promotion at registration and startup; see administrator lifecycle below | FR-ADM-01 | Anyone controlling an allowlisted mailbox |

### 5.4 Trust design: how students come to trust each other

| Trust question | Design |
|---|---|
| Is this a real Beihang student? | University email must be confirmed. Student ID is recorded but not verified (accepted limitation) |
| Can I rely on this person? | Two-way 1 to 5 star reviews after each completed rental; average shown on the dashboard |
| Is the item as described? | Meetup in person, pickup photo, both parties verify before any payment |
| What if the item comes back damaged? | Owner records damage and a charge within the deposit; borrower has 48 hours to dispute; owner may lower or cancel; an independent administrator can uphold; the pickup photo is the reference; settlement waits the full 48 hours from the report |
| What if it is late? | Automatic Overdue status, reminders, late fee of the saved rate per late day |
| Who settles disputes or removes bad actors? | Administrator can resolve disputes, remove listings, and suspend accounts, without deleting history |
| Is my private information safe? | Names only are shown; passwords hashed; data retention script; account deletion keeps only what the other party needs |

### 5.5 Security controls summary

| Control | Status | SRS | Testing-package verification |
|---|---|---|---|
| Email confirmation | In place | SEC-01 | VE (TC-02) |
| Password rules and salted hashing | In place | SEC-02, SEC-03 | AH / IN |
| Secret key from configuration | In place | SEC-04 | IN |
| CSRF protection | In place | SEC-05 | VE (TC-11) |
| Session timeout and cookie flags | In place | SEC-06 | AH |
| Login attempt limit (rolling window) | In place | SEC-07 | VE (TC-12) |
| Ownership and state checks | Partial | SEC-08 | VT; remaining actions unverified |
| Input validation | Partial | SEC-09 | VE-p (AT-04); completeness not shown |
| Parameterized SQL | In place | SEC-10 | IN |
| Reset links single-use, neutral reply | In place | SEC-11 | VT / AH |
| Loopback binding; HTTPS in deployment | Partial: production switch is not wired | SEC-12 | IN (ngrok demo); Partial |
| Names only for other users | In place | SEC-13 | AH (`test_other_users_public_pages_show_names_not_emails_or_student_ids`) |
| No secrets in logs | In place | SEC-14 | AH |
| Output escaping | In place | SEC-15 | VT / IN (TC-13; `render_template_string` noted) |
| Security event log | In place | SEC-16 | AH |

*v1.2.0 note:* the statuses above follow SRS v0.5.0 and the testing package's traceability matrix; the right-hand column uses the testing package's verification codes (VE, VE-p, VT, AH, IN, NV). Where the design's earlier text and the testing matrix differed, the matrix is authoritative for test evidence and the SRS v0.5.0 is authoritative for the requirement status.

---

**Administrator lifecycle.** Registration assigns the admin role to allowlisted emails. Startup database initialization also promotes existing accounts whose emails are in `CAMPUSSHARE_ADMIN_EMAILS`. Runtime checks use the stored `users.role`, refreshed into the session for signed-in requests. Removing an address or emptying the list prevents promotion on the next startup but leaves existing administrator roles in the database. An administrator cannot suspend or restore any administrator account, including their own.

### 5.6 Retention and account lifecycle

The retention script previews changes unless invoked with `--apply`. FR-DAT-01/02 evidence includes `test_retention_cleanup_applies_only_eligible_rows` and account deletion tests in `tests/test_app.py`.

| Store | Retention action |
|---|---|
| Login and verification attempts | Delete rows older than 24 hours |
| Messages and notifications | Delete rows older than 365 days |
| Rental reminders | Delete reminders for eligible resolved rentals ending over 30 days ago |
| Rental records | Redact meetup location and damage/dispute/inspection text after 24 months for eligible resolved rentals; preserve identifiers and financial totals. Pending disputes, Held deposits and outstanding late fees are excluded. |
| Users, equipment and ratings | Age-based cleanup does not cover these tables. The account deletion route handles identity and listings separately from rental history. |
| Listing and inspection media, logs and backups | The retention script does not cover files. SQLite backups may preserve data from before deletion. The Windows backup task can bundle referenced inspection photos with its database snapshot (`test_evidence_backup_includes_only_referenced_photos`). Backup expiry and media cleanup require a separate policy. |

Account deletion and suspension are distinct. Deletion requires the current password and refuses administrator accounts, Pending/Approved/Overdue rentals, pending damage disputes, Held deposits and positive unpaid late fees. It anonymizes identity fields and replaces the password hash, hides listings and deletes their images, redacts both sides of linked messages and the user's authored rating comments, and deletes the user's notifications and email-linked throttle rows. Rental and rating linkage and inspection photos remain. Suspension restricts account access; it does not settle existing rentals or deposits. An operational process for the other participant when a rental is interrupted by suspension remains open.

---

## 6. Design decisions and rationale

### 6.1 Decisions as built

| ID | Decision | Rationale | Consequence |
|---|---|---|---|
| D-01 | One Flask application with server-rendered pages; routes in one module | Quick to build, run, and demonstrate | A large routes file is hard to review |
| D-02 | SQLite file database with foreign keys on | No installation; enough for a campus demo | One writer at a time; no migration tool, only `add_missing_columns` |
| D-03 | One account type; owner and borrower roles come from the listing or request; an `admin` role from an email allowlist | A student is often both lender and borrower | Every route must check the actor itself |
| D-04 | Signed cookie sessions, 30-minute idle timeout | Built into Flask | Security rests on the secret key |
| D-05 | Rental stage kept as several columns on one row, with a seven-value `status` | One table covers the life of a rental | Valid combinations are enforced in SQL conditions, not by one state function |
| D-06 | Hourly and daily pricing; hourly time rounded up to whole hours; unit price and total saved at request time | Simple and predictable | Later price edits do not change a request |
| D-07 | Payment is simulated by a signed QR link valid 10 minutes; borrower declares, owner confirms; deposit declared then marked Held by the owner | No payment gateway is available; project is academic | "Paid" proves nothing about real money |
| D-08 | In-person meetup, pickup photo, and verification by both parties before payment and approval | Builds trust and gives evidence for disputes | More steps for users |
| D-09 | Overdue is detected by a hook on each request | No scheduler needed on any machine | Status changes at the next request, not at the exact time |
| D-10 | Reminders, backups, and retention cleanup are separate scripts | Keeps the web process simple | Need a scheduler; Windows scripts only |
| D-11 | Damage charge waits 48 hours from the report; only an independent administrator can uphold a dispute; owner may revise or cancel | Gives the borrower 48 hours to contest a charge | An open dispute can stall without an independent administrator; settlement and refund remain manual |
| D-12 | Equipment status (Available, Pending, Booked, Expired) is derived from requests and dates, not stored | Avoids two values going out of step | Extra queries; a listing with one booking shows Booked |
| D-13 | Pickup photos stored outside `static/` and served through a checked route | Private evidence | Not in the database backup; evidence backup includes them |

### 6.2 Proposals from v0.1: where they stand

| ID | Proposal | State |
|---|---|---|
| P-01 | Split the app into blueprints and a data-access module | Open (section 7) |
| P-02 | Secret key and settings from environment variables | Done (secret key, admin list, SMTP). Production switch not wired |
| P-03 | One status-change function | Not done; conditions are in each route's SQL |
| P-04 | CSRF protection | Done |
| P-05 | Rate limiting on login and reset | Done (database-backed counters) |
| P-06 | Email confirmation and reset links | Done |
| P-07 | Foreign keys on; block deletion of listings with history | Done |
| P-08 | One login guard and one ownership check | Not done; checked per route |
| P-09 | `role` column | Done |
| P-10 | Date and time for availability and rentals | Done |
| P-11 | Audit log | Done as log lines (SEC-16), not a table |
| P-12 | Bind to 127.0.0.1; HTTPS for shared use | Binding done; HTTPS switch not wired |

---

## 7. Future architecture (proposed)

These are proposals only and are not required for the course deliverable.

```mermaid
flowchart TB
    BR[Browser] --> PX[HTTPS reverse proxy]
    PX --> WS[WSGI server]
    WS --> FACTORY[create_app factory]
    subgraph APP[Flask application]
        FACTORY --> BP1 & BP2 & BP3 & BP4 & BP5 & BP6
        BP1[auth blueprint]
        BP2[listings blueprint]
        BP3[rentals blueprint]
        BP4[payments and damage blueprint]
        BP5[messaging blueprint]
        BP6[admin blueprint]
        SVC[Service layer: pricing, state rules, notifications]
        REPO[Data access module]
    end
    BP1 & BP2 & BP3 & BP4 & BP5 & BP6 --> SVC --> REPO --> DB[(Database)]
```

| Step | Change | Benefit |
|---|---|---|
| 1 | Read `CAMPUSSHARE_ENV` and the trusted-proxy count from the environment; apply proxy-header handling | HTTPS controls actually work (SEC-12) |
| 2 | Split `campusshare_routes.py` into blueprints, with the pricing and state rules in a service module | Smaller files, unit-testable rules (NFR-MNT-02) |
| 3 | One decorator for login and role, one function for state changes | Removes per-route differences (SEC-08) |
| 4 | Notify on inspection rejection | Closes the inspection notification gap |
| 5 | Move to a server database only if load grows beyond a campus pilot | Concurrency |
| 6 | Real payment provider | Out of scope for the course |
| 7 | Configure continuous integration to run the suite on each push (AUT-03) | Dated record per commit; closes OBS-01 risk |

---

## 8. Traceability to the SRS

### 8.1 Area-level traceability

| SRS area | Requirements | Design element | Tests (examples) |
|---|---|---|---|
| Accounts | FR-AUTH-01 to 07, SEC-01, 02, 07, 11 | Accounts component; `users`, `login_attempts`, `verification_email_attempts`; `email_utils` | `test_registration_requires_verification_before_login`, `test_login_throttles_repeated_failures_and_clears_after_success` |
| Listings and browse | FR-LST-01 to 09, FR-BRW-01 to 06 | Listings and Discovery; `equipment`; `static/uploads` | `test_listing_photo_upload_rejects_fake_image_content`, `test_browse_paginates_and_keeps_search_filters` |
| Requests and pricing | FR-REQ-01 to 12 | Rental workflow; `borrowing_requests`; `BEGIN IMMEDIATE`; overdue hook | `test_hourly_request_rounds_up_and_requires_one_hour_minimum`, `test_unreturned_rental_is_marked_overdue_and_can_be_completed` |
| Meetup, inspection, handover | FR-MTG-01 to 07 | Rental workflow; `rental_condition_photos`; meetup columns | `test_borrower_request_approval_and_demo_payment`, `test_handover_roles_and_replay_are_enforced` |
| Payment, deposit, damage | FR-PAY-01 to 15, FR-EXT-07 | Payment component; signed QR tokens; deposit, damage, dispute
