"""
CS 425 Class Project - Phase III: Airline Flight Booking Application
Group 2: Miron Denisenko, Hesham Ghiasuddin, Paul Mosincat

A menu-driven (command-line) application on top of our PostgreSQL schema
(schema.sql). Numbers like (4.3) refer to sections of the project description:

    4.1  Registration                  -> register()
    4.2  Payment info and addresses    -> addresses_menu(), cards_menu()
    4.3  Search for flight connections -> search_and_book(), find_connections()
    4.4  Booking flights               -> book_trip()
    4.5  Manage bookings               -> bookings_menu(), cancel_booking()

Setup:   pip install psycopg2-binary
         createdb airline
         psql -d airline -f schema.sql
Run:     python3 app.py
"""

import calendar
import datetime
from decimal import Decimal, InvalidOperation

import psycopg2


# ---------------------------------------------------------------------------
# Database connection settings - change these to match your PostgreSQL setup
# ---------------------------------------------------------------------------
DB_SETTINGS = {
    "dbname": "airline",
    "host": "localhost",
    "port": 5432,
    "user": None,       # None = your computer's username (Postgres.app / Homebrew default)
    "password": None,   # put your password here if your PostgreSQL user has one
}

# Search rules (see README for why)
MAX_STOPS = 3                # most stops (connections) a search can ask for
MIN_LAYOVER = "30 minutes"   # shortest time allowed between two connecting flights
MAX_LAYOVER = "24 hours"     # longest time allowed between two connecting flights

conn = None  # the database connection, opened in main()


# ===========================================================================
# Database helpers
# ===========================================================================

def query(sql, params=None):
    """Run a SELECT and return all rows as a list of tuples."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def query_one(sql, params=None):
    """Run a SELECT (or INSERT ... RETURNING) and return the first row, or None."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def execute(sql, params=None):
    """Run an INSERT / UPDATE / DELETE and return how many rows it changed."""
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


# When the database rejects a change because of one of our constraints,
# show a friendly message instead of the raw error. Keys are constraint
# names from schema.sql.
FRIENDLY_ERRORS = {
    "customer_pk": "An account with that email already exists.",
    "customer_email_check": "That doesn't look like an email address.",
    "card_pk": "That card number is already registered.",
    "card_number_check": "A card number must be 13 to 19 digits.",
    "card_billing_address_fk": (
        "That address is the billing address of one of your credit cards. "
        "Delete that card or give it a different billing address first."),
    "booking_flight_card_fk": (
        "That card was used to pay for a booking. "
        "Cancel the booking first, then delete the card."),
}


def run_action(action, *args):
    """Run one menu action as one transaction.

    If the action finishes, everything it changed is saved (commit).
    If the database reports an error, everything is undone (rollback)
    and a friendly message is shown. Returns whatever the action returns,
    or None if it failed.
    """
    try:
        result = action(*args)
        conn.commit()
        return result
    except psycopg2.Error as error:
        conn.rollback()
        constraint = error.diag.constraint_name
        if constraint in FRIENDLY_ERRORS:
            print("\n  ! " + FRIENDLY_ERRORS[constraint])
        else:
            message = error.diag.message_primary or str(error)
            print("\n  ! Database error: " + message.strip())
    except KeyboardInterrupt:
        conn.rollback()
        print("\n  Cancelled - nothing was changed.")
    return None


# ===========================================================================
# Input and display helpers
# ===========================================================================

def ask(prompt, default=None, required=True):
    """Ask for text. Pressing Enter keeps the default, or skips if not required."""
    hint = f" [{default}]" if default not in (None, "") else ""
    while True:
        answer = input(f"  {prompt}{hint}: ").strip()
        if answer:
            return answer
        if default is not None:
            return default
        if not required:
            return None
        print("    Please enter a value.")


