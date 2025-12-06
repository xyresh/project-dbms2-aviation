-- 1. CLEANUP: Wipe all existing data to start fresh
TRUNCATE flight, aircraft, aircraft_type, airport CASCADE;

-- 2. AIRPORTS: A heavy focus on Greece + International Hubs
INSERT INTO airport (code, name, city, country, latitude, longitude) VALUES
-- Mainland Greece
('ATH', 'Eleftherios Venizelos', 'Athens', 'Greece', 37.9364, 23.9445),
('SKG', 'Makedonia Airport', 'Thessaloniki', 'Greece', 40.5197, 22.9709),
('KLX', 'Kalamata Intl', 'Kalamata', 'Greece', 37.0683, 22.0255),

-- Greek Islands
('JTR', 'Santorini (Thira)', 'Santorini', 'Greece', 36.3992, 25.4793),
('JMK', 'Mykonos Island', 'Mykonos', 'Greece', 37.4351, 25.3481),
('HER', 'Nikos Kazantzakis', 'Heraklion', 'Greece', 35.3397, 25.1803),
('RHO', 'Diagoras Airport', 'Rhodes', 'Greece', 36.4054, 28.0862),
('CFU', 'Ioannis Kapodistrias', 'Corfu', 'Greece', 39.6019, 19.9117),
('ZTH', 'Zakynthos Intl', 'Zakynthos', 'Greece', 37.7509, 20.8843),

-- International Destinations
('LHR', 'Heathrow Airport', 'London', 'UK', 51.4700, -0.4543),
('CDG', 'Charles de Gaulle', 'Paris', 'France', 49.0097, 2.5479),
('JFK', 'John F. Kennedy Intl', 'New York', 'USA', 40.6413, -73.7781),
('MUC', 'Munich Airport', 'Munich', 'Germany', 48.3537, 11.7750);

-- 3. AIRCRAFT TYPES: Mixed fleet for different routes
INSERT INTO aircraft_type (model, cruise_speed_knots, capacity) VALUES
('ATR 72-600', 275, 72),      -- Slower, prop plane for short island hops
('A320neo', 450, 180),        -- Standard jet for Europe/Mainland
('A321neo', 450, 220),        -- Larger jet for busy routes
('A350-900', 480, 325);       -- Widebody for long haul (USA)

-- 4. AIRCRAFT: Using Greek 'SX-' registration prefixes
INSERT INTO aircraft (registration, model) VALUES
-- The Island Hoppers (ATRs)
('SX-OBA', 'ATR 72-600'),
('SX-OBB', 'ATR 72-600'),

-- The European Workhorses (A320/A321)
('SX-DNE', 'A320neo'),
('SX-DNF', 'A320neo'),
('SX-DVG', 'A321neo'),

-- The Flagship (A350)
('SX-EGR', 'A350-900');

-- 5. FLIGHTS: A busy day in the Greek skies
-- Note: Distances and Times are pre-calculated approximations.
-- Date used is 2025-06-15 (Summer season)

INSERT INTO flight (flight_no, origin, destination, aircraft_registration, departure_time, arrival_time, distance_nm) VALUES

-- === ROUTE 1: The Island Hopper (SX-OBA) ===
-- Athens -> Mykonos
('OA100', 'ATH', 'JMK', 'SX-OBA', '2025-06-15 07:00:00', '2025-06-15 07:45:00', 73),
-- Mykonos -> Santorini
('OA101', 'JMK', 'JTR', 'SX-OBA', '2025-06-15 08:30:00', '2025-06-15 09:10:00', 64),
-- Santorini -> Heraklion (Crete)
('OA102', 'JTR', 'HER', 'SX-OBA', '2025-06-15 10:00:00', '2025-06-15 10:40:00', 65),
-- Heraklion -> Rhodes
('OA103', 'HER', 'RHO', 'SX-OBA', '2025-06-15 11:30:00', '2025-06-15 12:30:00', 160),
-- Rhodes -> Athens (Return to base)
('OA104', 'RHO', 'ATH', 'SX-OBA', '2025-06-15 13:30:00', '2025-06-15 14:45:00', 230),

-- === ROUTE 2: Ionian Connection (SX-OBB) ===
-- Athens -> Zakynthos
('OA200', 'ATH', 'ZTH', 'SX-OBB', '2025-06-15 09:00:00', '2025-06-15 09:55:00', 145),
-- Zakynthos -> Corfu
('OA201', 'ZTH', 'CFU', 'SX-OBB', '2025-06-15 10:45:00', '2025-06-15 11:45:00', 120),
-- Corfu -> Athens
('OA202', 'CFU', 'ATH', 'SX-OBB', '2025-06-15 12:30:00', '2025-06-15 13:45:00', 215),

-- === ROUTE 3: The Northern Shuttle (SX-DNE) ===
-- Athens -> Thessaloniki (Morning)
('OA300', 'ATH', 'SKG', 'SX-DNE', '2025-06-15 08:00:00', '2025-06-15 08:55:00', 161),
-- Thessaloniki -> Munich (International)
('OA301', 'SKG', 'MUC', 'SX-DNE', '2025-06-15 10:00:00', '2025-06-15 12:15:00', 800),
-- Munich -> Thessaloniki
('OA302', 'MUC', 'SKG', 'SX-DNE', '2025-06-15 13:30:00', '2025-06-15 15:45:00', 800),
-- Thessaloniki -> Athens (Evening)
('OA303', 'SKG', 'ATH', 'SX-DNE', '2025-06-15 17:00:00', '2025-06-15 17:55:00', 161),

-- === ROUTE 4: The Long Haul (SX-EGR) ===
-- Athens -> New York (JFK)
('OA900', 'ATH', 'JFK', 'SX-EGR', '2025-06-15 11:00:00', '2025-06-15 21:30:00', 4300),
-- Note: The return flight would realistically be the next day, so it's not listed here.

-- === ROUTE 5: European Business (SX-DVG) ===
-- Athens -> London Heathrow
('OA400', 'ATH', 'LHR', 'SX-DVG', '2025-06-15 08:30:00', '2025-06-15 12:30:00', 1300),
-- London Heathrow -> Athens
('OA401', 'LHR', 'ATH', 'SX-DVG', '2025-06-15 14:00:00', '2025-06-15 18:00:00', 1300);