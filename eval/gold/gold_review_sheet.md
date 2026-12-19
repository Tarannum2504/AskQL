# Gold review sheet (draft)

Each row shows the question, the SQL, and the result on `smart_bus_eval.db`. Approve a question only if the SQL really answers it and the result looks right.

### Q01 (single_table)
**Q:** List the bus_id and route of every bus with more than 40 occupied seats.

```sql
SELECT bus_id, route FROM buses WHERE occupied_seats > 40;
```
**Result:** 6 row(s); columns ['bus_id', 'route']; first rows: [(1, 'Route A - Downtown'), (3, 'Route C - East Valley'), (5, 'Route E - South Park'), (7, 'Route G - Green Hills')]


### Q02 (single_table)
**Q:** Which bus has the most occupied seats? Return its bus_id and route.

```sql
SELECT bus_id, route FROM buses ORDER BY occupied_seats DESC LIMIT 1;
```
**Result:** 1 row(s); columns ['bus_id', 'route']; first rows: [(3, 'Route C - East Valley')]


### Q03 (single_table)
**Q:** List the bus_id and the number of available seats (total_seats minus occupied_seats) for buses that have at least 25 available seats.

```sql
SELECT bus_id, total_seats - occupied_seats AS available_seats FROM buses WHERE total_seats - occupied_seats >= 25;
```
**Result:** 6 row(s); columns ['bus_id', 'available_seats']; first rows: [(4, 40), (6, 25), (9, 25), (10, 45)]


### Q04 (single_table)
**Q:** List the alert_id, bus_id and smoke_level of all alerts with safety status Critical.

```sql
SELECT alert_id, bus_id, smoke_level FROM alerts WHERE safety_status = 'Critical';
```
**Result:** 3 row(s); columns ['alert_id', 'bus_id', 'smoke_level']; first rows: [(4, 5, 0.95), (14, 12, 0.91), (18, 17, 0.88)]


### Q05 (single_table) — ordered
**Q:** List the alert_id and smoke_level of alerts with a smoke level above 0.5, from the highest smoke level to the lowest.

```sql
SELECT alert_id, smoke_level FROM alerts WHERE smoke_level > 0.5 ORDER BY smoke_level DESC;
```
**Result:** 7 row(s); columns ['alert_id', 'smoke_level']; first rows: [(4, 0.95), (14, 0.91), (18, 0.88), (2, 0.85)]


### Q06 (single_table)
**Q:** List the driver_name of buses whose route name contains the word Park.

```sql
SELECT driver_name FROM buses WHERE route LIKE '%Park%';
```
**Result:** 2 row(s); columns ['driver_name']; first rows: [('Robert Brown',), ('John Doe',)]


### Q07 (single_table)
**Q:** Which students have an apostrophe in their name? Return student_id and name.

```sql
SELECT student_id, name FROM students WHERE name LIKE '%''%';
```
**Result:** 1 row(s); columns ['student_id', 'name']; first rows: [(126, "Aisha O'Brien")]


### Q08 (single_table)
**Q:** Which bus runs the O'Hare Loop route? Return its bus_id and driver_name.

```sql
SELECT bus_id, driver_name FROM buses WHERE route LIKE '%O''Hare%';
```
**Result:** 1 row(s); columns ['bus_id', 'driver_name']; first rows: [(11, 'Liam Patel')]


### Q09 (single_table)
**Q:** List the student_id and name of students who are not assigned to any bus.

```sql
SELECT student_id, name FROM students WHERE bus_id IS NULL;
```
**Result:** 2 row(s); columns ['student_id', 'name']; first rows: [(159, 'Hugo Sanders'), (160, 'Isla Fisher')]


### Q10 (single_table) — ordered
**Q:** Show the three buses with the highest occupancy percentage (occupied_seats as a percentage of total_seats, rounded to 2 decimals). Return bus_id, route and occupancy_pct, highest first.

