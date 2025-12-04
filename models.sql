-- Airlines
CREATE TABLE airline (
    airline_id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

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
CREATE TABLE aircraft (
    registration TEXT PRIMARY KEY,
    model TEXT NOT NULL REFERENCES aircraft_type(model),
    airline_id INT NOT NULL REFERENCES airline(airline_id)
);

-- Flights (flight number + departure date = unique → PK)
CREATE TABLE flight (
    flight_no TEXT PRIMARY KEY,
    airline_id INT NOT NULL REFERENCES airline(airline_id),
    origin CHAR(3) NOT NULL REFERENCES airport(code),
    destination CHAR(3) NOT NULL REFERENCES airport(code),
    aircraft_registration TEXT NOT NULL REFERENCES aircraft(registration),
    departure_time TIMESTAMP NOT NULL,
    arrival_time TIMESTAMP NOT NULL,
    distance_nm DOUBLE PRECISION NOT NULL
);