def ask_int(prompt, low=None, high=None, default=None, required=True):
    """Ask for a whole number, optionally between low and high."""
    while True:
        answer = ask(prompt, default, required)
        if answer is None:
            return None
        try:
            number = int(answer)
        except ValueError:
            print("    Please enter a whole number.")
            continue
        if (low is not None and number < low) or (high is not None and number > high):
            print(f"    Please enter a number from {low} to {high}.")
            continue
        return number


def ask_decimal(prompt, required=True):
    """Ask for a positive number such as 300 or 4.5 (Enter skips if not required)."""
    while True:
        answer = ask(prompt, required=required)
        if answer is None:
            return None
        try:
            number = Decimal(answer.replace("$", "").replace(",", ""))
        except InvalidOperation:
            print("    Please enter a number.")
            continue
        if number <= 0:
            print("    Please enter a number greater than 0.")
            continue
        return number


def ask_date(prompt):
    """Ask for a date written as YYYY-MM-DD."""
    while True:
        answer = ask(prompt)
        try:
            return datetime.datetime.strptime(answer, "%Y-%m-%d").date()
        except ValueError:
            print("    Please use the format YYYY-MM-DD, for example 2026-12-15.")


def ask_expiration(prompt, default=None):
    """Ask for a card expiration as MM/YYYY and return the last day of that month."""
    while True:
        answer = ask(prompt, default)
        try:
            month, year = answer.split("/")
            month, year = int(month), int(year)
            if year < 100:
                year += 2000
            last_day = calendar.monthrange(year, month)[1]
            expires = datetime.date(year, month, last_day)
        except ValueError:
            print("    Please use the format MM/YYYY, for example 08/2028.")
            continue
        if expires < datetime.date.today():
            print("    That card has already expired.")
            continue
        return expires


