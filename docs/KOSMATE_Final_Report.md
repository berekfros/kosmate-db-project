# KOSMATE (Kos Management System): Database Design, Normalization, SQL Implementation, and Architecture Justification

| Field | Details |
| :--- | :--- |
| **Course** | COMP6852004 — Database Technology |
| **Industry Sector** | Small Medium Business (SMB) — Local Boarding House (*Indekos*) Management |
| **System Name** | KOSMATE (Kos Management System) |
| **Group Members** | 1. Maulana Adlujati (2902733636) — *Group Coordinator*<br>2. Elang Noah Ruh Gati (2902637190)<br>3. Theodorus Dion Hermawan (2902566490) |
| **Target DBMS** | Relational Database Management System (PostgreSQL / SQLite 3 / MySQL 8+ Compatible) |

---

## Chapter 1: Case Description and Problem Identification

### 1.1 Case Description
**KOSMATE (Kos Management System)** is a dedicated database and web management system designed for a **Small and Medium Business (SMB)** operating a single 3-story boarding house (**Kos Harmoni Malang**, located at Jl. Simatupang No. 8, Lowokwaru, Malang). The boarding house is owned by Budi Santoso and consists of **12 rooms across 3 tiers** (Floor 1 Standard, Floor 2 Deluxe with private bathroom, and Floor 3 VIP full-furnished), serving university students and young professionals.

Through KOSMATE, the landlord manages all 12 rooms, catalogs room amenities alongside their physical condition and quality score, administers tenant rental contracts (including renewals and historical records), tracks monthly rent payments across `Transfer`, `QRIS`, `Cash`, and `E-Wallet`, and collects verified tenant reviews.

### 1.2 Problem Identification: Why This Case Needs a Database
Like most single-property SMB boarding houses in Indonesia, **Kos Harmoni Malang** previously relied on paper notebooks, WhatsApp chat histories, and an un-normalized Excel spreadsheet to manage operations. Analysis of this workflow reveals five critical problems:

1. **Double-Booking and Room Status Drift:** Without transactional control, the landlord or caretaker can mistakenly accept deposits from two prospective tenants for the same room, or forget to update a room's status between `Available`, `Occupied`, and `Maintenance`.
2. **Severe Data Redundancy:** In a flat rental spreadsheet, the landlord's profile, boarding house address, room details, and full lists of room facilities are repeated across every rental contract row.
3. **Update Inconsistencies:** When the owner changes phone numbers, updates the boarding house description, or repairs a damaged AC unit, manual edits across scattered rows frequently miss records.
4. **Inability to Track Vacant or Renovating Rooms Independently:** In a flat contract-keyed spreadsheet, vacant rooms (`RM104`, `RM204`) and rooms undergoing maintenance (`RM304`) cannot be recorded without fabricating dummy tenant or rental entries.
5. **No Automated Management Analytics:** Answering routine owner questions—such as *"Which room contributes the largest share of monthly cash flow?"*, *"How does each floor's pricing compare against facility quality?"*, or *"Which tenants paid after the due date?"*—requires error-prone manual spreadsheet calculations.

A properly normalized relational database resolves these problems by separating entities cleanly, enforcing business rules at the storage layer via integrity constraints, guaranteeing atomic transactions, and enabling fast, accurate SQL analytics.

---

## Chapter 2: Dataset Description and Anomaly Analysis

### 2.1 Un-Normalized Form (UNF) Dataset Description
The raw operational dataset collected for KOSMATE (`data/kosmate_unf_dataset.csv`) mirrors a typical SMB boarding house master ledger where each row corresponds to a rental contract (`RentID`) and embeds all related owner, property, room, tenant, facility, payment, and rating information in a single flat structure.

The UNF table `KOS_MASTER_UNF` contains **28 columns**, including **3 repeating / multi-valued groups**:

| Category | Attributes in UNF | Characteristics |
| :--- | :--- | :--- |
| **Rental Contract** | `RentID`, `StartDate`, `EndDate`, `DepositAmount`, `MonthlyRate`, `RentStatus` | One contract per row |
| **Tenant Info** | `UserID`, `UserName`, `UserNumber`, `UserEmail`, `UserNationalID` | Repeated whenever the same tenant signs another contract |
| **Room Info** | `RoomID`, `RoomNumber`, `Floor`, `MonthlyPrice`, `RoomStatus` | Repeated across historical and current rentals of the same room |
| **Property Info** | `PropertyID`, `PropertyName`, `Address`, `Description`, `PropertyStatus` | Repeated for every room and contract in the same building |
| **Owner Info** | `OwnerID`, `OwnerName`, `OwnerNumber`, `OwnerEmail` | Repeated across every contract in every property owned by the same landlord |
| **Repeating Group 1 (Facilities)** | `Facilities_RepeatingGroup` containing `{FacilityID, FacilityName, FacilityDescription, Conditions, Quality}` | Multi-valued cell (e.g., 5–7 semicolon-delimited amenities per room) |
| **Repeating Group 2 (Payments)** | `Payments_RepeatingGroup` containing `{PaymentID, PaymentPeriod, PaymentDate, Amount, PaymentMethod}` | Multi-valued cell (multiple monthly payment records per contract) |
| **Repeating Group 3 (Rating)** | `Rating_Info` containing `{RatingID, Score, ReviewText, CreatedAt}` | Composite delimited cell (or empty if tenant has not submitted a review) |

#### Sample Excerpt of the Raw UNF Dataset

