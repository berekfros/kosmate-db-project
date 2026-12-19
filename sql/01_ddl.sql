-- =============================================================================
-- KOSMATE (Kos Management System - Kos Harmoni Malang)
-- Data Definition Language (DDL) — 3NF & BCNF Verified
-- Supports all Bapak Kost operational needs: Rooms/Booking, Tenants/Emergency
-- Contacts, Payments/Add-ons/Verification, Maintenance Tickets, Announcements,
-- Operational Expenses, and Tenant Reviews.
-- =============================================================================

DROP TABLE IF EXISTS ANNOUNCEMENT;
DROP TABLE IF EXISTS EXPENSE;
DROP TABLE IF EXISTS MAINTENANCE_TICKET;
DROP TABLE IF EXISTS PAYMENT;
DROP TABLE IF EXISTS RATE;
DROP TABLE IF EXISTS RENT;
DROP TABLE IF EXISTS ROOM_FACILITY;
DROP TABLE IF EXISTS ROOM;
DROP TABLE IF EXISTS PROPERTY;
DROP TABLE IF EXISTS FACILITY;
DROP TABLE IF EXISTS USERS;
DROP TABLE IF EXISTS OWNER;

-- 1. OWNER: Pemilik kost
CREATE TABLE OWNER (
    OwnerID     CHAR(5)      PRIMARY KEY,
    OwnerName   VARCHAR(50)  NOT NULL,
    OwnerNumber VARCHAR(15)  NOT NULL,
    OwnerEmail  VARCHAR(80)  NOT NULL,

    CONSTRAINT uq_owner_email  UNIQUE (OwnerEmail),
    CONSTRAINT uq_owner_number UNIQUE (OwnerNumber),
    CONSTRAINT ck_owner_email  CHECK (OwnerEmail LIKE '%@%.%')
);

-- 2. USERS: Data penghuni (termasuk asal kampus/kerja & kontak darurat ortu/wali)
CREATE TABLE USERS (
    UserID                CHAR(5)      PRIMARY KEY,
    UserName              VARCHAR(60)  NOT NULL,
    UserNumber            VARCHAR(15)  NOT NULL,
    UserEmail             VARCHAR(80)  NOT NULL,
    UserNationalID        CHAR(16)     NOT NULL,
    Province              VARCHAR(60)  NOT NULL DEFAULT '-',
    City                  VARCHAR(60)  NOT NULL DEFAULT '-',
    AddressDetail         VARCHAR(200) NOT NULL DEFAULT '-',
    EmergencyContactName  VARCHAR(60)  NOT NULL,
    EmergencyContactPhone VARCHAR(15)  NOT NULL,

    CONSTRAINT uq_users_email       UNIQUE (UserEmail),
    CONSTRAINT uq_users_national_id UNIQUE (UserNationalID),
    CONSTRAINT ck_users_email       CHECK (UserEmail LIKE '%@%.%'),
    CONSTRAINT ck_users_nik_len     CHECK (LENGTH(UserNationalID) = 16)
);

-- 3. FACILITY: Katalog master fasilitas kamar
CREATE TABLE FACILITY (
    FacilityID          CHAR(5)      PRIMARY KEY,
    FacilityName        VARCHAR(50)  NOT NULL,
    FacilityDescription VARCHAR(200) NOT NULL,

    CONSTRAINT uq_facility_name UNIQUE (FacilityName)
);

