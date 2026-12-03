# CS 425 Project – Phase III: Airline Flight Booking Application

**Group 2 (Section 2):** Miron Denisenko, Hesham Ghiasuddin, Paul Mosincat

A menu-driven command-line application, written in Python with the `psycopg2`
driver, that runs on our PostgreSQL relational schema from Phase II.

## Files

| File | What it is |
|---|---|
| `schema.sql` | Creates all tables, constraints, indexes and the `Flight_Seats` view, then loads sample data. Re-running it resets the database. |
| `app.py` | The application (menus for every requirement in section 4 of the project description). |
| `README.md` | This file. |

## How to run it

1. **Install the PostgreSQL driver for Python**
   ```
   pip3 install psycopg2-binary
   ```
2. **Create the database and load the schema**
   ```
   createdb airline
   psql -d airline -f schema.sql
   ```
   If you use pgAdmin instead of the terminal: create a database named `airline`,
   open `schema.sql` in its Query Tool and run it.
3. **Check the connection settings** at the top of `app.py` (`DB_SETTINGS`).
   - Postgres.app or Homebrew on a Mac: the defaults work as they are.
   - PostgreSQL installed with the EnterpriseDB installer / pgAdmin: set
     `"user": "postgres"` and `"password"` to the password you chose during installation.
4. **Start the app**
   ```
   python3 app.py
   ```

## Sample data to try

Log in with any of these accounts (no password; section 4.1 only asks for an email and name):

- `jordan.lee@example.com` (has two cards and two bookings)
- `maria.garcia@example.com`
- `emily.chen@example.com`

Or register a new account.

Good searches to try:

- **ORD → LAX on 2026-12-15, return 2026-12-22.** Shows a nonstop flight, 1-stop
  connections via Denver and Atlanta, and a 2-stop connection via Denver and San Francisco.
  - UA 310 is completely sold out, so it never appears.
  - AA 1240 has no Economy seats left, so only its First class price is shown.
  - The return search includes an overnight flight (AA 1299, lands the next day).
- **The same search with max 0 stops, max price $300, sorted by trip length** shows the filters working.

## What the application does

| Project description | Menu | How it works in the database |
|---|---|---|
| 4.1 Registration | Register | `insert into Customer`. The primary key rejects an email that is already registered. |
| 4.2 Addresses | My addresses | Add (`insert`), edit (`update`) and delete (`delete`) rows in `Address`. Deleting an address that is a card's billing address is blocked by the `card_billing_address_fk` foreign key. |
| 4.2 Credit cards | My credit cards | Add, edit and delete rows in `Credit_Card`. The billing address must be one of the customer's own addresses (composite foreign key). A card that paid for a booking can't be deleted (`booking_flight_card_fk`). |
| 4.3 Search for connections | Search and book flights | One recursive query (`WITH RECURSIVE`) builds every connection from the departure airport to the destination. You can set a stop limit, a maximum trip length and a maximum price, and sort by price or length. Each result shows the total price per class, total length, and departure and arrival times. You can open a result to see each flight's airports, times, length, price and the layovers between flights. |
| 4.4 Booking | (after choosing a search result) | Choose a seat class and card, then confirm. One transaction locks the flight rows (`select ... for update`), checks seats again, then inserts one `Booking` row and one `Booking_Flight` row per flight. |
| 4.5 Manage bookings | My bookings | Lists each booking with its flights, class, price and card. Cancelling deletes the `Booking` row, and `on delete cascade` removes its `Booking_Flight` rows, which releases the seats. |

### How the app uses the database

- **Seats left** come from the `Flight_Seats` view: each class's capacity minus the
  number of `Booking_Flight` rows in that class. Seats are never stored separately,
  so they can't get out of sync with the bookings.
- **Business rules live in the schema.** The rules for First class costing more than
  Economy, billing-address ownership, card number format, seat classes, and blocking
  deletes of addresses and cards still in use are all constraints. When a change
  breaks one of them, the app catches the database error and shows a plain-English
  message.
- **Transactions.** Each menu action is one transaction: it is committed if it
  succeeds and rolled back if anything fails. A booking with several flights is
  therefore saved completely or not at all.
- **Parameterized queries.** Every query passes user input as parameters (`%s`)
  instead of pasting it into the SQL text, which prevents SQL injection.
- **Indexes** (in `schema.sql`) support the queries the app runs. These cover
  searching for flights by departure airport and date, counting bookings per flight,
  and looking up a customer's addresses, cards and bookings.

## Design decisions and assumptions

- **Time zone:** all flight times are stored in one time zone (US Central) so trip lengths can be
  computed by subtracting times. If a flight's arrival time is earlier than its
  departure time, it lands the next day.
- **Connections:** the first flight must leave on the chosen date. Each connecting flight must
  leave 30 minutes to 24 hours after the previous one lands. A connection never
  visits the same airport twice. A search allows at most 3 stops (default 2).
- **Round trips:** the outbound and return trips are searched separately, and the customer
  picks one of each. The maximum price applies to each direction. Both are booked
  together as one booking.
- **Seat class:** a booking uses one seat class for all of its flights. A class's total price is
  shown only if that class has seats on every flight of the connection.
- **Payment:** expired cards aren't offered at checkout. The app only offers the customer's own
  cards, so the card always belongs to the customer making the booking.
- **Fully booked flights:** a flight with no seats in either class is left out of searches.

## Changes to the schema since Phase II

- **Sample data fixed (grader feedback):** JFK is now inserted before the flights
  that use it, and booking 3 and card `6011111111111117` now exist.
- **Composite foreign key (grader suggestion, section 3.1):** `Credit_Card(Billing_address_ID, Customer_email)`
  now references `Address(Address_ID, Customer_email)`, so a card's billing address
  must belong to the card's owner.
- **Price rule (section 3.2):** a check constraint requires First class to cost more than Economy.
- **Airport state (section 3.2):** a check constraint allows a state only for US and
  Canadian airports.
- **Cancelling (section 4.5):** `on delete cascade` from `Booking` to `Booking_Flight`,
  so cancelling a booking releases its seats.
- **Automatic IDs:** `Address_ID` and `Booking_ID` are generated by the database.
- **Indexes** and the **`Flight_Seats`** view were added.
- **More sample flights** were added so the search has connections, sold-out flights
  and an overnight flight to show.

None of these changes add or remove entities or relationships, so the ER diagram
is unchanged.