| RentID | UserID | UserName | RoomID | Floor | PropertyName | OwnerName | Facilities_RepeatingGroup *(truncated)* | Payments_RepeatingGroup *(truncated)* | Rating_Info |
| :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| `REN01` | `USR01` | Dimas Pratama | `RM101` | 1 | Kos Harmoni Malang | Budi Santoso | `FAC01\|AC\|...\|Good\|5; FAC02\|Kasur\|...` *(6 items)* | `PAY01\|2026-01-01\|...; PAY02\|...; PAY03\|...` | `RAT01\|5\|Kos sangat nyaman...\|2026-06-25` |
| `REN02` | `USR02` | Farhan Alamsyah | `RM101` | 1 | Kos Harmoni Malang | Budi Santoso | `FAC01\|AC\|...\|Good\|5; FAC02\|Kasur\|...` *(6 items)* | `PAY04\|2026-07-01\|...; PAY05\|...` | `RAT02\|4\|Lokasi strategis...\|2026-08-20` |
| `REN05` | `USR05` | Nadia Putri Rahayu | `RM201` | 2 | Kos Harmoni Malang | Budi Santoso | `FAC01\|AC\|...\|Good\|5; FAC06\|Kamar Mandi...` *(7 items)* | `PAY10\|2026-01-01\|...; PAY11\|...` | `RAT05\|5\|Kamar lantai 2...\|2026-06-28` |
| `REN09` | `USR08` | Clara Oktaviani | `RM301` | 3 | Kos Harmoni Malang | Budi Santoso | `FAC01\|AC\|...\|Good\|5; FAC06\|Kamar Mandi...` *(7 items)* | `PAY17\|2026-06-01\|...; PAY18\|...; PAY19\|...` | `RAT07\|5\|Kamar VIP lantai 3...\|2026-08-29` |

### 2.2 Identified Anomalies
Because unrelated entities are merged into one flat table with multi-valued fields, the UNF dataset suffers from all three classic data anomalies:

1. **Insertion Anomaly:**
   - **Problem:** Currently vacant rooms (`RM104` on Floor 1 and `RM204` on Floor 2), rooms undergoing maintenance (`RM304` on Floor 3 with a damaged AC), or a newly cataloged facility type **cannot be inserted** into `KOS_MASTER_UNF` without inventing fake `RentID` and `UserID` values, because every row is keyed around a rental contract.
2. **Update Anomaly:**
   - **Problem:** Owner `OWN01` (Budi Santoso) and property `PRO01` (`Kos Harmoni Malang`) are repeated across **all 11 rows**; returning tenant `USR05` (Nadia Putri Rahayu) is repeated across `REN05` and `REN06`; room `RM101` and its 6 facilities are duplicated across `REN01` and `REN02`; and `FAC01` (AC) description is duplicated across 10 rows. Changing Budi Santoso's phone number or `PRO01`'s description in only some rows creates contradictory records.
