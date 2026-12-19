# KOSMATE Presentation Plan (8–10 Minutes) & Live Demo Script

**Total Target Time:** 9 minutes 30 seconds (strictly inside the 8–10 minute window) + Q&A  
**Speakers (3 Members):**
- **Speaker 1 — Maulana Adlujati:** Case Context, UNF Dataset & Anomalies, Conclusions (Slides 1–3, 10)
- **Speaker 2 — Elang Noah Ruh Gati:** Normalization (UNF → 3NF), BCNF Audit & Crow's Foot ERD (Slides 4–6)
- **Speaker 3 — Theodorus Dion Hermawan:** SQL Implementation, Live Demo & Database Type Justification (Slides 7–9)

---

## Slide-by-Slide Deck Outline

| Slide | Title | Time | Speaker | Key Talking Points |
| :---: | :--- | :---: | :---: | :--- |
| **1** | **Title & Team Introduction** | 0:30 | Maulana | Introduce **KOSMATE (Kos Management System)**, SMB sector (boarding houses in Malang), and group members. |
| **2** | **Problem Statement: Why a Database?** | 0:50 | Maulana | Real SMB pain points with Excel/paper ledgers: double booking, duplicated owner/property info, cannot log vacant/renovating rooms, no revenue analytics. |
| **3** | **Raw UNF Dataset & Anomalies** | 1:00 | Maulana | Show excerpt of `data/kosmate_unf_dataset.csv` for **Kos Harmoni Malang** (1 kos, 12 rooms, 3 floors; 3 repeating groups). Highlight concrete **Insertion** (`RM104`, `RM204`, `RM304`), **Update** (`OWN01` & `PRO01` repeated in all 11 rows), and **Deletion** (`REN09` erasing `RM301`) anomalies. |
| **4** | **Normalization: UNF → 1NF → 2NF** | 1:00 | Elang | **1NF:** Split the 3 independent repeating groups into atomic tables (`RENTAL_1NF`, `ROOM_FACILITY_1NF`, `PAYMENT_1NF`, `RATING_1NF`).<br>**2NF:** Remove partial FDs (`FacilityID -> Name, Desc` split into `FACILITY`; simplify `PAYMENT` PK to `PaymentID`). |
| **5** | **Normalization: 2NF → 3NF & BCNF Decision** | 1:10 | Elang | **3NF:** Remove transitive chains (`RentID -> UserID -> ...` and `RentID -> RoomID -> PropertyID -> OwnerID -> ...`) → 9 clean tables.<br>**BCNF Decision:** Audit proves every determinant in all 9 tables is a superkey → **already BCNF, no extra split needed**. Highlight why `RENT.MonthlyRate` is an intentional historical price snapshot (not a violation). |
| **6** | **Final Crow's Foot ERD & Relational Mapping** | 0:50 | Elang | Walk through the Crow's Foot ERD (Mermaid/draw.io export): `OWNER 1:N PROPERTY 1:N ROOM M:N FACILITY`, `USERS/ROOM -> RENT -> PAYMENT`, and `RATE`. Note referential rules (`ON UPDATE CASCADE`, `ON DELETE RESTRICT/CASCADE`). |
| **7** | **SQL DDL & Integrity Constraints** | 0:40 | Theodorus | Show how `sql/01_ddl.sql` enforces `PK`, `FK`, `NOT NULL`, `UNIQUE` (`OwnerEmail`, `UserNationalID`, `(PropertyID, RoomNumber)`, `(RentID, PaymentPeriod)`), `CHECK` (`Score BETWEEN 1 AND 5`, `EndDate > StartDate`), and `DEFAULT`. |
| **8** | **Live / Recorded System Demo** | 2:10 | Theodorus | Launch `python3 web_app.py` → open `http://127.0.0.1:8000` (or run `demo.py` in terminal) — see exact script below! |
| **9** | **Database Type Justification** | 0:50 | Theodorus | Why **RDBMS (PostgreSQL)** over NoSQL/Vector/Polyglot: structured relations, **ACID** prevents double-booking & billing errors vs **BASE**, **CAP** prioritizes Strong Consistency (CP) for SMB scale, and future semantic search can use `pgvector` inside Postgres without distributed polyglot overhead. |
| **10** | **Conclusion & Q&A** | 0:30 | Maulana | Recap: 0 anomalies, 3NF/BCNF verified, live constraints enforced, actionable SQL analytics, right-sized RDBMS architecture. Invite questions. |

---

## Live / Recorded Demo Script (2 Minutes 10 Seconds)

**Before starting:** Start the zero-dependency web app from `/home/berek/kosmate-db-project`:
```bash
python3 web_app.py
```
Then open **`http://127.0.0.1:8000`** in your browser.

