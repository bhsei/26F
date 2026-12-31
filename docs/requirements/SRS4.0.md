# CampusShare: Software Requirements Specification (SRS)

| | |
|---|---|
| **Project** | CampusShare (Team 26F) |
| **Document** | Software Requirements Specification |
| **Version** | v0.5.2 (final verification revision) |
| **Date** | 2026-12-30 |
| **Author** | Sandra Masiwa (system design and documentation) |
| **Team** | Turay Edward Joe (backend and business logic), Amanda Nancy Skaikay (requirements analysis and usability review), Sandra Masiwa (system design and documentation) |
| **Standard followed** | ISO/IEC/IEEE 29148:2018 (structure adapted for a course project) |
| **Supersedes** | v0.5.1 (2026-12-28) |
| **Location** | `docs/requirements/SRS4.0.md` |

**Revision basis (2026-12-30):** This revision records the final project cleanup, 123 passing tests, 55 passing subtests, improved dispute access-control tests and scheduler startup verification. Requirement statuses and evidence have been updated. Application business logic and requirement IDs remain unchanged.

**Previous revision basis (2026-12-28):** This revision adds follow-up verification evidence for Windows scheduler execution, rental reminder automated tests, and database backup restoration. It updates the evidence recorded for FR-EXT-06, FR-NTF-04, and NFR-REL-02, while retaining their Partial status because live reminder delivery and listing-photo backup remain unverified. No requirement IDs or application behaviour are changed.

## Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| v0.1 | 2026-10-18 | Sandra Masiwa | First draft, based on review of the first prototype (`main`, commit `2403816`) and manual testing |
| v0.2 | 2026-10-22 | Sandra Masiwa | Statuses revised after retesting the first prototype; status legend extended |
| v0.3 | 2026-10-27 | Sandra Masiwa | Re-baselined against branch `joe-work`: statuses checked by running the 76 automated tests and reading the code; new requirements added; Appendix A rewritten |
| v0.4 | 2026-11-03 | Sandra Masiwa | Responds to peer-review issues from Teams E and D; lifecycle reordered; meetup, inspection, handover, payment, deposit, dispute, retention, interface requirements added; withdrawn IDs listed |
| v0.4.1 | 2026-11-29 | Team 26F | Documented commit `9ef5438`; recorded 95-test and 96-test runs; corrected duplicate TC ID |
| **v0.5.0** | **2026-12-15** | **Team 26F** | **Consolidated testing-package revision: resolves SRS-01 to SRS-14; aligns FR-PAY-01, FR-PAY-02, FR-PAY-06, FR-PAY-07, FR-PAY-08, SEC-07, SEC-12, SEC-15, NFR-REL-02, Â§3.5, Â§4.1, Â§4.2, Â§4.3 with the implementation and evidence; adds Declared/Refund Declared/Settlement states, Expired listing status, Revised/Cancelled/Upheld dispute states; adds AT-01 to AT-11 to Â§5.3 and maps them in Â§5.4; adds Â§5.5 verification results and traceability to `docs/testing/`; promotes FR-REQ-10, FR-PAY-07, FR-MTG-05, NFR-USE-03 to Done; records build-traceability gap OBS-01 and defect DEF-01** |
| **v0.5.1** | **2026-12-28** | **Team 26F** | **Follow-up verification: records successful Windows scheduler execution, return-reminder automated tests, database backup restoration and full regression results; updates FR-EXT-06, FR-NTF-04 and NFR-REL-02 evidence; retains documented limitations.** |
| **v0.5.2** | **2026-12-30** | **Team 26F** | Final project cleanup, regression verification, improved security and scheduler tests, and requirement status updates. |

## Table of contents

