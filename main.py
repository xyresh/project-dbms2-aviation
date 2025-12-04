import npyscreen
from datetime import datetime
import db

conn = db.get_connection()


# --- Base form ---
class BaseForm(npyscreen.ActionFormMinimal):
    def create(self):
        self.add_handlers({27: lambda _: self.parentApp.switchForm("MAIN")})

    def add_back_button(self, name="Return"):
        max_y, _ = self.useable_space()
        self.back_button = self.add(
            npyscreen.ButtonPress,
            name=name,
            relx=2,
            rely=max_y - 3,
            when_pressed_function=lambda: self.parentApp.switchForm("MAIN"),
        )


# --- Main Menu ---
class MainMenu(npyscreen.Form):
    def create(self):
        self.add(npyscreen.FixedText, value="flight management CRS", editable=False)
        self.add(npyscreen.ButtonPress, name="Add Flight",
                 when_pressed_function=lambda: self.parentApp.switchForm("ADD_FLIGHT"))
        #self.add(npyscreen.ButtonPress, name="View Flights",
        #         when_pressed_function=lambda: self.parentApp.switchForm("VIEW_FLIGHTS"))
        self.add(npyscreen.ButtonPress, name="Manage Flights",
                 when_pressed_function=lambda: self.parentApp.switchForm("MANAGE_FLIGHTS"))
        self.add(npyscreen.ButtonPress, name="Query Flights",
         when_pressed_function=lambda: self.parentApp.switchForm("QUERY_FLIGHTS"))
        self.add(npyscreen.ButtonPress, name="Exit", when_pressed_function=self.exit_app)
        self.add_handlers({27: lambda _: self.exit_app()})

    def exit_app(self):
        self.parentApp.setNextForm(None)
        self.parentApp.switchFormNow()