```sql
SELECT bus_id, route, ROUND(occupied_seats * 100.0 / total_seats, 2) AS occupancy_pct FROM buses ORDER BY occupancy_pct DESC LIMIT 3;
```
**Result:** 3 row(s); columns ['bus_id', 'route', 'occupancy_pct']; first rows: [(7, 'Route G - Green Hills', 96.0), (5, 'Route E - South Park', 93.33), (3, 'Route C - East Valley', 91.67)]


### Q11 (single_table)
**Q:** List bus_id, route and occupancy percentage (rounded to 2 decimals) for buses that are more than 90 percent full.

```sql
SELECT bus_id, route, ROUND(occupied_seats * 100.0 / total_seats, 2) AS occupancy_pct FROM buses WHERE occupied_seats * 100.0 / total_seats > 90;
```
**Result:** 3 row(s); columns ['bus_id', 'route', 'occupancy_pct']; first rows: [(3, 'Route C - East Valley', 91.67), (5, 'Route E - South Park', 93.33), (7, 'Route G - Green Hills', 96.0)]


### Q12 (single_table)
**Q:** How many trips have no recorded delay (delay_minutes is missing)? Return a single number.

```sql
SELECT COUNT(*) AS trips_without_delay FROM trips WHERE delay_minutes IS NULL;
```
**Result:** 1 row(s); columns ['trips_without_delay']; first rows: [(9,)]


### Q13 (single_table) — ordered
**Q:** List the distinct stop names where students wait, in alphabetical order.

```sql
SELECT DISTINCT stop_name FROM students ORDER BY stop_name;
```
**Result:** 18 row(s); columns ['stop_name']; first rows: [('Airport Terminal',), ('Central Bus Stop',), ('Green Hill Park',), ('Harbor View',)]


### Q14 (single_table)
**Q:** List the trip_id, bus_id and delay_minutes of trips on 2026-03-05 that were delayed by 10 minutes or more.

```sql
SELECT trip_id, bus_id, delay_minutes FROM trips WHERE trip_date = '2026-03-05' AND delay_minutes >= 10;
```
**Result:** 8 row(s); columns ['trip_id', 'bus_id', 'delay_minutes']; first rows: [(24, 2, 21), (25, 6, 10), (28, 13, 16), (29, 14, 11)]


### Q15 (aggregation)
**Q:** How many buses are in the fleet? Return a single number.

```sql
SELECT COUNT(*) AS total_buses FROM buses;
```
**Result:** 1 row(s); columns ['total_buses']; first rows: [(20,)]


### Q16 (aggregation)
**Q:** How many students are assigned to a bus? Return a single number.

```sql
SELECT COUNT(bus_id) AS assigned_students FROM students;
```
**Result:** 1 row(s); columns ['assigned_students']; first rows: [(58,)]


### Q17 (aggregation)
**Q:** What is the total seating capacity (the sum of total_seats) of all buses?

```sql
SELECT SUM(total_seats) AS total_capacity FROM buses;
```
**Result:** 1 row(s); columns ['total_capacity']; first rows: [(990,)]


### Q18 (aggregation)
**Q:** What is the average smoke level across all alerts, rounded to 3 decimals?

```sql
SELECT ROUND(AVG(smoke_level), 3) AS avg_smoke_level FROM alerts;
```
**Result:** 1 row(s); columns ['avg_smoke_level']; first rows: [(0.371,)]


### Q19 (aggregation)
**Q:** How many alerts are there for each safety status? Return safety_status and the count.

```sql
SELECT safety_status, COUNT(*) AS alert_count FROM alerts GROUP BY safety_status;
```
**Result:** 3 row(s); columns ['safety_status', 'alert_count']; first rows: [('Critical', 3), ('Safe', 12), ('Warning', 5)]


### Q20 (aggregation)
**Q:** How many students wait at each stop? Return stop_name and the count.