1. [Introduction](#1-introduction)
2. [Overall description](#2-overall-description)
3. [Specific requirements](#3-specific-requirements)
4. [Process flows](#4-process-flows)
5. [Verification and traceability](#5-verification-and-traceability)
6. [Open issues for team decision](#6-open-issues-for-team-decision)
7. [Appendix A: Gaps found in the first prototype](#appendix-a-gaps-found-in-the-first-prototype)
8. [Appendix B: Peer-review findings and where v0.4 addresses them](#appendix-b-peer-review-findings-and-where-v04-addresses-them)
9. [Appendix C: Status changes from v0.3](#appendix-c-status-changes-from-v03)
10. [Appendix D: Changes in v0.5.0 and resolution of SRS-01 to SRS-14](#appendix-d-changes-in-v050-and-resolution-of-srs-01-to-srs-14)

---

## 1. Introduction

### 1.1 Purpose

This document specifies the requirements of CampusShare, a web application that lets Beihang University students lend and borrow equipment. It is written for the development team, the instructor, and the peer-review teams. It describes what the system must do, which requirements the current application already meets, and which it does not.

### 1.2 Scope

**CampusShare** lets a student list equipment they own, lets other students browse and request it, and supports the whole loan: approval, payment status, deposit handling, return, damage assessment and disputes, ratings, messaging, and notifications. An administrator role handles moderation. Before a rental is approved, the borrower and the owner meet in person to inspect the item.

**Out of scope for the current release:** real online payment processing (payments are simulated, see section 2.5), delivery or logistics, and users outside Beihang University. Real online payment is listed as future work in section 6.3.

### 1.3 Definitions

| Term | Meaning |
|---|---|
| Owner (lender) | A registered user who has listed an item |
| Borrower | A registered user who has requested an item |
| Listing | An equipment record created by an owner |
| Request / rental | A borrowing request, which becomes a rental once approved |
| Deposit | An amount set by the owner and held against damage or loss |
| Late fee | A charge for returning an item after the agreed end date |
| Rental fee | The price of borrowing the item for the agreed period. It does not include the deposit |
| Meetup and inspection | The in-person meeting where the borrower and owner check the item before the rental is confirmed |
| Condition photos | Photos of the item taken by the borrower before the rental starts, kept as evidence of its condition |
| Dispute | A borrower's objection to a damage report, raised within 48 hours of the report |
| Administrator | A user whose email is on the configured allowlist |
| SRS | Software Requirements Specification |

### 1.4 References

1. ISO/IEC/IEEE 29148:2018, *Systems and software engineering: Life cycle processes: Requirements engineering*
2. ISO/IEC/IEEE 42010:2022, *Architecture description*
3. Software Engineering GitHub Operations Guide (course)
4. `docs/requirements/user-roles-and-permissions.md` (roles and permissions detail)
5. `docs/design/design.md` (architecture and design description)
6. Source code and README of branch `joe-work`
7. **`docs/testing/` â€” testing documentation package (2026-12-15):** `README.md`, `TEST_PLAN.md`, `TEST_CASES.md`, `TEST_EXECUTION_REPORT.md`, `REQUIREMENT_TRACEABILITY_MATRIX.md`, `AUTOMATED_TEST_REPORT.md`, `TESTING_STRATEGY_AND_COMPLETION_CHECKLIST.md`, `evidence/`
8. ISO/IEC/IEEE 29119-2, -3, and -4 (test processes, documentation, techniques) â€” used as guidance by the testing package

### 1.5 Conventions

- Requirements use the word **shall**. Each has a unique ID.
- **ID format:** `FR-<area>-<nn>` for functional, `SEC-<nn>` for security, `NFR-<area>-<nn>` for non-functional.
- **Priority** (MoSCoW): **M** = Must, **S** = Should, **C** = Could, **W** = Won't (agreed not to be built in the current release). No requirement currently has priority W; items that were dropped are listed in section 3.7 and section 6.3.
- **Status** of the current application:
  - **Done**: works as specified, confirmed by an automated test, by running the code, or by reading it (see section 5.2).
  - **Partial**: works in part, or works with a known limitation.
  - **Missing**: not implemented.
  - **To verify**: not yet confirmed.
  - **Under study**: the team is assessing whether it is feasible.
- **Verification** method planned: **T** = test, **D** = demonstration, **I** = inspection of code or documents.
- Only the five status values above are used. IDs are never reused or renumbered. IDs that were withdrawn or merged are listed in section 3.7.
- A rule marked *(proposed, to confirm)* has not yet been agreed by the team. Section 6.2 lists the matching questions.
- **Verification status** (distinct from the application *Status* column) is recorded per requirement in `REQUIREMENT_TRACEABILITY_MATRIX.md` using the codes VE, VE-p, VT, AH, IN, NV (defined in section 5.5).

### 1.6 Overview

Section 2 describes the product and its users. Section 3 lists the requirements. Section 4 shows the main process flows. Section 5 explains how requirements are verified. Section 6 lists decisions for the team. The appendices record the gaps found in the first prototype, the peer-review findings, the v0.3 to v0.4 status changes, and the changes made in v0.5.0.

---

## 2. Overall description

### 2.1 Product perspective

CampusShare is a standalone web application. Users access it through a browser. The server stores all data in a single SQLite database file and uploaded photos on local disk. Email is sent through an SMTP service configured at deployment. The simulated QR payment is served by the application itself and is not an external interface. Section 3.1 has one requirement for each interface.

```mermaid
flowchart LR
    O[Owner student] --> W[CampusShare web application]
    B[Borrower student] --> W
    A[Administrator] --> W
    W --> D[(SQLite database)]
    W --> F[(Uploaded photos on disk)]
    W -->|SMTP, configured per deployment| E[Email service]
    T["Scheduled scripts (return reminders, database backups)"] --> D
```

### 2.2 Product functions (summary)

1. Register with email confirmation, log in, log out, and reset a password
2. Create, edit, and delete equipment listings with photos, priced per day or per hour
3. Browse, search, and filter listings
4. Request equipment for a date range or time range, with a live cost estimate
5. Reject a request, or arrange a meetup and inspection and, after inspection, payment, and deposit, approve it (owner)
6. Pay the rental fee and deposit, upload condition photos, and record return, late fees, damage, and disputes
7. Review owners and borrowers after completed rentals
8. Message other students, including from an item or a request, and see unread counts
9. Receive in-app notifications, optional email notifications, and return reminders
10. Administer the platform: remove listings, suspend accounts, resolve damage disputes

### 2.3 User classes

CampusShare has one account type with a role field. Full detail is in `user-roles-and-permissions.md`.

| Role | Description |
|---|---|
| Visitor | Not logged in. Can view the home and browse pages and register or log in |
| Registered user | Logged-in student whose university email is confirmed (the student ID is recorded but not verified). Can list items, request items, message, and review |
| Owner | Registered user who owns a given listing. Can reject requests, schedule inspections, approve rentals, complete rentals, and handle deposits and damage for that listing |
| Borrower | Registered user who made a given request. Can confirm inspection, pay, upload condition photos, dispute damage reports, and review |
| Administrator | Provisioned only from the `CAMPUSSHARE_ADMIN_EMAILS` allowlist. Can remove listings, suspend non-administrator accounts, and resolve damage disputes that the owner and borrower have not settled (section 6.1, resolved in v0.5.0) |

### 2.4 Operating environment

- Python 3.9 or newer with Flask 3.1.3, Flask-WTF 1.2.2, and qrcode with Pillow (listed in `requirements.txt`)
- SQLite database file `campusshare.db`, created on first run
- Developed on Windows with Python 3.14; a macOS run was reported; the automated tests also passed on Linux with Python 3.12 in the reviewer's run (historical)
- The development server binds to `127.0.0.1` only. Deployment requires a production server behind an HTTPS proxy (see SEC-12)

### 2.5 Constraints

- Registration is limited to Beihang University email addresses (`@buaa.edu.cn`).
- The project is developed by a student team within one semester. Deadlines: SRS in Week 7, design in Week 11, product launch in Week 16.
- No real payment gateway is available to the team. Payments are simulated, and real online payment is out of scope for the current release.
- **Database:** all persistent data is kept in a relational database (SQLite). This was requirement FR-EXT-02 in v0.3 and is a design constraint, not an interface.
- **Identity check:** the current release confirms only that a user owns a `@buaa.edu.cn` email address. No authoritative source is available to check student IDs.

### 2.6 Assumptions and dependencies

- Users meet in person to inspect the item, hand it over, and return it. The system records the loan but does not move the item.
- A working SMTP account is needed for verification, password-reset, and notification emails.
- Return reminders and database backups need an operating-system scheduler. Scripts are provided for Windows.

---

## 3. Specific requirements

### 3.1 External interfaces

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-EXT-01 | The system shall provide a browser-based user interface for all functions, supported in the current versions of Chrome, Edge, Firefox, and Safari. (desktop Safari required; see section 6.2, question 13) | M | To verify | D |
| FR-EXT-03 | Send account verification, password reset, and opt-in notification emails. If delivery fails, keep the unverified account and show a signup warning, preserve the generic password-reset response for privacy, and keep the in-app notification with a delivery warning. | M | Done | T |
| FR-EXT-04 | The system shall keep persistent data in one SQLite database file. If the database cannot be opened or written, the system shall show a styled error page and make no partial change. *(error behavior proposed, to confirm)* | M | Done | T |
| FR-EXT-05 | The system shall store uploaded photos on local disk. If a stored photo is missing, the system shall show the page without it instead of failing. *(proposed, to confirm)* | S | Done | T |
| FR-EXT-06 | The system shall run return reminders and database backups through scripts started by the operating-system scheduler. The system shall work normally when the scheduler is not set up; reminders and backups then do not run. | S | Done | I |
| FR-EXT-07 | The system shall provide simulated payment through a QR-code link served by the application. The signed-in borrower reports payment before the link expires after 10 minutes. The payment remains **Declared** until the owner confirms receipt, then becomes **Paid**. No money moves. | M | Done | T |

*FR-EXT-02 note:* withdrawn in v0.4 and moved to the constraints in section 2.5 (section 3.7).

*FR-EXT-06 note:* Windows backup and reminder scheduled tasks verified. Application startup and overdue status updates work without the scheduler, while automatic reminders depend on scheduled execution. macOS and Linux require manual scheduler configuration and were not independently tested.

*FR-EXT-03 note:* Automated tests mock the SMTP client. Registration reports delivery failure, password reset keeps the same response for known and unknown addresses, and an in-app notification is kept if its email fails. Confirm the proposed failure behavior before treating it as a shared rule for all email flows.

### 3.2 Functional requirements

#### 3.2.1 Accounts and authentication

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-AUTH-01 | The system shall let a visitor register by providing name, university email, student ID, password, and password confirmation. | M | Done | T |
| FR-AUTH-02 | The system shall accept registration only for email addresses ending in `@buaa.edu.cn`. | M | Done | T |
| FR-AUTH-03 | The system shall reject registration if the email or student ID is already registered. | M | Done | T |
| FR-AUTH-04 | The system shall let a user with a verified, non-suspended account log in with email and password, ignoring letter case in the email. | M | Done | T |
| FR-AUTH-05 | The system shall end the user's session on logout, and logout shall require a form submission protected against forgery. | M | Done | T |
| FR-AUTH-06 | The system shall let a user reset a forgotten password using a link sent to the registered email, valid for 30 minutes and usable once. | M | Done | T |
| FR-AUTH-07 | The system shall let a user request a new verification email, limited to three requests per email or source IP address per hour. | S | Done | T |

*FR-AUTH-06 delivery check:* CampusShare delivered a reset link to a Beihang inbox in the local demo on 2026-12-09.

*FR-AUTH-07 note:* Automated rate-limiting tests passed. Live resend delivery to a Beihang University inbox and successful account activation were manually verified on 2026-12-31.

*FR-AUTH-06 note:* The link expires after 30 minutes. A successful reset invalidates it. Automated tests cover expiration and single use. The local demo confirmed delivery to a real inbox.

#### 3.2.2 Equipment listings

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-LST-01 | The system shall let a registered user create a listing with name, category, description, condition, sharing type (Free or Paid), price per day or per hour, deposit, availability dates, daily pickup and return times (hourly listings), and location. | M | Done | T |
| FR-LST-02 | The system shall reject a listing whose availability end date is before its start date. | M | Done | T |
| FR-LST-03 | The system shall reject a listing whose availability start date is in the past. | M | Done | T |
| FR-LST-04 | The system shall let an owner edit their own listings. | M | Done | T |
| FR-LST-05 | The system shall prevent deletion of a listing that has rental request history. | M | Done | T |
| FR-LST-06 | The system shall show each listing's status as Available (no Pending or Approved request), Pending (at least one Pending request and none Approved), Booked (at least one Approved request), or **Expired** (availability end date has passed). *(Expired status implemented; scope of display proposed, to confirm â€” section 6.2, question 5)* | M | Done | T |
| FR-LST-07 | The system shall let an owner upload, replace, and remove a photo for a listing (JPG, PNG, or WebP, at most 5 MB, checked by file content). | S | Done | T |
| FR-LST-08 | The system shall let an owner offer hourly rentals within a daily pickup and return window. | S | Done | T |
| FR-LST-09 | The system shall not let an owner edit a listing while it has a Pending, Approved, or Overdue request. *(scope of the restriction proposed, to confirm)* | M | Done | T |

*FR-LST-04 team comment:* Need to block the owner from editing a listing during a booking. This is now requirement FR-LST-09 (v0.4). The price and deposit of a request are saved when the request is created (FR-REQ-05), so later edits do not change a request already made.

*FR-LST-06 note:* a listing shows Booked as soon as it has one approved request, even if other dates are free (see section 6). **Expired** is shown when the availability end date has passed (`date('now', '+8 hours')`, CST). This status was implemented and visible in testing but was not specified in v0.4.1 (SRS-08; resolved in v0.5.0).

*FR-LST-07 note:* Uploaded photos remain excluded from Git. The evidence backup now includes both referenced listing and inspection photos.

#### 3.2.3 Browse and search

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-BRW-01 | The system shall list equipment, newest first. | M | Done | T |
| FR-BRW-02 | The system shall search listings by keyword in name, category, and description. | M | Done | T |
| FR-BRW-03 | The system shall filter listings by category and by status. | M | Done | T |
| FR-BRW-04 | The system shall show a detail page with description, condition, price, deposit, availability, location, owner name, photo, and status. | M | Done | T |
| FR-BRW-05 | The system shall not count a listing as available once its availability end date has passed. | S | Done | T |
| FR-BRW-06 | The system shall show results in pages of 24 listings and keep the search filters between pages. | S | Done | T |

*FR-BRW-06 team comment:* We do not have enough listings to verify this yet.

#### 3.2.4 Borrowing requests

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-REQ-01 | The system shall let a logged-in user request a listing for a date range, or for a time range on one day for hourly listings. | M | Done | T |
| FR-REQ-02 | The system shall reject a request on the user's own listing. | M | Done | T |
| FR-REQ-04 | The system shall reject a request that overlaps an existing pending or approved booking of the same listing. | M | Done | T |
| FR-REQ-05 | The system shall calculate the rental fee using the saved rate: whole days for daily rentals; whole billable hours for hourly rentals, rounding any partial hour up to the next full hour, with a minimum charge of one hour; and zero for Free listings. The security deposit shall be shown separately and shall not be included in the rental fee. | M | Done | T |
| FR-REQ-06 | The system shall show the borrower a running cost estimate while they choose dates or times, before they submit. | S | Done | D |
| FR-REQ-07 | The system shall let an owner reject a request only while it is Pending. The system shall let an owner approve a request only while it is Pending, and only after the borrower has confirmed the inspection (FR-MTG-03), the rental fee is Paid, condition photos are uploaded (FR-MTG-05), and the deposit is Held (FR-PAY-02). | M | Done | T |
| FR-REQ-08 | The system shall allow only the status changes shown in section 4.1 and listed in the table below, and shall refuse every other change. | M | Done | T |
| FR-REQ-09 | The system shall allow several non-overlapping bookings of one listing. | S | Done | T |
| FR-REQ-10 | The system shall show a borrower the time remaining on an approved rental, counted from the owner's confirmation of handover (FR-MTG-07) to the agreed end. | C | **Done** | T |
| FR-REQ-11 | The system shall check for an overlapping booking and save a new request in a single step, so that two simultaneous requests for overlapping times cannot both be saved. | M | Done | T |
| FR-REQ-12 | The system shall automatically change a rental from Approved to Overdue when the agreed return deadline has passed and the equipment has been handed over but not returned. Daily and hourly rentals shall use China Standard Time (UTC+8). | M | Done | T |

*FR-REQ-05 team comment:* The current system charges hourly rentals in whole hours, rounding up any partial hour. Per-minute pricing was proposed but has not been implemented.

*FR-REQ-08 team comment:* Automatic overdue detection has been tested successfully for daily and hourly rentals. Four automated tests passed, including checks that rentals are not marked Overdue before their deadline or before handover. Other status transitions still require separate verification.

*FR-REQ-05 examples:* At 10 per hour, a 90-minute rental costs 20 (rounded up to 2 hours), and a 30-minute rental costs 10 (minimum 1 hour). At 10 per day, a 3-day rental costs 30 (TC-05).

*FR-REQ-07 note:* v0.3 showed approval before the meetup, which broke the lifecycle in section 4.1. In v0.4 approval is the last step before handover. Reviewers report that the code already works in this order; the team is to confirm this against the code.

*FR-REQ-10 note (v0.5.0, resolves SRS-12):* AT-07 evidenced the countdown ("Return due in 2h 5m"). Whether the countdown starts at handover rather than at approval is not visible in the screenshot; the automated test covers the countdown display. Status promoted to Done.

**Status changes allowed by FR-REQ-08** (one row per change, so that each has its own status):

| Change | Governing requirement | Status |
|---|---|---|
| Pending to Approved | FR-REQ-07 | Done |
| Pending to Rejected | FR-REQ-07, FR-MTG-04, FR-PAY-14 | Done |
| Pending to Cancelled, if unpaid and no deposit was recorded, by borrower action or expiry | FR-REQ-08 | Done |
| Approved to Overdue | FR-REQ-12 | Done |
| Approved to Completed | FR-PAY-03 | Done |
| Overdue to Completed | FR-PAY-03 | Done |
| Overdue to Approved, after an independent administrator grants a non-overlapping extension | FR-REQ-08 | Done |
| Overdue to Lost, after an independent administrator decides an unreturned-item review | FR-REQ-08 | Done |

#### 3.2.5 Payment, return, deposit, and damage

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-PAY-01 | The system shall record the payment status of each request as **Unpaid**, **Declared** (the borrower has reported payment), or **Paid** (the owner has confirmed receipt). | M | Done | T |
| FR-PAY-02 | The system shall let the owner mark the deposit as Held only after the rental fee is recorded as Paid and the borrower has paid the deposit. The deposit status shall pass through **Pending** (not yet paid), **Declared** (the borrower has reported the deposit transfer), and **Held** (the owner has confirmed receipt). | M | Done | T |
| FR-PAY-03 | The system shall let the owner mark an approved or overdue rental as returned (Completed), only after handover has been confirmed (FR-MTG-07). | M | Done | T |
| FR-PAY-04 | The system shall calculate a late fee at return as the saved rate multiplied by the whole days after the agreed end date. | M | Done | T |
| FR-PAY-05 | The system shall let the owner record the item's condition on return as Good Condition, or as Damaged with a description and a non-negative charge within the held deposit. | M | Done | T |
| FR-PAY-06 | The system shall let the owner record the refund of the full deposit only when the rental is Completed, the deposit is Held, and the condition is Good Condition. The refund is a two-step record: the owner declares the refund (**Refund Declared**) and the borrower confirms receipt (**Refunded**). | M | Done | T |
| FR-PAY-07 | The system shall apply a damage charge against the held deposit only after the 48-hour review period from the damage report has ended. A resolved dispute does not shorten the 48-hour period. | S | **Done** | T |
| FR-PAY-08 | The system shall let the borrower view a damage report and submit a dispute within 48 hours of the report. Only an independent administrator may uphold, revise, or cancel a submitted dispute. Neither the owner nor borrower may resolve it. The outcome shall be recorded. | S | Done | T |
| FR-PAY-11 | The system shall let the borrower pay a late fee after the rental is completed. | S | Done | T |
| FR-PAY-12 | The system shall not let a rental with a price above zero be marked returned until its payment is recorded as Paid. | M | Done | T |
| FR-PAY-13 | The system shall show the rental fee and the security deposit as separate amounts, state that the deposit is not part of the rental fee, and let the borrower pay in this order: the rental fee after confirming to proceed (FR-MTG-03), then condition photos (FR-MTG-05), then the deposit. | M | Done | T |
| FR-PAY-14 | The system shall refund the rental fee and release the deposit if the owner rejects a request after the borrower has paid. | M | Done | T |
| FR-PAY-15 | The system shall refund the remaining deposit (the held deposit minus the settled damage charge) to the borrower after a damage charge is settled. | M | Done | T |

*FR-PAY-03 team comment:* Need to work on the Overdue module.

*FR-PAY-11 team comment:* Structure is done but still needs testing.

*FR-PAY-01 note (v0.5.0, resolves SRS-01 to SRS-03):* payment is simulated (see FR-EXT-07). The borrower declares payment by opening the QR-code link and selecting **Continue Demo Payment**; the owner confirms receipt. The intermediate **Declared** state is implemented (`qr_payment_confirm` sets Declared for the borrower only; `confirm_rental_payment_receipt` sets Paid for the owner only). No money moves.

*FR-PAY-02 note (v0.5.0, resolves SRS-04):* the deposit passes through **Pending â†’ Declared â†’ Held** before approval, and **Held â†’ Refund Declared â†’ Refunded** after a good-condition return. `report-deposit` requires Pending, Paid, and deposit Pending; `confirm-deposit` sets Held only from Declared while the request is Pending.

*FR-PAY-07 note (v0.5.0, resolves SRS-06):* the implementation waits the full 48 hours from the damage report even after a dispute is resolved (TC-25 observed the refusal after a revision). The v0.4.1 wording "or after a dispute has been resolved" was inaccurate and has been replaced. Status promoted to Done on the strength of TC-25 evidence.

*FR-PAY-08 implementation update (2026-12-23):* The earlier owner-resolution policy is superseded. The tests `test_owner_cannot_resolve_damage_disputes` and `test_administrator_can_resolve_open_damage_dispute` verify administrator-only resolution.

*FR-PAY-09 and FR-PAY-10:* FR-PAY-09 was merged into FR-REQ-12 and FR-PAY-10 was withdrawn because real online payment is out of scope (section 3.7).

*FR-PAY-14 and FR-PAY-15 note:* refunds are records in the system. No money moves.

#### 3.2.6 Ratings and reviews

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-RAT-01 | The system shall let a borrower rate the owner from 1 to 5 stars with a comment, once per completed rental. | M | Done | T |
| FR-RAT-02 | The system shall let a user view the reviews they have received. | M | Done | T |
| FR-RAT-03 | The system shall show each user's average received rating on their dashboard. | S | Done | T |
| FR-RAT-04 | The system shall let an owner rate the borrower, once per completed rental. | C | Done | T |

#### 3.2.7 Messaging

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-MSG-01 | The system shall let a registered user send a text message of up to 1,000 characters to another registered user. | M | Done | T |
| FR-MSG-02 | The system shall show a list of conversations with the latest message and unread count. | M | Done | T |
| FR-MSG-03 | The system shall mark messages as read when the recipient opens the conversation. | M | Done | T |
| FR-MSG-04 | The system shall let a user delete only messages they sent. | S | Done | T |
| FR-MSG-05 | The system shall let a borrower start a conversation with an item's owner from the item page (Message Owner button). | S | Done | T |
| FR-MSG-06 | The system shall let an owner start a conversation with a borrower from a request (Message Borrower link). | S | Done | T |

*FR-MSG-06 note:* confirmed by reading the code; the reviewer's script checked the Message Owner path.

#### 3.2.8 Notifications and reminders

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-NTF-01 | The system shall create a notification for the relevant user when a request is received, approved, or rejected, and when a rental is paid, returned, assessed for damage, disputed, or overdue. | M | Done | T |
| FR-NTF-02 | The system shall create a notification when a user receives a new message. | M | Done | T |
| FR-NTF-03 | The system shall let a user mark their own notifications as read. | M | Done | T |
| FR-NTF-04 | The system shall remind a borrower 24 hours before the end date and when a rental becomes overdue. | S | Done | T |
| FR-NTF-05 | The system shall offer email delivery of notifications, off by default and sent only to verified addresses. | C | Done | D |
| FR-NTF-06 | The system shall show the number of unread private messages as a badge, and remove it when the messages are read. | S | Done | T |
| FR-NTF-07 | The system shall show the number of unread notifications as a badge. | S | Done | T |

*FR-NTF-01 team comment:* Need to work on the Overdue, dispute, and damage notifications.

*FR-NTF-05 note:* Automated tests and live email delivery to a verified, opted-in Beihang account passed on 2026-12-31.

*FR-NTF-04 note:* Automated and live Windows scheduler verification passed on 2026-12-31. Daily rentals receive day-before reminders; hourly rentals use a 24-hour window. Overdue reminders are sent by the scheduler; rental statuses are also updated by request-time checks, with duplicate prevention.

*FR-NTF-06 note:* the badge appears on the dashboard page (`dashboard.html`). Other pages were not checked.

#### 3.2.9 Administration

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-ADM-01 | The system shall provide an Administrator role, assigned only from a configured allowlist and never selectable at registration. | S | Done | T |
| FR-ADM-02 | The system shall let an administrator remove listings from view and suspend or restore non-administrator accounts, without deleting rental history. | S | Done | T |
| FR-ADM-03 | The system shall allow an independent administrator to open and review overdue rental cases and damage disputes, examine evidence, and record decisions. Damage decisions include Upheld, Revised, and Cancelled. After a seven-day unreturned-item review and 48-hour evidence window, overdue decisions include Extended, Lost, or Returned when physical return has been recorded. A loss charge shall not exceed the held deposit. Administrator decisions shall be recorded in the activity history. | C | Done | T |
| FR-ADM-04 | The system shall refuse login to suspended accounts and end their existing sessions on their next request. | S | Done | T |

*Administrator implementation update (2026-12-23):* Account suspension, restoration, listing moderation, system statistics, clickable overdue and damage case pages, independent decision controls and recent administrator activities are implemented. The local browser demonstration confirmed an Extended overdue decision and an Upheld damage dispute. Both appeared in the activity history and disappeared from the open review queues. In-app notifications to both parties are implemented; their delivery was not separately demonstrated. The repository test run reported 111 passed and 55 subtests passed.

#### 3.2.10 Meetup, inspection, and handover

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-MTG-01 | After a borrower submits a request, the system shall prompt the borrower and the owner to arrange a physical meetup, and shall let the owner either reject the request or schedule the meetup and inspection. | M | Done | T |
| FR-MTG-02 | The system shall let the borrower confirm the scheduled meetup and inspection. | M | Done | T |
| FR-MTG-03 | After the inspection, the system shall let the borrower confirm whether to proceed with the rental, and shall not accept payment or approval before that confirmation. | M | Done | T |
| FR-MTG-04 | If the inspection fails or the borrower decides not to proceed, the system shall change the request from Pending to Rejected, notify both parties, and record no payment or deposit. | M | Done | T |
| FR-MTG-05 | After the borrower has paid the rental fee, the system shall let the borrower upload photos of the item's condition (JPG, PNG, or WebP, at most 5 MB, checked by file content). The photos shall be linked to the request, visible to the borrower, the owner, and an administrator handling a dispute, and kept with the request so that they can be compared with the condition on return. | S | **Done** | T |
| FR-MTG-06 | After approval, the system shall let the borrower confirm that they are ready to receive the item. | M | Done | T |
| FR-MTG-07 | After approval, the system shall let the owner confirm that the item was handed over, shall start the rental countdown at that moment, and shall not offer Mark as Returned before handover is confirmed. | M | Done | T |

*FR-MTG-05 note (v0.5.0, resolves SRS-12):* evidence shows "Pickup and return photos" sections and the borrower's upload step; `test_borrower_request_approval_and_demo_payment` (pickup photo order) and `test_only_owner_can_upload_private_return_photo_before_condition_report` cover the server-side rules. Status promoted to Done.

*Prototype state:* Appendix A, G-31 records the meetup prompt and the condition photos as resolved, the borrower's confirmation to proceed as not resolved, and the rest as in development. The file size limit in FR-MTG-05 is taken from FR-LST-07.

*Open point:* the code is reported to refuse handover without inspection approval from both parties, while FR-MTG-03 names only the borrower (section 6.2, question 10).

### 3.3 Security requirements

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| SEC-01 | The system shall activate an account only after the user confirms, within 24 hours, a link sent to the registered university email. | M | Done | T |
| SEC-02 | The system shall require passwords of 8 to 128 characters that are not on a list of common passwords. | M | Done | T |
| SEC-03 | The system shall store passwords only as salted hashes. | M | Done | I |
| SEC-04 | The system shall read its secret key from configuration outside the source code and refuse to start without it. | M | Done | I |
| SEC-05 | The system shall protect every state-changing request against cross-site request forgery. | M | Done | T |
| SEC-06 | The system shall end sessions after 30 minutes of inactivity and shall set the cookie flags HttpOnly and SameSite, and Secure when served over HTTPS. | M | Done | T |
| SEC-07 | The system shall block further login attempts when 5 failed attempts for the same account fall within a rolling 15-minute window. The block ends when the oldest counted failure is more than 15 minutes old. A refused (locked) attempt is not counted. | M | Done | T |
| SEC-08 | The system shall check on the server that the acting user owns the listing or request, and that the request is in a valid state, before any owner-only or borrower-only action. | M | Done | T |
| SEC-09 | The system shall validate all input on the server (types, ranges, dates, lengths) and respond with a clear, styled error page instead of failing. | M | Done | T |
| SEC-10 | The system shall use parameterized database queries for all data access. | M | Done | I |
| SEC-11 | The system shall make password-reset links single-use and shall not reveal whether an email is registered. | M | Done | T |
| SEC-12 | The system shall bind the development server to the local machine only, and shall be served over HTTPS in deployment. | M | Done | I |
| SEC-13 | The system shall show other users only a name, not an email address or student ID. | M | Done | T |
| SEC-14 | The system shall not write secrets, tokens, or reset links to logs or consoles. | M | Done | T |
| SEC-15 | The system shall escape user-supplied text on every page to prevent script injection. | M | Done | I |
| SEC-16 | The system shall log security-relevant events (failed logins, approvals, deposit changes, damage decisions, dispute decisions) without recording credentials or personal text. | S | Done | T |

*SEC-07 note (v0.5.0, resolves SRS-14):* the implementation stores each failed attempt with its own time and counts that account's failures newer than 15 minutes before checking the password; it refuses sign-in when there are 5 or more. The block therefore ends when the **first** of the five counted failures is older than 15 minutes â€” a rolling window from the first counted failure, not a fixed 15 minutes from the 6th attempt. Example: failures at 10:00â€“10:04 and a 6th attempt at 10:05 give a block until about 10:15 (about 10 minutes after the 6th attempt). The v0.4.1 wording ("block further login attempts for 15 minutes after 5 failed attempts") was ambiguous; the wording above is the implemented behaviour and matches TC-12 and `test_login_throttles_repeated_failures_and_clears_after_success` (which stores all five failures at the same time and therefore does not distinguish the two models). Count is per email address; the IP address is stored but not used. Observation OBS-02.

*SEC-08 note:* Server-side ownership, rental-state restrictions, unrelated-user access, financial permissions, inspection actions and administrator-only dispute resolution were reviewed and verified through automated tests on 2026-12-31.

*SEC-11 delivery dependency:* Track real-inbox delivery separately under FR-EXT-03.

*SEC-14 note:* the reset link is no longer printed to the console (G-15); other secrets and tokens in logs have not been checked.

*SEC-03 and SEC-04:* Registration and password reset store salted hashes. Startup requires the signing key from the environment.

*SEC-01 note:* the logic is tested (TC-02). The student ID is recorded as a unique identifier but is not checked against any source, so the current release verifies only the university email (section 6.1). The 24-hour validity was shown in the account flow (section 4.3) but not stated here in v0.3.

*SEC-09 note:* Server-side input validation was reviewed and tested for registration, login, passwords, dates, amounts, listing fields, search, pagination, files and notification preferences. Boundary and invalid-input tests passed on 2026-12-31. Testing does not constitute exhaustive security certification.

*SEC-11 note:* The reset response is the same for known and unknown emails. A successful reset invalidates the link. Both behaviors are covered by automated tests.

*SEC-12 note (v0.5.0, resolves SRS-09):* the development entry point binds to `127.0.0.1` with debug disabled; production mode requires a trusted HTTPS proxy, redirects HTTP, and sets HSTS (`test_production_redirects_http_to_https_and_adds_hsts`). The demonstration instance was served over HTTPS through an ngrok tunnel (address bar visible in screenshots). No permanent HTTPS deployment exists; status remains Done for the local-binding and redirect behaviour, and the note is updated to record the ngrok demonstration. Recheck if the demo host changes.

*SEC-15 note (v0.5.0, resolves SRS-10):* templates use automatic escaping and no `|safe` filter was found. `render_template_string` **is** used in `/qr-payment/demo-preview` with context variables; Jinja auto-escaping remains active, so the requirement is met. The v0.4.1 note claiming `render_template_string` was not found is corrected.

### 3.4 Non-functional requirements

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| NFR-PERF-01 | The system shall return browse and search results within 2 seconds for 95% of requests with 1,000 listings and 50 simultaneous users. | S | Done | T |
| NFR-USE-01 | The system shall show validation messages beside the form fields, and prevent selecting past dates in date pickers. | S | Done | T |
| NFR-USE-02 | The system shall show consistently styled error pages instead of plain text messages. | S | Done | T |
| NFR-USE-03 | The system shall be usable on screens from 360 px wide. | S | **Done** | D |
| NFR-REL-01 | The system shall enforce database referential integrity so that no record refers to a deleted record. | M | Done | T |
| NFR-REL-02 | The system shall back up the database at least once a day. The evidence backup shall include referenced rental inspection photos and uploaded listing photos. | S | Done | I |
| NFR-MNT-01 | The project shall provide a `requirements.txt` listing all dependencies. | M | Done | I |
| NFR-MNT-02 | The project shall split the application into modules and include automated tests for the request lifecycle and access control. | S | Done | I |
| NFR-POR-01 | The system shall run on macOS, Windows, and Linux with Python 3. | S | Done | D |

*NFR-PERF-01 note:* The team approved the two-second P95 target and local Windows demonstration environment. Actual HTTP testing with 1,000 listings and 50 concurrent simulated users completed 250 requests successfully. Overall P95 was 1.332 seconds, and all requests completed within two seconds. The automated benchmark uses an isolated database. Internet and production hosting performance were not measured.

*NFR-USE-03 note (v0.5.0, resolves SRS-12):* TC-17 checked Dashboard, Browse Equipment, and Equipment Details at 360 Ã— 800 CSS px with no sideways scrolling; iPhone screenshots supplement the result. Other pages are not covered (OBS-04). Status promoted to Done for the three pages tested.

*NFR-REL-02 note (updated 2026-12-31):* Backup coverage expanded to include referenced listing photos and inspection photos. Both photo types were restored and compared using controlled test images. The latest scheduled database archive passed ZIP and SQLite integrity checks. Windows scheduling requires an active user session; macOS and Linux require manual scheduling.

*NFR-MNT-02 note:* the latest repository commit `18df083` contains **118** test methods in 5 test files (`tests/test_app.py` 108, `tests/test_email_utils.py` 4, `tests/test_hourly_overdue.py` 3, `tests/test_database_backup.py` 2, `tests/test_app_startup.py` 1). Historical runs: 76 (Oct 2026), 95 and 96 (Nov 2026). `campusshare_routes.py` is about 5,874 lines (G-28 still open). The application is split into `app.py`, `campusshare_routes.py`, and `database.py`, but most routes remain in one large module.

*NFR-POR-01 note:* macOS was reported by the team, Windows is the development system, and the test suite passed on Linux. No Windows or Linux run is evidenced in the 2026-12-15 testing package (traceability matrix Â§5.1).

### 3.5 Data requirements

| Entity | Key attributes |
|---|---|
| users | id, name, email (unique), student_id (unique), password hash, email verified, role, suspended, email notifications enabled |
| equipment | id, owner, name, category, description, condition, sharing type, price, price unit, deposit, availability dates, pickup and return times, location, photo path, removed flag |
| borrowing_requests | id, equipment, borrower, start and end date and time, status, meetup and inspection details and confirmations, payment status, deposit status, price unit and rate (saved when the request is created), total price, late fee and its status, handover confirmation time, damage status, report, charge and report time, dispute status, reason, and resolution |
| rental_condition_photos | id, request, uploader, file path, upload time (see FR-MTG-05) |
| ratings | id, request, rater, rated user, rating (1 to 5), comment, time |
| messages | id, sender, receiver, text, time, read flag |
| notifications | id, user, message, link, read flag, time |
| rental_reminders | request, reminder type, time (prevents duplicate reminders) |
| login_attempts, verification_email_attempts | email, IP address, time (for throttling) |

Allowed values (updated in v0.5.0 to match the implementation; resolves SRS-04, SRS-05, SRS-08):

| Field | Values |
|---|---|
| Request status | Pending, Approved, Rejected, Overdue, Completed, Cancelled, Lost |
| Listing status | Available, Pending, Booked, **Expired** |
| Payment status | Unpaid, **Declared**, Paid, **Refund Declared**, Refunded |
| Deposit status | Pending (not yet paid), **Declared** (borrower reported transfer), Held, **Refund Declared** (owner declared refund), Refunded (the full deposit, or what remains after a damage charge, has been returned), Settlement Refund Declared, Settled (a damage charge has been applied to the deposit) |
| Damage status | Not Checked, Good Condition, Damaged |
| Dispute status | Not Disputed, **Pending**, **Revised**, **Cancelled**, **Upheld**, Resolved |
| Dispute resolution | **Revised** (with the new amount), **Cancelled**, **Upheld** (by an administrator only, FR-ADM-03) |
| Late-fee status | Unpaid, **Declared**, Paid |

*State-transition notes (v0.5.0):* `qr_payment_confirm` sets Payment **Declared** for the borrower only; `confirm_rental_payment_receipt` sets **Paid** for the owner only. `report-deposit` requires Payment Paid and deposit Pending and sets deposit **Declared**; `confirm-deposit` sets deposit **Held** only from Declared while the request is Pending. `refund-deposit` sets deposit **Refund Declared**; the borrower's confirmation sets **Refunded**. Only an independent administrator may set **Upheld**, **Revised**, or **Cancelled** for a submitted dispute (FR-ADM-03).

### 3.6 Data retention and deletion

v0.3 had no rule for how long personal data is kept or how it is deleted. The periods below are proposed and need a team decision (section 6.2, question 11).

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-DAT-01 | The system shall let a user request deletion of their account. On deletion the system shall remove the user's name, email, and student ID and show "Deleted user" instead, and shall keep the rental, payment, and rating records that the other party needs. | S | Done | T |
| FR-DAT-02 | The system shall delete or anonymise each kind of data in the table below when its retention period ends. | S | Done | T |

| Data | Purpose | Approved retention | On account deletion |
|---|---|---|---|
| Account data (name, email, student ID, password hash) | Login and showing the owner or borrower name | While the account exists | Removed; shown as "Deleted user" |
| Listings and listing photos | Showing equipment | While the listing exists; a listing with request history is hidden, not deleted (FR-LST-05) | Listings are hidden |
| Rental requests, payments, deposits, damage reports, disputes, condition photos | Record of the loan and evidence | 24 months after the rental ends | Kept, with the user's name replaced |
| Messages and notifications | Communication | 12 months | The deleted user's messages are anonymised |
| Ratings | Trust between users | While the rated user's account exists | Kept, with the rater shown as "Deleted user" |
| Login and verification-email attempt records | Throttling | 24 hours | Not applicable |
| Rental reminder records | Prevent duplicate reminders | Until 30 days after the rental ends | Not applicable |
| Security log (SEC-16) | Audit | 90 days | Not applicable |
| Database backups | Recovery | The most recent 14 daily copies | Deleted data leaves the backups as old copies are replaced |

*FR-DAT-01 implementation note:* Account deletion requires password confirmation and is blocked while the user has open rentals. It replaces account identifiers with placeholders and preserves linked history.

*FR-DAT-02 implementation note:* The team approved the retention periods. Automatic daily retention is enabled on Windows at 02:00, following successful backup verification. Expired settled rentals and referenced inspection photos are removed while valid ratings are preserved. Unresolved financial transactions and disputes are protected. Messages and notifications expire after 12 calendar months, security logs after 90 days, and backups retain the latest 14 distinct backup dates. Multiple copies from the same date may be retained. Preview mode remains available. The Windows task requires the configured user to be logged in.

### 3.7 Withdrawn and merged IDs

| ID | What happened in v0.4 | Where it is now |
|---|---|---|
| FR-REQ-03 | Unused. The ID is kept unassigned so that existing references stay valid | None |
| FR-EXT-02 | Withdrawn: a design constraint, not an interface | Section 2.5, Database constraint |
| FR-PAY-09 | Merged: it duplicated the automatic Overdue rule | FR-REQ-12 |
| FR-PAY-10 | Withdrawn: real online payment is out of scope for the current release | Section 6.3, future work |
| Question 4 (section 6.2) | Number not used | None |

No ID was withdrawn or merged in v0.5.0.

---

## 4. Process flows

### 4.1 Request lifecycle

The request statuses (Pending, Approved, Rejected, Overdue, Completed, Cancelled, Lost) are the values stored in the status field. The boxes inside Pending, Approved, and Completed are stages of the borrowing flow, not extra statuses. The payment and deposit values recorded at each stage are listed in the table after the diagram.

```mermaid
stateDiagram-v2
    [*] --> Pending: borrower submits request

    state Pending {
        state "Awaiting meetup and inspection" as AwaitingInspection
        state "Inspection passed, borrower confirmed to proceed" as Inspected
        state "Rental fee Declared by borrower, then Paid by owner" as FeePaid
        state "Condition photos uploaded" as PhotosUploaded
        state "Deposit Declared by borrower, then Held by owner" as DepositHeld
        [*] --> AwaitingInspection
        AwaitingInspection --> Inspected: meetup held, inspection passed
        Inspected --> FeePaid: borrower declares payment, owner confirms receipt
        FeePaid --> PhotosUploaded: borrower uploads photos
        PhotosUploaded --> DepositHeld: borrower declares deposit, owner marks Held
    }

    Pending --> Rejected: owner rejects, inspection fails, borrower does not proceed, or owner rejects after payment with refund
    Pending --> Approved: owner approves after inspection, payment, photos, and deposit Held
    Pending --> Cancelled: unpaid request expires or borrower cancels

    state Approved {
        state "Awaiting handover" as AwaitingHandover
        state "Countdown running" as Countdown
        [*] --> AwaitingHandover
        AwaitingHandover --> Countdown: borrower ready, owner confirms handover
    }

    Approved --> Overdue: end date passes without return (automatic)
    Approved --> Completed: owner marks item returned
    Overdue --> Completed: owner marks item returned, late fee applied
    Overdue --> Approved: administrator grants a non-overlapping extension
    Overdue --> Lost: administrator resolves the review as lost

    state Completed {
        state "Condition checked on return" as ConditionChecked
        state "Deposit Refund Declared by owner, then Refunded by borrower confirmation" as FullRefund
        state "Damage charge in 48-hour review" as ChargeReview
        state "Charge settled" as ChargeSettled
        state "Remaining deposit refunded" as RemainingRefund
        [*] --> ConditionChecked
        ConditionChecked --> FullRefund: Good Condition
        ConditionChecked --> ChargeReview: Damaged
        ChargeReview --> ChargeSettled: no dispute after 48 hours, or dispute resolved, and 48 hours have passed
        ChargeSettled --> RemainingRefund: remaining deposit returned
        FullRefund --> [*]
        RemainingRefund --> [*]
    }

    Rejected --> [*]
    Completed --> [*]
    Cancelled --> [*]
    Lost --> [*]
```

| Stage | Request status | Payment | Deposit status | Requirements |
|---|---|---|---|---|
| Request submitted, price calculated | Pending | Unpaid | Pending | FR-REQ-01, FR-REQ-05, FR-REQ-11 |
| Meetup arranged, inspection held, borrower confirms to proceed | Pending | Unpaid | Pending | FR-MTG-01, FR-MTG-02, FR-MTG-03 |
| Inspection fails or borrower does not proceed | Rejected | Unpaid | Pending | FR-MTG-04 |
| Borrower declares rental fee payment | Pending | **Declared** | Pending | FR-PAY-01, FR-EXT-07 |
| Owner confirms rental fee receipt | Pending | Paid | Pending | FR-PAY-01, FR-EXT-07 |
| Condition photos uploaded | Pending | Paid | Pending | FR-MTG-05 |
| Borrower declares deposit transfer | Pending | Paid | **Declared** | FR-PAY-02, FR-PAY-13 |
| Owner marks deposit Held | Pending | Paid | Held | FR-PAY-02, FR-PAY-13 |
| Owner rejects after payment | Rejected | Paid, then refunded | Refunded | FR-PAY-14 |
| Owner approves | Approved | Paid | Held | FR-REQ-07 |
| Borrower ready, owner confirms handover, countdown starts | Approved | Paid | Held | FR-MTG-06, FR-MTG-07, FR-REQ-10 |
| Reminder 24 hours before the end date | Approved | Paid | Held | FR-NTF-04 |
| End date passes without return | Overdue | Paid | Held | FR-REQ-12, FR-NTF-04 |
| Owner marks item returned (from Approved or Overdue), late fee calculated | Completed | Paid | Held | FR-PAY-03, FR-PAY-04, FR-PAY-11 |
| Good Condition: owner declares refund | Completed | Paid | **Refund Declared** | FR-PAY-05, FR-PAY-06 |
| Good Condition: borrower confirms refund receipt | Completed | Paid | Refunded | FR-PAY-06 |
| Damaged: report recorded, 48-hour review, dispute if any, charge settled after 48 hours | Completed | Paid | Settled | FR-PAY-05, FR-PAY-07, FR-PAY-08 |
| Damaged: remaining deposit refunded | Completed | Paid | Refunded | FR-PAY-15 |

The status changes themselves are listed in section 3.2.4 (FR-REQ-08). Handover is confirmed after approval and starts the countdown. The meaning of the Refunded and Settled deposit values is proposed in section 3.5.

*v0.5.0 note:* the Pending/Declared/Paid payment sequence and the Pending/Declared/Held deposit sequence were implemented but not specified in v0.4.1. They are now shown explicitly (SRS-01 to SRS-04). The 48-hour settlement rule applies regardless of a resolved dispute (SRS-06).

### 4.2 Main borrowing flow

Requirement IDs are shown in brackets next to the steps.

```mermaid
sequenceDiagram
    actor B as Borrower
    participant S as CampusShare
    actor O as Owner

    B->>S: Request item with dates or times [FR-REQ-01]
    S-->>B: Save request as Pending and calculate price, rental fee and deposit shown separately [FR-REQ-05, FR-PAY-13]
    S-->>O: Notify owner of new request [FR-NTF-01]

    alt Owner rejects request
        O->>S: Reject request [FR-REQ-07]
        S->>S: Pending to Rejected
        S-->>B: Notify borrower of rejection
        Note over B,O: End rental process
    else Owner schedules inspection
        O->>S: Schedule meetup and inspection [FR-MTG-01]
        S-->>B: Notify borrower of the meetup
        B->>S: Confirm meetup [FR-MTG-02]
        Note over B,O: Meet in person and inspect item

        B->>S: Confirm whether to proceed after inspection [FR-MTG-03]

        alt Inspection fails or borrower does not proceed
            S->>S: Pending to Rejected [FR-MTG-04]
            S-->>O: Notify owner of rejection
            S-->>B: Notify borrower of rejection
            Note over B,O: No payment or deposit is made
        else Borrower proceeds
            S-->>B: Generate simulated QR payment [FR-EXT-07]
            B->>S: Declare rental fee payment [FR-PAY-01, FR-PAY-13]
            S->>S: Payment status becomes Declared
            S-->>O: Notify owner of payment declaration
            O->>S: Confirm receipt of rental fee [FR-PAY-01]
            S->>S: Payment status becomes Paid
            S-->>B: Notify borrower of confirmed payment
            B->>S: Upload photos of item condition [FR-MTG-05]
            B->>S: Declare deposit transfer [FR-PAY-02, FR-PAY-13]
            S->>S: Deposit status becomes Declared
            S-->>O: Notify owner of deposit declaration
            O->>S: Mark deposit as Held [FR-PAY-02]
            S->>S: Deposit status becomes Held
            S-->>O: Request is ready for approval

            alt Owner rejects request
                O->>S: Reject request [FR-REQ-07]
                S->>S: Pending to Rejected, refund rental fee and release deposit [FR-PAY-14]
                S-->>B: Notify borrower of rejection and refund
            else Owner approves request
                O->>S: Approve request [FR-REQ-07]
                S->>S: Pending to Approved
                S-->>B: Notify borrower of approval

                B->>S: Confirm readiness to receive item [FR-MTG-06]
                O->>S: Confirm item handover [FR-MTG-07]
                S-->>B: Start rental countdown [FR-REQ-10]

                Note over B,O: Countdown runs while the borrower uses the item
                S-->>B: Remind borrower 24 hours before the end date [FR-NTF-04]

                alt Item returned on or before the end date
                    B->>O: Return item
                else Item not returned by the end date
                    S->>S: Approved to Overdue (automatic) [FR-REQ-12]
                    S-->>B: Notify borrower that the rental is overdue [FR-NTF-04]
                    Note over O,S: Separate unreturned review opens after seven calendar days; evidence window is 48 hours [FR-ADM-03]
                    Note over O,S: Administrator may extend, mark lost, or close a recorded return
                    B->>O: Return item late (if returned)
                    S->>S: Calculate late fee [FR-PAY-04]
                end

                O->>S: Mark item as returned, Approved or Overdue to Completed [FR-PAY-03]
                S-->>B: Notify borrower of return
                opt Late fee is due
                    B->>S: Declare late fee payment [FR-PAY-11]
                end
                O->>S: Inspect item and compare with the condition photos [FR-MTG-05, FR-PAY-05]

                alt Item damaged
                    O->>S: Record damage and proposed charge [FR-PAY-05]
                    S-->>B: Notify borrower and allow 48 hours to review [FR-PAY-08]
                    opt Borrower disputes damage report
                        B->>S: Submit dispute [FR-PAY-08]
                        Note over O,S: Independent administrator reviews evidence [FR-ADM-03]
                        S->>S: Record administrator decision (Upheld, Revised or Cancelled)
                        S-->>B: Notify borrower of decision
                        S-->>O: Notify owner of decision
                    end
                    S->>S: After the 48-hour period from the report, deduct the settled charge from the deposit [FR-PAY-07]
                    S-->>B: Refund remaining deposit [FR-PAY-15]
                else Item in good condition
                    O->>S: Confirm good condition and declare refund [FR-PAY-05, FR-PAY-06]
                    S->>S: Deposit status becomes Refund Declared
                    S-->>B: Notify borrower to confirm refund receipt
                    B->>S: Confirm simulated refund receipt [FR-PAY-06]
                    S->>S: Deposit status becomes Refunded
                    S-->>B: Notify borrower of deposit refund
                end

                B->>S: Review owner [FR-RAT-01]
                O->>S: Review borrower [FR-RAT-04]
            end
        end
    end
```

*v0.5.0 changes to the flow:* the borrower's payment **declaration** and the owner's **confirmation** are shown as separate steps (FR-PAY-01, resolves SRS-01 to SRS-03); the deposit passes through **Declared** before **Held** (FR-PAY-02, SRS-04); submitted disputes are resolved exclusively by an independent administrator (FR-PAY-08, FR-ADM-03, SRS-05); settlement waits the full 48 hours from the damage report (FR-PAY-07, SRS-06); the deposit refund is a two-step record (Refund Declared â†’ Refunded, FR-PAY-06).

### 4.3 Account flow

Requirement IDs are shown in brackets next to the decisions.

```mermaid
flowchart TD
    A[Visitor opens Register] --> B{"Email ends with @buaa.edu.cn? [FR-AUTH-02]"}
    B -- No --> X[Registration rejected]
    B -- Yes --> P{"Password 8 to 128 characters, not common, and matches confirmation? [SEC-02]"}
    P -- No --> X
    P -- Yes --> C{"Email or student ID already used? [FR-AUTH-03]"}
    C -- Yes --> X
    C -- No --> D[Account created, not yet active]
    D --> M[Verification email sent]
    M --> V{"Link confirmed within 24 hours? [SEC-01]"}
    V -- No --> R["Resend verification, limited to 3 per email or source IP per hour [FR-AUTH-07]"]
    R --> M
    V -- Yes --> Q["Link opens a confirmation form; user submits it"]
    Q --> E[Account active]
    E --> L[User logs in with email and password]
    L --> K{"Credentials correct, email verified, account not suspended, not locked out? [FR-AUTH-04, FR-ADM-04, SEC-07]"}
    K -- No --> Y["Login refused. 5 failed attempts within a rolling 15-minute window lock the account until the oldest counted failure is more than 15 minutes old [SEC-07]"]
    K -- Yes --> F[Dashboard]
    F --> G["Logout, or session ends after 30 minutes idle [FR-AUTH-05, SEC-06]"]
    L -.-> FP["Forgot password: same response whether or not the email is registered [SEC-11]"]
    FP --> RL["Reset link emailed, valid for 30 minutes [FR-AUTH-06]"]
    RL --> NP["New password set, same password rules [SEC-02]"]
    NP --> L
```

*v0.5.0 change:* the lockout wording now matches the rolling-window behaviour (SEC-07, resolves SRS-14).

---

## 5. Verification and traceability

### 5.1 Automated tests

**Historical runs.** The original v0.3 reviewer run on 2026-10-27 (Linux, Python 3.12) contained 76 passing automated tests. In the November 2026 checks, the team Git worktree passed **95 tests** and a separate working copy passed **96 tests**, each with no test failures, using `python -m unittest discover -s tests -p "test_*.py"`. These results are historical and are retained as records; they do not prove a run on the current commit.

**Current inventory (commit `18df083`, 2026-12-09).** The repository contains **118** test methods in five files:

| File | Test class | Test methods |
|---|---|---|
| `tests/test_app.py` | `RentalWorkflowTests` | 108 |
| `tests/test_email_utils.py` | `PasswordResetEmailTests` | 4 |
| `tests/test_hourly_overdue.py` | `HourlyOverdueTests` | 3 |
| `tests/test_database_backup.py` | `DatabaseBackupTests` | 2 |
| `tests/test_app_startup.py` | `DirectAppStartupTests` | 1 |
| **Total** | | **118** |

The automated suite covers registration and email verification, login lockout, sessions and cookies, CSRF, password rules, administrator actions, listing and rental validation, hourly and daily pricing, status transitions, late fees, payment, deposit and damage handling, disputes, ratings, notifications and email, return reminders, photo upload, database integrity, backups, and error pages.

**Re-run for the 2026-12-15 testing package.** In the documentation reviewer's environment (Linux, Python 3.13) Flask-WTF, WTForms, and qrcode were not installed and package installation was blocked. Only 6 tests ran and passed (backup and email-utility tests); 1 test failed and 2 modules (111 tests) could not be imported because `flask_wtf` was missing. The failure and import errors are environment defects, not product defects. **The full suite has not been re-run on the demonstrated build.** See `AUTOMATED_TEST_REPORT.md` for the full record, observations AUT-01 to AUT-05, and the procedure for recording a future full run.

**Build traceability (OBS-01).** The demonstrated build contains user-interface code that is not present in any commit of `bhsei/26F` (checked across all branches and pull-request refs on 2026-12-15). The repository commit `18df083` is used for code inspection only and **must not be treated as the tested build**. The demonstrated code must be pushed and its commit recorded before the results below can be tied to a specific revision.

**How the team should record a full run.** On the demonstrated commit, create a clean virtual environment; `pip install -r requirements.txt`; set `FLASK_SECRET_KEY` to a test value; run `python -m unittest discover -s tests -p "test_*.py" -v > docs/testing/evidence/automated-test-run-<date>.txt 2>&1`; add the date, commit, OS, Python version, number run, and result as a new row in Â§5.5. Keep the historical rows unchanged.

### 5.2 Statuses confirmed without an automated test

| Requirement | How it was checked |
|---|---|
| FR-REQ-06 live cost estimate | Read the script in `item_details.html` |
| FR-MSG-05 Message Owner button | Reviewer script: button present; message sent; owner notified |
| FR-MSG-06 Message Borrower link | Read `requests.html` and the route |
| FR-MSG-03, FR-NTF-02, FR-NTF-06 | Reviewer script: unread count rose to 1, then cleared when the owner opened the chat |
| FR-NTF-07 | Read the code |
| SEC-10 no string-built SQL | Searched the code; none found |
| SEC-15 output escaping | No `safe` filter found; one `render_template_string` in `/qr-payment/demo-preview` with context variables, still auto-escaped (v0.5.0) |
| NFR-PERF-01 | Reviewer ran `performance_test.py` |

### 5.3 Acceptance test cases (manual)

#### 5.3.1 SRS acceptance test cases (TC-01 to TC-32)

| Test | Requirement | Expected result |
|---|---|---|
| TC-01 Register with a Gmail address | FR-AUTH-02 | Registration refused |
| TC-02 Register with a valid address, try to log in before confirming | SEC-01 | Login refused until the link is confirmed |
| TC-03 List an item starting yesterday | FR-LST-03 | Listing refused |
| TC-04 Request your own item | FR-REQ-02 | Request refused |
| TC-05 Request 3 days of a Paid item at 10 per day | FR-REQ-05 | Total price is 30 |
| TC-06 Request overlapping dates after an approved booking | FR-REQ-04 | Refused; non-overlapping dates accepted |
| TC-07 Try to approve a rejected request | FR-REQ-08 | Action refused |
| TC-08 Return an item 2 days late at 10 per day | FR-PAY-04 | Late fee is 20 |
| TC-09 Mark Damaged without a description | FR-PAY-05 | Refused with a message |
| TC-10 Open another user's edit page by its address | SEC-08 | Access refused |
| TC-11 Submit a form without a security token | SEC-05 | Request refused |
| TC-12 Six wrong passwords in a row | SEC-07 | Account locked for 15 minutes (rolling-window semantics, OBS-02) |
| TC-13 Send a message containing a script tag | SEC-15 | Shown as text, not run |
| TC-14 Use Message Owner, send a message, log in as the owner | FR-MSG-05, FR-NTF-06 | Owner sees a badge with 1 unread message |
| TC-15 Open the conversation as the owner | FR-NTF-06 | Badge disappears |
| TC-16 Use a password reset link twice | SEC-11 | Second use is refused |
| TC-17 View the app on a 360 px wide screen | NFR-USE-03 | No sideways scrolling |
| TC-18 Try to refund the deposit when the condition is Damaged, then when it is Good Condition and the rental is Completed | FR-PAY-06 | Refused when Damaged; accepted when Good Condition |
| TC-19 Start the application without a secret key configured | SEC-04 | The application refuses to start |
| TC-20 Request 90 minutes, then 30 minutes, of an hourly item at 10 per hour | FR-REQ-05 | Totals are 20 and 10, respectively, because partial hours are rounded up |
| TC-21 Report a failed inspection after the meetup | FR-MTG-04, FR-REQ-08 | Request becomes Rejected, both students receive a notification, and no payment or deposit is recorded |
| TC-22 Owner tries to approve before the fee is Paid, and before the deposit is Held | FR-REQ-07, FR-PAY-02 | Approval refused both times |
| TC-23 Owner rejects after the borrower has paid | FR-PAY-14 | Request Rejected; rental fee refunded and deposit released |
| TC-24 Submit two overlapping requests at the same moment | FR-REQ-11, FR-REQ-04 | Only one request is saved |
| TC-25 Record damage, then check the deposit before 48 hours have passed | FR-PAY-07, FR-PAY-08 | Charge not applied until the 48-hour review period ends (a resolved dispute does not shorten it) |
| TC-26 Dispute a damage report | FR-PAY-08 | Dispute recorded; only an independent administrator may resolve it; outcome recorded |
| TC-27 Open a verification link after 24 hours | SEC-01 | Link refused; a new email can be requested |
| TC-28 Try Mark as Returned before handover is confirmed | FR-MTG-07, FR-PAY-03 | Option not offered; action refused |
| TC-29 Owner edits a listing that has a Pending request | FR-LST-09 | Edit refused |
| TC-30 Open the main pages in Chrome, Edge, Firefox, and Safari | FR-EXT-01 | Pages work in each browser |
| TC-31 Real email delivery using the demo SMTP configuration | FR-EXT-03, FR-AUTH-06, FR-AUTH-07 | Register with a test Beihang inbox; receive the verification email and a resend, confirm the account, receive and use a reset link, then opt in and receive a notification email |
| TC-32 As the borrower, open an expired QR link and attempt to confirm payment | FR-EXT-07 | The link is rejected after 10 minutes and payment is not recorded |

*TC-18 to TC-32 were introduced in v0.4. Some functions are covered by automated tests, but completion of the individual manual acceptance tests has not been established for every case. Record manual outcomes separately rather than treating the successful automated suite as proof of every manual case.*

#### 5.3.2 Additional acceptance test cases (AT-01 to AT-11)

These cases are **additional tests**, not part of SRS section 5.3 in v0.4.1. Each is justified by a requirement that has no specific acceptance test, or by a confirmed result the team asked to record. They are introduced here as **proposed additions to the SRS test set** (v0.5.0). They were specified and executed by the 2026-12-15 testing package.

| Test | Requirement | Expected result |
|---|---|---|
| AT-01 Simulated QR payment end-to-end: payment breakdown, borrower declaration, owner confirmation of receipt | FR-EXT-07, FR-MTG-03, FR-PAY-01, FR-PAY-13 | Fee and deposit shown separately; demo amount equals the rental fee only; borrower's declaration sets payment to **Declared**; owner's confirmation sets it to **Paid**; no money moves |
| AT-02 Deposit transfer report and Held status | FR-PAY-02, FR-PAY-13 | Deposit **Declared** after the borrower's report, then **Held** after the owner's confirmation |
| AT-03 Administrator resolves an unresolved damage dispute | FR-ADM-03 | Dispute shown to the administrator with evidence; chosen resolution recorded; both parties notified |
| AT-04 Damage charge above the held deposit is refused | FR-PAY-05, SEC-09 | Refused with a message; no charge recorded |
| AT-05 Owner attempts to resolve a disputed damage charge | FR-PAY-08 | Owner is forbidden from upholding, revising or cancelling the submitted dispute |
| AT-06 Live cost estimate for an hourly request | FR-REQ-06, FR-REQ-05, FR-LST-08 | Estimate shown, partial hours rounded up, deposit excluded |
| AT-07 Rental countdown after handover | FR-REQ-10 | Remaining time shown |
| AT-08 Keyword search with and without matches | FR-BRW-02 | Matching listings returned; a clear message when nothing matches |
| AT-09 Only the sender can delete a message | FR-MSG-04, FR-MSG-01 | Each user sees Delete only on messages they sent |
| AT-10 Unpaid request expires when the rental window begins | FR-REQ-08, FR-NTF-01 | Status Cancelled; notification shown |
| AT-11 Administrator review opens for a rental seven or more days overdue (notification) | FR-REQ-08, FR-NTF-01 | A notification states that an administrator review has opened and that both students have 48 hours to respond |

*AT-11 evidence update:* The original AT-11 evidence covers opening the review and notification only. The separate demonstration on 2026-12-23 confirmed an administrator extending an overdue rental and recording the decision in the activity history. Lost and recorded-return decisions are covered by automated tests.

*AT-03 evidence update:* The separate browser demonstration on 2026-12-23 confirmed that an independent administrator opened the damage dispute, upheld the charge and recorded the decision. Both-party notification delivery was not separately demonstrated. The older testing-package evidence remains historical.

### 5.4 Requirement-to-test table

This table links every requirement to the evidence recorded for it. The historical 76-test run and the later 95/96-test runs are summarized in section 5.1. The column **Verification** uses the testing-package codes defined in Â§5.5. The full mapping, including evidence file names, is in `REQUIREMENT_TRACEABILITY_MATRIX.md`.

| Requirement | Ver | Status | Recorded evidence (summary) |
|---|---|---|---|
| FR-EXT-01 | D | To verify | TC-30 (team-reported); desktop Safari evidenced; browser versions not recorded |
| FR-EXT-03 | T | Done | TC-31; TC-02 verification-email evidence; SMTP mocked (AUT-05) |
| FR-EXT-04 | T | Done | `test_database_open_failure_shows_styled_error_for_signed_in_user`, `test_failed_listing_insert_rolls_back_database_changes` |
| FR-EXT-05 | T | Done | `test_missing_listing_photo_leaves_browse_and_item_detail_usable`; `test_administrator_can_resolve_open_damage_dispute`; Missing listing and inspection photo handling verified across borrower, owner and administrator pages. Evidence: `2026-12-31-photo-verification.txt`; commit `e718a23`. |
| FR-EXT-06 | I | Done | Windows scheduled backup and reminder tasks: execution result 0, missed runs 0; `2026-12-28-scheduler-verification.txt`. Live return and overdue reminder delivery verified on 2026-12-31; Startup test confirms routes register without importing backup or reminder scripts. Scheduler independence verified on 2026-12-31; `2026-12-31-scheduler-verification.txt`. |
| FR-EXT-07 | T | Done | TC-32, AT-01; `test_borrower_request_approval_and_demo_payment`; QR page evidence |
| FR-AUTH-01 | T | Done | Automated tests (registration and email verification) |
| FR-AUTH-02 | T | Done | TC-01; automated tests |
| FR-AUTH-03 | T | Done | **No test case** â€” see Â§5.5 uncovered list |
| FR-AUTH-04 | T | Done | `test_login_throttles_repeated_failures_and_clears_after_success` |
| FR-AUTH-05 | T | Done | `test_logout_requires_csrf_and_does_not_mutate_on_get` |
| FR-AUTH-06 | T | Done | TC-16, TC-31; `test_expired_password_reset_link_is_rejected`, `test_password_reset_link_can_only_be_used_once` |
| FR-AUTH-07 | T | Done | `test_verification_resends_are_limited_per_email_and_ip`, `test_verification_resends_limited_across_different_ips`, `test_resend_verification_response_does_not_disclose_account_status`; Live resend delivery and account activation verified on 2026-12-31; commit b2ef097. |
| FR-LST-01 | T | Done | `test_listing_pricing_unit_persists_and_displays`; no listing-creation acceptance test |
| FR-LST-02 | T | Done | `test_hourly_listing_rejects_invalid_or_reversed_time_window` |
| FR-LST-03 | T | Done | TC-03; `test_new_listing_rejects_past_availability_start_date`, `test_edit_listing_rejects_past_availability_start_date` |
| FR-LST-04 | T | Done | `test_listing_can_be_edited_after_rental_completes`, `test_only_listing_owner_can_open_edit_save_or_delete` |
| FR-LST-05 | T | Done | `test_non_owner_cannot_approve_and_pending_history_blocks_listing_delete`, `test_listing_with_approved_or_completed_rental_cannot_be_deleted` |
| FR-LST-06 | T | Done | `test_dashboard_does_not_count_pending_or_booked_items_as_available`; Expired status visible in Browse evidence |
| FR-LST-07 | T | Done | `test_listing_photo_upload_displays_replaces_and_removes_safely`, `test_listing_photo_upload_rejects_files_over_five_megabytes`, `test_listing_photo_upload_rejects_fake_image_content` |
| FR-LST-08 | T | Done | AT-06; `test_hourly_listing_accepts_multiple_non_overlapping_bookings`, `test_hourly_request_must_fit_owner_time_window` |
| FR-LST-09 | T | Done | TC-29; `test_listing_cannot_be_edited_during_active_rental` |
| FR-BRW-01 | T | Done | **No test case** â€” see Â§5.5 uncovered list |
| FR-BRW-02 | T | Done | AT-08; `test_browse_paginates_and_keeps_search_filters`; search/no-match evidence |
| FR-BRW-03 | T | Done | `test_browse_paginates_and_keeps_search_filters` (filters kept between pages); filter results not tested |
| FR-BRW-04 | T | Done | TC-17; equipment-details evidence |
| FR-BRW-05 | T | Done | Expired status in Browse evidence |
| FR-BRW-06 | T | Done | `test_browse_paginates_and_keeps_search_filters` |
| FR-REQ-01 | T | Done | AT-06; `test_hourly_request_rejects_cross_day_and_past_start` |
| FR-REQ-02 | T | Done | TC-04 |
| FR-REQ-04 | T | Done | TC-06, TC-24; `test_daily_listing_accepts_multiple_non_overlapping_bookings`, `test_borrower_can_request_non_overlapping_time_while_listing_is_booked` |
| FR-REQ-05 | T | Done | TC-05, TC-20, AT-06; `test_hourly_request_rounds_up_and_requires_one_hour_minimum` |
| FR-REQ-06 | D | Done | AT-06; `item_details.html` inspection |
| FR-REQ-07 | T | Done | TC-22; `test_borrower_request_approval_and_demo_payment`, `test_owner_can_reject_pending_request`, `test_rental_status_routes_reject_disallowed_transitions` |
| FR-REQ-08 | T | Done | TC-07, TC-21, AT-10, AT-11; `test_rental_status_routes_reject_disallowed_transitions` and others |
| FR-REQ-09 | T | Done | `test_daily_listing_accepts_multiple_non_overlapping_bookings`, `test_hourly_listing_accepts_multiple_non_overlapping_bookings` |
| FR-REQ-10 | T | **Done** | AT-07; `test_active_rental_displays_due_date_countdown` |
| FR-REQ-11 | T | Done | TC-24; `test_only_one_simultaneous_overlapping_request_is_saved` |
| FR-REQ-12 | T | Done | `test_unreturned_rental_is_marked_overdue_and_can_be_completed`, `test_hourly_rental_overdue_same_day`, `test_hourly_rental_not_overdue_before_end_time`, `test_rental_awaiting_handover_not_overdue` |
| FR-PAY-01 | T | Done | AT-01; `test_borrower_request_approval_and_demo_payment`; Paid/Unpaid evidence; Declared by inspection |
| FR-PAY-02 | T | Done | TC-22, AT-02; `test_deposit_requires_paid_pending_request_and_can_only_be_held_once` |
| FR-PAY-03 | T | Done | TC-28; `test_borrower_request_approval_and_demo_payment`, `test_unreturned_rental_is_marked_overdue_and_can_be_completed` |
| FR-PAY-04 | T | Done | TC-08; `test_daily_late_fee_is_daily_rate_times_days_overdue`, `test_hourly_late_fee_uses_hourly_rate_once_per_late_day` |
| FR-PAY-05 | T | Done | TC-09, AT-04; `test_owner_can_record_zero_damage_charge`, `test_owner_cannot_record_negative_damage_charge`, `test_owner_can_record_good_condition_on_return` |
| FR-PAY-06 | T | Done | TC-18; `test_deposit_refund_requires_completed_held_good_condition` |
| FR-PAY-07 | T | **Done** | TC-25; `test_damage_charge_cannot_be_settled_before_48_hour_review_window` |
| FR-PAY-08 | T | Done | TC-26, updated AT-05; `test_owner_cannot_resolve_damage_disputes`, `test_borrower_cannot_dispute_after_review_window_or_dispute_another_rental`, `test_expired_dispute_cancels_charge_and_allows_deposit_refund`, `test_cancelled_damage_dispute_allows_refund_not_settlement`; Both owner and borrower are forbidden from upholding, revising or cancelling disputes. |
| FR-PAY-11 | T | Done | `test_only_borrower_can_pay_completed_late_fee`; Borrower declaration, owner confirmation and duplicate-action rejection verified. |
| FR-PAY-12 | T | Done | `test_paid_rental_cannot_be_completed_before_payment` |
| FR-PAY-13 | T | Done | AT-01, AT-02; `test_borrower_request_approval_and_demo_payment`; QR page and deposit evidence; DEF-01 open |
| FR-PAY-14 | T | Done | TC-23; `test_paid_pending_rejection_refunds_payment_and_held_deposit`, `test_non_owner_cannot_reject_paid_pending_request` |
| FR-PAY-15 | T | Done | `test_owner_can_record_and_settle_damage_within_deposit` |
| FR-RAT-01 | T | Done | `test_borrower_and_owner_can_review_each_other_once_after_completion` |
| FR-RAT-02 | T | Done | **No test case** â€” see Â§5.5 uncovered list |
| FR-RAT-03 | T | Done | `test_dashboard_shows_average_rating_received_by_user`; average "â€”" evidence |
| FR-RAT-04 | T | Done | `test_borrower_and_owner_can_review_each_other_once_after_completion`; Rate Borrower button visible |
| FR-MSG-01 | T | Done | AT-09; `test_registration_and_chat_reject_missing_fields_with_styled_errors` |
| FR-MSG-02 | T | Done | **No test case** â€” see Â§5.5 uncovered list |
| FR-MSG-03 | T | Done | **No test case** â€” see Â§5.5 uncovered list |
| FR-MSG-04 | T | Done | AT-09; `test_only_message_sender_can_delete_message` |
| FR-MSG-05 | T | Done | TC-14 |
| FR-MSG-06 | T | Done | Message Borrower button visible; route inspection |
| FR-NTF-01 | T | Done | TC-26, AT-10, AT-11; `test_borrower_request_approval_and_demo_payment`, `test_owner_can_reject_pending_request`, `test_owner_can_record_and_settle_damage_within_deposit`; notification evidence |
| FR-NTF-02 | T | Done | **No test case** â€” see Â§5.5 uncovered list |
| FR-NTF-03 | T | Done | `test_user_can_mark_only_their_own_notifications_as_read` |
| FR-NTF-04 | T | Done | `test_return_reminder_is_created_once_for_rental_due_tomorrow`, `test_scheduled_return_reminder_uses_campus_date`, `test_hourly_return_reminder_waits_until_24_hours_before_end`; 3 tests and 5 subtests passed; `2026-12-28-return-reminder-verification.txt`. Live return and overdue reminder delivery verified on 2026-12-31; Daily rentals use a day-before reminder; hourly rentals use a 24-hour window.; `test_scheduled_overdue_reminder_is_created_once`; `2026-12-31-reminder-verification.txt`. |
| FR-NTF-05 | D | Done | TC-31 (opt-in step); `test_notification_email_is_opt_in_and_sent_to_recipient`; Real Beihang email delivery verified on 2026-12-31. |
| FR-NTF-06 | T | Done | TC-14, TC-15; badge evidence |
| FR-NTF-07 | T | Done | Notifications badge evidence (count accuracy not checked) |
| FR-ADM-01 | T | Done | `test_configured_admin_email_promotes_existing_account`, `test_allowlisted_registration_receives_admin_role`, `test_removing_allowlist_entry_does_not_revoke_stored_admin_role` |
| FR-ADM-02 | T | Done | `test_admin_can_remove_listing_without_deleting_rental_history`, `test_administrator_cannot_suspend_another_admin_or_themselves` |
| FR-ADM-03 | T | Done | AT-03 and separate overdue-decision browser demonstration; `test_clickable_administrator_case_review_pages`, `test_administrator_can_resolve_open_damage_dispute`, `test_unreturned_review_evidence_and_loss_refund`, `test_unreturned_review_can_extend_or_close_a_recorded_return` |
| FR-ADM-04 | T | Done | `test_admin_suspension_ends_existing_sessions_and_blocks_login` |
| FR-MTG-01 | T | Done | `test_borrower_request_approval_and_demo_payment`, `test_owner_can_reject_pending_request`; schedule-meetup evidence |
| FR-MTG-02 | T | Done | Meetup Status: Confirmed evidence; `test_borrower_request_approval_and_demo_payment` |
| FR-MTG-03 | T | Done | AT-01 (precondition); `test_borrower_request_approval_and_demo_payment` |
| FR-MTG-04 | T | Done | TC-21; `test_rejecting_inspection_notifies_both_students_once` |
| FR-MTG-05 | T | **Done** | AT-01/AT-02; `test_borrower_request_approval_and_demo_payment` (pickup photo order), `test_only_owner_can_upload_private_return_photo_before_condition_report`; Pickup and return photos sections visible |
| FR-MTG-06 | T | Done | `test_handover_roles_and_replay_are_enforced`; handover-ready notification evidence |
| FR-MTG-07 | T | Done | TC-28; `test_borrower_request_approval_and_demo_payment` |
| SEC-01 | T | Done | TC-02, TC-27; `test_registration_requires_verification_before_login` |
| SEC-02 | T | Done | `test_passwords_reject_common_values_and_accept_eight_characters`, `test_short_password_and_missing_csrf_token_are_rejected` |
| SEC-03 | I | Done | `generate_password_hash` (Werkzeug) used at registration and reset |
| SEC-04 | I | Done | `app.py` reads `FLASK_SECRET_KEY` and raises when missing |
| SEC-05 | T | Done | TC-11; `test_short_password_and_missing_csrf_token_are_rejected`, `test_logout_requires_csrf_and_does_not_mutate_on_get` |
| SEC-06 | T | Done | `test_login_session_timeout_and_cookie_security_attributes` |
| SEC-07 | T | Done | TC-12; `test_login_throttles_repeated_failures_and_clears_after_success`; rolling-window semantics (OBS-02, SRS-14) |
| SEC-08 | T | Done | TC-10; `test_only_listing_owner_can_open_edit_save_or_delete`, `test_non_owner_cannot_reject_paid_pending_request`, `test_handover_roles_and_replay_are_enforced`, `test_only_borrower_can_pay_completed_late_fee`; Dispute tests verify that neither owner nor borrower can resolve a submitted dispute; `test_additional_rental_actions_enforce_user_roles`, `test_financial_actions_enforce_user_roles`, `test_unrelated_user_cannot_manage_pending_rental`; `2026-12-31-security-verification.txt`. |
| SEC-09 | T | Done | AT-04; `test_browse_rejects_page_numbers_outside_sqlite_range`, `test_invalid_listing_amount_returns_styled_validation_error`, `test_listing_forms_reject_unknown_sharing_type`; `test_server_rejects_invalid_input`, `test_final_validation_boundaries`, `test_listing_text_length_limits`; `2026-12-31-security-verification.txt`. |
| SEC-10 | I | Done | No `execute(f"...")` calls found; queries use `?` parameters |
| SEC-11 | T | Done | TC-16; `test_password_reset_link_can_only_be_used_once`, `test_forgot_password_handles_unknown_and_registered_emails` |
| SEC-12 | I | Done | `app.py` binds to `127.0.0.1`; `test_production_redirects_http_to_https_and_adds_hsts`; ngrok HTTPS demo in screenshots |
| SEC-13 | T | Done | `test_other_users_public_pages_show_names_not_emails_or_student_ids`; cards show owner names only |
| SEC-14 | T | Done | `test_exception_and_access_logs_do_not_expose_tokens`, `test_password_reset_email_failure_is_logged_without_account_disclosure` |
| SEC-15 | I | Done | TC-13; no `|safe`; `render_template_string` in `/qr-payment/demo-preview` with context variables, still auto-escaped (SRS-10 corrected) |
| SEC-16 | T | Done | `test_security_relevant_actions_are_logged_without_credentials` |
| NFR-PERF-01 | T | Done | `http_performance_test.py`; 1,000 listings, 50 concurrent users, 250 successful requests, zero failures, P95 1.332 seconds; team-approved target and demonstration environment. Evidence: `2027-01-01-performance-verification.txt`. |
| NFR-USE-01 | T | Done | `test_date_pickers_block_past_dates_and_follow_availability` |
| NFR-USE-02 | T | Done | `test_unknown_url_uses_styled_not_found_page`, `test_past_rental_date_is_rejected_with_styled_error`; styled error evidence |
| NFR-USE-03 | D | **Done** | TC-17 (three pages at 360 px); iPhone screenshots; other pages OBS-04 |
| NFR-REL-01 | T | Done | `test_sqlite_foreign_keys_are_enabled_on_application_connections`, `test_sqlite_foreign_keys_prevent_deleting_referenced_records`, `test_database_initialization_rejects_existing_orphan_records` |
| NFR-REL-02 | I | Done | Daily Windows scheduler verified; database and referenced-photo restoration tests passed; `2026-12-31-backup-verification.txt`. Missing photos preserve a database-only backup and report the evidence backup failure. |
| NFR-MNT-01 | I | Done | `requirements.txt` lists Flask 3.1.3, Flask-WTF 1.2.2, qrcode[pil] 8.2 |
| NFR-MNT-02 | I | Done | 118 test methods in 5 test files; `campusshare_routes.py` â‰ˆ5,874 lines (G-28 open) |
| NFR-POR-01 | D | Done | **No test case** â€” see Â§5.5 uncovered list; macOS screenshots only |
| FR-DAT-01 | T | Done | `test_account_deletion_requires_password_and_confirm_word`, `test_account_deletion_blocks_open_rentals_and_preserves_completed_history` |
| FR-DAT-02 | T | Done | `test_retention_cleanup_previews_without_changing_rows`, `test_retention_expires_rentals_and_preserves_active_ratings`, `test_retention_preserves_unsettled_financial_records`, `test_backup_retention_integration`; Approved policy and Windows scheduled retention verified. Evidence: `2027-01-01-retention-verification.txt`. |

### 5.5 Verification and test results (initial verification: 2026-12-15; follow-ups: 2026-12-28 and 2026-12-30)

A testing package dated 2026-12-15 verifies this SRS against the application. Full detail is in `docs/testing/` (README, TEST_PLAN, TEST_CASES, TEST_EXECUTION_REPORT, REQUIREMENT_TRACEABILITY_MATRIX, AUTOMATED_TEST_REPORT, TESTING_STRATEGY_AND_COMPLETION_CHECKLIST, evidence/).

#### 5.5.1 Verification status legend

| Code | Meaning |
|---|---|
| **VE** | Verified with evidence â€” at least one PASS test case has screenshot evidence in `docs/testing/evidence/` |
| **VE-p** | Verified with partial evidence â€” evidence covers part of the requirement only |
| **VT** | Team-reported pass â€” a manual test passed according to the team, with no stored evidence |
| **AH** | Automated coverage only â€” named automated tests exist but their pass result is historical and was not re-run |
| **IN** | Inspection only â€” checked only by reading code or documents |
| **NV** | Not verified â€” no test case, named automated test, evidence, or inspection was found |

#### 5.5.2 Scope of results

| Source | Count |
|---|---|
| Manual/additional test cases (TC-01â€“TC-32, AT-01â€“AT-11) | 43 |
| Passed with screenshot evidence | 17 |
| Passed, team-reported (4 with partial evidence) | 26 |
| Failed / blocked / not run | 0 / 0 / 0 |
| Defects | 1 (Low): DEF-01 |
| Observations | 8 (OBS-01 to OBS-08) |

**Automated suite** (commit `18df083`, not re-run for this package): 118 test methods in 5 files. Historical pass results: 76 (Oct 2026), 95, 96 (Nov 2026). The review environment could not install dependencies, so only 6 tests ran (all passed) and 112 could not run. Full re-run required on the demonstrated build.


**Full regression verification update (2026-12-28):** The command `python -m pytest -q --tb=short` completed successfully on the current `main` branch. Result: **123 passed, 55 subtests passed, 0 failures**, in 87.71 seconds. This is the full automated test-suite result and is separate from the historical 2026-12-15 testing-package counts and the 2026-12-23 administrator-only test run.

**Current administrator verification update (2026-12-23):** `python -m pytest tests/test_app.py -q --tb=short` returned **111 passed, 55 subtests passed** in the team integration branch. This result covers test_app.py, not the entire multi-file suite. The verification counts above describe the historical 2026-12-15 package and have not been recalculated.

**Final regression verification (2026-12-30):** The clean automated test suite returned **123 passed, 55 subtests passed and 0 failures** in 72.74 seconds. The two improved security and startup tests were retested after formatting cleanup: 2 passed and 3 subtests passed. Duplicate backup tests were excluded. Evidence is recorded in `docs/testing/evidence/2026-12-30-final-regression.txt`. Test improvements are recorded in commit `870613c`. Historical requirement coverage counts below are retained and have not been recalculated.

**Follow-up photo verification (2026-12-31):** FR-EXT-05 passed automated verification. Targeted testing recorded 11 passed and 9 subtests passed. Full regression recorded 129 passed, 103 subtests passed and 0 failures in 126.09 seconds. Evidence: `docs/testing/evidence/2026-12-31-photo-verification.txt`. Implementation commit: `e718a23`. Listing-photo backup remains a separate limitation under NFR-REL-02.


#### 5.5.3 Requirement coverage (107 active IDs)

| Verification status | Count |
|---|---|
| VE: verified with evidence | 20 |
| VE-p: partial evidence | 15 |
| VT: team-reported pass | 22 |
| AH: automated coverage only | 37 |
| IN: inspection only | 5 |
| NV: not verified | 8 |
| **Total** | **107** |

Where two codes are shown (for example "VT / VE-p"), the first code is counted.

#### 5.5.4 Requirements without test coverage

These requirements have **no manual test case, no additional test case, and no named automated test**:

| Requirement | Gap | Recommended action |
|---|---|---|
| FR-AUTH-03 | Duplicate email / student ID rejection | Add a manual case and name or add an automated test |
| FR-BRW-01 | Newest-first ordering | Add a case comparing listing creation order |
| FR-RAT-02 | Viewing received reviews | Add a case on **My Reviews** |
| FR-MSG-02 | Conversation list and unread count | Add a case on **Messages** |
| FR-MSG-03 | Messages marked read when opened | Extend TC-15 to check the conversation list |
| FR-NTF-02 | Notification for a new message | Extend TC-14 to check the notification list |
| NFR-PERF-01 | Performance target | Re-run `performance_test.py` and record the host |
| NFR-POR-01 | Windows / Linux / macOS operation | Record a startup run on each operating system |

#### 5.5.5 Known defects and observations

| ID | Description | Effect | Status |
|---|---|---|---|
| DEF-01 | QR payment page says the deposit is confirmed "after rental approval", but FR-REQ-07 and FR-PAY-02 hold the deposit before approval | Confusing UI text | Open; retest AT-01 after fix |
| OBS-01 | Demonstrated build contains code not on GitHub; commit not recorded | Results cannot be tied to a revision | Open; push and record commit |
| OBS-02 | Login lockout is a rolling 15-minute window from the first counted failure, not fixed 15 minutes from the 6th attempt | Wording in v0.4.1 ambiguous | Resolved in v0.5.0 SEC-07 (SRS-14) |
| OBS-03 | (See execution report) | | |
| OBS-04 | Some iPhone screenshots appear horizontally offset on pages outside TC-17 scope | Unverified pages | Open |
| OBS-05 | Browse search field renders much taller than one text line at narrow widths | Cosmetic | Open |
| OBS-06 | Some on-screen timestamps appear in UTC, not CST | Minor confusion | Documented |
| OBS-07 | (See execution report) | | |
| OBS-08 | README quick-start is out of date | Setup friction | Open |

#### 5.5.6 Build-traceability gap (OBS-01)

The demonstrated build contains user-interface code not present in any commit of `bhsei/26F` (full history, all branches and pull-request refs, checked 2026-12-15). The repository commit `18df083` is used for code inspection only and **is not the tested build**. The demonstrated code must be pushed and its commit recorded before the results above can be tied to a specific revision.

#### 5.5.7 Exit criteria

**Not yet met.** See `TEST_EXECUTION_REPORT.md` Â§6 and the action list in `TESTING_STRATEGY_AND_COMPLETION_CHECKLIST.md`. The main outstanding items are:

1. Push the demonstrated code and record its commit (closes OBS-01).
2. Re-run the automated suite on that commit and store the output in `evidence/`.
3. Administrator decision screenshots have been captured in the local demonstration; archive them with the testing evidence. Remaining screenshots include suspended-user login refusal, borrower payment declaration, and owner deposit confirmation.
4. Capture evidence for the team-reported Must cases.
5. Add and run cases for the 8 uncovered requirements.
6. Fix DEF-01, retest AT-01, then run a regression pass.
7. Team decision on SRS-01 to SRS-14; this v0.5.0 revision records the team's decisions where taken.
8. Reissue the completion report.

---

## 6. Open issues for team decision

### 6.1 Decisions settled

The decisions below are settled by the implementation, by the team's review of v0.3, or by the 2026-12-15 testing package. Please confirm each one.

| Decision | Where it applies |
|---|---|
| Hourly borrowing is in scope and built | FR-LST-08, FR-REQ-05 |
| Real online payment is out of scope for the current release. Payments are simulated | Section 1.2, section 2.5, section 6.3 |
| The current release confirms only the university email. The student ID is recorded but not verified | SEC-01, section 2.3 |
| Administrator moderation is part of the current release | FR-ADM-01 to FR-ADM-04 |
| The owner approves only after inspection, payment, condition photos, and deposit. Before that, the owner can reject or schedule the inspection | Section 4.1, section 4.2, FR-REQ-07, FR-MTG-01 to FR-MTG-07 |
| The borrower pays in this order: rental fee, then condition photos, then deposit | FR-PAY-13, FR-MTG-05 |
| Database-only backups exclude photographs; evidence ZIP backups include referenced listing and condition photographs | NFR-REL-02, G-26 |
| **Payment is a two-step record: borrower declares (Declared), owner confirms (Paid)** | FR-PAY-01, FR-EXT-07, Â§4.1, Â§4.2 (v0.5.0, SRS-01 to SRS-03) |
| **Deposit passes through Declared before Held; refund passes through Refund Declared before Refunded** | FR-PAY-02, FR-PAY-06, Â§3.5, Â§4.1 (v0.5.0, SRS-04) |
| **Only an independent administrator may uphold, revise or cancel a submitted damage dispute** | FR-PAY-08, FR-ADM-03, section 4.2; updated 2026-12-23 |
| **Settlement waits the full 48 hours from the damage report even after a dispute is resolved** | FR-PAY-07, Â§4.1 (v0.5.0, SRS-06) |
| **A listing whose availability end date has passed shows status Expired** | FR-LST-06, Â§3.5 (v0.5.0, SRS-08) |
| **The login lockout is a rolling 15-minute window from the first counted failure; a refused attempt is not counted** | SEC-07, Â§4.3 (v0.5.0, SRS-14) |
| **Templates use auto-escaping; `render_template_string` is used in `/qr-payment/demo-preview` with context variables and remains auto-escaped** | SEC-15 (v0.5.0, SRS-10) |
| **A successful password reset invalidates the link** | SEC-11 |

### 6.2 Questions still open, also open to reviewers

| # | Question | Why it matters |
|---|---|---|
| 1 | Should browsing stay public? | Visitors can open the browse page without logging in |
| 5 | Should a listing with one booking still show Booked for its free dates? | Now that several bookings are allowed, the label may mislead (FR-LST-06); Expired status is now specified (SRS-08) |
| 6 | Who sets up HTTPS, SMTP, and the schedulers for the demonstration? | SEC-12, FR-EXT-03, FR-NTF-04, and NFR-REL-02 depend on it |
| 7 | Resolved: a successful password reset invalidates the link. | SEC-11 |
| 8 | Which `Partial` and `To verify` items will be finished before Week 16? | Fixes the scope for the demonstration |
| 9 | **Resolved; updated 2026-12-23:** submitted damage disputes are resolved exclusively by an independent administrator. The earlier owner revise/cancel policy is superseded. | FR-PAY-08, FR-ADM-03 |
| 10 | Resolved in the local implementation: borrower confirmation is required for payment and approval. The owner may also record an inspection confirmation. | FR-MTG-03 |
| 11 | Are the proposed data retention periods in section 3.6 acceptable? | Fixes FR-DAT-01 and FR-DAT-02; team approval confirmed on 2027-01-01 |
| 12 | Should CampusShare continue charging hourly rentals by rounding up to the next full hour, or should the team introduce per-minute pricing? | FR-REQ-05 and TC-20; the current system uses whole-hour billing |
| 13 | Confirmed: the demonstration requires Chrome, Edge, Firefox, and desktop Safari. | FR-EXT-01 and TC-30 |
| 14 | Is the performance target (2 seconds for 95% of requests, 1,000 listings, 50 users) the right target? | NFR-PERF-01 was marked *proposed* in v0.3; team approval confirmed on 2027-01-01 |

Question 4 is not used (section 3.7). Questions 2 and 3 were settled and moved to section 6.1.

### 6.3 Future work

| Item | Reason |
|---|---|
| Real online payment through an external provider (was FR-PAY-10) | No payment gateway is available to the team (section 2.5) |

---

## Appendix A: Gaps found in the first prototype

The first review (v0.1, 2026-10-17 and 2026-10-18) found these gaps in `main`. The fourth column shows their state on branch `joe-work`.

| ID | Observation in the first prototype | State on `joe-work` | Requirement |
|---|---|---|---|
| G-01 | A made-up `@buaa.edu.cn` email and student ID were accepted | Partly resolved: email must be confirmed; student ID still unchecked | SEC-01 |
| G-02 | Past dates could be chosen as availability dates | Resolved | FR-LST-03 |
| G-03 | Validation messages appeared only after submission | Resolved: errors beside fields, values kept | NFR-USE-01 |
| G-04 | No option to upload an image | Resolved | FR-LST-07 |
| G-05 | Unexpected logouts while moving between pages | Open to verify: sessions now expire after 30 minutes idle by design; cause of the earlier logouts not confirmed | SEC-06 |
| G-06 | Any password was accepted | Resolved | SEC-02 |
| G-07 | No time of day, so hourly borrowing was impossible | Resolved | FR-LST-08 |
| G-08 | Damage button failed; no countdown or overdue state | Resolved | FR-PAY-05, FR-REQ-10, FR-PAY-09 |
| G-09 | No notification when a request arrived or changed | Resolved | FR-NTF-01 |
| G-10 | No live cost calculator and no reminders | Cost estimate resolved; reminders verified on Windows (2026-12-31) | FR-REQ-06, FR-NTF-04 |
| G-11 | No in-app payment; Paid was only a label | Partly resolved: simulated QR payment; no real money | FR-PAY-01, FR-PAY-10 |
| G-12 | Secret key written in the source | Resolved: startup requires `FLASK_SECRET_KEY` | SEC-04 |
| G-13 | No CSRF protection | Resolved | SEC-05 |
| G-14 | Student directory showed every user's name and email | Resolved | SEC-13 |
| G-15 | Reset link printed to the console and reusable | Resolved: sent by email, omitted from logs, and invalidated after use | FR-AUTH-06, SEC-11, SEC-14 |
| G-16 | Request status changes were not checked | Resolved | FR-REQ-08 |
| G-17 | Deleting a listing deleted its rental history | Resolved | FR-LST-05 |
| G-18 | Server listened on all network addresses | To verify | SEC-12 |
| G-19 | Foreign keys were not enforced | To verify | NFR-REL-01 |
| G-20 | No `requirements.txt` | Resolved | NFR-MNT-01 |
| G-21 | Rating reported as not implemented at retest | Resolved: both parties can review | FR-RAT-01, FR-RAT-04 |
| G-22 | Retest on `main` (2026-10-22): editing listings, price, late fee, reviews, and message notifications did not work | Resolved on `joe-work` | FR-LST-04, FR-REQ-05, FR-PAY-04, FR-RAT-02, FR-NTF-02 |

### Gaps found in the 2026-10-27 review of the latest prototype

| ID | Observation | Requirement | State |
|---|---|---|---|
| G-23 | Password-reset links are not invalidated after use | SEC-11, FR-AUTH-06 | Resolved on main. Real-inbox delivery remains pending under FR-EXT-03. |
| G-24 | Email delivery through a real SMTP account has not been verified | FR-EXT-03, FR-NTF-05 | Real SMTP delivery verified for registration, verification resend and opted-in notifications on 2026-12-31 |
| G-25 | Return reminders and database backups need a scheduler; scripts exist for Windows only | FR-NTF-04, NFR-REL-02, FR-EXT-06 | Windows scheduler execution verified on 2026-12-28; macOS and Linux still need manual scheduling |
| G-26 | Uploaded photos are stored on local disk and are not backed up | FR-LST-07, NFR-REL-02, FR-EXT-05 | Resolved on 2026-12-31: referenced listing and condition photo backup and restoration verified using controlled test images. |
| G-27 | The unread message badge appears only on the dashboard page | FR-NTF-06 | Resolved |
| G-28 | All route handlers are in one file of about 3,700 lines | NFR-MNT-02 | Not resolved; testing package measures â‰ˆ5,874 lines at `18df083` |
| G-29 | The 360 px screen width has not been tested | NFR-USE-03 | Resolved in testing package (TC-17); status promoted in v0.5.0 |
| G-30 | A listing shows Booked after one approved request, even when other dates are free | FR-LST-06 | Not resolved |
| G-31 | Rental workflow items in development (detail below) | FR-MTG-01 to FR-MTG-07, FR-PAY-13 to FR-PAY-15, FR-REQ-07 | In development; requirements added in v0.4; several promoted to Done in v0.5.0 |

#### G-31: Rental workflow items in development

States marked "revised in v0.4" show where the v0.4 workflow differs from the wording recorded in v0.3.

| # | Area | Item | Requirement | State |
|---|---|---|---|---|
| 1 | Security deposit display | The item description should display the required security deposit. | FR-BRW-04 | Not resolved (v0.3 record; FR-BRW-04 lists the deposit, so re-check) |
| 1 | Security deposit display | The estimated rental cost should clearly state that the security deposit is not included in the rental fee. | FR-PAY-13, FR-REQ-06 | Resolved |
| 2 | Meetup and physical inspection | Once a borrower requests an item, the system should prompt the borrower and owner to arrange a physical meetup. | FR-MTG-01 | Resolved |
| 2 | Meetup and physical inspection | Both parties must meet and inspect the item before the rental is confirmed. | FR-MTG-01, FR-MTG-02, FR-REQ-07 | In development |
| 2 | Meetup and physical inspection | The borrower should confirm whether they wish to proceed after inspecting the item. | FR-MTG-03 | Not resolved |
| 3 | Item condition documentation | If the borrower agrees to proceed, they should be able to take and upload pictures of the item's current condition. | FR-MTG-05 | Resolved (revised in v0.4: pictures are uploaded after the rental fee is paid and before the deposit); promoted Done v0.5.0 |
| 3 | Item condition documentation | These pictures will serve as evidence of the item's condition at the time of collection and can be compared against its condition upon return. | FR-MTG-05, FR-PAY-05 | In development |
| 4 | Rental payment | After documenting the item's condition, the borrower should proceed with the rental and payment. | FR-PAY-13 | In development (revised in v0.4: the borrower confirms to proceed, pays the rental fee, uploads pictures, then pays the deposit) |
| 4 | Rental payment | The system should clearly display the rental fee and security deposit separately. | FR-PAY-13 | Resolved |
| 5 | Approval workflow | The current approval workflow needs to be revised. | FR-REQ-07, section 4.2 | Revised in v0.4; implementation to verify |
| 5 | Approval workflow | The owner should only approve the rental after the borrower has completed the required inspection, condition documentation, and payment. | FR-REQ-07 | Revised in v0.4; implementation to verify |
| 5 | Approval workflow | The system should not display the Mark as Returned option immediately after approval. | FR-MTG-07, FR-PAY-03 | In development |
| 6 | Rental countdown and return tracking | Introduce a timer or countdown based on the agreed borrowing period. | FR-REQ-10 | In development; promoted Done v0.5.0 |
| 6 | Rental countdown and return tracking | The countdown should begin when the rental is confirmed and the item is handed over. | FR-MTG-07 | In development |
| 6 | Rental countdown and return tracking | The owner should be able to mark the item as returned once it has been physically returned. | FR-PAY-03 | In development |
| 7 | Late return and penalties | Introduce a late-return policy for items returned after the agreed deadline. | FR-PAY-04 | In development |
| 7 | Late return and penalties | The system should calculate late fees based on the duration of the delay and the applicable penalty rate. | FR-PAY-04 | In development |
| 7 | Late return and penalties | Notify the borrower when the return deadline is approaching or has passed. | FR-NTF-04 | In development |
| 8 | Security deposit refund | After the item is returned, the owner should inspect its condition. | FR-PAY-05 | In development |
| 8 | Security deposit refund | If the item is returned in good condition, the security deposit should be refunded to the borrower. | FR-PAY-06 | In development |
| 8 | Security deposit refund | If damage is identified, the system should support documenting the damage and determining any applicable deductions according to the agreed policy. | FR-PAY-05, FR-PAY-07, FR-PAY-08, FR-PAY-15 | In development |
| 9 | Hourly rental rates | Introduce an hourly rental rate in addition to the existing rental pricing options. | FR-LST-08 | Resolved (see G-07) |
| 9 | Hourly rental rates | The system should calculate the rental cost based on the selected hourly or daily borrowing period. | FR-REQ-05 | Partial |

---

## Appendix B: Peer-review findings and where v0.4 addresses them

Team E reviewed v0.3 on 2026-11-01 (findings F-01 to F-15) and Team D on 2026-11-02 (findings 1 to 13).

### Team E

| Finding | Subject | Addressed in v0.4 |
|---|---|---|
| F-01 | Approval order | Sections 4.1 and 4.2, FR-REQ-07, FR-MTG-01 to FR-MTG-07, G-31 |
| F-02 | Rejection after approval | Section 4.1, FR-MTG-04, FR-PAY-14, TC-21, TC-23 |
| F-03 | Simultaneous requests | FR-REQ-11, TC-24 |
| F-04 | Hourly pricing | FR-REQ-05, question 12, TC-20 |
| F-05 | Listing status | FR-LST-06 rule written; question 5 stays open |
| F-06 | Deposit and dispute states | FR-PAY-06 to FR-PAY-08, FR-PAY-15, section 3.5 allowed values, TC-25, TC-26 |
| F-07 | Real payment scope | Sections 1.2, 2.5, 6.1, 6.3; FR-PAY-10 withdrawn |
| F-08 | Student ID verification | SEC-01 note, sections 2.3 and 6.1 |
| F-09 | Data retention and deletion (implemented 2027-01-01) | Section 3.6, FR-DAT-01, FR-DAT-02, question 11 |
| F-10 | Photo backup | NFR-REL-02, FR-EXT-05, G-26, section 6.1 |
| F-11 | Condition photos | FR-MTG-05, rental_condition_photos in section 3.5 |
| F-12 | Editing during a booking | FR-LST-09, TC-29 |
| F-13 | Administration status | Section 3.2.9 statuses and note |
| F-14 | Performance target | NFR-PERF-01 status and note, question 14 |
| F-15 | Unfinished text and numbering | Section 6.1 sentence, section 6.2 numbering, section 3.7, Appendix A states |

### Team D

| Finding | Subject | Addressed in v0.4 |
|---|---|---|
| 1 | Lifecycle order | Same as Team E F-01 and F-02 |
| 2 | Flow steps without requirements | Section 3.2.10, FR-MTG-01 to FR-MTG-07, IDs in section 4.2 |
| 3 | Deposit actions and refund after damage | FR-PAY-02, FR-PAY-13, FR-PAY-15, section 4.2 |
| 4 | Duplicate Overdue requirement | FR-REQ-12, FR-REQ-08 table, FR-PAY-09 merged |
| 5 | Interface requirements | FR-EXT-01 to FR-EXT-07, section 2.5 |
| 6 | Real payment scope | Same as Team E F-07 |
| 7 | Priority legend and FR-REQ-03 | Section 1.5 (W added), section 3.7 |
| 8 | 24-hour verification link | SEC-01, IDs in section 4.3, TC-27 |
| 9 | Administration status | Same as Team E F-13 |
| 10 | Status values | Section 1.5, all requirement tables |
| 11 | Hourly minimum | Same as Team E F-04 |
| 12 | HTTPS wording | SEC-12 |
| 13 | Requirement-to-test table | Section 5.4, TC-18, TC-19 |

### Additional corrections found by Team F

| Correction | Where |
|---|---|
| FR-PAY-06 wording ("record refund") | FR-PAY-06 |
| FR-PAY-07 applied the charge immediately while FR-PAY-08 allowed 48 hours | FR-PAY-07, FR-PAY-08 |
| FR-PAY-08 and FR-ADM-03 named different deciders for disputes | Question 9 |

---

## Appendix C: Status changes from v0.3

The statuses below were mapped from the evidence already in this document. The code was not re-run for v0.4. Items now marked To verify need a check against the code and tests.

| Requirement | v0.3 status | v0.4 status | Reason |
|---|---|---|---|
| FR-EXT-01 | Done | To verify | Supported browsers were not named in v0.3 |
| FR-BRW-06 | Testing | To verify | "Testing" is not in the section 1.5 legend; mapped to To verify |
| FR-REQ-07 | Done | To verify | Requirement wording changed in v0.4 |
| FR-REQ-08 | Testing | Partial | Split into one status per change (table in section 3.2.4) |
| FR-REQ-10 | Not Done | To verify | G-08 records it as resolved but the code was not re-checked |
| FR-PAY-04 | Testing | To verify | "Testing" is not in the section 1.5 legend; mapped to To verify |
| FR-PAY-07 | Done | To verify | Requirement wording changed in v0.4 (charge applied after the review period) |
| FR-PAY-11 | Testing | To verify | "Testing" is not in the section 1.5 legend; mapped to To verify |
| FR-MSG-04 | Not Done | Missing | No evidence of implementation recorded |
| FR-NTF-04 | Not Done | Partial | G-10 records reminders as Partial; tests cover return reminders |
| FR-NTF-05 | Not Done | Partial | Email notifications are tested with a simulated mail server; real SMTP is unverified |
| FR-ADM-01 | Not Done | Done | The documentation note, section 2.3, and the tests show it is implemented |
| FR-ADM-02 | Not Done | Done | The documentation note, section 2.3, and the tests show it is implemented |
| FR-ADM-03 | Not Done | To verify | Implemented per the documentation note, but the dispute rule is open (question 9) |
| FR-ADM-04 | Not Done | Done | The documentation note, section 2.3, and the tests show it is implemented |
| SEC-01 | Not Done | Done | TC-02 and the registration tests cover it |
| SEC-03 | Not Done | To verify | No evidence recorded in the document |
| SEC-04 | Not Done | To verify | No evidence recorded; G-12 is To verify |
| SEC-07 | Not Done | Done | TC-12 and the login lockout tests cover it |
| SEC-08 | Not Done | Partial | G-16 records status checks as resolved; the team comment says it still needs fixing |
| SEC-10 | Not Done | Done | Section 5.2: code searched, no string-built SQL found |
| SEC-14 | Not Done | Partial | G-15: the reset link is no longer printed |
| SEC-15 | Not Done | Done | Section 5.2 inspection and TC-13 |
| SEC-16 | Not Done | Missing | No evidence of implementation recorded |
| NFR-PERF-01 | Done | Partial | Target met in the in-process benchmark only |
| NFR-REL-02 | Not Done | Partial | Backup script and tests exist; only a Windows scheduler exists |

Requirements removed from the tables: FR-EXT-02, FR-PAY-09, FR-PAY-10 (section 3.7).

---

## Appendix D: Changes in v0.5.0 and resolution of SRS-01 to SRS-14

### D.1 Resolution of the 14 SRS inconsistencies

| ID | Issue in v0.4.1 | Resolution in v0.5.0 | Where |
|---|---|---|---|
| SRS-01 | Who declares/confirms payment contradicted FR-EXT-07 | FR-PAY-01 now reads Unpaid â†’ Declared (borrower) â†’ Paid (owner) | FR-PAY-01, Â§3.5, Â§4.1, Â§4.2 |
| SRS-02 | Payment status only listed Unpaid/Paid; implementation also has Declared, Refund Declared | Added to Â§3.5 allowed values and state-transition notes | Â§3.5 |
| SRS-03 | Â§4.2 sequence did not show declaration and confirmation as separate steps | Â§4.2 now shows both steps | Â§4.2 |
| SRS-04 | Deposit states Declared, Refund Declared, Settlement Refund Declared not specified; Disputed/Resolved dispute states not matching Pending/Upheld/Revised/Cancelled | Â§3.5 allowed values updated; FR-PAY-02 and FR-PAY-06 two-step wording; state-transition notes | Â§3.5, FR-PAY-02, FR-PAY-06 |
| SRS-05 | SRS said owner "revises or upholds" a dispute; code allows owner only revise/cancel, admin upholds | FR-PAY-08 rewritten; FR-ADM-03 extended; question 9 settled | FR-PAY-08, FR-ADM-03, Â§6.1, Â§6.2 |
| SRS-06 | FR-PAY-07 said "or after a dispute has been resolved"; code waits full 48 hours from the report | FR-PAY-07 rewritten; Â§4.1 note; Â§4.2 flow updated | FR-PAY-07, Â§4.1, Â§4.2 |
| SRS-07 | Â§5.1 test counts (76/95/96) did not match current 118 tests | Â§5.1 rewritten with 118 inventory and historical runs separated; Â§5.5 added | Â§5.1, Â§5.5 |
| SRS-08 | Expired listing status implemented but not specified in FR-LST-06 | FR-LST-06 now includes Expired; Â§3.5 listing status values updated | FR-LST-06, Â§3.5 |
| SRS-09 | SEC-12 status Done but note said Partial pending HTTPS deployment | Note updated to record ngrok HTTPS demo; status Done for local binding and redirect; recheck if host changes | SEC-12 |
| SRS-10 | SEC-15 note said no `render_template_string`; it is used in `/qr-payment/demo-preview` | Note corrected; auto-escaping remains active | SEC-15 |
| SRS-11 | Â§5.4 said "None recorded" for FR-EXT-05 and SEC-13; tests exist | Â§5.4 rows updated with named tests | Â§5.4 |
| SRS-12 | Four requirements (FR-REQ-10, FR-PAY-07, FR-MTG-05, NFR-USE-03) marked To verify despite evidence | Promoted to Done with evidence references | FR-REQ-10, FR-PAY-07, FR-MTG-05, NFR-USE-03 |
| SRS-13 | NFR-REL-02 note said photos not backed up; evidence backup now includes condition photos | Note corrected | NFR-REL-02 |
| SRS-14 | SEC-07 wording implied fixed 15 minutes from 6th attempt; code uses rolling window from first counted failure | SEC-07 rewritten; Â§4.3 account flow updated; OBS-02 referenced | SEC-07, Â§4.3 |

### D.2 Other changes in v0.5.0

| Change | Where |
|---|---|
| Added AT-01 to AT-11 to the SRS acceptance test set (previously only in the testing package) | Â§5.3.2 |
| Added AT references to the requirement-to-test table | Â§5.4 |
| Added Â§5.5 verification results: status legend, scope, coverage counts, uncovered requirements, defects/observations, build-traceability gap, exit criteria | Â§5.5 |
| Added OBS-01 build-traceability gap and DEF-01 defect to Â§5.5.5 and Â§5.5.6 | Â§5.5 |
| Moved question 9 to settled decisions (Â§6.1); question 9 marked resolved in Â§6.2 | Â§6.1, Â§6.2 |
| Added late-fee status values Unpaid/Declared/Paid to Â§3.5 | Â§3.5 |
| Added `Declared` and `Refund Declared` to payment status in Â§3.5 | Â§3.5 |
| Added `Settlement Refund Declared` to deposit status in Â§3.5 | Â§3.5 |
| Added OBS-02, OBS-04 to OBS-08 references in Â§5.5.5 | Â§5.5.5 |
| Updated Appendix A G-26, G-28, G-29, G-31 states for v0.5.0 | Appendix A |
| Added this Appendix D | Appendix D |

### D.3 Items in the testing package that the SRS does not yet act on

These are recorded so the team can decide whether to add requirements or leave as limitations:

| Item | Testing-package reference | Suggested SRS action |
|---|---|---|
| Seven-day unreturned-item review, loss refund, extension | Traceability matrix Â§5.2; AT-11 | Add requirements for the 7-day rule, 48-hour response period, and loss refund (currently only in FR-REQ-08 transition table) |
| Database migration (`add_missing_columns`) | Traceability matrix Â§5.2 | Consider an NFR for safe schema migration |
| `performance_test.py` benchmark | Â§5.1, NFR-PERF-01 | Keep as Partial; add to evidence when run on demonstrated host |
| `render_template_string` in `/qr-payment/demo-preview` | SEC-15 | Already noted; no requirement change needed |
| Password reset competing-change test | SEC-11 | Already covered by SEC-11 wording |
| `Message Borrower` route | FR-MSG-06 | Already covered |
| 8 uncovered requirements | Â§5.5.4 | Add test cases in the next revision; no requirement change needed |

---

*End of SRS v0.5.2.*

