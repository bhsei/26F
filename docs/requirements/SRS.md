# CampusShare: Software Requirements Specification (SRS)

| | |
|---|---|
| **Project** | CampusShare (Team 26F) |
| **Document** | Software Requirements Specification |
| **Version** | v0.5.0 (consolidated revision from testing package) |
| **Date** | 2026-12-15 |
| **Author** | Sandra Masiwa (system design and documentation) |
| **Team** | Turay Edward Joe (backend and business logic), Amanda Nancy Skaikay (requirements analysis and usability review), Sandra Masiwa (system design and documentation) |
| **Standard followed** | ISO/IEC/IEEE 29148:2018 (structure adapted for a course project) |
| **Supersedes** | v0.4.1 (2026-11-29) |
| **Location** | `docs/requirements/SRS4.0.md` |

**Revision basis (2026-12-15):** This revision consolidates the findings of the testing package in `docs/testing/` (prepared 2026-12-15 against commit `18df083` for code inspection and the team demonstration build for manual evidence). It resolves 14 SRS inconsistencies (SRS-01 to SRS-14), records the verification status of every active requirement, promotes four requirements to Done on the strength of new evidence, aligns the wording of payment, dispute, lockout, and backup requirements with the implementation, and adds a verification-results section (§5.5). Requirement IDs are unchanged; no requirement is withdrawn or renumbered. Historical v0.4.1 text that remains accurate is retained without change.

## Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| v0.1 | 2026-10-18 | Sandra Masiwa | First draft, based on review of the first prototype (`main`, commit `2403816`) and manual testing |
| v0.2 | 2026-10-22 | Sandra Masiwa | Statuses revised after retesting the first prototype; status legend extended |
| v0.3 | 2026-10-27 | Sandra Masiwa | Re-baselined against branch `joe-work`: statuses checked by running the 76 automated tests and reading the code; new requirements added; Appendix A rewritten |
| v0.4 | 2026-11-03 | Sandra Masiwa | Responds to peer-review issues from Teams E and D; lifecycle reordered; meetup, inspection, handover, payment, deposit, dispute, retention, interface requirements added; withdrawn IDs listed |
| v0.4.1 | 2026-11-29 | Team 26F | Documented commit `9ef5438`; recorded 95-test and 96-test runs; corrected duplicate TC ID |
| **v0.5.0** | **2026-12-15** | **Team 26F** | **Consolidated testing-package revision: resolves SRS-01 to SRS-14; aligns FR-PAY-01, FR-PAY-07, FR-PAY-08, SEC-07, SEC-12, SEC-15, NFR-REL-02, §3.5, §4.1, §4.2 with the implementation and evidence; adds Declared/Refund Declared/Settlement states and Expired listing status; adds §5.5 verification results and traceability to `docs/testing/`; promotes FR-REQ-10, FR-PAY-07, FR-MTG-05, NFR-USE-03 to Done; records build-traceability gap OBS-01 and defect DEF-01** |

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
7. **`docs/testing/` — testing documentation package (2026-12-15):** `README.md`, `TEST_PLAN.md`, `TEST_CASES.md`, `TEST_EXECUTION_REPORT.md`, `REQUIREMENT_TRACEABILITY_MATRIX.md`, `AUTOMATED_TEST_REPORT.md`, `TESTING_STRATEGY_AND_COMPLETION_CHECKLIST.md`, `evidence/`
8. ISO/IEC/IEEE 29119-2, -3, and -4 (test processes, documentation, techniques) — used as guidance by the testing package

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
| Administrator | Provisioned only from the `CAMPUSSHARE_ADMIN_EMAILS` allowlist. Can remove listings, suspend non-administrator accounts, and resolve damage disputes that the owner and borrower have not settled (section 6.2, question 9 — resolved in v0.5.0, see §6.1) |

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
| FR-EXT-05 | The system shall store uploaded photos on local disk. If a stored photo is missing, the system shall show the page without it instead of failing. *(proposed, to confirm)* | S | To verify | T |
| FR-EXT-06 | The system shall run return reminders and database backups through scripts started by the operating-system scheduler. The system shall work normally when the scheduler is not set up; reminders and backups then do not run. | S | Partial | I |
| FR-EXT-07 | The system shall provide simulated payment through a QR-code link served by the application. The signed-in borrower reports payment before the link expires after 10 minutes. The payment remains **Declared** until the owner confirms receipt, then becomes **Paid**. No money moves. | M | Done | T |