```sql
SELECT stop_name, COUNT(*) AS student_count FROM students GROUP BY stop_name;
```
**Result:** 18 row(s); columns ['stop_name', 'student_count']; first rows: [('Airport Terminal', 4), ('Central Bus Stop', 6), ('Green Hill Park', 2), ('Harbor View', 2)]


### Q21 (aggregation)
**Q:** What is the average number of passengers per trip, rounded to 2 decimals?

```sql
SELECT ROUND(AVG(passengers), 2) AS avg_passengers FROM trips;
```
**Result:** 1 row(s); columns ['avg_passengers']; first rows: [(31.42,)]


### Q22 (aggregation)
**Q:** What is the average delay in minutes across all trips that have a recorded delay, rounded to 2 decimals?

```sql
SELECT ROUND(AVG(delay_minutes), 2) AS avg_delay FROM trips;
```
**Result:** 1 row(s); columns ['avg_delay']; first rows: [(13.08,)]


### Q23 (aggregation)
**Q:** How many trips did each bus make? Return bus_id and the number of trips.

```sql
SELECT bus_id, COUNT(*) AS trip_count FROM trips GROUP BY bus_id;
```
**Result:** 20 row(s); columns ['bus_id', 'trip_count']; first rows: [(1, 5), (2, 8), (3, 7), (4, 5)]


### Q24 (aggregation)
**Q:** Which buses made more than 7 trips? Return bus_id and the number of trips.

```sql
SELECT bus_id, COUNT(*) AS trip_count FROM trips GROUP BY bus_id HAVING COUNT(*) > 7;
```
**Result:** 4 row(s); columns ['bus_id', 'trip_count']; first rows: [(2, 8), (5, 8), (6, 8), (11, 9)]


### Q25 (aggregation)
**Q:** What is the total number of passengers carried on each date? Return trip_date and the total passengers.

```sql
SELECT trip_date, SUM(passengers) AS total_passengers FROM trips GROUP BY trip_date;
```
**Result:** 14 row(s); columns ['trip_date', 'total_passengers']; first rows: [('2026-03-02', 214), ('2026-03-03', 292), ('2026-03-04', 193), ('2026-03-05', 358)]


### Q26 (aggregation)
**Q:** How many students ride each bus? Include buses that have no students. Return bus_id and the student count.

```sql
SELECT b.bus_id, COUNT(s.student_id) AS student_count FROM buses b LEFT JOIN students s ON b.bus_id = s.bus_id GROUP BY b.bus_id;
```
**Result:** 20 row(s); columns ['bus_id', 'student_count']; first rows: [(1, 5), (2, 4), (3, 4), (4, 3)]


### Q27 (aggregation)
**Q:** For each safety status, what is the average smoke level, rounded to 2 decimals? Return safety_status and the average.

```sql
SELECT safety_status, ROUND(AVG(smoke_level), 2) AS avg_smoke_level FROM alerts GROUP BY safety_status;
```
**Result:** 3 row(s); columns ['safety_status', 'avg_smoke_level']; first rows: [('Critical', 0.91), ('Safe', 0.12), ('Warning', 0.65)]


### Q28 (aggregation)
**Q:** Which drivers drive more than one bus? Return the driver_name and the number of buses.

```sql
SELECT driver_name, COUNT(*) AS bus_count FROM buses GROUP BY driver_name HAVING COUNT(*) > 1;
```
**Result:** 1 row(s); columns ['driver_name', 'bus_count']; first rows: [('John Doe', 2)]


### Q29 (aggregation)
**Q:** What is the total number of available seats (total_seats minus occupied_seats) across all buses?

```sql
SELECT SUM(total_seats - occupied_seats) AS total_available FROM buses;
```
**Result:** 1 row(s); columns ['total_available']; first rows: [(364,)]


### Q30 (aggregation)
**Q:** For each bus, what is the date of its most recent trip? Return bus_id and the latest trip_date.

