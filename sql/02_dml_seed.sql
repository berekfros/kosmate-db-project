-- =============================================================================
-- KOSMATE (Kos Harmoni Malang) - Seed Data (DML)
-- 1 Owner, 1 Boarding House (3 Floors, 12 Rooms: 8 Occupied, 2 Available,
-- 1 Booked/DP, 1 Maintenance), 11 Tenants (1 Alumni, 1 Booked, 9 Active/Past),
-- Realistic current-month billing (Paid, Pending Verification, Overdue),
-- Maintenance Tickets, Operational Expenses, Announcements, and Reviews.
-- =============================================================================

-- 1. OWNER
INSERT INTO OWNER (OwnerID, OwnerName, OwnerNumber, OwnerEmail) VALUES
('OWN01', 'Budi Santoso', '081234567801', 'budi.santoso@kosharmoni.id');

-- 2. USERS (Penghuni aktif, calon penghuni DP, dan alumni)
INSERT INTO USERS (UserID, UserName, UserNumber, UserEmail, UserNationalID, Province, City, AddressDetail, EmergencyContactName, EmergencyContactPhone) VALUES
('USR01', 'Dimas Pratama',      '081355441101', 'dimas.pratama@mail.com',     '3573011205030001', 'Jawa Timur',   'Kota Surabaya',   'Jl. Dharmahusada No. 14, Kec. Gubeng',     'Slamet Pratama (Ayah)',   '081231001101'),
('USR02', 'Farhan Alamsyah',    '085244557702', 'farhan.alamsyah@mail.com',   '3573010908020002', 'Jawa Timur',   'Kota Kediri',     'Jl. Dhoho No. 22, Kec. Kota',              'Hendra Alamsyah (Ayah)',  '081231001102'),
('USR03', 'Rizky Ramadhan',     '085788993303', 'rizky.ramadhan@mail.com',    '3573031507020003', 'Jawa Timur',   'Kab. Sidoarjo',   'Perum Pondok Jati Blok C-5, Kec. Buduran', 'Siti Rahma (Ibu)',        '081231001103'),
('USR04', 'Bagus Setiawan',     '082133445504', 'bagus.setiawan@mail.com',    '3573046103050004', 'Jawa Timur',   'Kota Blitar',     'Jl. Merdeka No. 88, Kec. Kepanjenkidul',   'Agus Setiawan (Ayah)',    '081231001104'),
('USR05', 'Nadia Putri Rahayu', '081266772205', 'nadia.rahayu@mail.com',      '3573024809040005', 'DKI Jakarta',  'Jakarta Selatan', 'Jl. Kemang Raya No. 31, RT 04/RW 02',      'Dewi Rahayu (Ibu)',       '081231001105'),
('USR06', 'Kevin Gunawan',      '081977886606', 'kevin.gunawan@mail.com',     '3573052211030006', 'Jawa Tengah',  'Kota Semarang',   'Jl. Pandanaran No. 50, Kec. Semarang Tengah', 'Rudi Gunawan (Ayah)',  '081231001106'),
('USR07', 'Aulia Khairunnisa',  '082144556607', 'aulia.khairunnisa@mail.com', '3573045410040007', 'Jawa Timur',   'Kab. Jember',     'Jl. Kalimantan No. 19, Kec. Sumbersari',   'Yusuf Hakim (Ayah)',      '081231001107'),
('USR08', 'Clara Oktaviani',    '081722338808', 'clara.oktaviani@mail.com',   '3573026107030008', 'Bali',         'Kota Denpasar',   'Jl. Teuku Umar No. 102, Kec. Denpasar Barat', 'Made Oktaviani (Ibu)', '081231001108'),
('USR09', 'Reza Mahendra',      '081899001109', 'reza.mahendra@mail.com',     '3573011402020009', 'Jawa Barat',   'Kota Bandung',    'Jl. Dago Pakar No. 7, Kec. Cimenyan',      'Bambang Mahendra (Ayah)', '081231001109'),
('USR10', 'Putri Wulandari',    '081377665510', 'putri.wulandari@mail.com',   '3573034505040010', 'Jawa Timur',   'Kab. Tulungagung','Jl. Pahlawan No. 41, Kec. Kedungwaru',     'Sri Wulandari (Ibu)',     '081231001110'),
('USR11', 'Galih Permana',      '081566778811', 'galih.permana@mail.com',     '3573051904030011', 'Jawa Timur',   'Kota Madiun',     'Jl. Pahlawan No. 12, Kec. Manguharjo',     'Eko Permana (Ayah)',      '081231001111');