*FR-EXT-02 note:* withdrawn in v0.4 and moved to the constraints in section 2.5 (section 3.7).

*FR-EXT-06 note:* scripts exist for Windows only (G-25).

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
| FR-AUTH-07 | The system shall let a user request a new verification email, limited to three requests per email or source IP address per hour. | S | Partial | T |

*FR-AUTH-06 delivery check:* CampusShare delivered a reset link to a Beihang inbox in the local demo on 2026-12-09.

*FR-AUTH-07 note:* Automated tests cover resend throttling and the generic response. Status remains Partial until a resent link arrives in a real inbox and activates the account.

*FR-AUTH-06 note:* The link expires after 30 minutes. A successful reset invalidates it. Automated tests cover expiration and single use. The local demo confirmed delivery to a real inbox.

#### 3.2.2 Equipment listings

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-LST-01 | The system shall let a registered user create a listing with name, category, description, condition, sharing type (Free or Paid), price per day or per hour, deposit, availability dates, daily pickup and return times (hourly listings), and location. | M | Done | T |
| FR-LST-02 | The system shall reject a listing whose availability end date is before its start date. | M | Done | T |
| FR-LST-03 | The system shall reject a listing whose availability start date is in the past. | M | Done | T |
| FR-LST-04 | The system shall let an owner edit their own listings. | M | Done | T |
| FR-LST-05 | The system shall prevent deletion of a listing that has rental request history. | M | Done | T |
| FR-LST-06 | The system shall show each listing's status as Available (no Pending or Approved request), Pending (at least one Pending request and none Approved), Booked (at least one Approved request), or **Expired** (availability end date has passed). *(Expired status implemented; scope of display proposed, to confirm — section 6.2, question 5)* | M | Done | T |
| FR-LST-07 | The system shall let an owner upload, replace, and remove a photo for a listing (JPG, PNG, or WebP, at most 5 MB, checked by file content). | S | Done | T |
| FR-LST-08 | The system shall let an owner offer hourly rentals within a daily pickup and return window. | S | Done | T |
| FR-LST-09 | The system shall not let an owner edit a listing while it has a Pending, Approved, or Overdue request. *(scope of the restriction proposed, to confirm)* | M | Done | T |

*FR-LST-04 team comment:* Need to block the owner from editing a listing during a booking. This is now requirement FR-LST-09 (v0.4). The price and deposit of a request are saved when the request is created (FR-REQ-05), so later edits do not change a request already made.

*FR-LST-06 note:* a listing shows Booked as soon as it has one approved request, even if other dates are free (see section 6). **Expired** is shown when the availability end date has passed (`date('now', '+8 hours')`, CST). This status was implemented and visible in testing but was not specified in v0.4.1 (SRS-08; resolved in v0.5.0).

*FR-LST-07 note:* photos are stored on local disk, excluded from Git. The database backup does not include listing photos, but the evidence backup now includes condition photos (see NFR-REL-02 and SRS-13).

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

*FR-REQ-10 note (v0.5.0):* AT-07 evidenced the countdown ("Return due in 2h 5m"). Whether the countdown starts at handover rather than at approval is not visible in the screenshot; the automated test covers the countdown display. Status promoted to Done (SRS-12).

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
| FR-PAY-11 | The system shall let the borrower pay a late fee after the rental is completed. | S | To verify | T |
| FR-PAY-12 | The system shall not let a rental with a price above zero be marked returned until its payment is recorded as Paid. | M | Done | T |
| FR-PAY-13 | The system shall show the rental fee and the security deposit as separate amounts, state that the deposit is not part of the rental fee, and let the borrower pay in this order: the rental fee after confirming to proceed (FR-MTG-03), then condition photos (FR-MTG-05), then the deposit. | M | Done | T |
| FR-PAY-14 | The system shall refund the rental fee and release the deposit if the owner rejects a request after the borrower has paid. | M | Done | T |
| FR-PAY-15 | The system shall refund the remaining deposit (the held deposit minus the settled damage charge) to the borrower after a damage charge is settled. | M | Done | T |