```sql
SELECT bus_id, MAX(trip_date) AS last_trip_date FROM trips GROUP BY bus_id;
```
**Result:** 20 row(s); columns ['bus_id', 'last_trip_date']; first rows: [(1, '2026-03-15'), (2, '2026-03-14'), (3, '2026-03-15'), (4, '2026-03-14')]


### Q31 (aggregation)
**Q:** How many different drivers are there? Return a single number.

```sql
SELECT COUNT(DISTINCT driver_name) AS driver_count FROM buses;
```
**Result:** 1 row(s); columns ['driver_count']; first rows: [(19,)]


### Q32 (join)
**Q:** List the names of students who ride a bus driven by John Doe.

```sql
SELECT s.name FROM students s JOIN buses b ON s.bus_id = b.bus_id WHERE b.driver_name = 'John Doe';
```
**Result:** 7 row(s); columns ['name']; first rows: [('Alice Gupta',), ('Bob Sharma',), ('Olivia Rao',), ('Will Smith',)]


### Q33 (join)
**Q:** List the name and stop_name of students who ride the bus on the route Route A - Downtown.

```sql
SELECT s.name, s.stop_name FROM students s JOIN buses b ON s.bus_id = b.bus_id WHERE b.route = 'Route A - Downtown';
```
**Result:** 5 row(s); columns ['name', 'stop_name']; first rows: [('Alice Gupta', 'Station 1'), ('Bob Sharma', 'Station 2'), ('Olivia Rao', 'Station 1'), ('Will Smith', 'Station 2')]


### Q34 (join)
**Q:** List the student_id and name of students who ride a bus that has a Critical alert.

```sql
SELECT s.student_id, s.name FROM students s JOIN alerts a ON s.bus_id = a.bus_id WHERE a.safety_status = 'Critical';
```
**Result:** 9 row(s); columns ['student_id', 'name']; first rows: [(108, 'Hank Joshi'), (109, 'Ivy Malhotra'), (118, 'Rose Mani'), (148, 'Wendy Wu')]


### Q35 (join)
**Q:** Which drivers have at least one alert with safety status Warning or Critical? Return the distinct driver_name values.

```sql
SELECT DISTINCT b.driver_name FROM buses b JOIN alerts a ON b.bus_id = a.bus_id WHERE a.safety_status IN ('Warning', 'Critical');
```
**Result:** 8 row(s); columns ['driver_name']; first rows: [('Jane Smith',), ('Robert Brown',), ('Rachel Anderson',), ('Liam Patel',)]


### Q36 (join)
**Q:** What are the route and driver_name of the bus that has the alert with the highest smoke level?

```sql
SELECT b.route, b.driver_name FROM alerts a JOIN buses b ON a.bus_id = b.bus_id ORDER BY a.smoke_level DESC LIMIT 1;
```
**Result:** 1 row(s); columns ['route', 'driver_name']; first rows: [('Route E - South Park', 'Robert Brown')]


### Q37 (join)
**Q:** For each bus that has at least one alert, return its route and the highest smoke level among its alerts.

```sql
SELECT b.route, MAX(a.smoke_level) AS max_smoke_level FROM buses b JOIN alerts a ON b.bus_id = a.bus_id GROUP BY b.bus_id, b.route;
```
**Result:** 18 row(s); columns ['route', 'max_smoke_level']; first rows: [('Route A - Downtown', 0.05), ('Route B - North Side', 0.85), ('Route C - East Valley', 0.12), ('Route D - West Coast', 0.01)]


### Q38 (join)
**Q:** How many students ride on buses that have a Warning alert? Return a single number.

```sql
SELECT COUNT(*) AS student_count FROM students s JOIN alerts a ON s.bus_id = a.bus_id WHERE a.safety_status = 'Warning';
```
**Result:** 1 row(s); columns ['student_count']; first rows: [(14,)]


### Q39 (join)
**Q:** For each route, return the route and the total number of passengers carried over all its trips.