-- 3. FACILITY
INSERT INTO FACILITY (FacilityID, FacilityName, FacilityDescription) VALUES
('FAC01', 'AC',                'Air Conditioner untuk pendingin ruangan'),
('FAC02', 'Kasur',             'Kasur springbed untuk beristirahat'),
('FAC03', 'Meja Belajar',      'Meja untuk belajar dan bekerja'),
('FAC04', 'Kursi',             'Kursi ergonomis untuk duduk'),
('FAC05', 'Lemari Pakaian',    'Lemari kayu 2 pintu untuk penyimpanan'),
('FAC06', 'Kamar Mandi Dalam', 'Kamar mandi pribadi dengan water heater'),
('FAC07', 'Wi-Fi',             'Akses internet fiber berkecepatan tinggi');

-- 4. PROPERTY
INSERT INTO PROPERTY (PropertyID, OwnerID, PropertyName, Address, Description, PropertyStatus) VALUES
('PRO01', 'OWN01', 'Kos Harmoni Malang', 'Jl. Simatupang No. 8, Lowokwaru, Malang',
 'Kos 3 lantai modern 5 menit ke kampus dengan Wi-Fi fiber dan CCTV 24 jam', 'ACTIVE');

-- 5. ROOM (12 Kamar: 8 Terisi, 2 Kosong, 1 Booking DP, 1 Perbaikan)
INSERT INTO ROOM (RoomID, PropertyID, RoomNumber, Floor, RoomType, MonthlyPrice, RoomStatus) VALUES
('RM101', 'PRO01', 101, 1, 'Standard', 1500000.00, 'Occupied'),
('RM102', 'PRO01', 102, 1, 'Standard', 1500000.00, 'Occupied'),
('RM103', 'PRO01', 103, 1, 'Standard', 1300000.00, 'Occupied'),
('RM104', 'PRO01', 104, 1, 'Standard', 1550000.00, 'Available'),
('RM201', 'PRO01', 201, 2, 'Deluxe',   1900000.00, 'Occupied'),
('RM202', 'PRO01', 202, 2, 'Deluxe',   1900000.00, 'Occupied'),
('RM203', 'PRO01', 203, 2, 'Deluxe',   1800000.00, 'Booked'),
('RM204', 'PRO01', 204, 2, 'Deluxe',   1950000.00, 'Available'),
('RM301', 'PRO01', 301, 3, 'VIP',      2600000.00, 'Occupied'),
('RM302', 'PRO01', 302, 3, 'VIP',      2800000.00, 'Occupied'),
('RM303', 'PRO01', 303, 3, 'VIP',      2400000.00, 'Occupied'),
('RM304', 'PRO01', 304, 3, 'VIP',      2600000.00, 'Maintenance');