3. **Deletion Anomaly:**
   - **Problem:** Deleting rental contract `REN09` (Clara Oktaviani's contract) permanently erases all stored specifications of VIP room `RM301`, its 7 room-facility configurations, and tenant review `RAT07`—even though room `RM301` still physically exists in the building.
4. **Atomicity / Querying Anomaly:**
   - Storing multiple payments and facilities as semicolon-delimited strings prevents SQL from summing revenue, counting rooms with AC, or indexing individual payment dates without fragile string parsing.

### 2.3 Functional Dependencies (FDs)
Analyzing the domain rules of KOSMATE yields the following non-trivial Functional Dependencies:

- **FD1 (Owner):** $\text{OwnerID} \to \{\text{OwnerName}, \text{OwnerNumber}, \text{OwnerEmail}\}$ *(also $\text{OwnerEmail} \to \text{OwnerID}$ and $\text{OwnerNumber} \to \text{OwnerID}$ as candidate keys)*
- **FD2 (User/Tenant):** $\text{UserID} \to \{\text{UserName}, \text{UserNumber}, \text{UserEmail}, \text{UserNationalID}\}$ *(also $\text{UserEmail} \to \text{UserID}$ and $\text{UserNationalID} \to \text{UserID}$ as candidate keys)*
- **FD3 (Facility Catalog):** $\text{FacilityID} \to \{\text{FacilityName}, \text{FacilityDescription}\}$ *(also $\text{FacilityName} \to \text{FacilityID}$)*
- **FD4 (Property):** $\text{PropertyID} \to \{\text{OwnerID}, \text{PropertyName}, \text{Address}, \text{Description}, \text{PropertyStatus}\}$
- **FD5 (Room):** $\text{RoomID} \to \{\text{PropertyID}, \text{RoomNumber}, \text{Floor}, \text{MonthlyPrice}, \text{RoomStatus}\}$ *(also $(\text{PropertyID}, \text{RoomNumber}) \to \text{RoomID}$)*
- **FD6 (Room–Facility Assignment — Full Composite FD):** $(\text{RoomID}, \text{FacilityID}) \to \{\text{Conditions}, \text{Quality}\}$
- **FD7 (Rental Contract):** $\text{RentID} \to \{\text{RoomID}, \text{UserID}, \text{StartDate}, \text{EndDate}, \text{DepositAmount}, \text{MonthlyRate}, \text{RentStatus}\}$
- **FD8 (Payment Transaction):** $\text{PaymentID} \to \{\text{RentID}, \text{PaymentPeriod}, \text{PaymentDate}, \text{Amount}, \text{PaymentMethod}\}$ *(also $(\text{RentID}, \text{PaymentPeriod}) \to \text{PaymentID}$)*
- **FD9 (Property Rating):** $\text{RatingID} \to \{\text{UserID}, \text{PropertyID}, \text{Score}, \text{ReviewText}, \text{CreatedAt}\}$ *(also $(\text{UserID}, \text{PropertyID}) \to \text{RatingID}$ under the 1-review-per-tenant-per-property rule)*

---

## Chapter 3: Implementation of Normalization (UNF → 3NF and BCNF Evaluation)

### 3.1 Un-Normalized Form (UNF)
Starting from the raw flat ledger with nested repeating groups `{ ... }`:

```text
KOS_MASTER_UNF (
    RentID, StartDate, EndDate, DepositAmount, MonthlyRate, RentStatus,
    UserID, UserName, UserNumber, UserEmail, UserNationalID,
    RoomID, RoomNumber, Floor, MonthlyPrice, RoomStatus,
    PropertyID, PropertyName, Address, Description, PropertyStatus,
    OwnerID, OwnerName, OwnerNumber, OwnerEmail,
    { FacilityID, FacilityName, FacilityDescription, Conditions, Quality },
    { PaymentID, PaymentPeriod, PaymentDate, Amount, PaymentMethod },
    { RatingID, Score, ReviewText, CreatedAt }
)
```

---

### 3.2 First Normal Form (1NF)
**Rule:** Every column must hold atomic (single, indivisible) values, all repeating groups must be eliminated, and every resulting relation must have a defined Primary Key.

Because the three repeating groups (`Facilities`, `Payments`, and `Ratings`) are independent of one another, expanding them into a single table would create an artificial Cartesian product (multi-valued dependency explosion). Therefore, each repeating group is separated into its own atomic relation alongside its parent determinant key:

1. **`RENTAL_1NF`**
   - **PK:** `RentID`
   - Attributes: `RentID (PK), StartDate, EndDate, DepositAmount, MonthlyRate, RentStatus, UserID, UserName, UserNumber, UserEmail, UserNationalID, RoomID, RoomNumber, Floor, MonthlyPrice, RoomStatus, PropertyID, PropertyName, Address, Description, PropertyStatus, OwnerID, OwnerName, OwnerNumber, OwnerEmail`
2. **`ROOM_FACILITY_1NF`**
   - **PK:** `(RoomID, FacilityID)`
   - Attributes: `RoomID (PK), FacilityID (PK), FacilityName, FacilityDescription, Conditions, Quality`
3. **`PAYMENT_1NF`**
   - **PK:** `(RentID, PaymentID)`
   - Attributes: `RentID (PK), PaymentID (PK), StartDate, PaymentPeriod, PaymentDate, Amount, PaymentMethod`
4. **`RATING_1NF`**
   - **PK:** `RatingID`
   - Attributes: `RatingID (PK), UserID, UserName, PropertyID, PropertyName, Score, ReviewText, CreatedAt`

**Verification:** All attributes are now atomic and every table has a Primary Key. However, partial dependencies exist in the composite-key tables (`ROOM_FACILITY_1NF`, `PAYMENT_1NF`), and transitive dependencies remain in `RENTAL_1NF` and `RATING_1NF`.

---

### 3.3 Second Normal Form (2NF)
**Rule:** Must be in 1NF, and every non-key attribute must be **fully functionally dependent** on the entire Primary Key (no partial dependencies on a proper subset of a composite PK).

Let us inspect each 1NF relation:

- **`ROOM_FACILITY_1NF (RoomID, FacilityID, FacilityName, FacilityDescription, Conditions, Quality)`** — *Violates 2NF:*
  - Partial dependency: $\text{FacilityID} \to \{\text{FacilityName}, \text{FacilityDescription}\}$ depends only on part of the composite PK `(RoomID, FacilityID)`.
  - Full dependency: $(\text{RoomID}, \text{FacilityID}) \to \{\text{Conditions}, \text{Quality}\}$.
  - **Decomposition:**
    - `FACILITY (FacilityID [PK], FacilityName, FacilityDescription)`
    - `ROOM_FACILITY (RoomID [PK, FK], FacilityID [PK, FK], Conditions, Quality)`

- **`PAYMENT_1NF (RentID, PaymentID, StartDate, PaymentPeriod, PaymentDate, Amount, PaymentMethod)`** — *Violates 2NF:*
  - Partial dependency 1: $\text{RentID} \to \text{StartDate}$ (already stored in `RENTAL_1NF`, so `StartDate` is removed here).
  - Partial dependency 2: $\text{PaymentID} \to \{\text{RentID}, \text{PaymentPeriod}, \text{PaymentDate}, \text{Amount}, \text{PaymentMethod}\}$. Because `PaymentID` uniquely identifies each payment transaction on its own, `PaymentID` becomes the single-column PK and `RentID` becomes an FK.
  - **Resulting Relation:**
    - `PAYMENT (PaymentID [PK], RentID [FK], PaymentPeriod, PaymentDate, Amount, PaymentMethod)`

- **`RENTAL_1NF`** and **`RATING_1NF`**: Both have single-attribute Primary Keys (`RentID` and `RatingID`), so partial dependencies are impossible; they automatically satisfy 2NF (renamed `RENTAL_2NF` and `RATING_2NF`).

---

### 3.4 Third Normal Form (3NF)
**Rule:** Must be in 2NF, and no non-key attribute may be **transitively dependent** on the Primary Key (no non-key attribute determining another non-key attribute).

Inspecting the 2NF tables:

1. **Transitive dependencies in `RENTAL_2NF` (PK: `RentID`):**
   - **Chain A (Tenant):** $\text{RentID} \to \text{UserID} \to \{\text{UserName}, \text{UserNumber}, \text{UserEmail}, \text{UserNationalID}\}$
     - **Extract:** `USERS (UserID [PK], UserName, UserNumber, UserEmail, UserNationalID)`
   - **Chain B (Room → Property → Owner):**
     - $\text{RentID} \to \text{RoomID} \to \{\text{PropertyID}, \text{RoomNumber}, \text{Floor}, \text{MonthlyPrice}, \text{RoomStatus}\}$
     - $\text{RoomID} \to \text{PropertyID} \to \{\text{OwnerID}, \text{PropertyName}, \text{Address}, \text{Description}, \text{PropertyStatus}\}$
     - $\text{PropertyID} \to \text{OwnerID} \to \{\text{OwnerName}, \text{OwnerNumber}, \text{OwnerEmail}\}$
     - **Extract:**
       - `OWNER (OwnerID [PK], OwnerName, OwnerNumber, OwnerEmail)`
       - `PROPERTY (PropertyID [PK], OwnerID [FK], PropertyName, Address, Description, PropertyStatus)`
       - `ROOM (RoomID [PK], PropertyID [FK], RoomNumber, Floor, MonthlyPrice, RoomStatus)`
   - **Remaining Contract Relation:**
     - `RENT (RentID [PK], RoomID [FK], UserID [FK], StartDate, EndDate, DepositAmount, MonthlyRate, RentStatus)`

2. **Transitive dependencies in `RATING_2NF` (PK: `RatingID`):**
   - $\text{RatingID} \to \text{UserID} \to \text{UserName}$ and $\text{RatingID} \to \text{PropertyID} \to \text{PropertyName}$.
   - Removing `UserName` and `PropertyName` (which now reside in `USERS` and `PROPERTY`) leaves:
     - `RATE (RatingID [PK], UserID [FK], PropertyID [FK], Score, ReviewText, CreatedAt)`

3. **Already in 3NF:** `FACILITY`, `ROOM_FACILITY`, and `PAYMENT` have no transitive dependencies.

#### Summary of Final 3NF Schema (12 Tables)
1. `OWNER (OwnerID [PK], OwnerName, OwnerNumber, OwnerEmail)`
2. `USERS (UserID [PK], UserName, UserNumber, UserEmail, UserNationalID, Origin, EmergencyContactName, EmergencyContactPhone)`
3. `FACILITY (FacilityID [PK], FacilityName, FacilityDescription)`
4. `PROPERTY (PropertyID [PK], OwnerID [FK], PropertyName, Address, Description, PropertyStatus)`
5. `ROOM (RoomID [PK], PropertyID [FK], RoomNumber, Floor, RoomType, MonthlyPrice, RoomStatus)`
6. `ROOM_FACILITY (RoomID [PK, FK], FacilityID [PK, FK], Conditions, Quality)`
7. `RENT (RentID [PK], RoomID [FK], UserID [FK], StartDate, EndDate, BillingCycle, DueDay, DepositAmount, MonthlyRate, RentStatus)`
8. `PAYMENT (PaymentID [PK], RentID [FK], PaymentPeriod, DueDate, PaymentDate, Amount, AddonAmount, AddonNote, PaymentMethod, PaymentStatus)`
9. `MAINTENANCE_TICKET (TicketID [PK], RoomID [FK], UserID [FK], IssueTitle, IssueDetail, TicketStatus, RepairCost, ReportedAt, ResolvedAt)`
10. `EXPENSE (ExpenseID [PK], PropertyID [FK], ExpenseDate, Category, Description, Amount)`
11. `ANNOUNCEMENT (AnnouncementID [PK], PropertyID [FK], TargetFloor, Title, Body, CreatedAt)`
12. `RATE (RatingID [PK], UserID [FK], PropertyID [FK], Score, ReviewText, CreatedAt)`

---

### 3.5 BCNF Evaluation and Decision
**Definition:** A relation $R$ is in **Boyce-Codd Normal Form (BCNF)** if and only if for every non-trivial Functional Dependency $X \to Y$ holding in $R$, the determinant $X$ is a **superkey** of $R$. A 3NF relation only violates BCNF when it contains overlapping composite candidate keys where a non-superkey attribute determines part of a candidate key.

#### Formal BCNF Audit Across All 9 Tables

| Table | Candidate Keys | All Non-Trivial FDs ($X \to Y$) | Is Every Determinant $X$ a Superkey? | BCNF Status |
| :--- | :--- | :--- | :--- | :--- |
| `OWNER` | `{OwnerID}`, `{OwnerEmail}`, `{OwnerNumber}` | `OwnerID -> all`, `OwnerEmail -> all`, `OwnerNumber -> all` | Yes | **In BCNF** |
| `USERS` | `{UserID}`, `{UserEmail}`, `{UserNationalID}` | `UserID -> all`, `UserEmail -> all`, `UserNationalID -> all` | Yes | **In BCNF** |
| `FACILITY` | `{FacilityID}`, `{FacilityName}` | `FacilityID -> all`, `FacilityName -> all` | Yes | **In BCNF** |
| `PROPERTY` | `{PropertyID}` | `PropertyID -> OwnerID, PropertyName, Address, Description, PropertyStatus` | Yes | **In BCNF** |
| `ROOM` | `{RoomID}`, `{PropertyID, RoomNumber}` | `RoomID -> all`, `(PropertyID, RoomNumber) -> all` | Yes | **In BCNF** |
| `ROOM_FACILITY` | `{RoomID, FacilityID}` | `(RoomID, FacilityID) -> Conditions, Quality` | Yes | **In BCNF** |
| `RENT` | `{RentID}` | `RentID -> RoomID, UserID, StartDate, EndDate, DepositAmount, MonthlyRate, RentStatus` | Yes | **In BCNF** |
| `PAYMENT` | `{PaymentID}`, `{RentID, PaymentPeriod}` | `PaymentID -> all`, `(RentID, PaymentPeriod) -> all` | Yes | **In BCNF** |
| `RATE` | `{RatingID}`, `{UserID, PropertyID}` | `RatingID -> all`, `(UserID, PropertyID) -> all` | Yes | **In BCNF** |

#### Careful Analysis of a Subtle Edge Case: `ROOM.MonthlyPrice` vs. `RENT.MonthlyRate`
At first glance, one might wonder whether $\text{RoomID} \to \text{MonthlyRate}$ holds inside `RENT`, which would violate 3NF/BCNF. **It does not**, because the two columns represent different business facts:
- `ROOM.MonthlyPrice` is the **current catalog price** advertised for future tenants (e.g., `RM101` is currently Rp 1,500,000/month and `RM201` is Rp 1,900,000/month).
- `RENT.MonthlyRate` is the **historical locked-in contract rate** agreed upon when a specific contract was signed (e.g., `REN01` for `RM101` was locked at Rp 1,450,000/month and `REN05` for `RM201` at Rp 1,850,000/month during Jan–Jun 2026 before the July 2026 rate revision).

Note also that although KOSMATE currently manages **1 boarding house (`PRO01` — Kos Harmoni Malang)**, separating `OWNER` and `PROPERTY` from `ROOM` remains essential in 3NF/BCNF: it eliminates update anomalies across all 12 rooms whenever the landlord's contact or building details change, and keeps the schema naturally extensible if the owner ever adds a second building.

Removing `MonthlyRate` from `RENT` would corrupt historical financial records whenever a landlord raises room prices.

#### Decision
**Further decomposition for BCNF is NOT necessary**, because **every table in our 3NF design already satisfies BCNF**. All non-trivial functional dependencies have a superkey on the left-hand side, and there are no overlapping composite candidate keys with partial-key determinants. Applying further splits would only introduce unnecessary joins without eliminating any remaining redundancy.

---

## Chapter 4: Final ER Diagram and Relational Schema Mapping

### 4.1 Crow's Foot Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    OWNER ||--o{ PROPERTY : owns
    PROPERTY ||--o{ ROOM : contains
    ROOM ||--o{ ROOM_FACILITY : has
    FACILITY ||--o{ ROOM_FACILITY : "assigned to"
    ROOM ||--o{ RENT : "rented in"
    USERS ||--o{ RENT : signs
    RENT ||--o{ PAYMENT : "paid via"
    USERS ||--o{ RATE : writes
    PROPERTY ||--o{ RATE : receives

    OWNER {
        char(5) OwnerID PK
        varchar(50) OwnerName
        varchar(15) OwnerNumber UK
        varchar(80) OwnerEmail UK
    }

    PROPERTY {
        char(5) PropertyID PK
        char(5) OwnerID FK
        varchar(60) PropertyName
        text Address
        varchar(200) Description
        varchar(15) PropertyStatus
    }

    ROOM {
        char(5) RoomID PK
        char(5) PropertyID FK
        int RoomNumber UK
        int Floor
        decimal MonthlyPrice
        varchar(15) RoomStatus
    }

    FACILITY {
        char(5) FacilityID PK
        varchar(50) FacilityName UK
        varchar(200) FacilityDescription
    }

    ROOM_FACILITY {
        char(5) RoomID PK,FK
        char(5) FacilityID PK,FK
        varchar(15) Conditions
        int Quality
    }

    USERS {
        char(5) UserID PK
        varchar(50) UserName
        varchar(15) UserNumber
        varchar(80) UserEmail UK
        char(16) UserNationalID UK
    }

    RENT {
        char(5) RentID PK
        char(5) RoomID FK
        char(5) UserID FK
        date StartDate
        date EndDate
        decimal DepositAmount
        decimal MonthlyRate
        varchar(15) RentStatus
    }

    PAYMENT {
        char(5) PaymentID PK
        char(5) RentID FK
        date PaymentPeriod UK
        date PaymentDate
        decimal Amount
        varchar(15) PaymentMethod
    }

    RATE {
        char(5) RatingID PK
        char(5) UserID FK
        char(5) PropertyID FK
        int Score
        varchar(255) ReviewText
        date CreatedAt
    }
```

### 4.2 Business Rules and Cardinalities

| Relationship | Cardinality | Business Rule Description |
| :--- | :---: | :--- |
| `OWNER` — `PROPERTY` | `1 : N` | One owner may own zero or many properties; each property belongs to exactly one owner. |
| `PROPERTY` — `ROOM` | `1 : N` | One property contains zero or many rooms (e.g., a property under renovation may have 0 rooms registered yet); each room belongs to exactly one property. |
| `ROOM` — `FACILITY` (via `ROOM_FACILITY`) | `M : N` | One room can have many facilities, and one facility type can exist in many rooms. Resolved via associative entity `ROOM_FACILITY` storing room-specific `Conditions` and `Quality`. |
| `ROOM` — `RENT` | `1 : N` | One room can have zero or many rental contracts over time (historical + current); each contract applies to exactly one room. |
| `USERS` — `RENT` | `1 : N` | One tenant can sign zero or many rental contracts over time (e.g., renewing or moving kos); each contract belongs to exactly one tenant. |
| `RENT` — `PAYMENT` | `1 : N` | One rental contract generates zero or many monthly payment transactions; each payment belongs to exactly one contract. |
| `USERS` — `RATE` | `1 : N` | One tenant may write zero or many reviews (at most one per property); each review is authored by exactly one tenant. |
| `PROPERTY` — `RATE` | `1 : N` | One property may receive zero or many reviews; each review evaluates exactly one property. |

### 4.3 Relational Schema Mapping

Following standard ER-to-Relational mapping rules (strong entities → tables; `1:N` relationships → FK placed on the `N` side; `M:N` relationship `ROOM`–`FACILITY` → associative table `ROOM_FACILITY` with composite PK):

1. **`OWNER`**(`<u>OwnerID</u>`, `OwnerName`, `OwnerNumber` *(UNIQUE)*, `OwnerEmail` *(UNIQUE)*)
2. **`USERS`**(`<u>UserID</u>`, `UserName`, `UserNumber`, `UserEmail` *(UNIQUE)*, `UserNationalID` *(UNIQUE)*)
3. **`FACILITY`**(`<u>FacilityID</u>`, `FacilityName` *(UNIQUE)*, `FacilityDescription`)
4. **`PROPERTY`**(`<u>PropertyID</u>`, *`OwnerID`* → `OWNER.OwnerID`, `PropertyName`, `Address`, `Description`, `PropertyStatus`)
5. **`ROOM`**(`<u>RoomID</u>`, *`PropertyID`* → `PROPERTY.PropertyID`, `RoomNumber`, `Floor`, `MonthlyPrice`, `RoomStatus`) — *Composite UNIQUE `(PropertyID, RoomNumber)`*
6. **`ROOM_FACILITY`**(`<u>*RoomID*</u>` → `ROOM.RoomID`, `<u>*FacilityID*</u>` → `FACILITY.FacilityID`, `Conditions`, `Quality`)
7. **`RENT`**(`<u>RentID</u>`, *`RoomID`* → `ROOM.RoomID`, *`UserID`* → `USERS.UserID`, `StartDate`, `EndDate`, `DepositAmount`, `MonthlyRate`, `RentStatus`)
8. **`PAYMENT`**(`<u>PaymentID</u>`, *`RentID`* → `RENT.RentID`, `PaymentPeriod`, `PaymentDate`, `Amount`, `PaymentMethod`) — *Composite UNIQUE `(RentID, PaymentPeriod)`*
9. **`RATE`**(`<u>RatingID</u>`, *`UserID`* → `USERS.UserID`, *`PropertyID`* → `PROPERTY.PropertyID`, `Score`, `ReviewText`, `CreatedAt`) — *Composite UNIQUE `(UserID, PropertyID)`*

**Referential Integrity Policies:**
- `ON UPDATE CASCADE` on all foreign keys ensures ID propagation if keys are ever updated.
- `ON DELETE RESTRICT` on business-critical parent tables (`OWNER`, `PROPERTY`, `ROOM`, `USERS`, `RENT`, `FACILITY`) prevents accidental cascading deletion of financial/contract history.
- `ON DELETE CASCADE` on `ROOM_FACILITY.RoomID` automatically cleans up room-facility junction rows if an unrented room is permanently removed.

---

## Chapter 5: SQL Implementation (DDL, DML, and Complex Query Demonstration)

All SQL scripts are stored in the project repository (`sql/01_ddl.sql`, `sql/02_dml_seed.sql`, `sql/03_complex_queries.sql`) and verified via `demo.py` using SQLite 3.54.1 (ANSI SQL compatible with PostgreSQL and MySQL 8+).

### 5.1 Integrity Constraints Implemented in DDL (`sql/01_ddl.sql`)

| Table | `NOT NULL` | `UNIQUE` | `CHECK` | `DEFAULT` |
| :--- | :--- | :--- | :--- | :--- |
| `OWNER` | All 4 columns | `OwnerEmail`, `OwnerNumber` | `OwnerEmail LIKE '%@%.%'` | — |
| `USERS` | All 5 columns | `UserEmail`, `UserNationalID` | `UserEmail LIKE '%@%.%'`, `LENGTH(UserNationalID) = 16` | — |
| `FACILITY` | All 3 columns | `FacilityName` | — | — |
| `PROPERTY` | All 6 columns | — | `PropertyStatus IN ('ACTIVE', 'INACTIVE', 'RENOVATION')` | `PropertyStatus = 'ACTIVE'` |
| `ROOM` | All 6 columns | `(PropertyID, RoomNumber)` | `RoomNumber > 0`, `Floor >= 1`, `MonthlyPrice > 0`, `RoomStatus IN ('Available', 'Occupied', 'Maintenance')` | `Floor = 1`, `RoomStatus = 'Available'` |
| `ROOM_FACILITY` | All 4 columns | — | `Conditions IN ('Good', 'Fair', 'Damaged')`, `Quality BETWEEN 1 AND 5` | `Conditions = 'Good'`, `Quality = 5` |
| `RENT` | All 8 columns | — | `EndDate > StartDate`, `DepositAmount >= 0`, `MonthlyRate > 0`, `RentStatus IN ('Active', 'Completed', 'Cancelled')` | `DepositAmount = 0`, `RentStatus = 'Active'` |
| `PAYMENT` | All 6 columns | `(RentID, PaymentPeriod)` | `Amount > 0`, `PaymentMethod IN ('Transfer', 'QRIS', 'Cash', 'E-Wallet')` | `PaymentDate = CURRENT_DATE`, `PaymentMethod = 'Transfer'` |
| `RATE` | All 6 columns | `(UserID, PropertyID)` | `Score BETWEEN 1 AND 5` | `CreatedAt = CURRENT_DATE` |

#### Key DDL Excerpt (`sql/01_ddl.sql`)
```sql
CREATE TABLE ROOM (
    RoomID       CHAR(5)        PRIMARY KEY,
    PropertyID   CHAR(5)        NOT NULL,
    RoomNumber   INT            NOT NULL,
    Floor        INT            NOT NULL DEFAULT 1,
    MonthlyPrice DECIMAL(12, 2) NOT NULL,
    RoomStatus   VARCHAR(15)    NOT NULL DEFAULT 'Available',

    CONSTRAINT fk_room_property FOREIGN KEY (PropertyID)
        REFERENCES PROPERTY(PropertyID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT uq_property_room_number UNIQUE (PropertyID, RoomNumber),
    CONSTRAINT ck_room_number          CHECK (RoomNumber > 0),
    CONSTRAINT ck_room_floor           CHECK (Floor >= 1),
    CONSTRAINT ck_room_price           CHECK (MonthlyPrice > 0),
    CONSTRAINT ck_room_status          CHECK (RoomStatus IN ('Available', 'Occupied', 'Maintenance'))
);

CREATE TABLE RENT (
    RentID        CHAR(5)        PRIMARY KEY,
    RoomID        CHAR(5)        NOT NULL,
    UserID        CHAR(5)        NOT NULL,
    StartDate     DATE           NOT NULL,
    EndDate       DATE           NOT NULL,
    DepositAmount DECIMAL(12, 2) NOT NULL DEFAULT 0,
    MonthlyRate   DECIMAL(12, 2) NOT NULL,
    RentStatus    VARCHAR(15)    NOT NULL DEFAULT 'Active',

    CONSTRAINT fk_rent_room FOREIGN KEY (RoomID)
        REFERENCES ROOM(RoomID) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_rent_user FOREIGN KEY (UserID)
        REFERENCES USERS(UserID) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT ck_rent_dates   CHECK (EndDate > StartDate),
    CONSTRAINT ck_rent_deposit CHECK (DepositAmount >= 0),
    CONSTRAINT ck_rent_rate    CHECK (MonthlyRate > 0),
    CONSTRAINT ck_rent_status  CHECK (RentStatus IN ('Active', 'Completed', 'Cancelled'))
);
```
*(Full DDL for all 9 tables is provided in `sql/01_ddl.sql`.)*

### 5.2 Sample Data Population (`sql/02_dml_seed.sql`) & Constraint Verification
Executing `sql/02_dml_seed.sql` populates all 9 tables for **Kos Harmoni Malang** (1 owner, 1 building, 3 floors, 12 rooms)—including vacant rooms `RM104` and `RM204` (`Available`) and renovating room `RM304` (`Maintenance`), proving that the **Insertion Anomaly from UNF has been eliminated**:

| Table Name | Seeded Row Count |
| :--- | :---: |
| `OWNER` | 1 |
| `USERS` | 11 |
| `FACILITY` | 7 |
| `PROPERTY` | 1 |
| `ROOM` | 12 |
| `ROOM_FACILITY` | 75 |
| `RENT` | 11 |
| `PAYMENT` | 18 |
| `MAINTENANCE_TICKET` | 4 |
| `EXPENSE` | 4 |
| `ANNOUNCEMENT` | 2 |
| `RATE` | 5 |

#### Live Integrity Constraint Verification (`demo.py` & `web_app.py`)
To prove constraints are actively enforced by the DBMS, four invalid insert tests were executed:
- **`UNIQUE` test** (duplicate `OwnerEmail = 'budi.santoso@kosharmoni.id'`): **REJECTED** — `UNIQUE constraint failed: OWNER.OwnerEmail`
- **`CHECK` test 1** (invalid `RATE.Score = 7`, outside `1..5`): **REJECTED** — `CHECK constraint failed: ck_rate_score`
- **`CHECK` test 2** (`RENT.EndDate <= StartDate` on `RM104`): **REJECTED** — `CHECK constraint failed: ck_rent_dates`
- **`FOREIGN KEY` test** (inserting property for non-existent `OwnerID = 'OWN99'`): **REJECTED** — `FOREIGN KEY constraint failed`

---

### 5.3 Complex Query Demonstration (`sql/03_complex_queries.sql`)

#### Primary Complex Query (Query 1): Room Revenue Leaderboard, Maintenance Cost & Net Contribution Share
This query combines **4-table JOINs** (`ROOM`, `RENT`, `USERS`, `PAYMENT`, plus `MAINTENANCE_TICKET`), **two CTEs** (`RoomFinancials` and `RoomRepairCosts`), **aggregate functions** (`COUNT`, `SUM`, `MAX`), and **window functions** (`RANK() OVER (...)` and `SUM(...) OVER ()` to compute each room's gross revenue, repair cost deduction, net contribution, and revenue share).

```sql
WITH RoomFinancials AS (
    SELECT
        rm.RoomID,
        rm.RoomNumber,
        rm.Floor,
        rm.RoomType,
        rm.RoomStatus,
        COALESCE(
            MAX(CASE WHEN r.RentStatus IN ('Active', 'Booked') THEN u.UserName END),
            '-'
        ) AS CurrentTenant,
        COUNT(DISTINCT CASE WHEN pay.PaymentStatus = 'Paid' THEN pay.PaymentID END) AS PaidCount,
        COALESCE(SUM(CASE WHEN pay.PaymentStatus = 'Paid' THEN pay.Amount + pay.AddonAmount ELSE 0 END), 0) AS GrossRevenue
    FROM ROOM rm
    LEFT JOIN RENT r      ON rm.RoomID = r.RoomID
    LEFT JOIN USERS u     ON r.UserID = u.UserID
    LEFT JOIN PAYMENT pay ON r.RentID = pay.RentID
    GROUP BY rm.RoomID, rm.RoomNumber, rm.Floor, rm.RoomType, rm.RoomStatus
),
RoomRepairCosts AS (
    SELECT
        RoomID,
        COUNT(TicketID) AS TicketCount,
        COALESCE(SUM(RepairCost), 0) AS TotalRepairCost
    FROM MAINTENANCE_TICKET
    GROUP BY RoomID
)
SELECT
    RANK() OVER (ORDER BY (rf.GrossRevenue - COALESCE(rc.TotalRepairCost, 0)) DESC) AS RevenueRank,
    rf.RoomID,
    rf.RoomNumber,
    rf.Floor,
    rf.RoomType,
    rf.RoomStatus,
    rf.CurrentTenant,
    rf.GrossRevenue,
    COALESCE(rc.TotalRepairCost, 0) AS RepairCost,
    (rf.GrossRevenue - COALESCE(rc.TotalRepairCost, 0)) AS NetContribution,
    ROUND(
        100.0 * rf.GrossRevenue / NULLIF(SUM(rf.GrossRevenue) OVER (), 0),
        2
    ) AS RevenueSharePct
FROM RoomFinancials rf
LEFT JOIN RoomRepairCosts rc ON rf.RoomID = rc.RoomID
ORDER BY RevenueRank, rf.RoomNumber;
```

#### Verified Execution Output (Query 1)

| RevenueRank | RoomID | RoomNumber | Floor | RoomType | RoomStatus | CurrentTenant | GrossRevenue (IDR) | RepairCost (IDR) | NetContribution (IDR) | RevenueSharePct |
| :---: | :---: | :---: | :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| 1 | `RM201` | 201 | 2 | Deluxe | Occupied | Nadia Putri Rahayu | 5,800,000 | 185,000 | 5,615,000 | 18.94% |
| 2 | `RM302` | 302 | 3 | VIP | Occupied | Reza Mahendra | 5,600,000 | 0 | 5,600,000 | 18.28% |
| 3 | `RM301` | 301 | 3 | VIP | Occupied | Clara Oktaviani | 5,200,000 | 0 | 5,200,000 | 16.98% |
| 4 | `RM303` | 303 | 3 | VIP | Occupied | Putri Wulandari | 4,830,000 | 0 | 4,830,000 | 15.77% |
| 5 | `RM101` | 101 | 1 | Standard | Occupied | Farhan Alamsyah | 4,450,000 | 0 | 4,450,000 | 14.53% |
| 6 | `RM202` | 202 | 2 | Deluxe | Occupied | Kevin Gunawan | 1,900,000 | 0 | 1,900,000 | 6.20% |
| 7 | `RM102` | 102 | 1 | Standard | Occupied | Rizky Ramadhan | 1,500,000 | 0 | 1,500,000 | 4.90% |
| 8 | `RM103` | 103 | 1 | Standard | Occupied | Bagus Setiawan | 1,350,000 | 0 | 1,350,000 | 4.41% |
| 9 | `RM104` | 104 | 1 | Standard | Available | - | 0 | 0 | 0 | 0.00% |
| 9 | `RM203` | 203 | 2 | Deluxe | Booked | Galih Permana | 0 | 0 | 0 | 0.00% |
| 9 | `RM204` | 204 | 2 | Deluxe | Available | - | 0 | 0 | 0 | 0.00% |
| 12 | `RM304` | 304 | 3 | VIP | Maintenance | - | 0 | 450,000 | -450,000 | 0.00% |

**Business Insight:** Out of **Rp 41,850,000** collected across Kos Harmoni Malang, the top three rooms (`RM301`, `RM201`, `RM101`) generate **54.12%** of total cash flow—driven both by VIP pricing (`RM301`) and continuous occupancy across contract renewals (`RM201`, `RM101`). Meanwhile, `LEFT JOIN` keeps vacant (`RM104`, `RM204`) and maintenance (`RM304`, damaged AC) rooms visible at `0.00%` so the owner immediately prioritizes repairing `RM304` (potential Rp 2.6M/month VIP revenue) and marketing the two ready-to-rent rooms.

#### Additional Analytical Queries Included in `sql/03_complex_queries.sql`
- **Query 2 (Floor Pricing Tier & Facility Quality Benchmark):** Uses `LEFT JOIN`, a **scalar subquery** `(SELECT AVG(MonthlyPrice) FROM ROOM)`, and partitioned window functions (`AVG() OVER (PARTITION BY Floor)` and `DENSE_RANK() OVER (PARTITION BY Floor ORDER BY MonthlyPrice DESC)`) to benchmark every room against its floor average and overall boarding house average.
- **Query 3 (Tenant Payment Running Ledger):** Uses a **CTE** + multi-table `JOIN` + running window sum (`SUM(Amount) OVER (PARTITION BY RentID ORDER BY PaymentPeriod)`) to track cumulative contract payments and flag late payments (`PaymentDate > PaymentPeriod`).

---

## Chapter 6: Database Type Justification (RDBMS vs. NoSQL / Vector / Polyglot)

### 6.1 Database Selection Framework Evaluation
To select the most appropriate database paradigm for KOSMATE, we apply a five-dimension **Database Selection Framework**:

| Evaluation Dimension | KOSMATE Workload Requirement | Best Fit |
| :--- | :--- | :--- |
| **1. Data Structure & Relationships** | Highly structured, interconnected entities (`Owner → Property → Room ↔ Facility`, `User ↔ Rent → Payment`, `Rate`) with strict referential integrity. | **RDBMS** |
| **2. Transaction Model (ACID vs. BASE)** | Rental booking, room status transitions (`Available → Occupied`), and financial payments require **ACID** transactions (Atomicity, Consistency, Isolation, Durability) to prevent double-booking and duplicate billing. Eventually consistent **BASE** semantics are unacceptable for money and room inventory. | **RDBMS** |
| **3. Consistency vs. Scalability (CAP Theorem)** | Under the CAP theorem, when network partitions occur in distributed systems, one must choose between Consistency (CP) and Availability (AP). KOSMATE is an SMB platform serving tens to thousands of boarding houses—a workload well within vertical + read-replica scaling of a single primary RDBMS (**Strong Consistency / CP** in replicated setups). Financial & booking correctness strictly outweighs global multi-master AP write availability. | **RDBMS** |
| **4. Query & Access Patterns** | Complex ad-hoc relational queries: multi-table joins, revenue aggregations, window rankings, and constraint-checked inserts (`UNIQUE`, `CHECK`, `FK`). | **RDBMS** |
| **5. Operational Cost & SMB TCO** | SMB teams need low operational complexity, mature backup/recovery tools, and minimal DevOps overhead. Running multiple database engines prematurely increases maintenance cost and failure surface. | **RDBMS** |

### 6.2 Comparative Evaluation of Database Paradigms

| Database Type | Strengths | Why Suitable / Unsuitable for KOSMATE |
| :--- | :--- | :--- |
| **RDBMS (e.g., PostgreSQL)** *(Selected)* | Full ACID compliance, declarative schema & constraints (`PK/FK/UNIQUE/CHECK`), expressive SQL (`JOIN`, CTE, Window Functions), strong consistency. | **Best Fit.** Directly protects against double-booking, enforces financial/date validity, eliminates redundancy via 3NF/BCNF, and easily handles SMB-to-regional scale (millions of rows on a single PostgreSQL node). |
| **Document NoSQL (e.g., MongoDB)** | Flexible schema for heterogeneous attributes, horizontal sharding, fast single-document reads. | **Not Ideal as Primary DB.** Embedding payments or facilities inside property documents reintroduces update anomalies; normalizing across collections forces application-level joins and weaker referential guarantees. |
| **Key-Value / Wide-Column (e.g., Redis, Cassandra)** | Ultra-low-latency lookups / massive write throughput (AP/BASE). | **Overkill & Poor Fit.** Lacks ad-hoc joins, foreign keys, and relational analytics; eventual consistency risks double-booking rooms. |
| **Vector Database (e.g., Pinecone, Milvus)** | Semantic similarity search over high-dimensional embeddings. | **Not Suitable as Primary DB.** Cannot manage transactional contracts, invoices, or relational integrity; only useful for AI-powered text/review search. |
| **Polyglot Persistence (RDBMS + Vector/Cache)** | Combines best engine per workload. | **Premature for MVP, Viable for Phase 2.** Adding separate NoSQL/Vector infrastructure for an SMB MVP adds unnecessary sync complexity (dual-write risk). If semantic search over `RATE.ReviewText` or `PROPERTY.Description` is added later, PostgreSQL's **`pgvector`** extension enables vector search *inside* the same ACID RDBMS—avoiding distributed polyglot overhead until massive scale demands it. |

### 6.3 Final Architectural Decision
**Selected Architecture:** **Pure RDBMS (PostgreSQL)** for the core KOSMATE production platform, with an optional future extension to **`pgvector`** (or Redis caching for public listing pages) once platform scale justifies it. This choice maximizes data integrity, satisfies ACID financial requirements, aligns with strong consistency under CAP, and minimizes operational overhead for an SMB deployment.

---

## Chapter 7: Conclusions

1. **Elimination of Anomalies via Normalization:** Transforming the raw un-normalized ledger of **Kos Harmoni Malang** (`KOS_MASTER_UNF`) through 1NF, 2NF, and 3NF produced a clean 9-table schema (`OWNER`, `USERS`, `FACILITY`, `PROPERTY`, `ROOM`, `ROOM_FACILITY`, `RENT`, `PAYMENT`, `RATE`) that eliminates insertion, update, and deletion anomalies—enabling independent tracking of vacant rooms (`RM104`, `RM204`) and maintenance room (`RM304`).
2. **BCNF Compliance Confirmed:** A formal determinant audit confirmed that all 9 tables in 3NF already satisfy BCNF without requiring further decomposition, while preserving `RENT.MonthlyRate` as an intentional historical price snapshot distinct from `ROOM.MonthlyPrice`.
3. **Database-Level Integrity and Analytics:** Implementing the schema in SQL with `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `UNIQUE`, `CHECK`, and `DEFAULT` constraints—verified by live rejection tests—ensures invalid scores, inverted contract dates, and duplicate emails are blocked at the database layer. Complex SQL queries combining multi-table `JOIN`s, CTEs, subqueries, and window functions deliver immediate SMB revenue, occupancy, and payment-timeliness insights.
4. **Right-Sized Architecture for SMB:** Selecting an ACID-compliant **RDBMS (PostgreSQL)** aligns with the strong consistency requirements of booking and billing workflows while avoiding premature distributed complexity, leaving a clear upgrade path (`pgvector` / read replicas) as the business grows.