-- 4. PROPERTY: Profil 1 bangunan kost (Kos Harmoni Malang)
CREATE TABLE PROPERTY (
    PropertyID     CHAR(5)      PRIMARY KEY,
    OwnerID        CHAR(5)      NOT NULL,
    PropertyName   VARCHAR(60)  NOT NULL,
    Address        TEXT         NOT NULL,
    Description    VARCHAR(200) NOT NULL,
    PropertyStatus VARCHAR(15)  NOT NULL DEFAULT 'ACTIVE',

    CONSTRAINT fk_property_owner FOREIGN KEY (OwnerID)
        REFERENCES OWNER(OwnerID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT ck_property_status CHECK (PropertyStatus IN ('ACTIVE', 'INACTIVE', 'RENOVATION'))
);

-- 5. ROOM: Kamar kost (Available, Occupied, Maintenance, Booked)
CREATE TABLE ROOM (
    RoomID       CHAR(5)        PRIMARY KEY,
    PropertyID   CHAR(5)        NOT NULL,
    RoomNumber   INT            NOT NULL,
    Floor        INT            NOT NULL DEFAULT 1,
    RoomType     VARCHAR(20)    NOT NULL DEFAULT 'Standard',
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
    CONSTRAINT ck_room_status          CHECK (RoomStatus IN ('Available', 'Occupied', 'Maintenance', 'Booked'))
);

-- 6. ROOM_FACILITY: Relasi M:N kamar & fasilitas beserta kondisi/kualitas
CREATE TABLE ROOM_FACILITY (
    RoomID     CHAR(5)     NOT NULL,
    FacilityID CHAR(5)     NOT NULL,
    Conditions VARCHAR(15) NOT NULL DEFAULT 'Good',
    Quality    INT         NOT NULL DEFAULT 5,

    PRIMARY KEY (RoomID, FacilityID),

    CONSTRAINT fk_rf_room FOREIGN KEY (RoomID)
        REFERENCES ROOM(RoomID)
        ON UPDATE CASCADE
        ON DELETE CASCADE,
    CONSTRAINT fk_rf_facility FOREIGN KEY (FacilityID)
        REFERENCES FACILITY(FacilityID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT ck_rf_conditions CHECK (Conditions IN ('Good', 'Fair', 'Damaged')),
    CONSTRAINT ck_rf_quality    CHECK (Quality BETWEEN 1 AND 5)
);

-- 7. RENT: Kontrak sewa & booking DP calon penghuni (Active, Booked, Completed, Cancelled)
CREATE TABLE RENT (
    RentID        CHAR(5)        PRIMARY KEY,
    RoomID        CHAR(5)        NOT NULL,
    UserID        CHAR(5)        NOT NULL,
    StartDate     DATE           NOT NULL,
    EndDate       DATE           NOT NULL,
    BillingCycle  VARCHAR(15)    NOT NULL DEFAULT 'Bulanan',
    BillingMonths INT            NOT NULL DEFAULT 1,
    DueDay        INT            NOT NULL DEFAULT 5,
    DepositAmount DECIMAL(12, 2) NOT NULL DEFAULT 0,
    MonthlyRate   DECIMAL(12, 2) NOT NULL,
    RentStatus    VARCHAR(15)    NOT NULL DEFAULT 'Active',

    CONSTRAINT fk_rent_room FOREIGN KEY (RoomID)
        REFERENCES ROOM(RoomID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_rent_user FOREIGN KEY (UserID)
        REFERENCES USERS(UserID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT ck_rent_dates   CHECK (EndDate > StartDate),
    CONSTRAINT ck_rent_cycle          CHECK (BillingCycle IN ('Bulanan', 'Tahunan')),
    CONSTRAINT ck_rent_billing_months CHECK (BillingMonths BETWEEN 1 AND 12),
    CONSTRAINT ck_rent_dueday  CHECK (DueDay BETWEEN 1 AND 28),
    CONSTRAINT ck_rent_deposit CHECK (DepositAmount >= 0),
    CONSTRAINT ck_rent_rate    CHECK (MonthlyRate > 0),
    CONSTRAINT ck_rent_status  CHECK (RentStatus IN ('Active', 'Booked', 'Completed', 'Cancelled'))
);

-- 8. PAYMENT: Tagihan & pembayaran bulanan (termasuk Add-on & Status Verifikasi)
CREATE TABLE PAYMENT (
    PaymentID     CHAR(5)        PRIMARY KEY,
    RentID        CHAR(5)        NOT NULL,
    PaymentPeriod DATE           NOT NULL,
    MonthsCovered INT            NOT NULL DEFAULT 1,
    DueDate       DATE           NOT NULL,
    PaymentDate   DATE,
    Amount        DECIMAL(12, 2) NOT NULL,
    AddonAmount   DECIMAL(12, 2) NOT NULL DEFAULT 0,
    AddonNote     VARCHAR(120)   NOT NULL DEFAULT '-',
    PaymentMethod VARCHAR(15)    NOT NULL DEFAULT 'Transfer',
    PaymentStatus VARCHAR(15)    NOT NULL DEFAULT 'Paid',

    CONSTRAINT fk_payment_rent FOREIGN KEY (RentID)
        REFERENCES RENT(RentID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT uq_rent_period            UNIQUE (RentID, PaymentPeriod),
    CONSTRAINT ck_payment_months_covered CHECK (MonthsCovered BETWEEN 1 AND 12),
    CONSTRAINT ck_payment_amount CHECK (Amount > 0),
    CONSTRAINT ck_payment_addon  CHECK (AddonAmount >= 0),
    CONSTRAINT ck_payment_method CHECK (PaymentMethod IN ('Transfer', 'QRIS', 'Cash', 'E-Wallet')),
    CONSTRAINT ck_payment_status CHECK (PaymentStatus IN ('Paid', 'Pending', 'Overdue'))
);

-- 9. MAINTENANCE_TICKET: Laporan kerusakan/keluhan kamar & biaya perbaikan
CREATE TABLE MAINTENANCE_TICKET (
    TicketID     CHAR(5)        PRIMARY KEY,
    RoomID       CHAR(5)        NOT NULL,
    UserID       CHAR(5),
    IssueTitle   VARCHAR(80)    NOT NULL,
    IssueDetail  VARCHAR(255)   NOT NULL,
    TicketStatus VARCHAR(15)    NOT NULL DEFAULT 'Menunggu',
    RepairCost   DECIMAL(12, 2) NOT NULL DEFAULT 0,
    ReportedAt   DATE           NOT NULL DEFAULT CURRENT_DATE,
    ResolvedAt   DATE,

    CONSTRAINT fk_ticket_room FOREIGN KEY (RoomID)
        REFERENCES ROOM(RoomID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_ticket_user FOREIGN KEY (UserID)
        REFERENCES USERS(UserID)
        ON UPDATE CASCADE
        ON DELETE SET NULL,
    CONSTRAINT ck_ticket_status CHECK (TicketStatus IN ('Menunggu', 'Diproses', 'Selesai')),
    CONSTRAINT ck_ticket_cost   CHECK (RepairCost >= 0)
);

-- 10. EXPENSE: Pengeluaran operasional kost (listrik, PDAM, WiFi, gaji penjaga)
CREATE TABLE EXPENSE (
    ExpenseID   CHAR(5)        PRIMARY KEY,
    PropertyID  CHAR(5)        NOT NULL,
    ExpenseDate DATE           NOT NULL DEFAULT CURRENT_DATE,
    Category    VARCHAR(30)    NOT NULL,
    Description VARCHAR(160)   NOT NULL,
    Amount      DECIMAL(12, 2) NOT NULL,

    CONSTRAINT fk_expense_property FOREIGN KEY (PropertyID)
        REFERENCES PROPERTY(PropertyID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT ck_expense_amount CHECK (Amount > 0)
);

-- 11. ANNOUNCEMENT: Papan pengumuman untuk semua penghuni atau lantai tertentu
CREATE TABLE ANNOUNCEMENT (
    AnnouncementID CHAR(5)      PRIMARY KEY,
    PropertyID     CHAR(5)      NOT NULL,
    TargetFloor    INT,         -- NULL = Semua Penghuni, 1/2/3 = Lantai tertentu
    Title          VARCHAR(80)  NOT NULL,
    Body           TEXT         NOT NULL,
    CreatedAt      DATE         NOT NULL DEFAULT CURRENT_DATE,

    CONSTRAINT fk_ann_property FOREIGN KEY (PropertyID)
        REFERENCES PROPERTY(PropertyID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT ck_ann_floor CHECK (TargetFloor IS NULL OR TargetFloor >= 1)
);

-- 12. RATE: Ulasan & rating penghuni
CREATE TABLE RATE (
    RatingID   CHAR(5)      PRIMARY KEY,
    UserID     CHAR(5)      NOT NULL,
    PropertyID CHAR(5)      NOT NULL,
    Score      INT          NOT NULL,
    ReviewText VARCHAR(255) NOT NULL,
    CreatedAt  DATE         NOT NULL DEFAULT CURRENT_DATE,

    CONSTRAINT fk_rate_user FOREIGN KEY (UserID)
        REFERENCES USERS(UserID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT fk_rate_property FOREIGN KEY (PropertyID)
        REFERENCES PROPERTY(PropertyID)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    CONSTRAINT uq_user_property_rating UNIQUE (UserID, PropertyID),
    CONSTRAINT ck_rate_score           CHECK (Score BETWEEN 1 AND 5)
);
