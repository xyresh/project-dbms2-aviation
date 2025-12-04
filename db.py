import psycopg2
from datetime import timedelta
from math import radians, sin, cos, sqrt, atan2

TURNAROUND_MINUTES = 30  # time on ground before next departure
REPOSITION_BUFFER = 15   # extra minutes for taxi/climb/descend etc.


def get_connection():
    return psycopg2.connect(
        host="localhost",
        dbname="airline_db",
        user="mrayo",
        password="1111"
    )


# --- Utility: distance calculation ---
def distance_nm(lat1, lon1, lat2, lon2):
    R = 3440.065  # nautical miles
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))
    return R * c


def calculate_arrival(dep_time, distance, cruise_speed, buffer_minutes=REPOSITION_BUFFER):
    """Roughly estimate flight duration from speed + buffer."""
    hours = distance / cruise_speed
    total_minutes = hours * 60 + buffer_minutes
    return dep_time + timedelta(minutes=total_minutes)


# --- Fetch helpers ---
def get_airports(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT code, code || ' - ' || city FROM airport ORDER BY code")
        return cur.fetchall()


def get_aircraft(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT registration, registration || ' (' || model || ')' 
            FROM aircraft ORDER BY registration
        """)
        return cur.fetchall()


def get_airlines(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT airline_id, name FROM airline ORDER BY name")
        return cur.fetchall()


# --- Flight utilities ---
def flight_exists(conn, flight_no):
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM flight WHERE flight_no = %s", (flight_no,))
        return cur.fetchone() is not None


def _get_cruise_speed(conn, registration):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT at.cruise_speed_knots
            FROM aircraft a
            JOIN aircraft_type at ON a.model = at.model
            WHERE a.registration = %s
        """, (registration,))
        row = cur.fetchone()
        if not row:
            raise ValueError(f"Unknown aircraft {registration}")
        return row[0]


def _validate_aircraft_schedule(conn, registration, origin, destination,
                                dep_time, arr_time,
                                exclude_flight_no=None,
                                turnaround_minutes=TURNAROUND_MINUTES):
    """
    Verify aircraft availability:
      1. No overlapping flights.
      2. If last destination ≠ new origin, check reposition time.
      3. Turnaround times respected before & after.
    """
    cruise_speed = _get_cruise_speed(conn, registration)

    # --- Check overlapping flights ---
    with conn.cursor() as cur:
        if exclude_flight_no:
            cur.execute("""
                SELECT flight_no, origin, destination, departure_time, arrival_time
                FROM flight
                WHERE aircraft_registration=%s
                  AND flight_no <> %s
                  AND departure_time < %s
                  AND arrival_time > %s
                LIMIT 1
            """, (registration, exclude_flight_no, arr_time, dep_time))
        else:
            cur.execute("""
                SELECT flight_no, origin, destination, departure_time, arrival_time
                FROM flight
                WHERE aircraft_registration=%s
                  AND departure_time < %s
                  AND arrival_time > %s
                LIMIT 1
            """, (registration, arr_time, dep_time))
        busy = cur.fetchone()
        if busy:
            fn, o, d, ed, ea = busy
            raise ValueError(
                f"Aircraft {registration} is busy ({fn}: {o}->{d} {ed:%Y-%m-%d %H:%M}-{ea:%H:%M})."
            )

    # --- Find previous flight (latest before this departure) ---
    with conn.cursor() as cur:
        if exclude_flight_no:
            cur.execute("""
                SELECT destination, arrival_time
                FROM flight
                WHERE aircraft_registration=%s
                  AND flight_no <> %s
                  AND arrival_time <= %s
                ORDER BY arrival_time DESC
                LIMIT 1
            """, (registration, exclude_flight_no, dep_time))
        else:
            cur.execute("""
                SELECT destination, arrival_time
                FROM flight
                WHERE aircraft_registration=%s
                  AND arrival_time <= %s
                ORDER BY arrival_time DESC
                LIMIT 1
            """, (registration, dep_time))
        prev = cur.fetchone()

    if prev:
        prev_dest, prev_arr = prev
        with conn.cursor() as cur:
            cur.execute("SELECT latitude, longitude FROM airport WHERE code=%s", (prev_dest,))
            prev_lat, prev_lon = cur.fetchone()
            cur.execute("SELECT latitude, longitude FROM airport WHERE code=%s", (origin,))
            orig_lat, orig_lon = cur.fetchone()

        reposition_nm = distance_nm(prev_lat, prev_lon, orig_lat, orig_lon)
        reposition_time = timedelta(hours=reposition_nm / cruise_speed) + timedelta(minutes=turnaround_minutes)
        earliest_next = prev_arr + reposition_time

        if dep_time < earliest_next:
            raise ValueError(
                f"Aircraft {registration} last arrived at {prev_dest} ({prev_arr:%H:%M}); "
                f"needs reposition {reposition_nm:.0f} NM to {origin}. "
                f"Earliest possible departure is {earliest_next:%Y-%m-%d %H:%M}."
            )

    # --- Find next flight (soonest after this arrival) ---
    with conn.cursor() as cur:
        if exclude_flight_no:
            cur.execute("""
                SELECT origin, departure_time
                FROM flight
                WHERE aircraft_registration=%s
                  AND flight_no <> %s
                  AND departure_time >= %s
                ORDER BY departure_time ASC
                LIMIT 1
            """, (registration, exclude_flight_no, arr_time))
        else:
            cur.execute("""
                SELECT origin, departure_time
                FROM flight
                WHERE aircraft_registration=%s
                  AND departure_time >= %s
                ORDER BY departure_time ASC
                LIMIT 1
            """, (registration, arr_time))
        nxt = cur.fetchone()

    if nxt:
        nxt_origin, nxt_dep = nxt
        with conn.cursor() as cur:
            cur.execute("SELECT latitude, longitude FROM airport WHERE code=%s", (destination,))
            dest_lat, dest_lon = cur.fetchone()
            cur.execute("SELECT latitude, longitude FROM airport WHERE code=%s", (nxt_origin,))
            nxt_lat, nxt_lon = cur.fetchone()

        reposition_nm = distance_nm(dest_lat, dest_lon, nxt_lat, nxt_lon)
        reposition_time = timedelta(hours=reposition_nm / cruise_speed) + timedelta(minutes=turnaround_minutes)
        latest_arrival = nxt_dep - reposition_time

        if arr_time > latest_arrival:
            raise ValueError(
                f"Not enough time before next flight! Next departs {nxt_origin} at {nxt_dep:%H:%M}. "
                f"Need to reposition {reposition_nm:.0f} NM from {destination}."
            )


def insert_flight(conn, flight_no, airline_id, origin, destination, registration, dep_time):
    """Insert new flight after validating aircraft schedule."""
    with conn.cursor() as cur:
        cur.execute("SELECT latitude, longitude FROM airport WHERE code=%s", (origin,))
        dep_lat, dep_lon = cur.fetchone()
        cur.execute("SELECT latitude, longitude FROM airport WHERE code=%s", (destination,))
        arr_lat, arr_lon = cur.fetchone()

    cruise_speed = _get_cruise_speed(conn, registration)
    distance = distance_nm(dep_lat, dep_lon, arr_lat, arr_lon)
    arr_time = calculate_arrival(dep_time, distance, cruise_speed)

    _validate_aircraft_schedule(conn, registration, origin, destination, dep_time, arr_time)

    with conn.cursor() as cur:
        cur.execute("""
            INSERT INTO flight (
                flight_no, airline_id, origin, destination,
                aircraft_registration, departure_time, arrival_time, distance_nm
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (flight_no, airline_id, origin, destination, registration, dep_time, arr_time, distance))
    conn.commit()


def update_flight(conn, flight_no, airline_id, origin, destination, registration, dep_time):
    """Update flight, with same validation as insert."""
    with conn.cursor() as cur:
        cur.execute("SELECT latitude, longitude FROM airport WHERE code=%s", (origin,))
        dep_lat, dep_lon = cur.fetchone()
        cur.execute("SELECT latitude, longitude FROM airport WHERE code=%s", (destination,))
        arr_lat, arr_lon = cur.fetchone()

    cruise_speed = _get_cruise_speed(conn, registration)
    distance = distance_nm(dep_lat, dep_lon, arr_lat, arr_lon)
    arr_time = calculate_arrival(dep_time, distance, cruise_speed)

    _validate_aircraft_schedule(conn, registration, origin, destination, dep_time, arr_time,
                                exclude_flight_no=flight_no)

    with conn.cursor() as cur:
        cur.execute("""
            UPDATE flight
            SET airline_id=%s,
                origin=%s,
                destination=%s,
                aircraft_registration=%s,
                departure_time=%s,
                arrival_time=%s,
                distance_nm=%s
            WHERE flight_no=%s
        """, (airline_id, origin, destination, registration, dep_time, arr_time, distance, flight_no))
    conn.commit()


def delete_flight(conn, flight_no):
    with conn.cursor() as cur:
        cur.execute("DELETE FROM flight WHERE flight_no=%s", (flight_no,))
    conn.commit()


def list_flights(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT f.flight_no,
                   al.name,
                   f.origin,
                   f.destination,
                   f.departure_time,
                   f.arrival_time,
                   f.aircraft_registration,
                   at.model,
                   f.distance_nm
            FROM flight f
            JOIN airline al ON f.airline_id = al.airline_id
            JOIN aircraft a ON f.aircraft_registration = a.registration
            JOIN aircraft_type at ON a.model = at.model
            ORDER BY f.departure_time DESC
        """)
        return cur.fetchall()
