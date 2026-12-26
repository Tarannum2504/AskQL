-- Q01
SELECT bus_id, route FROM buses WHERE occupied_seats > 40;

-- Q02
SELECT bus_id, route FROM buses ORDER BY occupied_seats DESC LIMIT 1;

-- Q03
SELECT bus_id, (total_seats - occupied_seats) AS available_seats FROM buses WHERE (total_seats - occupied_seats) >= 25;

-- Q04
SELECT alert_id, bus_id, smoke_level FROM alerts WHERE safety_status = 'Critical';

-- Q05
SELECT alert_id, smoke_level FROM alerts WHERE smoke_level > 0.5 ORDER BY smoke_level DESC;

-- Q06
SELECT driver_name FROM buses WHERE route LIKE '%Park%';

-- Q07
SELECT student_id, name FROM students WHERE name LIKE '%''%';

-- Q08
SELECT bus_id, driver_name FROM buses WHERE route LIKE '%O''Hare Loop%';

-- Q09
SELECT student_id, name FROM students WHERE bus_id IS NULL;

-- Q10
SELECT bus_id, route, ROUND(occupied_seats * 100.0 / total_seats, 2) AS occupancy_pct FROM buses ORDER BY occupancy_pct DESC LIMIT 3;

-- Q11
SELECT bus_id, route, ROUND(occupied_seats * 100.0 / total_seats, 2) AS occupancy_pct FROM buses WHERE occupied_seats * 100.0 / total_seats > 90;

-- Q12
SELECT COUNT(*) FROM trips WHERE delay_minutes IS NULL;

-- Q13
SELECT DISTINCT stop_name FROM students ORDER BY stop_name ASC;

-- Q14
SELECT trip_id, bus_id, delay_minutes FROM trips WHERE trip_date = '2026-03-05' AND delay_minutes >= 10;

-- Q15
SELECT COUNT(*) FROM buses;

-- Q16
SELECT COUNT(*) FROM students WHERE bus_id IS NOT NULL;

-- Q17
SELECT SUM(total_seats) FROM buses;

-- Q18
SELECT ROUND(AVG(smoke_level), 3) FROM alerts;

-- Q19
SELECT safety_status, COUNT(*) FROM alerts GROUP BY safety_status;

-- Q20
SELECT stop_name, COUNT(*) FROM students GROUP BY stop_name;

-- Q21
SELECT ROUND(AVG(passengers), 2) FROM trips;

-- Q22
SELECT ROUND(AVG(delay_minutes), 2) FROM trips WHERE delay_minutes IS NOT NULL;

-- Q23
SELECT bus_id, COUNT(*) FROM trips GROUP BY bus_id;

-- Q24
SELECT bus_id, COUNT(*) AS trip_count FROM trips GROUP BY bus_id HAVING COUNT(*) > 7;

-- Q25
SELECT trip_date, SUM(passengers) FROM trips GROUP BY trip_date;

-- Q26
SELECT b.bus_id, COUNT(s.student_id) FROM buses b LEFT JOIN students s ON b.bus_id = s.bus_id GROUP BY b.bus_id;

-- Q27
SELECT safety_status, ROUND(AVG(smoke_level), 2) FROM alerts GROUP BY safety_status;

-- Q28
SELECT driver_name, COUNT(*) FROM buses GROUP BY driver_name HAVING COUNT(*) > 1;

-- Q29
SELECT SUM(total_seats - occupied_seats) FROM buses;

-- Q30
SELECT bus_id, MAX(trip_date) FROM trips GROUP BY bus_id;

-- Q31
SELECT COUNT(DISTINCT driver_name) FROM buses;

-- Q32
SELECT s.name FROM students s JOIN buses b ON s.bus_id = b.bus_id WHERE b.driver_name = 'John Doe';

-- Q33
SELECT s.name, s.stop_name FROM students s JOIN buses b ON s.bus_id = b.bus_id WHERE b.route = 'Route A - Downtown';

-- Q34
SELECT DISTINCT s.student_id, s.name FROM students s JOIN alerts a ON s.bus_id = a.bus_id WHERE a.safety_status = 'Critical';

-- Q35
SELECT DISTINCT b.driver_name FROM buses b JOIN alerts a ON b.bus_id = a.bus_id WHERE a.safety_status IN ('Warning', 'Critical');

-- Q36
SELECT b.route, b.driver_name FROM alerts a JOIN buses b ON a.bus_id = b.bus_id ORDER BY a.smoke_level DESC LIMIT 1;

-- Q37
SELECT b.route, MAX(a.smoke_level) FROM buses b JOIN alerts a ON b.bus_id = a.bus_id GROUP BY b.bus_id, b.route;

-- Q38
SELECT COUNT(DISTINCT s.student_id) FROM students s JOIN alerts a ON s.bus_id = a.bus_id WHERE a.safety_status = 'Warning';

-- Q39
SELECT b.route, SUM(t.passengers) FROM buses b LEFT JOIN trips t ON b.bus_id = t.bus_id GROUP BY b.bus_id, b.route;

