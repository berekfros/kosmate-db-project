-- =============================================================================
-- KOSMATE (Kos Harmoni Malang) - Complex Analytical Queries
-- 100% ANSI SQL compatible with PostgreSQL 14+ and SQLite 3
-- Demonstrates JOIN + CTE / Subquery + Aggregate & Window Functions
-- =============================================================================

-- -----------------------------------------------------------------------------
-- QUERY 1 (Primary Complex Query):
-- Room Revenue Leaderboard, Maintenance Cost & Net Contribution Share
-- Combines: Multi-table JOINs, Two CTEs (RoomFinancials & RoomRepairCosts),
--           Aggregates (COUNT, SUM, MAX), and Window Functions
--           (RANK() OVER, SUM() OVER for revenue share %).
-- -----------------------------------------------------------------------------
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
    RANK() OVER (ORDER BY (rf.GrossRevenue - COALESCE(rc.TotalRepairCost, 0)) DESC) AS "RevenueRank",
    rf.RoomID AS "RoomID",
    rf.RoomNumber AS "RoomNumber",
    rf.Floor AS "Floor",
    rf.RoomType AS "RoomType",
    rf.RoomStatus AS "RoomStatus",
    rf.CurrentTenant AS "CurrentTenant",
    rf.GrossRevenue AS "GrossRevenue",
    COALESCE(rc.TotalRepairCost, 0) AS "RepairCost",
    (rf.GrossRevenue - COALESCE(rc.TotalRepairCost, 0)) AS "NetContribution",
    ROUND(
        CAST(100.0 * rf.GrossRevenue / NULLIF(SUM(rf.GrossRevenue) OVER (), 0) AS NUMERIC),
        2
    ) AS "RevenueSharePct"
FROM RoomFinancials rf
LEFT JOIN RoomRepairCosts rc ON rf.RoomID = rc.RoomID
ORDER BY "RevenueRank", rf.RoomNumber;


-- -----------------------------------------------------------------------------
-- QUERY 2:
-- Floor Pricing Tier & Facility Quality Benchmark
-- Combines: JOIN, Scalar Subquery (overall kos avg price), Aggregates,
--           and Partitioned Window Functions (AVG() OVER, DENSE_RANK() OVER).
-- -----------------------------------------------------------------------------
SELECT
    rm.Floor AS "Floor",
    rm.RoomID AS "RoomID",
    rm.RoomNumber AS "RoomNumber",
    rm.RoomType AS "RoomType",
    rm.RoomStatus AS "RoomStatus",
    rm.MonthlyPrice AS "MonthlyPrice",
    ROUND(CAST(AVG(rm.MonthlyPrice) OVER (PARTITION BY rm.Floor) AS NUMERIC), 2) AS "FloorAvgPrice",
    DENSE_RANK() OVER (PARTITION BY rm.Floor ORDER BY rm.MonthlyPrice DESC) AS "FloorPriceRank",
    COUNT(rf.FacilityID) AS "FacilityCount",
    ROUND(AVG(CAST(rf.Quality AS NUMERIC)), 2) AS "AvgFacilityQuality",
    CASE
        WHEN rm.MonthlyPrice > (SELECT AVG(MonthlyPrice) FROM ROOM)
        THEN 'Di Atas Rata-rata'
        ELSE 'Standar'
    END AS "PriceSegment"
FROM ROOM rm
LEFT JOIN ROOM_FACILITY rf ON rm.RoomID = rf.RoomID
GROUP BY rm.Floor, rm.RoomID, rm.RoomNumber, rm.RoomType, rm.RoomStatus, rm.MonthlyPrice
ORDER BY rm.Floor, "FloorPriceRank", rm.RoomNumber;


-- -----------------------------------------------------------------------------
-- QUERY 3:
-- Tenant Billing Ledger with Running Cumulative Paid
-- Combines: Multi-table JOINs, CTE, and Running Window Function
--           (SUM() OVER PARTITION BY RentID ORDER BY PaymentPeriod).
-- -----------------------------------------------------------------------------
WITH BillingLedger AS (
    SELECT
        r.RentID,
        u.UserName,
        rm.RoomNumber,
        pay.PaymentID,
        pay.PaymentPeriod,
        pay.DueDate,
        COALESCE(CAST(pay.PaymentDate AS VARCHAR), '-') AS PaymentDate,
        pay.PaymentMethod,
        (pay.Amount + pay.AddonAmount) AS TotalBill,
        pay.PaymentStatus
    FROM PAYMENT pay
    INNER JOIN RENT r  ON pay.RentID = r.RentID
    INNER JOIN USERS u ON r.UserID = u.UserID
    INNER JOIN ROOM rm ON r.RoomID = rm.RoomID
)
SELECT
    RentID AS "RentID",
    RoomNumber AS "RoomNumber",
    UserName AS "UserName",
    PaymentID AS "PaymentID",
    PaymentPeriod AS "PaymentPeriod",
    DueDate AS "DueDate",
    PaymentDate AS "PaymentDate",
    PaymentMethod AS "PaymentMethod",
    TotalBill AS "TotalBill",
    PaymentStatus AS "PaymentStatus",
    SUM(CASE WHEN PaymentStatus = 'Paid' THEN TotalBill ELSE 0 END) OVER (
        PARTITION BY RentID
        ORDER BY PaymentPeriod
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS "CumulativePaid"
FROM BillingLedger
ORDER BY PaymentPeriod DESC, RoomNumber ASC;
