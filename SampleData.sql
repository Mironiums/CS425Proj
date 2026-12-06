insert into Airline values ('AA', 'American Airlines', 'United States');
insert into Airline values ('UA', 'United Airlines', 'United States');


insert into Airport values ('ORD', 'Chicago O''Hare International Airport', 'United States', 'Illinois');
insert into Airport values ('MDW', 'Chicago Midway International Airport', 'United States', 'Illinois');
insert into Airport values ('LAX', 'Los Angeles International Airport', 'United States', 'California');


insert into Customer values ('jordan.lee@example.com', 'Jordan Lee', 'ORD');
insert into Customer values ('maria.garcia@example.com', 'Maria Garcia', 'LAX');
insert into Customer values ('emily.chen@example.com', 'Emily Chen', 'MDW');

insert into Address values ('jordan.lee@example.com', '10 W 35th St', 'Chicago', 'Illinois', '60616', 'United States');
insert into Address values ('jordan.lee@example.com', '500 Davis St', 'Evanston', 'Illinois', '60201', 'United States');
insert into Address values ('maria.garcia@example.com', '1200 Wilshire Blvd', 'Los Angeles', 'California', '90017', 'United States');
insert into Address values ('emily.chen@example.com', '233 S Wacker Dr', 'Chicago', 'Illinois', '60606', 'United States');

insert into Credit_Card values ('4111111111111111', 'Jordan Lee', '2028-08-31', 'jordan.lee@example.com', 1);
insert into Credit_Card values ('5555555555554444', 'Jordan Lee', '2027-12-31', 'jordan.lee@example.com', 2);
insert into Credit_Card values ('378282246310005', 'Maria Garcia', '2029-03-31', 'maria.garcia@example.com', 3);
insert into Credit_Card values ('4012888888881881', 'Emily Chen', '2027-06-30', 'emily.chen@example.com', 5);

insert into Flight values ('AA', 1234, '2026-12-15', 'ORD', 'LAX', '08:00', '10:35', 650.00, 16, 229.00, 150);
insert into Flight values ('AA', 1234, '2026-12-16', 'ORD', 'LAX', '08:00', '10:35', 650.00, 16, 239.00, 150);
insert into Flight values ('AA', 1235, '2026-12-22', 'LAX', 'ORD', '12:30', '18:40', 620.00, 16, 215.00, 150);
insert into Flight values ('UA', 500, '2026-12-15', 'ORD', 'JFK', '07:15', '10:25', 540.00, 12, 189.00, 140);
insert into Flight values ('UA', 501, '2026-12-20', 'JFK', 'ORD', '16:00', '17:45', 520.00, 12, 179.00, 140);


insert into Booking values ('jordan.lee@example.com');
insert into Booking values ('maria.garcia@example.com');
insert into Booking values ('emily.chen@example.com');
insert into Booking values ('jordan.lee@example.com');

insert into Booking_Flight values (1, 'AA', 1234, '2026-12-15', 'Economy', '4111111111111111');
insert into Booking_Flight values (1, 'AA', 1235, '2026-12-22', 'Economy', '4111111111111111');
insert into Booking_Flight values (5, 'UA', 500, '2026-12-15', 'Economy', '5555555555554444');