# --- Add / Edit Flight Form ---
class AddFlightForm(BaseForm):
    def create(self):
        self.name = "Add/Edit Flight"
        super().create()

        now = datetime.now()

        # --- Text Fields ---
        self.flight_no = self.add(npyscreen.TitleText, name="Flight No:")

        # --- Dropdown data from DB ---
        self.airlines = db.get_airlines(conn)
        self.airports = db.get_airports(conn)
        self.aircraft = db.get_aircraft(conn)

        # --- Combos ---
        self.airline = self.add(
            npyscreen.TitleCombo,
            name="Airline [Enter]:",
            values=[a[1] for a in self.airlines],
        )
        self.origin = self.add(
            npyscreen.TitleCombo,
            name="Origin [Enter]:",
            values=[a[1] for a in self.airports],
        )
        self.destination = self.add(
            npyscreen.TitleCombo,
            name="Destination [Enter]:",
            values=[a[1] for a in self.airports],
        )
        self.aircraft_sel = self.add(
            npyscreen.TitleCombo,
            name="Aircraft [Enter]:",
            values=[a[1] for a in self.aircraft],
        )

        # --- Date + Time ---
        self.dep_date = self.add(
            npyscreen.TitleDateCombo,
            name="Departure Date:",
            value=now.date(),
        )
        self.dep_hour = self.add(
            npyscreen.TitleText,
            name="Departure Time (HH:MM):",
            value=now.strftime("%H:%M"),
        )

        # --- Flags ---
        self.is_edit = False
        self.original_no = None

        # --- Buttons ---
        self.save_button = self.add(
            npyscreen.ButtonPress,
            name="Save / Update Flight",
            when_pressed_function=self.on_ok,
            relx=3,
            rely=15,
        )
        self.delete_button = self.add(
            npyscreen.ButtonPress,
            name="Delete Flight",
            when_pressed_function=self.on_delete,
            relx=30,
            rely=15,
        )
        self.add_back_button(name="Cancel and Return")

    def beforeEditing(self):
        """Prepare form for Add or Edit mode."""
        app = self.parentApp
        now = datetime.now()

        if hasattr(app, "edit_data") and app.edit_data:
            self.is_edit = True
            data = app.edit_data
            flight_no = data["flight_no"]

            with conn.cursor() as cur:
                cur.execute("""
                    SELECT f.flight_no, f.airline_id, f.origin, f.destination,
                           f.aircraft_registration, f.departure_time
                    FROM flight f WHERE f.flight_no=%s
                """, (flight_no,))
                row = cur.fetchone()

            if not row:
                npyscreen.notify_confirm("Flight not found in database.", title="Error")
                self.parentApp.switchFormPrevious()
                return

            # Populate fields
            self.original_no = row[0]
            self.flight_no.value = row[0]
            self.dep_date.value = row[5].date()
            self.dep_hour.value = row[5].strftime("%H:%M")

            self.airline.value = next((i for i, a in enumerate(self.airlines) if a[0] == row[1]), 0)
            self.origin.value = next((i for i, a in enumerate(self.airports) if a[0] == row[2]), 0)
            self.destination.value = next((i for i, a in enumerate(self.airports) if a[0] == row[3]), 0)
            self.aircraft_sel.value = next((i for i, a in enumerate(self.aircraft) if a[0] == row[4]), 0)

            # Enable delete button when editing
            self.delete_button.hidden = False
        else:
            # Reset for adding new flight
            self.is_edit = False
            self.original_no = None
            self.flight_no.value = ""
            self.airline.value = self.origin.value = self.destination.value = self.aircraft_sel.value = 0
            self.dep_date.value = now.date()
            self.dep_hour.value = now.strftime("%H:%M")

            # Hide delete button in Add mode
            self.delete_button.hidden = True

        self.display()

    def on_ok(self):
        """Validate and insert/update flight."""
        flight_no = (self.flight_no.value or "").strip()
        if not flight_no:
            npyscreen.notify_confirm("Flight number is required!", title="Error")
            return

        # --- Resolve selections ---
        try:
            airline_id = self.airlines[self.airline.value][0]
            origin = self.airports[self.origin.value][0]
            destination = self.airports[self.destination.value][0]
            registration = self.aircraft[self.aircraft_sel.value][0]
        except Exception:
            npyscreen.notify_confirm("Please select all dropdown fields.", title="Error")
            return

        # --- Validate route ---
        if origin == destination:
            npyscreen.notify_confirm("Origin and destination cannot be the same.", title="Error")
            return

        # --- Parse datetime ---
        try:
            date = self.dep_date.value
            hour, minute = map(int, self.dep_hour.value.strip().split(":"))
            dep_time = datetime.combine(date, datetime.min.time()).replace(hour=hour, minute=minute)
        except Exception:
            npyscreen.notify_confirm("Invalid date/time format! Use HH:MM (24-hour).", title="Error")
            return

        # --- Save to database ---
        try:
            if self.is_edit:
                db.update_flight(conn, self.original_no, airline_id, origin, destination, registration, dep_time)
                npyscreen.notify_confirm(f"Flight {self.original_no} updated successfully.", title="Success")
            else:
                if db.flight_exists(conn, flight_no):
                    npyscreen.notify_confirm("Flight already exists!", title="Error")
                    return
                db.insert_flight(conn, flight_no, airline_id, origin, destination, registration, dep_time)
                npyscreen.notify_confirm(f"Flight {flight_no} added successfully.", title="Success")
        except ValueError as e:
            npyscreen.notify_confirm(str(e), title="Schedule Conflict")
            return
        except Exception as e:
            npyscreen.notify_confirm(f"Database error:\n{e}", title="Error")
            return

        self.parentApp.edit_data = None
        self.parentApp.switchForm("MAIN")

    def on_delete(self):
        """Delete the currently loaded flight."""
        if not self.is_edit or not self.original_no:
            return

        if not npyscreen.notify_yes_no(f"Delete flight {self.original_no}?", title="Confirm Deletion"):
            return

        try:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM flight WHERE flight_no=%s", (self.original_no,))
                conn.commit()
            npyscreen.notify_confirm(f"Flight {self.original_no} deleted successfully.", title="Deleted")
        except Exception as e:
            npyscreen.notify_confirm(f"Error deleting flight:\n{e}", title="Error")
            return

        self.parentApp.edit_data = None
        self.parentApp.switchForm("MAIN")

