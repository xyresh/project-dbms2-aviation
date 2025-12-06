-- models.sql

-- Airports (IATA code is unique and meaningful → PK)
CREATE TABLE airport (
    code CHAR(3) PRIMARY KEY,
    name TEXT NOT NULL,
    city TEXT NOT NULL,
    country TEXT NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL
);

-- Aircraft types (model name is unique enough → PK)
CREATE TABLE aircraft_type (
    model TEXT PRIMARY KEY,
    cruise_speed_knots INT NOT NULL,
    capacity INT NOT NULL
);

-- Aircraft (registration numbers are globally unique → PK)
-- Removed: airline_id reference
CREATE TABLE aircraft (
    registration TEXT PRIMARY KEY,
    model TEXT NOT NULL REFERENCES aircraft_type(model)
);

-- Flights (flight number + departure date = unique → PK)
-- Removed: airline_id reference
CREATE TABLE flight (
    flight_no TEXT PRIMARY KEY,
    origin CHAR(3) NOT NULL REFERENCES airport(code),
    destination CHAR(3) NOT NULL REFERENCES airport(code),
    aircraft_registration TEXT NOT NULL REFERENCES aircraft(registration),
    departure_time TIMESTAMP NOT NULL,
    arrival_time TIMESTAMP NOT NULL,
    distance_nm DOUBLE PRECISION NOT NULL
);