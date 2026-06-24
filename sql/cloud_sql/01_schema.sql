-- =============================================================================
-- Cloud SQL (PostgreSQL) — Source OLTP schema
-- Database: ride_oltp
-- These are the source-of-truth dimension tables, batch-loaded into Bronze.
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS ride;
SET search_path TO ride;

-- -----------------------------------------------------------------------------
-- cities
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cities (
    city_id          INTEGER PRIMARY KEY,
    city_name        VARCHAR(100)    NOT NULL,
    state            VARCHAR(100)    NOT NULL,
    country          VARCHAR(100)    NOT NULL DEFAULT 'India',
    timezone         VARCHAR(64)     NOT NULL DEFAULT 'Asia/Kolkata',
    center_latitude  NUMERIC(9,6)    NOT NULL,
    center_longitude NUMERIC(9,6)    NOT NULL,
    base_fare        NUMERIC(10,2)   NOT NULL DEFAULT 50.00,
    per_km_rate      NUMERIC(10,2)   NOT NULL DEFAULT 12.00,
    per_min_rate     NUMERIC(10,2)   NOT NULL DEFAULT 1.50,
    is_active        BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ     NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ     NOT NULL DEFAULT now()
);

-- -----------------------------------------------------------------------------
-- riders
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS riders (
    rider_id       BIGINT PRIMARY KEY,
    first_name     VARCHAR(80)   NOT NULL,
    last_name      VARCHAR(80),
    email          VARCHAR(255)  UNIQUE,
    phone_number   VARCHAR(20)   NOT NULL,
    home_city_id   INTEGER       REFERENCES cities(city_id),
    rating         NUMERIC(3,2)  NOT NULL DEFAULT 5.00 CHECK (rating BETWEEN 0 AND 5),
    total_rides    INTEGER       NOT NULL DEFAULT 0,
    is_active      BOOLEAN       NOT NULL DEFAULT TRUE,
    signup_date    DATE          NOT NULL DEFAULT CURRENT_DATE,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- -----------------------------------------------------------------------------
-- drivers
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS drivers (
    driver_id        BIGINT PRIMARY KEY,
    first_name       VARCHAR(80)   NOT NULL,
    last_name        VARCHAR(80),
    email            VARCHAR(255)  UNIQUE,
    phone_number     VARCHAR(20)   NOT NULL,
    license_number   VARCHAR(50)   NOT NULL UNIQUE,
    home_city_id     INTEGER       REFERENCES cities(city_id),
    rating           NUMERIC(3,2)  NOT NULL DEFAULT 5.00 CHECK (rating BETWEEN 0 AND 5),
    total_trips      INTEGER       NOT NULL DEFAULT 0,
    status           VARCHAR(20)   NOT NULL DEFAULT 'OFFLINE'
                       CHECK (status IN ('ONLINE','OFFLINE','ON_TRIP','SUSPENDED')),
    onboarding_date  DATE          NOT NULL DEFAULT CURRENT_DATE,
    is_active        BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- -----------------------------------------------------------------------------
-- vehicles
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id       BIGINT PRIMARY KEY,
    driver_id        BIGINT        REFERENCES drivers(driver_id),
    make             VARCHAR(60)   NOT NULL,
    model            VARCHAR(60)   NOT NULL,
    year             INTEGER       NOT NULL CHECK (year BETWEEN 1990 AND 2100),
    color            VARCHAR(40),
    license_plate    VARCHAR(20)   NOT NULL UNIQUE,
    vehicle_type     VARCHAR(20)   NOT NULL DEFAULT 'SEDAN'
                       CHECK (vehicle_type IN ('HATCHBACK','SEDAN','SUV','AUTO','BIKE','LUXURY')),
    seat_capacity    SMALLINT      NOT NULL DEFAULT 4,
    is_active        BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- -----------------------------------------------------------------------------
-- Indexes for common access patterns
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_drivers_city   ON drivers(home_city_id);
CREATE INDEX IF NOT EXISTS idx_drivers_status ON drivers(status);
CREATE INDEX IF NOT EXISTS idx_riders_city    ON riders(home_city_id);
CREATE INDEX IF NOT EXISTS idx_vehicles_driver ON vehicles(driver_id);

-- -----------------------------------------------------------------------------
-- updated_at trigger
-- -----------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION ride.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['cities','riders','drivers','vehicles'] LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS trg_%1$s_updated_at ON ride.%1$s;
             CREATE TRIGGER trg_%1$s_updated_at BEFORE UPDATE ON ride.%1$s
             FOR EACH ROW EXECUTE FUNCTION ride.set_updated_at();', t);
    END LOOP;
END $$;