# --- View Flights Form ---
#class ViewFlightsForm(BaseForm):
    def create(self):
        self.name = "View Flights"
        super().create()

        self.header = self.add(npyscreen.FixedText,
            value=" FLT NO   | AIRLINE        | ROUTE          | DEPARTURE       | ARRIVAL         | DIST (NM) ",
            color="LABEL", editable=False,
        )

        self.flight_list = self.add(npyscreen.MultiLine,
            values=[], editable=True, max_height=-5, scroll_exit=True,
        )

        # Add scrolling handlers
        self.flight_list.add_handlers({
            259: self.flight_list.h_cursor_line_up,    # ↑
            258: self.flight_list.h_cursor_line_down  # ↓
        })


        self.footer = self.add(npyscreen.FixedText, rely=-4, color="CAUTIONHL", editable=False)
        self.add_back_button(name="[Back to Main Menu]")

    def beforeEditing(self):
        self.refresh_data()
        self.display()

    def refresh_data(self):
        flights = db.list_flights(conn)
        total = len(flights)
        rows = [
            f"{f[0]:<8} | {f[1][:14]:<14} | {f[2]}→{f[3]:<10} | "
            f"{f[4]:%Y-%m-%d %H:%M} | {f[5]:%Y-%m-%d %H:%M} | {f[8]:>8.0f}"
            for f in flights
        ]
        self.flight_list.values = rows or ["No flights scheduled."]
        self.footer.value = f"🞄 [↑↓] Scroll  🞄 [PgUp/PgDn] Page  🞄 Total Flights: {total}"
        self.display()


# --- Manage Flights Form ---
class ManageFlightsForm(BaseForm):
    def create(self):
        self.name = "Manage Flights"
        super().create()

        self.header = self.add(npyscreen.FixedText,
            value=" FLT NO   | AIRLINE        | ROUTE          | DEPARTURE       | ARRIVAL         | DIST (NM) ",
            color="LABEL", editable=False,
        )

        self.flight_list = self.add(npyscreen.MultiLineAction,
            values=[], scroll_exit=True, max_height=-5,
        )
        self.flight_list.add_handlers({
            "d": self.delete_selected,
            "e": self.edit_selected,
            259: self.flight_list.h_cursor_line_up,    # ↑
            258: self.flight_list.h_cursor_line_down  # ↓
        })

        self.footer = self.add(npyscreen.FixedText, rely=-4, color="CAUTIONHL", editable=False)
        self.add_back_button(name="[Back to Main Menu]")

    def beforeEditing(self):
        self.refresh_data()
        self.display()

    def refresh_data(self):
        self.flights = db.list_flights(conn)
        total = len(self.flights)
        rows = [
            f"{f[0]:<8} | {f[1][:14]:<14} | {f[2]}→{f[3]:<10} | "
            f"{f[4]:%Y-%m-%d %H:%M} | {f[5]:%Y-%m-%d %H:%M} | {f[8]:>8.0f}"
            for f in self.flights
        ]
        self.flight_list.values = rows or ["No flights available."]
        self.footer.value = f"🞄 [↑↓] Scroll  🞄 [E] Edit  🞄 [D] Delete  🞄 Total Flights: {total}"
        self.display()

    def delete_selected(self, *args):
        if not self.flights:
            return
        idx = self.flight_list.cursor_line
        flight_no = self.flights[idx][0]
        if npyscreen.notify_yes_no(f"Delete flight {flight_no}?", title="Confirm"):
            db.delete_flight(conn, flight_no)
            self.refresh_data()

    def edit_selected(self, *args):
        if not self.flights:
            return
        idx = self.flight_list.cursor_line
        f = self.flights[idx]
        app = self.parentApp
        app.edit_data = {"flight_no": f[0]}
        self.parentApp.switchForm("ADD_FLIGHT")