-- 6. ROOM_FACILITY (Seragam per lantai: Lt.1 = 6 fasilitas, Lt.2 = 7 fasilitas, Lt.3 = 7 fasilitas)
INSERT INTO ROOM_FACILITY (RoomID, FacilityID, Conditions, Quality) VALUES
-- Lantai 1 (Standard: AC, Kasur, Meja Belajar, Kursi, Lemari Pakaian, Wi-Fi)
('RM101', 'FAC01', 'Good', 5), ('RM101', 'FAC02', 'Good', 5), ('RM101', 'FAC03', 'Good', 4),
('RM101', 'FAC04', 'Good', 4), ('RM101', 'FAC05', 'Good', 4), ('RM101', 'FAC07', 'Good', 5),
('RM102', 'FAC01', 'Good', 4), ('RM102', 'FAC02', 'Good', 5), ('RM102', 'FAC03', 'Good', 4),
('RM102', 'FAC04', 'Good', 4), ('RM102', 'FAC05', 'Good', 4), ('RM102', 'FAC07', 'Good', 5),
('RM103', 'FAC01', 'Good', 4), ('RM103', 'FAC02', 'Fair', 4), ('RM103', 'FAC03', 'Fair', 3),
('RM103', 'FAC04', 'Good', 4), ('RM103', 'FAC05', 'Fair', 3), ('RM103', 'FAC07', 'Good', 4),
('RM104', 'FAC01', 'Good', 5), ('RM104', 'FAC02', 'Good', 5), ('RM104', 'FAC03', 'Good', 5),
('RM104', 'FAC04', 'Good', 5), ('RM104', 'FAC05', 'Good', 5), ('RM104', 'FAC07', 'Good', 5),
-- Lantai 2 (Deluxe: semua 7 fasilitas)
('RM201', 'FAC01', 'Good', 5), ('RM201', 'FAC02', 'Good', 5), ('RM201', 'FAC03', 'Good', 5),
('RM201', 'FAC04', 'Good', 5), ('RM201', 'FAC05', 'Good', 5), ('RM201', 'FAC06', 'Good', 5),
('RM201', 'FAC07', 'Good', 5),
('RM202', 'FAC01', 'Good', 5), ('RM202', 'FAC02', 'Good', 5), ('RM202', 'FAC03', 'Good', 4),
('RM202', 'FAC04', 'Good', 5), ('RM202', 'FAC05', 'Good', 4), ('RM202', 'FAC06', 'Good', 5),
('RM202', 'FAC07', 'Good', 4),
('RM203', 'FAC01', 'Good', 4), ('RM203', 'FAC02', 'Good', 5), ('RM203', 'FAC03', 'Good', 4),
('RM203', 'FAC04', 'Good', 4), ('RM203', 'FAC05', 'Good', 4), ('RM203', 'FAC06', 'Good', 4),
('RM203', 'FAC07', 'Good', 4),
('RM204', 'FAC01', 'Good', 5), ('RM204', 'FAC02', 'Good', 5), ('RM204', 'FAC03', 'Good', 5),
('RM204', 'FAC04', 'Good', 5), ('RM204', 'FAC05', 'Good', 5), ('RM204', 'FAC06', 'Good', 5),
('RM204', 'FAC07', 'Good', 5),
-- Lantai 3 (VIP: semua 7 fasilitas; RM304 AC sedang perbaikan)
('RM301', 'FAC01', 'Good', 5), ('RM301', 'FAC02', 'Good', 5), ('RM301', 'FAC03', 'Good', 5),
('RM301', 'FAC04', 'Good', 5), ('RM301', 'FAC05', 'Good', 5), ('RM301', 'FAC06', 'Good', 5),
('RM301', 'FAC07', 'Good', 5),
('RM302', 'FAC01', 'Good', 5), ('RM302', 'FAC02', 'Good', 5), ('RM302', 'FAC03', 'Good', 5),
('RM302', 'FAC04', 'Good', 5), ('RM302', 'FAC05', 'Good', 5), ('RM302', 'FAC06', 'Good', 5),
('RM302', 'FAC07', 'Good', 5),
('RM303', 'FAC01', 'Good', 5), ('RM303', 'FAC02', 'Good', 5), ('RM303', 'FAC03', 'Good', 5),
('RM303', 'FAC04', 'Good', 4), ('RM303', 'FAC05', 'Good', 5), ('RM303', 'FAC06', 'Good', 5),
('RM303', 'FAC07', 'Good', 5),
('RM304', 'FAC01', 'Damaged', 2), ('RM304', 'FAC02', 'Good', 5), ('RM304', 'FAC03', 'Good', 5),
('RM304', 'FAC04', 'Good', 5), ('RM304', 'FAC05', 'Good', 5), ('RM304', 'FAC06', 'Good', 5),
('RM304', 'FAC07', 'Good', 5);