*FR-PAY-03 team comment:* Need to work on the Overdue module.

*FR-PAY-11 team comment:* Structure is done but still needs testing.

*FR-PAY-01 note (v0.5.0, resolves SRS-01 to SRS-03):* payment is simulated (see FR-EXT-07). The borrower declares payment by opening the QR-code link and selecting **Continue Demo Payment**; the owner confirms receipt. The intermediate **Declared** state is implemented (`qr_payment_confirm` sets Declared for the borrower only; `confirm_rental_payment_receipt` sets Paid for the owner only). No money moves. Earlier wording in v0.4.1 that described the payment status as only Unpaid or Paid has been corrected.

*FR-PAY-02 note (v0.5.0, resolves SRS-04):* the deposit passes through **Pending → Declared → Held** before approval, and **Held → Refund Declared → Refunded** after a good-condition return. `report-deposit` requires Pending, Paid, and deposit Pending; `confirm-deposit` sets Held only from Declared while the request is Pending. The **Declared** and **Refund Declared** states were not listed in §3.5 of v0.4.1; they are now specified.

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
| FR-NTF-04 | The system shall remind a borrower 24 hours before the end date and when a rental becomes overdue. | S | Partial | T |
| FR-NTF-05 | The system shall offer email delivery of notifications, off by default and sent only to verified addresses. | C | Partial | D |
| FR-NTF-06 | The system shall show the number of unread private messages as a badge, and remove it when the messages are read. | S | Done | T |
| FR-NTF-07 | The system shall show the number of unread notifications as a badge. | S | Done | T |

*FR-NTF-01 team comment:* Need to work on the Overdue, dispute, and damage notifications.

*FR-NTF-05 note:* the same SMTP limitation as FR-EXT-03.

*FR-NTF-04 note:* status changed from Not Done to Partial because G-10 records the reminders as Partial (they need a scheduler) and the automated tests cover return reminders.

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
| SEC-08 | The system shall check on the server that the acting user owns the listing or request, and that the request is in a valid state, before any owner-only or borrower-only action. | M | Partial | T |
| SEC-09 | The system shall validate all input on the server (types, ranges, dates, lengths) and respond with a clear, styled error page instead of failing. | M | Partial | T |
| SEC-10 | The system shall use parameterized database queries for all data access. | M | Done | I |
| SEC-11 | The system shall make password-reset links single-use and shall not reveal whether an email is registered. | M | Done | T |
| SEC-12 | The system shall bind the development server to the local machine only, and shall be served over HTTPS in deployment. | M | Done | I |
| SEC-13 | The system shall show other users only a name, not an email address or student ID. | M | Done | T |
| SEC-14 | The system shall not write secrets, tokens, or reset links to logs or consoles. | M | Done | T |
| SEC-15 | The system shall escape user-supplied text on every page to prevent script injection. | M | Done | I |
| SEC-16 | The system shall log security-relevant events (failed logins, approvals, deposit changes, damage decisions, dispute decisions) without recording credentials or personal text. | S | Done | T |

*SEC-07 note (v0.5.0, resolves SRS-14):* the implementation stores each failed attempt with its own time and counts that account's failures newer than 15 minutes before checking the password; it refuses sign-in when there are 5 or more. The block therefore ends when the **first** of the five counted failures is older than 15 minutes — a rolling window from the first counted failure, not a fixed 15 minutes from the 6th attempt. Example: failures at 10:00–10:04 and a 6th attempt at 10:05 give a block until about 10:15 (about 10 minutes after the 6th attempt). The v0.4.1 wording ("block further login attempts for 15 minutes after 5 failed attempts") was ambiguous; the wording above is the implemented behaviour and matches TC-12 and `test_login_throttles_repeated_failures_and_clears_after_success` (which stores all five failures at the same time and therefore does not distinguish the two models). Count is per email address; the IP address is stored but not used. Observation OBS-02.

*SEC-08 team comment:* Needs fixing. Status changed from Not Done to Partial because G-16 records that request status changes are now checked.