class QueryFlightsForm(BaseForm):
    def create(self):
        self.name = "Dynamic Flight Query Builder"
        super().create()

        # --- Safety: ensure enough space ---
        max_y, max_x = self.useable_space()
        if max_y < 22:
            npyscreen.notify_wait("Please enlarge your terminal window (min height 22).", title="Too Small")
            return

        # --- Help Text ---
        self.add(
            npyscreen.FixedText,
            value="Add filters → Execute Query. Leave blank fields to ignore them.",
            color="LABEL",
            editable=False,
        )

        # --- Data and operators ---
        self.fields = [
            # --- Flights ---
            ("Flight No", "f.flight_no"),
            ("Origin Code", "f.origin"),
            ("Destination Code", "f.destination"),
            ("Departure Time", "f.departure_time"),
            ("Arrival Time", "f.arrival_time"),
            ("Distance (NM)", "f.distance_nm"),

            # --- Airlines ---
            ("Airline Name", "a.name"),

            # --- Aircraft ---
            ("Aircraft Registration", "ac.registration"),
            ("Aircraft Model", "ac.model"),

            # --- Aircraft Type ---
            ("Aircraft Type", "t.model"),
            ("Cruise Speed (knots)", "t.cruise_speed_knots"),
            
            # --- Origin Airport ---
            ("Origin Airport Name", "ao.name"),
            ("Origin City", "ao.city"),
            ("Origin Country", "ao.country"),

            # --- Destination Airport ---
            ("Destination Airport Name", "ad.name"),
            ("Destination City", "ad.city"),
            ("Destination Country", "ad.country"),
        ]
        self.operators = ["=", "!=", ">", "<", ">=", "<=", "ILIKE", "LIKE"]
        self.filter_rows = []

        # --- Filters Box ---
        self.filter_box = self.add(
            npyscreen.BoxTitle,
            name="Current Filters",
            values=["(No filters yet)"],
            relx=2,
            rely=2,
            max_height=10,
            scroll_exit=True,
        )

        # --- Buttons for control ---
        self.add_filter_btn = self.add(
            npyscreen.ButtonPress,
            name="[+] Add Filter",
            relx=2,
            rely=13,
            when_pressed_function=self.add_filter,
        )
        self.clear_filters_btn = self.add(
            npyscreen.ButtonPress,
            name="[-] Clear Filters",
            relx=22,
            rely=13,
            when_pressed_function=self.clear_filters,
        )
        self.exec_btn = self.add(
            npyscreen.ButtonPress,
            name="[▶] Execute Query",
            relx=42,
            rely=13,
            when_pressed_function=self.run_query,
        )

        # --- Results area ---
        results_height = max_y - 22 if max_y > 26 else 8
        self.results = self.add(
            npyscreen.BoxTitle,
            name="Results",
            rely=15,
            relx=2,
            max_height=results_height,
            values=["(No results yet — add filters and press Execute)"],
            scroll_exit=True,
        )

        # --- Footer (above Back button) ---
        footer_y = max_y - 5
        self.footer = self.add(
            npyscreen.FixedText,
            rely=footer_y,
            relx=2,
            color="CAUTIONHL",
            editable=False,
            value="🞄 [↑↓] Move  🞄 [Enter] Select  🞄 [ESC] Back",
        )

        # --- Back button below footer ---
        self.add_back_button(name="Return")

    # --- Add Filter Row ---
    def add_filter(self):
        """Open a centered popup that closes immediately after OK or Cancel."""
        class FilterPopup(npyscreen.ActionPopup):
            def create(inner_self):
                inner_self.add(
                    npyscreen.FixedText,
                    value="Select field, operator, and value, then press OK.",
                    editable=False,
                )
                inner_self.field_sel = inner_self.add(
                    npyscreen.TitleCombo,
                    name="Field:",
                    values=[f[0] for f in self.fields],
                    value=0,
                )
                inner_self.op_sel = inner_self.add(
                    npyscreen.TitleCombo,
                    name="Operator:",
                    values=self.operators,
                    value=0,
                )
                inner_self.val_input = inner_self.add(npyscreen.TitleText, name="Value:")

            def on_ok(inner_self):
                f_val = inner_self.val_input.value.strip() if inner_self.val_input.value else ""
                if inner_self.field_sel.value is None or inner_self.op_sel.value is None:
                    npyscreen.notify_confirm("Please select both a field and operator.", title="Error")
                    return
                if not f_val:
                    npyscreen.notify_confirm("Please enter a value.", title="Error")
                    return

                # Add to main form’s filters
                self.filter_rows.append(
                    (inner_self.field_sel.value, inner_self.op_sel.value, f_val)
                )
                self.refresh_filters()

                # Close the popup cleanly
                inner_self.parentApp._Forms.pop(inner_self.name, None)
                inner_self.editing = False
                inner_self.parentApp.switchFormPrevious()

            def on_cancel(inner_self):
                inner_self.parentApp._Forms.pop(inner_self.name, None)
                inner_self.editing = False
                inner_self.parentApp.switchFormPrevious()

        # Create, size, and center popup
        popup = FilterPopup(name="Add Filter", lines=12, columns=60)
        popup.center_on_display()

        # Register the popup temporarily with the app so it closes properly
        self.parentApp.addForm("FILTER_POPUP", popup.__class__)
        self.parentApp.switchForm("FILTER_POPUP")

    # --- Clear filters ---
    def clear_filters(self):
        if not self.filter_rows:
            return
        if npyscreen.notify_yes_no("Clear all filters?", title="Confirm"):
            self.filter_rows.clear()
            self.refresh_filters()

    # --- Refresh Filters ---
    def refresh_filters(self):
        if not self.filter_rows:
            self.filter_box.values = ["(No filters yet)"]
        else:
            self.filter_box.values = [
                f"{i+1}. {self.fields[f[0]][0]} {self.operators[f[1]]} '{f[2]}'"
                for i, f in enumerate(self.filter_rows)
            ]
        self.display()

    # --- Run Query ---
    def run_query(self):
        clauses, params = [], []

        for field_idx, op_idx, val in self.filter_rows:
            db_field = self.fields[field_idx][1]
            op = self.operators[op_idx]
            if op in ["LIKE", "ILIKE"]:
                val = f"%{val}%"
            clauses.append(f"{db_field} {op} %s")
            params.append(val)

        where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"""
            SELECT f.flight_no,
                   a.name AS airline,
                   f.origin,
                   f.destination,
                   f.departure_time,
                   f.arrival_time,
                   f.distance_nm,
                   ac.registration AS aircraft_reg,
                   t.model AS aircraft_type,
                   ao.name AS origin_name,
                   ad.name AS dest_name
            FROM flight f
            JOIN airline a ON f.airline_id = a.airline_id
            JOIN aircraft ac ON f.aircraft_registration = ac.registration
            JOIN aircraft_type t ON ac.model = t.model
            JOIN airport ao ON f.origin = ao.code
            JOIN airport ad ON f.destination = ad.code
            {where_clause}
            ORDER BY f.departure_time DESC
        """

        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
                rows = cur.fetchall()
        except Exception as e:
            npyscreen.notify_confirm(f"Query failed:\n{e}", title="Error")
            return

        if not rows:
            self.results.values = ["(No results found.)"]
        else:
            self.results.values = [
                f"{r[0]:<8} | {r[1][:14]:<14} | {r[8][:8]:<8} | "
                f"{r[9][:10]:<10} | {r[10][:10]:<10} | {r[4]:%Y-%m-%d %H:%M} | "
                f"{r[5]:%H:%M} | {r[6]:>7.0f} NM"
                for r in rows
            ]

        self.footer.value = (
            f"🞄 Filters: {len(self.filter_rows)}  🞄 Results: {len(rows)}  "
            "🞄 [↑↓] Scroll  🞄 [ESC] Back"
        )
        self.display()




# --- App ---
class AirlineApp(npyscreen.NPSAppManaged):
    def onStart(self):
        self.addForm("MAIN", MainMenu)
        self.addForm("ADD_FLIGHT", AddFlightForm)
        #self.addForm("VIEW_FLIGHTS", ViewFlightsForm)
        self.addForm("QUERY_FLIGHTS", QueryFlightsForm)
        self.addForm("MANAGE_FLIGHTS", ManageFlightsForm)


if __name__ == "__main__":
    try:
        AirlineApp().run()
    finally:
        conn.close()