1. **[0:00 – 0:45] Tab 1 — Ringkasan & Complex Queries**
   - Click rooms in the left Obsidian sidebar (**Daftar Kamar — 12 Kamar** across 3 floors) to show the Hero Spotlight switching between occupied rooms (`RM301`), vacant rooms (`RM104`), and maintenance (`RM304`), alongside Floor Revenue Share bars.
   - Point to **Query 1 (Performa Pendapatan & Kontribusi per Kamar)** and expand **Lihat Sintaks SQL** to show the 4-table `JOIN` + 2 CTEs + `RANK() OVER` & `SUM() OVER` revenue share across all 12 rooms (`RM301` leads with 18.64% of Rp 41.85M).
   - Briefly toggle **Q2 (Benchmark Lantai)** and **Q3 (Ledger Bayar)**.

2. **[0:45 – 1:25] Tab 2 — Kamar & Transaksi (DML)**
   - Show the 12-room inventory table including `RM104`/`RM204` (`Available`) and `RM304` (`Maintenance`), proving the insertion anomaly is gone.
   - Submit a new monthly payment (e.g., `REN02`, period `2026-09-01`, Rp `1500000`) → show it succeeds and immediately updates Kos Harmoni Malang's total revenue!
   - Submit the exact same payment again → show the database rejects it via `UNIQUE (RentID, PaymentPeriod)`.

3. **[1:25 – 1:55] Tab 3 — Uji Constraint Live**
   - Click 2–3 **Uji SQL** buttons (`UNIQUE` duplicate email, `CHECK` score = 7, `CHECK` inverted rent dates, `FOREIGN KEY` invalid owner) to show real DBMS integrity rejections live in the Obsidian telemetry box.

4. **[1:55 – 2:10] Tab 4 — Skema 9 Tabel & Reset**
   - Quickly open the dropdown showing all 9 normalized 3NF/BCNF tables (`OWNER`, `PROPERTY`, `ROOM`, `FACILITY`, `ROOM_FACILITY`, `USERS`, `RENT`, `PAYMENT`, `RATE`), and click **Reset** in the top-left masthead when done.

*(CLI/DBMS alternative: you can also run `python3 demo.py` in terminal, or paste `sql/01_ddl.sql`, `sql/02_dml_seed.sql`, and `sql/03_complex_queries.sql` directly in pgAdmin / PostgreSQL.)*

---

## Likely Q&A Questions & Prepared Answers

1. **Q: Why didn't you split `RENT.MonthlyRate` out if `ROOM` already has `MonthlyPrice`? Isn't that redundant / a 3NF or BCNF violation?**
   - **A:** No—they model two different facts. `ROOM.MonthlyPrice` is the *current advertised price* (which changes over time), whereas `RENT.MonthlyRate` is the *locked-in contract rate at signing*. For example, `RM001` was rented at Rp 1,750,000 in `REN01` (Jan–Jun 2026), then raised to Rp 1,800,000 for `REN02` (Jul–Dec 2026). Removing `MonthlyRate` would corrupt historical revenue when landlords update prices.

2. **Q: Why did you decide BCNF decomposition was not necessary?**
   - **A:** We audited every non-trivial Functional Dependency across all 9 tables in 3NF. Every determinant on the left-hand side (including alternate keys like `OwnerEmail`, `UserNationalID`, `(PropertyID, RoomNumber)`, and `(RentID, PaymentPeriod)`) is already a superkey. Since there are no overlapping composite candidate keys with a non-superkey determinant, the schema is already in BCNF.

3. **Q: Why not use MongoDB (NoSQL) since rooms have variable numbers of facilities?**
   - **A:** Embedding facilities inside a `Room` document works for display, but if a facility's standard name or description changes you get update anomalies across hundreds of documents. More importantly, KOSMATE handles financial transactions (`PAYMENT`) and room occupancy (`RENT`/`ROOM`), which require strict **ACID** transactions and referential integrity to prevent double-booking—something an RDBMS handles natively and reliably at SMB scale.

4. **Q: What if KOSMATE grows and wants AI-powered search over tenant reviews (e.g., "quiet boarding house near campus with fast Wi-Fi")?**
   - **A:** Instead of immediately adopting a separate distributed Vector DB (which introduces dual-write sync issues and higher DevOps cost for an SMB), PostgreSQL supports the **`pgvector`** extension. That lets us store review embeddings alongside relational tables inside the same ACID database, and only split into a full polyglot stack when traffic reaches massive scale.

5. **Q: How does your database prevent a tenant from being billed twice for the same month?**
   - **A:** We enforce `CONSTRAINT uq_rent_period UNIQUE (RentID, PaymentPeriod)` on the `PAYMENT` table, so the database itself rejects duplicate billing entries for the same contract and month.