-- Q40
SELECT b.route, SUM(t.passengers) AS total_passengers FROM buses b JOIN trips t ON b.bus_id = t.bus_id GROUP BY b.bus_id, b.route ORDER BY total_passengers DESC LIMIT 1;

-- Q41
SELECT b.driver_name, b.route FROM buses b JOIN trips t ON b.bus_id = t.bus_id WHERE t.delay_minutes IS NOT NULL GROUP BY b.bus_id, b.driver_name, b.route HAVING AVG(t.delay_minutes) > 15;

-- Q42
SELECT COUNT(*) FROM trips t WHERE t.bus_id IN (SELECT bus_id FROM alerts WHERE safety_status = 'Critical');

-- Q43
SELECT t.trip_date, t.passengers FROM trips t JOIN buses b ON t.bus_id = b.bus_id WHERE b.route = 'Route G - Green Hills' ORDER BY t.trip_date ASC;

-- Q44
SELECT s.name FROM students s JOIN buses b ON s.bus_id = b.bus_id WHERE b.occupied_seats > 40;

-- Q45
SELECT s.name, b.driver_name FROM students s LEFT JOIN buses b ON s.bus_id = b.bus_id WHERE s.stop_name = 'Station 1';

-- Q46
SELECT bus_id, occupied_seats FROM buses WHERE occupied_seats > (SELECT AVG(occupied_seats) FROM buses);

-- Q47
SELECT route FROM buses WHERE bus_id NOT IN (SELECT DISTINCT bus_id FROM alerts WHERE bus_id IS NOT NULL);

-- Q48
SELECT route FROM buses WHERE bus_id NOT IN (SELECT DISTINCT bus_id FROM students WHERE bus_id IS NOT NULL);

-- Q49
SELECT bus_id, occupied_seats, RANK() OVER (ORDER BY occupied_seats DESC) AS rnk FROM buses;

-- Q50
WITH ranked AS (SELECT safety_status, alert_id, smoke_level, RANK() OVER (PARTITION BY safety_status ORDER BY smoke_level DESC) AS rnk FROM alerts) SELECT safety_status, alert_id, smoke_level FROM ranked WHERE rnk = 1;

-- Q51
WITH ranked AS (SELECT trip_date, trip_id, passengers, RANK() OVER (PARTITION BY trip_date ORDER BY passengers DESC) AS rnk FROM trips) SELECT trip_date, trip_id, passengers FROM ranked WHERE rnk = 1;

-- Q52
WITH daily AS (SELECT trip_date, SUM(passengers) AS day_pax FROM trips GROUP BY trip_date) SELECT trip_date, SUM(day_pax) OVER (ORDER BY trip_date) AS cum_pax FROM daily ORDER BY trip_date;

-- Q53
SELECT trip_date, SUM(passengers) AS total_pax FROM trips GROUP BY trip_date ORDER BY total_pax DESC LIMIT 1;

-- Q54
WITH counts AS (SELECT bus_id, COUNT(*) AS cnt FROM students WHERE bus_id IS NOT NULL GROUP BY bus_id), top_bus AS (SELECT bus_id FROM counts ORDER BY cnt DESC LIMIT 1) SELECT s.name FROM students s JOIN top_bus t ON s.bus_id = t.bus_id;

-- Q55
SELECT bus_id, ROUND(occupied_seats * 100.0 / total_seats, 2) AS pct FROM buses WHERE bus_id NOT IN (SELECT DISTINCT bus_id FROM alerts WHERE bus_id IS NOT NULL) ORDER BY pct ASC LIMIT 1;

-- Q56
WITH daily AS (SELECT trip_date, SUM(passengers) AS total_passengers FROM trips GROUP BY trip_date) SELECT trip_date, total_passengers, total_passengers - LAG(total_passengers) OVER (ORDER BY trip_date) AS change FROM daily ORDER BY trip_date;

-- Q57
SELECT bus_id FROM buses WHERE bus_id NOT IN (SELECT DISTINCT bus_id FROM trips WHERE delay_minutes > 20 AND bus_id IS NOT NULL);

-- Q58
WITH stop_counts AS (SELECT stop_name, COUNT(*) AS cnt FROM students GROUP BY stop_name) SELECT stop_name, cnt FROM stop_counts WHERE cnt > (SELECT AVG(cnt) FROM stop_counts);

-- Q59
SELECT bus_id, occupied_seats FROM buses WHERE occupied_seats IN (SELECT occupied_seats FROM buses GROUP BY occupied_seats HAVING COUNT(*) > 1);

-- Q60
SELECT bus_id, COUNT(*) AS delayed_count FROM trips WHERE delay_minutes > 15 GROUP BY bus_id;

-- Q61
SELECT COUNT(*) FROM (SELECT bus_id FROM students WHERE bus_id IS NOT NULL GROUP BY bus_id HAVING COUNT(*) > (SELECT COUNT(*) FROM students WHERE bus_id = 2));

-- Q62
SELECT COUNT(*) FROM (SELECT bus_id FROM students WHERE bus_id IS NOT NULL GROUP BY bus_id HAVING COUNT(*) > 3);