```sql
SELECT b.route, SUM(t.passengers) AS total_passengers FROM buses b JOIN trips t ON b.bus_id = t.bus_id GROUP BY b.bus_id, b.route;
```
**Result:** 20 row(s); columns ['route', 'total_passengers']; first rows: [('Route A - Downtown', 213), ('Route B - North Side', 215), ('Route C - East Valley', 178), ('Route D - West Coast', 141)]


### Q40 (join)
**Q:** Which route carried the most passengers in total across all its trips? Return the route and the total.

```sql
SELECT b.route, SUM(t.passengers) AS total_passengers FROM buses b JOIN trips t ON b.bus_id = t.bus_id GROUP BY b.bus_id, b.route ORDER BY total_passengers DESC LIMIT 1;
```
**Result:** 1 row(s); columns ['route', 'total_passengers']; first rows: [("Route K - O'Hare Loop", 369)]


### Q41 (join)
**Q:** List the driver_name and route of buses whose trips had an average delay of more than 15 minutes (ignore trips without a recorded delay).

```sql
SELECT b.driver_name, b.route FROM buses b JOIN trips t ON b.bus_id = t.bus_id GROUP BY b.bus_id, b.driver_name, b.route HAVING AVG(t.delay_minutes) > 15;
```
**Result:** 7 row(s); columns ['driver_name', 'route']; first rows: [('Sarah Williams', 'Route D - West Coast'), ('Rachel Anderson', 'Route J - Junction City'), ('Maya Lin', 'Route L - Midtown'), ('Noah Kim', 'Route M - Riverside')]


### Q42 (join)
**Q:** How many trips were made by buses that have at least one Critical alert? Return a single number.

```sql
SELECT COUNT(*) AS trip_count FROM trips t JOIN alerts a ON t.bus_id = a.bus_id WHERE a.safety_status = 'Critical';
```
**Result:** 1 row(s); columns ['trip_count']; first rows: [(17,)]


### Q43 (join) — ordered
**Q:** List the trip_date and passengers of the trips made by the bus on the route Route G - Green Hills, earliest date first.

```sql
SELECT t.trip_date, t.passengers FROM trips t JOIN buses b ON t.bus_id = b.bus_id WHERE b.route = 'Route G - Green Hills' ORDER BY t.trip_date;
```
**Result:** 5 row(s); columns ['trip_date', 'passengers']; first rows: [('2026-03-02', 38), ('2026-03-04', 23), ('2026-03-05', 12), ('2026-03-07', 48)]


### Q44 (join)
**Q:** List the names of students who ride a bus with more than 40 occupied seats.

```sql
SELECT s.name FROM students s JOIN buses b ON s.bus_id = b.bus_id WHERE b.occupied_seats > 40;
```
**Result:** 22 row(s); columns ['name']; first rows: [('Alice Gupta',), ('Bob Sharma',), ('Eve Reddy',), ('Frank Nair',)]


### Q45 (join)
**Q:** List the name of each student whose stop is Station 1, together with the driver_name of their bus.

```sql
SELECT s.name, b.driver_name FROM students s JOIN buses b ON s.bus_id = b.bus_id WHERE s.stop_name = 'Station 1';
```
**Result:** 6 row(s); columns ['name', 'driver_name']; first rows: [('Alice Gupta', 'John Doe'), ('Olivia Rao', 'John Doe'), ("Aisha O'Brien", 'Liam Patel'), ('Jude Foster', 'Ethan Brooks')]


### Q46 (nested_window)
**Q:** Which buses have more occupied seats than the average number of occupied seats across all buses? Return bus_id and occupied_seats.

```sql
SELECT bus_id, occupied_seats FROM buses WHERE occupied_seats > (SELECT AVG(occupied_seats) FROM buses);
```
**Result:** 9 row(s); columns ['bus_id', 'occupied_seats']; first rows: [(1, 45), (3, 55), (5, 42), (7, 48)]


### Q47 (nested_window)
**Q:** List the routes of buses that have no alerts.

