CREATE TABLE Airline (
    Airline_code        char(2),
    Name                varchar(150) not null,
    Country_of_origin   varchar(100) not null,
    primary key (Airline_code)
);

CREATE TABLE Airport (
    IATA_code   char(3),
    Name        varchar(150) not null,
    Country     varchar(100) not null,
    State       varchar(100),
    primary key (IATA_code)
);

CREATE TABLE Customer (
    Email               varchar(254),
    Name                varchar(150) not null,
    Home_airport_code   char(3) not null,
    primary key (Email),
    foreign key (Home_airport_code) references Airport
);

CREATE TABLE Address (
    Address_ID       int GENERATED ALWAYS AS IDENTITY,
    Customer_email   varchar(254) not null,
    Street           varchar(200) not null,
    City             varchar(100) not null,
    State            varchar(100),
    Zip              varchar(20),
    Country          varchar(100) not null,
    primary key (Address_ID),
    foreign key (Customer_email) references Customer
);

CREATE TABLE Credit_Card (
    Card_number          varchar(19),
    Cardholder_name      varchar(150) not null,
    Expiration_date      date not null,
    Customer_email       varchar(254) not null,
    Billing_address_ID   int not null,
    primary key (Card_number),
    foreign key (Customer_email) references Customer,
    foreign key (Billing_address_ID) references Address
);

CREATE TABLE Flight (
    Airline_code           char(2),
    Flight_number          int,
    Flight_date            date,
    Departure_airport      char(3) not null,
    Destination_airport    char(3) not null,
    Departure_time         time not null,
    Arrival_time           time not null,
    First_class_price      numeric(10,2) not null,
    First_class_capacity   int not null,
    Economy_price          numeric(10,2) not null,
    Economy_capacity       int not null,
    primary key (Airline_code, Flight_number, Flight_date),
    foreign key (Airline_code) references Airline,
    check (Departure_airport <> Destination_airport)
);

CREATE TABLE Booking (
    Booking_ID       int GENERATED ALWAYS AS IDENTITY,
    Customer_email   varchar(254) not null,
    primary key (Booking_ID),
    foreign key (Customer_email) references Customer
);

CREATE TABLE Booking_Flight (
    Booking_ID      int,
    Airline_code    char(2),
    Flight_number   int,
    Flight_date     date,
    Seat_class      varchar(7) not null,
    Card_number     varchar(19) not null,
    primary key (Booking_ID, Airline_code, Flight_number, Flight_date),
    FOREIGN KEY (Booking_ID)
    REFERENCES Booking(Booking_ID)
    ON DELETE CASCADE,
    foreign key (Airline_code, Flight_number, Flight_date)
        references Flight (Airline_code, Flight_number, Flight_date),
    foreign key (Card_number) references Credit_Card,
    check (Seat_class in ('First', 'Economy'))
);
CREATE OR REPLACE VIEW Flight_Seats AS
SELECT
    f.*,

    -- Полная дата и время вылета
    f.Flight_date + f.Departure_time AS departure_ts,

    -- Полная дата и время прилёта
    -- Если прилёт по часам раньше вылета, значит рейс ночной
    f.Flight_date + f.Arrival_time
        + CASE
            WHEN f.Arrival_time < f.Departure_time
            THEN INTERVAL '1 day'
            ELSE INTERVAL '0 day'
          END AS arrival_ts,

    -- Свободные места Economy
    f.Economy_capacity - (
        SELECT COUNT(*)
        FROM Booking_Flight bf
        WHERE bf.Airline_code = f.Airline_code
          AND bf.Flight_number = f.Flight_number
          AND bf.Flight_date = f.Flight_date
          AND bf.Seat_class = 'Economy'
    ) AS economy_seats_left,

    -- Свободные места First
    f.First_class_capacity - (
        SELECT COUNT(*)
        FROM Booking_Flight bf
        WHERE bf.Airline_code = f.Airline_code
          AND bf.Flight_number = f.Flight_number
          AND bf.Flight_date = f.Flight_date
          AND bf.Seat_class = 'First'
    ) AS first_seats_left

FROM Flight f;