def ask_yes_no(prompt, default=None):
    """Ask a yes/no question and return True or False."""
    hint = {True: "Y/n", False: "y/N", None: "y/n"}[default]
    while True:
        answer = input(f"  {prompt} ({hint}): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        if answer == "" and default is not None:
            return default
        print("    Please answer y or n.")


def menu(title, options):
    """Print a numbered menu and return the number the user picks."""
    print()
    print(title)
    print("-" * len(title))
    for number, label in enumerate(options, 1):
        print(f"  {number}. {label}")
    return ask_int("Choose", 1, len(options))


def print_table(headers, rows):
    """Print rows as a simple text table."""
    rows = [["" if value is None else str(value) for value in row] for row in rows]
    widths = [max([len(header)] + [len(row[i]) for row in rows])
              for i, header in enumerate(headers)]
    print("  " + "  ".join(h.ljust(w) for h, w in zip(headers, widths)))
    print("  " + "  ".join("-" * w for w in widths))
    for row in rows:
        print("  " + "  ".join(v.ljust(w) for v, w in zip(row, widths)))


def money(amount):
    return "${:,.2f}".format(amount)


def money_or_sold_out(amount):
    return "sold out" if amount is None else money(amount)


def fmt_time(timestamp):
    return timestamp.strftime("%b %d %H:%M")      # e.g. Dec 15 07:00


def fmt_length(length):
    minutes = int(length.total_seconds() // 60)
    return f"{minutes // 60}h {minutes % 60:02d}m"  # e.g. 5h 45m


def mask(card_number):
    return "**** " + card_number[-4:]


# ===========================================================================
# 4.1 Registration and log in
# ===========================================================================

def show_airports():
    rows = query("""
        select IATA_code, Name, coalesce(State || ', ', '') || Country
        from Airport
        order by IATA_code""")
    print_table(["Code", "Airport", "Location"], rows)


def ask_airport(prompt):
    """Ask for an airport code until it matches an airport in the database."""
    while True:
        code = ask(prompt).upper()
        if query_one("select 1 from Airport where IATA_code = %s", (code,)):
            return code
        print(f"    There is no airport with code {code}.")


def register():
    """4.1: a customer registers with an email address and name
    (our schema also records their home airport)."""
    print("\nCreate an account")
    email = ask("Email").lower()
    name = ask("Full name")
    print()
    show_airports()
    home_airport = ask_airport("Home airport code")
    execute("""
        insert into Customer (Email, Name, Home_airport_code)
        values (%s, %s, %s)""", (email, name, home_airport))
    print(f"\n  Account created. Welcome, {name}!")
    return email


def log_in():
    email = ask("Email").lower()
    row = query_one("select Name from Customer where Email = %s", (email,))
    if row is None:
        print("  No account uses that email. Choose 'Register' to create one.")
        return None
    print(f"\n  Welcome back, {row[0]}!")
    return email


# ===========================================================================
# 4.2 Addresses
# ===========================================================================

def list_addresses(email):
    rows = query("""
        select Address_ID, Street, City, State, Zip, Country
        from Address
        where Customer_email = %s
        order by Address_ID""", (email,))
    if rows:
        print_table(["ID", "Street", "City", "State", "Zip", "Country"], rows)
    else:
        print("  You have no addresses yet.")
    return rows


def pick_address(email, prompt, enter_hint="Enter to cancel"):
    """Ask for one of this customer's address IDs. Enter returns None."""
    my_ids = [row[0] for row in query(
        "select Address_ID from Address where Customer_email = %s", (email,))]
    if not my_ids:
        return None
    while True:
        address_id = ask_int(f"{prompt} ({enter_hint})", required=False)
        if address_id is None or address_id in my_ids:
            return address_id
        print("    That isn't one of your addresses.")


def add_address(email):
    print("\n  New address")
    street = ask("Street")
    city = ask("City")
    state = ask("State (Enter to skip)", required=False)
    zip_code = ask("Zip code (Enter to skip)", required=False)
    country = ask("Country", "United States")
    new_id = query_one("""
        insert into Address (Customer_email, Street, City, State, Zip, Country)
        values (%s, %s, %s, %s, %s, %s)
        returning Address_ID""", (email, street, city, state, zip_code, country))[0]
    print(f"\n  Address {new_id} added.")


def edit_address(email):
    address_id = pick_address(email, "ID of the address to edit")
    if address_id is None:
        return
    street, city, state, zip_code, country = query_one("""
        select Street, City, State, Zip, Country
        from Address where Address_ID = %s""", (address_id,))
    print("  Press Enter to keep the value in [brackets].")
    street = ask("Street", street)
    city = ask("City", city)
    state = ask("State", state, required=False)
    zip_code = ask("Zip code", zip_code, required=False)
    country = ask("Country", country)
    execute("""
        update Address
        set Street = %s, City = %s, State = %s, Zip = %s, Country = %s
        where Address_ID = %s and Customer_email = %s""",
            (street, city, state, zip_code, country, address_id, email))
    print(f"\n  Address {address_id} updated.")


def delete_address(email):
    """4.2: an address that is a card's billing address can't be deleted.
    The card_billing_address_fk foreign key enforces this in the database."""
    address_id = pick_address(email, "ID of the address to delete")
    if address_id is None:
        return
    if not ask_yes_no(f"Delete address {address_id}?", default=False):
        return
    execute("delete from Address where Address_ID = %s and Customer_email = %s",
            (address_id, email))
    print(f"\n  Address {address_id} deleted.")


def addresses_menu(email):
    while True:
        print("\nMy addresses")
        run_action(list_addresses, email)
        choice = menu("Addresses", ["Add an address", "Edit an address",
                                    "Delete an address", "Back"])
        if choice == 1:
            run_action(add_address, email)
        elif choice == 2:
            run_action(edit_address, email)
        elif choice == 3:
            run_action(delete_address, email)
        else:
            return


# ===========================================================================
# 4.2 Credit cards
# ===========================================================================

def list_cards(email, only_valid=False):
    """Print the customer's cards with a # column and return their card numbers.
    only_valid=True leaves out expired cards (used when paying for a booking)."""
    rows = query("""
        select c.Card_number, c.Cardholder_name, c.Expiration_date,
               a.Address_ID, a.Street || ', ' || a.City
        from Credit_Card c
             join Address a on a.Address_ID = c.Billing_address_ID
        where c.Customer_email = %s
          and (not %s or c.Expiration_date >= current_date)
        order by c.Card_number""", (email, only_valid))
    if not rows:
        print("  You have no credit cards yet.")
        return []
    table = [[number, mask(card), holder, expires.strftime("%m/%Y"),
              f"{address_id}: {address}"]
             for number, (card, holder, expires, address_id, address) in enumerate(rows, 1)]
    print_table(["#", "Card", "Name on card", "Expires", "Billing address"], table)
    return [row[0] for row in rows]


def pick_card(card_numbers, prompt):
    """Ask for a # from the card list. Enter cancels (returns None)."""
    choice = ask_int(prompt + " (Enter to cancel)", 1, len(card_numbers), required=False)
    return None if choice is None else card_numbers[choice - 1]


def add_card(email):
    print("\n  New credit card")
    print("  Your addresses:")
    if not list_addresses(email):
        print("  Add an address first - every card needs a billing address.")
        return
    number = ask("Card number").replace(" ", "").replace("-", "")
    default_name = query_one("select Name from Customer where Email = %s", (email,))[0]
    holder = ask("Name on card", default_name)
    expires = ask_expiration("Expiration (MM/YYYY)")
    billing_id = pick_address(email, "Billing address ID")
    if billing_id is None:
        return
    execute("""
        insert into Credit_Card
            (Card_number, Cardholder_name, Expiration_date, Customer_email, Billing_address_ID)
        values (%s, %s, %s, %s, %s)""", (number, holder, expires, email, billing_id))
    print(f"\n  Card {mask(number)} added.")


def edit_card(email):
    card_numbers = list_cards(email)
    if not card_numbers:
        return
    number = pick_card(card_numbers, "# of the card to edit")
    if number is None:
        return
    holder, expires, billing_id = query_one("""
        select Cardholder_name, Expiration_date, Billing_address_ID
        from Credit_Card where Card_number = %s""", (number,))
    print("  Press Enter to keep the value in [brackets].")
    holder = ask("Name on card", holder)
    expires = ask_expiration("Expiration (MM/YYYY)", expires.strftime("%m/%Y"))
    print("  Your addresses:")
    list_addresses(email)
    new_billing_id = pick_address(email, f"Billing address ID [{billing_id}]",
                                  "Enter to keep it")
    if new_billing_id is not None:
        billing_id = new_billing_id
    execute("""
        update Credit_Card
        set Cardholder_name = %s, Expiration_date = %s, Billing_address_ID = %s
        where Card_number = %s and Customer_email = %s""",
            (holder, expires, billing_id, number, email))
    print(f"\n  Card {mask(number)} updated.")


def delete_card(email):
    card_numbers = list_cards(email)
    if not card_numbers:
        return
    number = pick_card(card_numbers, "# of the card to delete")
    if number is None:
        return
    if not ask_yes_no(f"Delete card {mask(number)}?", default=False):
        return
    execute("delete from Credit_Card where Card_number = %s and Customer_email = %s",
            (number, email))
    print(f"\n  Card {mask(number)} deleted.")


def cards_menu(email):
    while True:
        print("\nMy credit cards")
        run_action(list_cards, email)
        choice = menu("Credit cards", ["Add a card", "Edit a card", "Delete a card", "Back"])
        if choice == 1:
            run_action(add_card, email)
        elif choice == 2:
            run_action(edit_card, email)
        elif choice == 3:
            run_action(delete_card, email)
        else:
            return


# ===========================================================================
# 4.3 Search for flight connections
# ===========================================================================

# One recursive query finds every connection:
#   1. Start with each flight leaving the departure airport on the chosen date
#      that still has at least one seat (in either class).
#   2. Keep adding a flight that leaves from where the trip landed, 30 minutes
#      to 24 hours after it landed, going to an airport the trip hasn't visited.
#   3. Stop growing a trip once it reaches the destination or the stop limit.
# A class's total price is only shown if that class has seats on every flight.
SEARCH_SQL = """
with recursive trips as (
    select array[f.Airline_code::text]                                  as airlines,
           array[f.Flight_number]                                       as numbers,
           array[f.Flight_date]                                         as dates,
           array[f.Departure_airport::text, f.Destination_airport::text] as airports,
           f.Destination_airport                                        as last_airport,
           f.departure_ts                                               as trip_start,
           f.arrival_ts                                                 as trip_end,
           f.Economy_price::numeric                                     as economy_total,
           f.First_class_price::numeric                                 as first_total,
           f.economy_seats_left > 0                                     as economy_open,
           f.first_seats_left > 0                                       as first_open
    from Flight_Seats f
    where f.Departure_airport = %(origin)s
      and f.Flight_date = %(day)s
      and (f.economy_seats_left > 0 or f.first_seats_left > 0)

    union all

    select t.airlines || f.Airline_code::text,
           t.numbers  || f.Flight_number,
           t.dates    || f.Flight_date,
           t.airports || f.Destination_airport::text,
           f.Destination_airport,
           t.trip_start,
           f.arrival_ts,
           t.economy_total + f.Economy_price,
           t.first_total   + f.First_class_price,
           t.economy_open and f.economy_seats_left > 0,
           t.first_open   and f.first_seats_left > 0
    from trips t
         join Flight_Seats f
           on f.Departure_airport = t.last_airport
          and f.departure_ts >= t.trip_end + %(min_layover)s::interval
          and f.departure_ts <= t.trip_end + %(max_layover)s::interval
    where t.last_airport <> %(destination)s              -- already arrived
      and cardinality(t.numbers) < %(max_flights)s       -- stop limit
      and f.Destination_airport::text <> all (t.airports) -- no loops
      and (f.economy_seats_left > 0 or f.first_seats_left > 0)
),
results as (
    select airlines, numbers, dates, airports, trip_start, trip_end,
           trip_end - trip_start                                  as trip_length,
           case when economy_open then economy_total end          as economy_price,
           case when first_open   then first_total   end          as first_price,
           least(case when economy_open then economy_total end,
                 case when first_open   then first_total   end)   as cheapest
    from trips
    where last_airport = %(destination)s
      and (economy_open or first_open)
)
select *
from results
where (%(max_length)s::interval is null or trip_length <= %(max_length)s::interval)
  and (%(max_price)s::numeric is null or cheapest <= %(max_price)s::numeric)
"""

ORDER_BY = {
    "price": " order by cheapest, trip_length",
    "length": " order by trip_length, cheapest",
}


def find_connections(origin, destination, day, max_stops, max_hours, max_price, sort_by):
    """Run SEARCH_SQL and return the connections as a list of dictionaries."""
    max_length = None if max_hours is None else datetime.timedelta(hours=float(max_hours))
    rows = query(SEARCH_SQL + ORDER_BY[sort_by], {
        "origin": origin,
        "destination": destination,
        "day": day,
        "max_flights": max_stops + 1,
        "min_layover": MIN_LAYOVER,
        "max_layover": MAX_LAYOVER,
        "max_length": max_length,
        "max_price": max_price,
    })
    connections = []
    for (airlines, numbers, dates, airports, start, end, length,
         economy, first, cheapest) in rows:
        connections.append({
            "legs": list(zip(airlines, numbers, dates)),  # (airline, number, date) per flight
            "airports": airports,
            "start": start,
            "end": end,
            "length": length,
            "economy": economy,  # None = no Economy seats on some flight
            "first": first,      # None = no First class seats on some flight
        })
    return connections


def show_connection_details(connection):
    """Show every flight in a connection: airports, times, length and price."""
    print()
    previous_arrival = None
    for number, (airline, flight_number, day) in enumerate(connection["legs"], 1):
        (from_code, from_name, to_code, to_name, departs, arrives,
         economy, first, economy_left, first_left) = query_one("""
            select f.Departure_airport, dep.Name, f.Destination_airport, arr.Name,
                   f.departure_ts, f.arrival_ts, f.Economy_price, f.First_class_price,
                   f.economy_seats_left, f.first_seats_left
            from Flight_Seats f
                 join Airport dep on dep.IATA_code = f.Departure_airport
                 join Airport arr on arr.IATA_code = f.Destination_airport
            where f.Airline_code = %s and f.Flight_number = %s and f.Flight_date = %s""",
                                                         (airline, flight_number, day))
        if previous_arrival is not None:
            print(f"    Layover in {from_code}: {fmt_length(departs - previous_arrival)}")
        previous_arrival = arrives
        print(f"  Flight {number}: {airline} {flight_number}   "
              f"{fmt_time(departs)} -> {fmt_time(arrives)}   ({fmt_length(arrives - departs)})")
        print(f"      from {from_code}  {from_name}")
        print(f"      to   {to_code}  {to_name}")
        economy_text = f"{money(economy)} ({economy_left} seats left)" if economy_left > 0 else "sold out"
        first_text = f"{money(first)} ({first_left} seats left)" if first_left > 0 else "sold out"
        print(f"      Economy {economy_text}   First {first_text}")
    print(f"  Total: {fmt_length(connection['length'])}   "
          f"Economy {money_or_sold_out(connection['economy'])}   "
          f"First {money_or_sold_out(connection['first'])}")


def choose_connection(title, origin, destination, day, max_stops, max_hours,
                      max_price, sort_by):
    """Show the search results and let the user open one and pick it."""
    connections = find_connections(origin, destination, day, max_stops,
                                   max_hours, max_price, sort_by)
    print("\n" + title)
    print("=" * len(title))
    if not connections:
        print("  No flights match your search.")
        return None
    rows = []
    for number, c in enumerate(connections, 1):
        flights = " > ".join(f"{airline} {flight}" for airline, flight, _ in c["legs"])
        stops = len(c["legs"]) - 1
        rows.append([number, flights, " > ".join(c["airports"]),
                     fmt_time(c["start"]), fmt_time(c["end"]), fmt_length(c["length"]),
                     "nonstop" if stops == 0 else stops,
                     money_or_sold_out(c["economy"]), money_or_sold_out(c["first"])])
    print_table(["#", "Flights", "Route", "Departs", "Arrives", "Length", "Stops",
                 "Economy", "First"], rows)
    while True:
        choice = ask_int("Enter a result # to see its details (Enter to go back)",
                         1, len(connections), required=False)
        if choice is None:
            return None
        connection = connections[choice - 1]
        show_connection_details(connection)
        if ask_yes_no("Choose this connection?", default=True):
            return connection


def search_and_book(email):
    """4.3: search by departure/destination airport and date, with an optional
    return flight, stop limit, maximum trip length and maximum price, sorted by
    price or trip length. 4.4: book one of the connections shown."""
    print("\nSearch for flights")
    show_airports()
    origin = ask_airport("From (airport code)")
    while True:
        destination = ask_airport("To (airport code)")
        if destination != origin:
            break
        print("    The destination must be different from the departure airport.")
    depart_day = ask_date("Departure date (YYYY-MM-DD)")
    return_day = None
    if ask_yes_no("Search for a return flight too?", default=False):
        while True:
            return_day = ask_date("Return date (YYYY-MM-DD)")
            if return_day >= depart_day:
                break
            print("    The return date can't be before the departure date.")

    print("  Optional limits (press Enter to skip):")
    max_stops = ask_int(f"Max number of stops/connections (0-{MAX_STOPS})",
                        0, MAX_STOPS, default=2)
    max_hours = ask_decimal("Max total trip length in hours", required=False)
    max_price = ask_decimal("Max price for each direction ($)", required=False)
    sort_by = "price" if menu("Sort results by", ["Total price", "Total trip length"]) == 1 else "length"

    trip = []
    outbound = choose_connection(f"Flights {origin} -> {destination} on {depart_day}",
                                 origin, destination, depart_day, max_stops,
                                 max_hours, max_price, sort_by)
    if outbound is None:
        return
    trip.append(outbound)
    if return_day is not None:
        back = choose_connection(f"Return flights {destination} -> {origin} on {return_day}",
                                 destination, origin, return_day, max_stops,
                                 max_hours, max_price, sort_by)
        if back is None:
            return
        trip.append(back)
    book_trip(email, trip)


# ===========================================================================
# 4.4 Booking flights
# ===========================================================================

def book_trip(email, trip):
    """Book the chosen connection(s) as one booking: one Booking row plus one
    Booking_Flight row per flight, all in one transaction."""
    legs = [leg for connection in trip for leg in connection["legs"]]

    # Seat class: offer a class only if it has seats on every flight of the trip
    options = []
    if all(c["economy"] is not None for c in trip):
        options.append(("Economy", sum(c["economy"] for c in trip)))
    if all(c["first"] is not None for c in trip):
        options.append(("First", sum(c["first"] for c in trip)))
    if not options:
        print("\n  No seat class has seats on every flight of this trip. "
              "Try different flights.")
        return
    labels = [f"{seat_class} - {money(total)}" for seat_class, total in options]
    seat_class, total = options[menu("Seat class", labels) - 1]

    # Payment method
    print("\nPay with which card?")
    card_numbers = list_cards(email, only_valid=True)
    if not card_numbers:
        print("  Add a credit card under 'My credit cards' first.")
        return
    card_number = pick_card(card_numbers, "Card #")
    if card_number is None:
        return

    print("\n  Booking summary")
    for airline, flight_number, day in legs:
        print(f"    {airline} {flight_number} on {day}")
    print(f"    {seat_class} class, total {money(total)}, paid with {mask(card_number)}")
    if not ask_yes_no("Confirm booking?", default=True):
        print("  Booking not made.")
        return

    # Lock these flights' rows so two customers can't take the last seat at the
    # same time, then check the seats again now that nobody else can change them.
    seats_column = "economy_seats_left" if seat_class == "Economy" else "first_seats_left"
    for leg in legs:
        execute("""
            select 1 from Flight
            where Airline_code = %s and Flight_number = %s and Flight_date = %s
            for update""", leg)
    for airline, flight_number, day in legs:
        seats_left = query_one(
            "select " + seats_column + " from Flight_Seats"
            " where Airline_code = %s and Flight_number = %s and Flight_date = %s",
            (airline, flight_number, day))[0]
        if seats_left <= 0:
            print(f"\n  Sorry, {airline} {flight_number} just sold out in {seat_class}. "
                  "Nothing was booked.")
            return

    booking_id = query_one(
        "insert into Booking (Customer_email) values (%s) returning Booking_ID",
        (email,))[0]
    for airline, flight_number, day in legs:
        execute("""
            insert into Booking_Flight
                (Booking_ID, Airline_code, Flight_number, Flight_date, Seat_class, Card_number)
            values (%s, %s, %s, %s, %s, %s)""",
                (booking_id, airline, flight_number, day, seat_class, card_number))
    print(f"\n  Booked! Your booking number is {booking_id}.")


# ===========================================================================
# 4.5 Manage bookings
# ===========================================================================

def show_bookings(email):
    rows = query("""
        select b.Booking_ID, bf.Airline_code, bf.Flight_number,
               f.Departure_airport, f.Destination_airport,
               f.departure_ts, f.arrival_ts, bf.Seat_class,
               case when bf.Seat_class = 'First' then f.First_class_price
                    else f.Economy_price end,
               bf.Card_number
        from Booking b
             join Booking_Flight bf on bf.Booking_ID = b.Booking_ID
             join Flight_Seats f on f.Airline_code = bf.Airline_code
                                and f.Flight_number = bf.Flight_number
                                and f.Flight_date = bf.Flight_date
        where b.Customer_email = %s
        order by b.Booking_ID, f.departure_ts""", (email,))
    if not rows:
        print("  You have no bookings.")
        return
    bookings = {}  # booking number -> its flights, in order
    for row in rows:
        bookings.setdefault(row[0], []).append(row[1:])
    for booking_id, flights in bookings.items():
        total = sum(flight[7] for flight in flights)
        print(f"\n  Booking {booking_id}   total {money(total)}   "
              f"paid with {mask(flights[0][8])}")
        print_table(["Flight", "Route", "Departs", "Arrives", "Class", "Price"],
                    [[f"{airline} {number}", f"{dep} > {arr}", fmt_time(departs),
                      fmt_time(arrives), seat_class, money(price)]
                     for airline, number, dep, arr, departs, arrives, seat_class, price, _
                     in flights])


def cancel_booking(email):
    """4.5: cancelling deletes the booking. Its Booking_Flight rows are deleted
    by "on delete cascade", so the seats become available again."""
    my_bookings = [row[0] for row in query(
        "select Booking_ID from Booking where Customer_email = %s", (email,))]
    if not my_bookings:
        print("  You have no bookings to cancel.")
        return
    booking_id = ask_int("Booking number to cancel (Enter to go back)", required=False)
    if booking_id is None:
        return
    if booking_id not in my_bookings:
        print("  That isn't one of your bookings.")
        return
    if not ask_yes_no(f"Cancel booking {booking_id}? Its seats will be released.",
                      default=False):
        return
    execute("delete from Booking where Booking_ID = %s and Customer_email = %s",
            (booking_id, email))
    print(f"\n  Booking {booking_id} cancelled. Its seats are available again.")


def bookings_menu(email):
    while True:
        print("\nMy bookings")
        run_action(show_bookings, email)
        if menu("Bookings", ["Cancel a booking", "Back"]) == 1:
            run_action(cancel_booking, email)
        else:
            return


# ===========================================================================
# Main menus
# ===========================================================================

def customer_menu(email):
    while True:
        choice = menu(f"Main menu ({email})", [
            "Search and book flights",
            "My bookings",
            "My addresses",
            "My credit cards",
            "Log out",
        ])
        if choice == 1:
            run_action(search_and_book, email)
        elif choice == 2:
            bookings_menu(email)
        elif choice == 3:
            addresses_menu(email)
        elif choice == 4:
            cards_menu(email)
        else:
            return


def main():
    global conn
    try:
        conn = psycopg2.connect(**DB_SETTINGS)
    except psycopg2.Error as error:
        print("Could not connect to the database:")
        print("  " + str(error).strip())
        print("Check DB_SETTINGS at the top of app.py, and that you ran schema.sql.")
        return

    print("=" * 44)
    print("  Airline Flight Booking - CS 425 Group 2")
    print("=" * 44)
    try:
        while True:
            choice = menu("Welcome", ["Log in", "Register (create an account)", "Exit"])
            if choice == 1:
                email = run_action(log_in)
            elif choice == 2:
                email = run_action(register)
            else:
                break
            if email:
                customer_menu(email)
    except (EOFError, KeyboardInterrupt):
        print()
    finally:
        conn.close()
    print("Goodbye!")


if __name__ == "__main__":
    main()