```sql
SELECT route FROM buses WHERE bus_id NOT IN (SELECT bus_id FROM alerts);
```
**Result:** 2 row(s); columns ['route']; first rows: [('Route O - Old Town',), ('Route S - Airport',)]


### Q48 (nested_window)
**Q:** List the routes of buses that have no students.

```sql
SELECT route FROM buses WHERE bus_id NOT IN (SELECT bus_id FROM students WHERE bus_id IS NOT NULL);
```
**Result:** 1 row(s); columns ['route']; first rows: [('Route O - Old Town',)]


### Q49 (nested_window)
**Q:** Rank all buses by occupied seats from highest to lowest using RANK() (buses with equal occupied seats share a rank). Return bus_id, occupied_seats and the rank.

```sql
SELECT bus_id, occupied_seats, RANK() OVER (ORDER BY occupied_seats DESC) AS seat_rank FROM buses;
```
**Result:** 20 row(s); columns ['bus_id', 'occupied_seats', 'seat_rank']; first rows: [(3, 55, 1), (7, 48, 2), (1, 45, 3), (16, 44, 4)]


### Q50 (nested_window)
**Q:** For each safety status, which alert has the highest smoke level? Return safety_status, alert_id and smoke_level.

```sql
SELECT safety_status, alert_id, smoke_level FROM (SELECT safety_status, alert_id, smoke_level, ROW_NUMBER() OVER (PARTITION BY safety_status ORDER BY smoke_level DESC) AS rn FROM alerts) WHERE rn = 1;
```
**Result:** 3 row(s); columns ['safety_status', 'alert_id', 'smoke_level']; first rows: [('Critical', 4, 0.95), ('Safe', 9, 0.33), ('Warning', 2, 0.85)]


### Q51 (nested_window)
**Q:** For each trip_date, which trip carried the most passengers? If several trips tie, return all of them. Return trip_date, trip_id and passengers.

```sql
SELECT trip_date, trip_id, passengers FROM (SELECT trip_date, trip_id, passengers, RANK() OVER (PARTITION BY trip_date ORDER BY passengers DESC) AS rk FROM trips) WHERE rk = 1;
```
**Result:** 14 row(s); columns ['trip_date', 'trip_id', 'passengers']; first rows: [('2026-03-02', 8, 54), ('2026-03-03', 12, 55), ('2026-03-04', 21, 50), ('2026-03-05', 32, 53)]


### Q52 (nested_window)
**Q:** Show a running total of passengers by date: for each trip_date return the date and the cumulative number of passengers up to and including that date.

```sql
SELECT trip_date, SUM(SUM(passengers)) OVER (ORDER BY trip_date) AS cumulative_passengers FROM trips GROUP BY trip_date;
```
**Result:** 14 row(s); columns ['trip_date', 'cumulative_passengers']; first rows: [('2026-03-02', 214), ('2026-03-03', 506), ('2026-03-04', 699), ('2026-03-05', 1057)]


### Q53 (nested_window)
**Q:** On which date was the total number of passengers the highest? Return trip_date and that total.

```sql
SELECT trip_date, SUM(passengers) AS total_passengers FROM trips GROUP BY trip_date ORDER BY total_passengers DESC LIMIT 1;
```
**Result:** 1 row(s); columns ['trip_date', 'total_passengers']; first rows: [('2026-03-12', 381)]


### Q54 (nested_window)
**Q:** Which students ride the bus that has the most students? Return the student name.

```sql
SELECT s.name FROM students s WHERE s.bus_id = (SELECT bus_id FROM students WHERE bus_id IS NOT NULL GROUP BY bus_id ORDER BY COUNT(*) DESC LIMIT 1);
```
**Result:** 5 row(s); columns ['name']; first rows: [('Alice Gupta',), ('Bob Sharma',), ('Olivia Rao',), ('Will Smith',)]


