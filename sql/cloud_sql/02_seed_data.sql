-- =============================================================================
-- Cloud SQL — Sample seed data for source dimensions.
-- Idempotent: uses ON CONFLICT DO NOTHING.
-- =============================================================================
SET search_path TO ride;

-- -----------------------------------------------------------------------------
-- cities
-- -----------------------------------------------------------------------------
INSERT INTO cities (city_id, city_name, state, country, timezone, center_latitude, center_longitude, base_fare, per_km_rate, per_min_rate) VALUES
 (1, 'Bengaluru', 'Karnataka',     'India', 'Asia/Kolkata', 12.971599, 77.594566, 50.00, 14.00, 1.50),
 (2, 'Mumbai',    'Maharashtra',   'India', 'Asia/Kolkata', 19.075984, 72.877656, 55.00, 15.00, 1.75),
 (3, 'Delhi',     'Delhi',         'India', 'Asia/Kolkata', 28.704060, 77.102493, 52.00, 13.50, 1.60),
 (4, 'Hyderabad', 'Telangana',     'India', 'Asia/Kolkata', 17.385044, 78.486671, 48.00, 12.50, 1.40),
 (5, 'Chennai',   'Tamil Nadu',    'India', 'Asia/Kolkata', 13.082680, 80.270718, 49.00, 13.00, 1.45)
ON CONFLICT (city_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- riders
-- -----------------------------------------------------------------------------
INSERT INTO riders (rider_id, first_name, last_name, email, phone_number, home_city_id, rating, total_rides, signup_date) VALUES
 (1001, 'Aarav',  'Sharma',   'aarav.sharma@example.com',  '+91-9000000001', 1, 4.85, 142, '2023-01-15'),
 (1002, 'Diya',   'Patel',    'diya.patel@example.com',    '+91-9000000002', 2, 4.92,  88, '2023-03-22'),
 (1003, 'Vivaan', 'Reddy',    'vivaan.reddy@example.com',  '+91-9000000003', 4, 4.70, 210, '2022-11-05'),
 (1004, 'Ananya', 'Iyer',     'ananya.iyer@example.com',   '+91-9000000004', 5, 4.99,  37, '2024-02-10'),
 (1005, 'Kabir',  'Singh',    'kabir.singh@example.com',   '+91-9000000005', 3, 4.60, 305, '2021-08-30'),
 (1006, 'Ishita', 'Nair',     'ishita.nair@example.com',   '+91-9000000006', 1, 4.88,  64, '2023-07-19'),
 (1007, 'Arjun',  'Mehta',    'arjun.mehta@example.com',   '+91-9000000007', 2, 4.75, 121, '2022-05-12'),
 (1008, 'Saanvi', 'Gupta',    'saanvi.gupta@example.com',  '+91-9000000008', 3, 4.95,  19, '2024-05-01')
ON CONFLICT (rider_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- drivers
-- -----------------------------------------------------------------------------
INSERT INTO drivers (driver_id, first_name, last_name, email, phone_number, license_number, home_city_id, rating, total_trips, status, onboarding_date) VALUES
 (5001, 'Ramesh',  'Kumar',    'ramesh.kumar@drivers.example.com',  '+91-9810000001', 'KA01-2019-0001', 1, 4.82, 3120, 'ONLINE',  '2019-06-01'),
 (5002, 'Suresh',  'Yadav',    'suresh.yadav@drivers.example.com',  '+91-9810000002', 'MH02-2020-0002', 2, 4.91, 2870, 'ONLINE',  '2020-02-14'),
 (5003, 'Mahesh',  'Verma',    'mahesh.verma@drivers.example.com',  '+91-9810000003', 'DL03-2018-0003', 3, 4.66, 4510, 'ON_TRIP', '2018-09-20'),
 (5004, 'Lakshmi', 'Rao',      'lakshmi.rao@drivers.example.com',   '+91-9810000004', 'TS04-2021-0004', 4, 4.95, 1980, 'ONLINE',  '2021-01-11'),
 (5005, 'Praveen', 'Naidu',    'praveen.naidu@drivers.example.com', '+91-9810000005', 'TN05-2017-0005', 5, 4.73, 5230, 'OFFLINE', '2017-03-03'),
 (5006, 'Anil',    'Joshi',    'anil.joshi@drivers.example.com',    '+91-9810000006', 'KA01-2022-0006', 1, 4.88, 1240, 'ONLINE',  '2022-08-17'),
 (5007, 'Deepak',  'Shetty',   'deepak.shetty@drivers.example.com', '+91-9810000007', 'MH02-2019-0007', 2, 4.79, 3360, 'ON_TRIP', '2019-12-01'),
 (5008, 'Vijay',   'Pillai',   'vijay.pillai@drivers.example.com',  '+91-9810000008', 'TN05-2023-0008', 5, 4.99,  640, 'ONLINE',  '2023-04-25')
ON CONFLICT (driver_id) DO NOTHING;

-- -----------------------------------------------------------------------------
-- vehicles
-- -----------------------------------------------------------------------------
INSERT INTO vehicles (vehicle_id, driver_id, make, model, year, color, license_plate, vehicle_type, seat_capacity) VALUES
 (9001, 5001, 'Maruti Suzuki', 'Dzire',   2020, 'White',  'KA01AB1001', 'SEDAN',     4),
 (9002, 5002, 'Hyundai',       'Aura',    2021, 'Silver', 'MH02CD2002', 'SEDAN',     4),
 (9003, 5003, 'Toyota',        'Innova',  2019, 'Grey',   'DL03EF3003', 'SUV',       6),
 (9004, 5004, 'Tata',          'Tiago',   2022, 'Blue',   'TS04GH4004', 'HATCHBACK', 4),
 (9005, 5005, 'Bajaj',         'RE Auto', 2018, 'Yellow', 'TN05IJ5005', 'AUTO',      3),
 (9006, 5006, 'Honda',         'City',    2023, 'Black',  'KA01KL6006', 'SEDAN',     4),
 (9007, 5007, 'Mahindra',      'XUV500',  2020, 'Red',    'MH02MN7007', 'SUV',       6),
 (9008, 5008, 'Maruti Suzuki', 'Swift',   2022, 'Orange', 'TN05OP8008', 'HATCHBACK', 4)
ON CONFLICT (vehicle_id) DO NOTHING;