-- 7. RENT (2 Alumni/Completed, 8 Active, 1 Booked DP)
INSERT INTO RENT (RentID, RoomID, UserID, StartDate, EndDate, BillingCycle, DueDay, DepositAmount, MonthlyRate, RentStatus) VALUES
('REN01', 'RM101', 'USR01', '2026-01-01', '2026-06-30', 'Bulanan', 5, 1500000.00, 1450000.00, 'Completed'),
('REN02', 'RM101', 'USR02', '2026-07-01', '2026-12-31', 'Bulanan', 5, 1500000.00, 1500000.00, 'Active'),
('REN03', 'RM102', 'USR03', '2026-07-01', '2026-12-31', 'Bulanan', 5, 1500000.00, 1500000.00, 'Active'),
('REN04', 'RM103', 'USR04', '2026-07-01', '2026-12-31', 'Bulanan', 5, 1300000.00, 1300000.00, 'Active'),
('REN05', 'RM201', 'USR05', '2026-01-01', '2026-06-30', 'Bulanan', 5, 1900000.00, 1850000.00, 'Completed'),
('REN06', 'RM201', 'USR05', '2026-07-01', '2026-12-31', 'Bulanan', 5, 1900000.00, 1900000.00, 'Active'),
('REN07', 'RM202', 'USR06', '2026-07-01', '2026-12-31', 'Bulanan', 5, 1900000.00, 1900000.00, 'Active'),
('REN08', 'RM203', 'USR11', '2027-01-01', '2027-06-30', 'Bulanan', 5,  500000.00, 1800000.00, 'Booked'),
('REN09', 'RM301', 'USR08', '2026-06-01', '2026-12-31', 'Bulanan', 5, 2600000.00, 2600000.00, 'Active'),
('REN10', 'RM302', 'USR09', '2026-07-01', '2027-06-30', 'Tahunan', 5, 2800000.00, 2800000.00, 'Active'),
('REN11', 'RM303', 'USR10', '2026-08-01', '2027-01-31', 'Bulanan', 5, 2400000.00, 2400000.00, 'Active');