### Q55 (nested_window)
**Q:** Among buses that have no alerts, which has the lowest occupancy percentage? Return bus_id and the percentage rounded to 2 decimals.

```sql
SELECT bus_id, ROUND(occupied_seats * 100.0 / total_seats, 2) AS occupancy_pct FROM buses WHERE bus_id NOT IN (SELECT bus_id FROM alerts) ORDER BY occupied_seats * 100.0 / total_seats ASC LIMIT 1;
```
**Result:** 1 row(s); columns ['bus_id', 'occupancy_pct']; first rows: [(19, 29.09)]


### Q56 (nested_window)
**Q:** For each trip_date, return the total passengers and the change compared with the previous date (NULL for the first date). Return trip_date, total_passengers and change.

```sql
SELECT trip_date, total_passengers, total_passengers - LAG(total_passengers) OVER (ORDER BY trip_date) AS change FROM (SELECT trip_date, SUM(passengers) AS total_passengers FROM trips GROUP BY trip_date);
```
**Result:** 14 row(s); columns ['trip_date', 'total_passengers', 'change']; first rows: [('2026-03-02', 214, None), ('2026-03-03', 292, 78), ('2026-03-04', 193, -99), ('2026-03-05', 358, 165)]


### Q57 (nested_window)
**Q:** Which buses never had a trip delayed by more than 20 minutes? Return bus_id.

```sql
SELECT bus_id FROM buses WHERE bus_id NOT IN (SELECT bus_id FROM trips WHERE delay_minutes > 20);
```
**Result:** 6 row(s); columns ['bus_id']; first rows: [(1,), (6,), (7,), (9,)]


### Q58 (nested_window)
**Q:** List the stops that have more students than the average number of students per stop. Return stop_name and the student count.

```sql
SELECT stop_name, COUNT(*) AS student_count FROM students GROUP BY stop_name HAVING COUNT(*) > (SELECT AVG(c) FROM (SELECT COUNT(*) AS c FROM students GROUP BY stop_name));
```
**Result:** 9 row(s); columns ['stop_name', 'student_count']; first rows: [('Airport Terminal', 4), ('Central Bus Stop', 6), ('North Gate', 5), ('Oakridge Mall', 5)]


### Q59 (nested_window)
**Q:** Which buses have exactly the same number of occupied seats as another bus? Return bus_id and occupied_seats.

```sql
SELECT bus_id, occupied_seats FROM buses WHERE occupied_seats IN (SELECT occupied_seats FROM buses GROUP BY occupied_seats HAVING COUNT(*) > 1);
```
**Result:** 2 row(s); columns ['bus_id', 'occupied_seats']; first rows: [(12, 28), (17, 28)]


### Q60 (nested_window)
**Q:** For each bus, how many of its trips were delayed by more than 15 minutes? Include only buses with at least one such trip. Return bus_id and the count.

```sql
SELECT bus_id, COUNT(*) AS delayed_trips FROM trips WHERE delay_minutes > 15 GROUP BY bus_id;
```
**Result:** 18 row(s); columns ['bus_id', 'delayed_trips']; first rows: [(1, 2), (2, 2), (3, 3), (4, 4)]


### Q61 (nested_window)
**Q:** How many buses have more students than bus 2 has? Return a single number.

```sql
SELECT COUNT(*) AS bus_count FROM (SELECT bus_id FROM students WHERE bus_id IS NOT NULL GROUP BY bus_id HAVING COUNT(*) > (SELECT COUNT(*) FROM students WHERE bus_id = 2));
```
**Result:** 1 row(s); columns ['bus_count']; first rows: [(1,)]


### Q62 (nested_window)
**Q:** How many buses have more than 3 students assigned? Return a single number.

```sql
SELECT COUNT(*) AS bus_count FROM (SELECT bus_id FROM students WHERE bus_id IS NOT NULL GROUP BY bus_id HAVING COUNT(*) > 3);
```
**Result:** 1 row(s); columns ['bus_count']; first rows: [(4,)]