*SEC-11 delivery dependency:* Track real-inbox delivery separately under FR-EXT-03.

*SEC-14 note:* the reset link is no longer printed to the console (G-15); other secrets and tokens in logs have not been checked.

*SEC-03 and SEC-04:* Registration and password reset store salted hashes. Startup requires the signing key from the environment.

*SEC-01 note:* the logic is tested (TC-02). The student ID is recorded as a unique identifier but is not checked against any source, so the current release verifies only the university email (section 6.1). The 24-hour validity was shown in the account flow (section 4.3) but not stated here in v0.3.

*SEC-09 note:* many validations are tested (dates, amounts, files, passwords), but completeness for every field has not been demonstrated.

*SEC-11 note:* The reset response is the same for known and unknown emails. A successful reset invalidates the link. Both behaviors are covered by automated tests.

*SEC-12 note (v0.5.0, resolves SRS-09):* the development entry point binds to `127.0.0.1` with debug disabled; production mode requires a trusted HTTPS proxy, redirects HTTP, and sets HSTS (`test_production_redirects_http_to_https_and_adds_hsts`). The demonstration instance was served over HTTPS through an ngrok tunnel (address bar visible in screenshots). No permanent HTTPS deployment exists; status remains Done for the local-binding and redirect behaviour, and the note is updated to record the ngrok demonstration. Recheck if the demo host changes.

*SEC-15 note (v0.5.0, resolves SRS-10):* templates use automatic escaping and no `|safe` filter was found. `render_template_string` **is** used in `/qr-payment/demo-preview` with context variables; Jinja auto-escaping remains active, so the requirement is met. The v0.4.1 note claiming `render_template_string` was not found is corrected.

### 3.4 Non-functional requirements

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| NFR-PERF-01 | The system shall return browse and search results within 2 seconds for 95% of requests with 1,000 listings and 50 simultaneous users. *(proposed target, to confirm)* | S | Partial | T |
| NFR-USE-01 | The system shall show validation messages beside the form fields, and prevent selecting past dates in date pickers. | S | Done | T |
| NFR-USE-02 | The system shall show consistently styled error pages instead of plain text messages. | S | Done | T |
| NFR-USE-03 | The system shall be usable on screens from 360 px wide. | S | **Done** | D |
| NFR-REL-01 | The system shall enforce database referential integrity so that no record refers to a deleted record. | M | Done | T |
| NFR-REL-02 | The system shall back up the database at least once a day. The evidence backup shall include the condition photos referenced by rentals; listing photos are not part of the backup in the current release (known limitation, G-26). | S | Partial | I |
| NFR-MNT-01 | The project shall provide a `requirements.txt` listing all dependencies. | M | Done | I |
| NFR-MNT-02 | The project shall split the application into modules and include automated tests for the request lifecycle and access control. | S | Done | I |
| NFR-POR-01 | The system shall run on macOS, Windows, and Linux with Python 3. | S | Done | D |

*NFR-PERF-01 note:* the benchmark `performance_test.py` uses an in-process test client. The developer measured p95 of about 0.88 seconds on Windows. The reviewer's run on Linux measured p95 of 1.37 seconds, which is within the target. This is not a real-network or production-host measurement, so the status is Partial: the target is met in the in-process benchmark only, and no deployment measurement exists. Whether the target itself is right is open (section 6.2, question 14).

*NFR-USE-03 note (v0.5.0, resolves SRS-12):* TC-17 checked Dashboard, Browse Equipment, and Equipment Details at 360 × 800 CSS px with no sideways scrolling; iPhone screenshots supplement the result. Other pages are not covered (OBS-04). Status promoted to Done for the three pages tested.

*NFR-REL-02 note (v0.5.0, resolves SRS-13):* `database_backup.py` makes consistent copies and a Windows scheduler installer exists; `test_backup_is_a_valid_copy_of_the_source_database` covers the copy. On macOS and Linux the team must schedule it. The evidence backup (`test_evidence_backup_includes_only_referenced_photos`) includes condition photos; the v0.4.1 note that photos are not backed up is corrected. Daily schedule not verified.

