# Campus Parking Management System (CPMS) — Phase 3

**Team 5 | Cairo University | Faculty of Computing and Artificial Intelligence**
Coursework prototype — Fall 2026

## 1. What is included
- Python object-oriented prototype with MVC separation.
- 13 domain classes carried forward from corrected Phase 2: `User`, `Student`, `Staff`, `Vehicle`, `PermitApplication`, `Permit`, `ParkingArea`, `VisitorPass`, `Violation`, `Fine`, `Notification`, `GateEvent`, and `ParkingReport`.
- SQLite persistence adapter and audit records.
- Core workflows: vehicle registration, permit application and approval, availability, visitor pass sponsorship/approval/use, fail-closed gate decisions, occupancy entry/exit, violation review, fine evidence verification, notifications and reporting.
- 25 automated unit tests using `unittest`.

## 2. Requirements
Python 3.10 or later. No third-party runtime packages are required.

## 3. Run
From the project root:

```bash
python -m cpms
```

The demo prints the parking availability of a sample zone. It does not connect to university SSO, physical gates, sensors, email/SMS, or payment services.

## 4. Run automated tests

```bash
python -m unittest discover -s tests -v
```

The tests use a temporary SQLite database. They do not modify the demo database.

## 5. Architecture
- **Model:** `cpms/domain.py` — domain entities, abstract `User`, role specializations and state.
- **View:** `cpms/views.py` — console output.
- **Controller:** `cpms/controllers.py` — maps user actions to application services.
- **Services:** `cpms/services.py` — use cases, validation, authorization and business rules.
- **Persistence:** `cpms/repository.py` — SQLite persistence and audit log.

## 6. Approved business rules
- Only provisioned student/staff accounts are eligible for standard permits; only Staff can sponsor visitor passes.
- An account may have at most two non-archived vehicles.
- An account may have only one active permit or pending application.
- Standard permit validity is 120 days.
- Vehicle archival is blocked while an active stay, active permit or pending application exists.
- Visitor passes require administrator approval, are plate/zone/time-bound, last no more than 12 hours and permit one accepted entry.
- Gate interface failure returns DENY. Full or unknown zones also deny access.
- Fine creation follows administrator review. A fine cannot become Paid until payment evidence is recorded and verified.
- Role checks occur in service methods; important operations are audited.

## 7. Security and deployment limitations
This is an educational local prototype, not a production deployment. The demonstration `User` instances use placeholder strings rather than a production password authentication implementation. University SSO, secure credential provisioning, hardware control, live sensor ingestion, real email/SMS delivery and external payment processing are not connected. Do not use real personal data or demo credentials in production. Institutional privacy, retention, backup and operational policies require approval.

## 8. Manual testing
The report includes a manual test checklist and blank execution record. The team must run these tests on the demonstration machine and fill in tester, date, actual result and pass/fail. No manual execution is claimed in advance.

## 9. GitHub submission
Create a private or course-approved GitHub repository, upload the contents of this project folder, and include the repository URL in the submission. The ZIP is repository-ready; it has not been published to GitHub automatically.