-- 8. PAYMENT (Riwayat bulan lalu + tagihan bulan Desember 2026: Lunas, Pending Verifikasi, & Overdue!)
INSERT INTO PAYMENT (PaymentID, RentID, PaymentPeriod, DueDate, PaymentDate, Amount, AddonAmount, AddonNote, PaymentMethod, PaymentStatus) VALUES
-- Historical Paid (Nov 2026 & earlier)
('PAY01', 'REN01', '2026-06-01', '2026-06-05', '2026-06-03', 1450000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY02', 'REN05', '2026-06-01', '2026-06-05', '2026-06-02', 1850000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY03', 'REN02', '2026-11-01', '2026-11-05', '2026-11-04', 1500000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY04', 'REN03', '2026-11-01', '2026-11-05', '2026-11-05', 1500000.00,      0.00, '-',                   'QRIS',     'Paid'),
('PAY05', 'REN04', '2026-11-01', '2026-11-05', '2026-11-08', 1300000.00,  50000.00, 'Denda telat 3 hari',  'Cash',     'Paid'),
('PAY06', 'REN06', '2026-11-01', '2026-11-05', '2026-11-01', 1900000.00,  75000.00, 'Tambahan kulkas mini','Transfer', 'Paid'),
('PAY07', 'REN07', '2026-11-01', '2026-11-05', '2026-11-04', 1900000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY08', 'REN09', '2026-11-01', '2026-11-05', '2026-11-02', 2600000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY09', 'REN10', '2026-11-01', '2026-11-05', '2026-11-01', 2800000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY10', 'REN11', '2026-11-01', '2026-11-05', '2026-11-05', 2400000.00,      0.00, '-',                   'E-Wallet', 'Paid'),
-- Current Month (Desember 2026): 5 Paid, 1 Pending Verification, 2 Overdue!
('PAY11', 'REN02', '2026-12-01', '2026-12-05', '2026-12-04', 1500000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY12', 'REN06', '2026-12-01', '2026-12-05', '2026-12-02', 1900000.00,  75000.00, 'Tambahan kulkas mini','Transfer', 'Paid'),
('PAY13', 'REN09', '2026-12-01', '2026-12-05', '2026-12-03', 2600000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY14', 'REN10', '2026-12-01', '2026-12-05', '2026-12-01', 2800000.00,      0.00, '-',                   'Transfer', 'Paid'),
('PAY15', 'REN11', '2026-12-01', '2026-12-05', '2026-12-05', 2400000.00,  30000.00, 'Iuran sampah & galon','QRIS',     'Paid'),
('PAY16', 'REN07', '2026-12-01', '2026-12-05', '2026-12-18', 1900000.00,      0.00, '-',                   'Transfer', 'Pending'),
('PAY17', 'REN03', '2026-12-01', '2026-12-05', NULL,         1500000.00,  50000.00, 'Denda telat',         'Transfer', 'Overdue'),
('PAY18', 'REN04', '2026-12-01', '2026-12-05', NULL,         1300000.00,  50000.00, 'Denda telat',         'Cash',     'Overdue');

-- 9. MAINTENANCE_TICKET (Tiket Keluhan & Perbaikan Kamar)
INSERT INTO MAINTENANCE_TICKET (TicketID, RoomID, UserID, IssueTitle, IssueDetail, TicketStatus, RepairCost, ReportedAt, ResolvedAt) VALUES
('TKT01', 'RM304', NULL,    'AC bocor dan tidak dingin',    'Unit indoor netes air, perlu cuci besar & isi freon sebelum disewakan', 'Diproses',  450000.00, '2026-12-15', NULL),
('TKT02', 'RM102', 'USR03', 'Kran wastafel menetes',        'Kran kamar mandi luar lantai 1 longgar, air menetes terus',            'Menunggu',       0.00, '2026-12-18', NULL),
('TKT03', 'RM202', 'USR06', 'Lampu kamar redup / berkedip', 'Bohlam LED utama berkedip, mohon diganti',                             'Menunggu',       0.00, '2026-12-19', NULL),
('TKT04', 'RM201', 'USR05', 'Water heater sempat mati',     'MCB water heater turun, sudah dicek dan diganti saklarnya',            'Selesai',   185000.00, '2026-12-06', '2026-12-07');

-- 10. EXPENSE (Pengeluaran Operasional Desember 2026)
INSERT INTO EXPENSE (ExpenseID, PropertyID, ExpenseDate, Category, Description, Amount) VALUES
('EXP01', 'PRO01', '2026-12-03', 'Listrik Induk', 'Tagihan listrik koridor, pompa air, dan CCTV bulan Desember', 850000.00),
('EXP02', 'PRO01', '2026-12-04', 'Wi-Fi & Internet', 'Langganan Biznet Fiber 150 Mbps (3 lantai)',                650000.00),
('EXP03', 'PRO01', '2026-12-05', 'Air PDAM',      'Tagihan PDAM & kebersihan sampah bulanan',                    420000.00),
('EXP04', 'PRO01', '2026-12-10', 'Gaji Penjaga',  'Gaji bulanan Pak Slamet (penjaga & kebersihan kost)',        1800000.00);

-- 11. ANNOUNCEMENT (Papan Pengumuman Digital)
INSERT INTO ANNOUNCEMENT (AnnouncementID, PropertyID, TargetFloor, Title, Body, CreatedAt) VALUES
('ANN01', 'PRO01', NULL, 'Pembersihan Toren Air Besok Pagi',
 'Besok pagi jam 09.00-11.30 WIB ada pembersihan toren air utama. Mohon tampung air secukupnya sebelum jam 09.00.', '2026-12-18'),
('ANN02', 'PRO01', 2, 'Pengecekan Router Wi-Fi Lantai 2',
 'Teknisi akan mengganti access point Lantai 2 hari Minggu jam 14.00 WIB (estimasi downtime 15 menit).', '2026-12-16');

-- 12. RATE (Ulasan Penghuni)
INSERT INTO RATE (RatingID, UserID, PropertyID, Score, ReviewText, CreatedAt) VALUES
('RAT01', 'USR01', 'PRO01', 5, 'Kos sangat nyaman, bersih, dan dekat kampus',                        '2026-06-25'),
('RAT02', 'USR02', 'PRO01', 4, 'Lokasi strategis, parkir motor rapi dan aman',                       '2026-11-20'),
('RAT03', 'USR05', 'PRO01', 5, 'Kamar lantai 2 sangat tenang dan water heater berfungsi baik',       '2026-11-28'),
('RAT04', 'USR08', 'PRO01', 5, 'Kamar VIP lantai 3 luas, pencahayaan bagus, serasa apartemen',       '2026-12-02'),
('RAT05', 'USR09', 'PRO01', 4, 'Sangat nyaman dan tenang untuk kerja remote, Wi-Fi kencang',         '2026-12-05');