*NFR-MNT-02 note:* the latest repository commit `18df083` contains **118** test methods in 5 test files (`tests/test_app.py` 108, `tests/test_email_utils.py` 4, `tests/test_hourly_overdue.py` 3, `tests/test_database_backup.py` 2, `tests/test_app_startup.py` 1). Historical runs: 76 (Oct 2026), 95 and 96 (Nov 2026). `campusshare_routes.py` is about 5,874 lines (G-28 still open). The application is split into `app.py`, `campusshare_routes.py`, and `database.py`, but most routes remain in one large module.

*NFR-POR-01 note:* macOS was reported by the team, Windows is the development system, and the test suite passed on Linux. No Windows or Linux run is evidenced in the 2026-12-15 testing package (traceability matrix §5.1).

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

Allowed values (updated in v0.5.0 to match the implementation; resolves SRS-04):

| Field | Values |
|---|---|
| Request status | Pending, Approved, Rejected, Overdue, Completed, Cancelled, Lost |
| Listing status | Available, Pending, Booked, Expired *(Expired added in v0.5.0; resolves SRS-08)* |
| Payment status | Unpaid, **Declared**, Paid |
| Deposit status | Pending (not yet paid), **Declared** (borrower reported transfer), Held, **Refund Declared** (owner declared refund), Refunded (the full deposit, or what remains after a damage charge, has been returned), Settled (a damage charge has been applied to the deposit) *(meaning of Refunded and Settled proposed, to confirm)* |
| Damage status | Not Checked, Good Condition, Damaged |
| Dispute status | Not Disputed, **Pending**, **Revised**, **Cancelled**, Resolved *(Pending, Revised and Cancelled added in v0.5.0; resolves SRS-04)* |
| Dispute resolution | **Revised** (with the new amount), **Cancelled**, **Upheld** (by an administrator only, FR-ADM-03) *(resolves SRS-05)* |

*State-transition notes (v0.5.0):* `qr_payment_confirm` sets Payment **Declared** for the borrower only; `confirm_rental_payment_receipt` sets **Paid** for the owner only. `report-deposit` requires Payment Paid and deposit Pending and sets deposit **Declared**; `confirm-deposit` sets deposit **Held** only from Declared while the request is Pending. `refund-deposit` sets deposit **Refund Declared**; the borrower's confirmation sets **Refunded**. Only an independent administrator may set **Upheld**, **Revised**, or **Cancelled** for a submitted dispute (FR-ADM-03).

### 3.6 Data retention and deletion

v0.3 had no rule for how long personal data is kept or how it is deleted. The periods below are proposed and need a team decision (section 6.2, question 11).

| ID | Requirement | Pri | Status | Ver |
|---|---|---|---|---|
| FR-DAT-01 | The system shall let a user request deletion of their account. On deletion the system shall remove the user's name, email, and student ID and show "Deleted user" instead, and shall keep the rental, payment, and rating records that the other party needs. | S | Done | T |
| FR-DAT-02 | The system shall delete or anonymise each kind of data in the table below when its retention period ends. | S | Partial | T |

| Data | Purpose | Proposed retention | On account deletion |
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

*FR-DAT-02 implementation note:* The manual cleanup command defaults to preview. It handles old attempt records, messages, notifications, eligible reminders, and selected rental text and meetup fields. It does not manage uploaded files, log rotation, or backup rotation, and retains the core rental records. The periods in the table still require team approval.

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
                    B->>S: Pay late fee [FR-PAY-11]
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

*v0.5.0 changes to the flow:* the borrower's payment **declaration** and the owner's **confirmation** are shown as separate steps (FR-PAY-01, resolves SRS-01 to SRS-03); the deposit passes through **Declared** before **Held** (FR-PAY-02, SRS-04); submitted disputes are resolved exclusively by an independent administrator (FR-PAY-08, FR-ADM-03, SRS-05); settlement waits the full 48 hours from the damage report (FR-PAY-07, SRS-06); the deposit refund is a two-step record (Refund Declared → Refunded, FR-PAY-06).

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

**Build traceability (OBS-01).** The demonstrated build contains user-interface code that is not present in any commit of `bhsei/26F` (checked across all branches and pull-request refs on 2026-12-15). The
