import datetime
import random
import shutil
import sqlite3
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SRC_DB = REPO_ROOT / "data" / "smart_bus.db"
DEFAULT_DST_DB = REPO_ROOT / "data" / "smart_bus_eval.db"

NEW_BUSES = [
    # (bus_id, route, total_seats, occupied_seats, driver_name)
    # Note: 'John Doe' also drives bus 1 (duplicate driver);
    #       occupied_seats=28 is tied on buses 12 and 17 (below rank 1=55, rank 2=48).
    (11, "Route K - O'Hare Loop", 50, 34, "Liam Patel"),
    (12, "Route L - Midtown", 45, 28, "Maya Lin"),
    (13, "Route M - Riverside", 55, 41, "Noah Kim"),
    (14, "Route N - Tech Park", 40, 22, "John Doe"),
    (15, "Route O - Old Town", 50, 18, "Olivia Cruz"),
    (16, "Route P - University", 60, 44, "Ethan Brooks"),
    (17, "Route Q - Lakeview", 45, 28, "Sophia Rao"),
    (18, "Route R - Oakridge", 50, 39, "Lucas Meyer"),
    (19, "Route S - Airport", 55, 16, "Chloe Bennett"),
    (20, "Route T - Hillcrest", 40, 31, "Mason Clark"),
]

NEW_STUDENTS = [
    # (student_id, name, bus_id, stop_name)
    # Note: bus 15 has 0 students; student_id 159 & 160 have bus_id=None; Aisha O'Brien has an apostrophe.
    (126, "Aisha O'Brien", 11, "Station 1"),
    (127, "Ben Turner", 11, "Oakridge Mall"),
    (128, "Cara Diaz", 12, "North Gate"),
    (129, "Devon Scott", 12, "Tech Campus"),
    (130, "Elena Novak", 13, "Central Bus Stop"),
    (131, "Farhan Ali", 13, "Riverfront"),
    (132, "Grace Cho", 14, "West End"),
    (133, "Hector Ruiz", 14, "Valley Hub"),
    (134, "Iris Wang", 16, "Airport Terminal"),
    (135, "Jude Foster", 16, "Station 1"),
    (136, "Kira Singh", 17, "Oakridge Mall"),
    (137, "Leo Price", 17, "North Gate"),
    (138, "Mina Park", 18, "Tech Campus"),
    (139, "Nolan Gray", 18, "Riverfront"),
    (140, "Owen Hayes", 19, "Central Bus Stop"),
    (141, "Priya Nair", 19, "Airport Terminal"),
    (142, "Quinn Ross", 20, "West End"),
    (143, "Rohan Mehta", 20, "Valley Hub"),
    (144, "Sana Khan", 1, "Oakridge Mall"),
    (145, "Toby Reed", 2, "Tech Campus"),
    (146, "Uma Bose", 3, "Riverfront"),
    (147, "Victor Cole", 4, "Airport Terminal"),
    (148, "Wendy Wu", 5, "Station 1"),
    (149, "Xander Bell", 6, "North Gate"),
    (150, "Yara Ahmed", 7, "Central Bus Stop"),
    (151, "Zane Cooper", 8, "West End"),
    (152, "Aria Jenkins", 9, "Valley Hub"),
    (153, "Blake Perry", 10, "Oakridge Mall"),
    (154, "Cora Long", 11, "Tech Campus"),
    (155, "Dylan Ward", 12, "Riverfront"),
    (156, "Eva Hughes", 13, "Airport Terminal"),
    (157, "Felix Morris", 16, "Central Bus Stop"),
    (158, "Gina Torres", 18, "Station 1"),
    (159, "Hugo Sanders", None, "North Gate"),
    (160, "Isla Fisher", None, "Oakridge Mall"),
]

NEW_ALERTS = [
    # (alert_id, bus_id, smoke_level, safety_status)
    # Note: buses 11 and 12 have 2 alerts; buses 15 and 19 have 0 alerts.
    (11, 11, 0.22, "Safe"),
    (12, 11, 0.78, "Warning"),
    (13, 12, 0.14, "Safe"),
    (14, 12, 0.91, "Critical"),
    (15, 13, 0.09, "Safe"),
    (16, 14, 0.64, "Warning"),
    (17, 16, 0.04, "Safe"),
    (18, 17, 0.88, "Critical"),
    (19, 18, 0.19, "Safe"),
    (20, 20, 0.52, "Warning"),
]


def _generate_trips(rng: random.Random) -> list[tuple[int, int, str, int, int | None]]:
    start_date = datetime.date(2026, 3, 2)
    dates = [(start_date + datetime.timedelta(days=d)).isoformat() for d in range(14)]
    bus_ids = list(range(1, 21))

    all_pairs = [(d, b) for d in dates for b in bus_ids]
    rng.shuffle(all_pairs)
    chosen_pairs = sorted(all_pairs[:120])

    present_buses = {b for _, b in chosen_pairs}
    if len(present_buses) < 20:
        missing = [b for b in bus_ids if b not in present_buses]
        for idx, b in enumerate(missing):
            chosen_pairs[idx] = (dates[idx % 14], b)
        chosen_pairs.sort()

    trips = []
    for trip_id, (trip_date, bus_id) in enumerate(chosen_pairs, start=1):
        passengers = rng.randint(8, 55)
        delay_minutes = None if rng.random() < 0.10 else rng.randint(0, 25)
        trips.append((trip_id, bus_id, trip_date, passengers, delay_minutes))
    return trips


def verify_eval_db(src_path: Path, dst_path: Path) -> dict[str, int]:
    src = sqlite3.connect(f"file:{src_path.resolve()}?mode=ro", uri=True)
    dst = sqlite3.connect(f"file:{dst_path.resolve()}?mode=ro", uri=True)
    try:
        counts = {
            tbl: dst.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            for tbl in ("buses", "students", "alerts", "trips")
        }
        assert counts["buses"] == 20, f"Expected 20 buses, got {counts['buses']}"
        assert counts["students"] == 60, f"Expected 60 students, got {counts['students']}"
        assert counts["alerts"] == 20, f"Expected 20 alerts, got {counts['alerts']}"
        assert counts["trips"] == 120, f"Expected 120 trips, got {counts['trips']}"

        for tbl, order_col, orig_n in (("buses", "bus_id", 10), ("students", "student_id", 25), ("alerts", "alert_id", 10)):
            orig_rows = src.execute(f"SELECT * FROM {tbl} ORDER BY {order_col}").fetchall()
            eval_rows = dst.execute(f"SELECT * FROM {tbl} ORDER BY {order_col} LIMIT ?", (orig_n,)).fetchall()
            assert orig_rows == eval_rows, f"Original rows mismatch in {tbl}"

        zero_student_buses = [
            r[0]
            for r in dst.execute(
                "SELECT b.bus_id FROM buses b LEFT JOIN students s ON b.bus_id = s.bus_id "
                "GROUP BY b.bus_id HAVING COUNT(s.student_id) = 0"
            ).fetchall()
        ]
        assert len(zero_student_buses) >= 1, "Expected at least 1 bus with 0 students"

        zero_alert_buses = [
            r[0]
            for r in dst.execute(
                "SELECT b.bus_id FROM buses b LEFT JOIN alerts a ON b.bus_id = a.bus_id "
                "GROUP BY b.bus_id HAVING COUNT(a.alert_id) = 0"
            ).fetchall()
        ]
        multi_alert_buses = [
            r[0]
            for r in dst.execute(
                "SELECT bus_id FROM alerts GROUP BY bus_id HAVING COUNT(*) >= 2"
            ).fetchall()
        ]
        assert len(zero_alert_buses) >= 2 and 15 in zero_alert_buses, f"Unexpected zero-alert buses: {zero_alert_buses}"
        assert len(multi_alert_buses) >= 2, f"Expected >=2 buses with >=2 alerts: {multi_alert_buses}"

        null_bus_students = dst.execute("SELECT COUNT(*) FROM students WHERE bus_id IS NULL").fetchone()[0]
        assert null_bus_students >= 2, f"Expected >=2 students with NULL bus_id, got {null_bus_students}"

        dup_drivers = dst.execute(
            "SELECT driver_name, COUNT(*) FROM buses GROUP BY driver_name HAVING COUNT(*) > 1"
        ).fetchall()
        assert len(dup_drivers) == 1, f"Expected 1 duplicate driver, got {dup_drivers}"

        top_two = [
            r[0]
            for r in dst.execute(
                "SELECT DISTINCT occupied_seats FROM buses ORDER BY occupied_seats DESC LIMIT 2"
            ).fetchall()
        ]
        ties = dst.execute(
            "SELECT occupied_seats, COUNT(*) FROM buses GROUP BY occupied_seats HAVING COUNT(*) >= 2"
        ).fetchall()
        assert ties and all(val not in top_two for val, _ in ties), f"Invalid occupied_seats tie: {ties}, top_two={top_two}"

        null_delays = dst.execute("SELECT COUNT(*) FROM trips WHERE delay_minutes IS NULL").fetchone()[0]
        trip_buses = dst.execute("SELECT COUNT(DISTINCT bus_id) FROM trips").fetchone()[0]
        assert null_delays >= 1, "Expected NULL delay_minutes rows in trips"
        assert trip_buses == 20, f"Expected all 20 buses in trips, got {trip_buses}"

        fk_errors = dst.execute("PRAGMA foreign_key_check").fetchall()
        assert fk_errors == [], f"Foreign key check failed: {fk_errors}"
        integrity = dst.execute("PRAGMA integrity_check").fetchone()[0]
        assert integrity == "ok", f"Integrity check failed: {integrity}"

        print("Guarantees verified:")
        print(f"  Row counts: {counts}")
        print("  Original 10/25/10 rows: byte-identical")
        print(f"  Buses with 0 students: {zero_student_buses}")
        print(f"  Buses with 0 alerts: {zero_alert_buses}")
        print(f"  Buses with >=2 alerts: {multi_alert_buses}")
        print(f"  Students with NULL bus_id: {null_bus_students}")
        print(f"  Duplicate driver: {dup_drivers}")
        print(f"  Tied occupied_seats (top_two={top_two}): {ties}")
        print(f"  Trips NULL delay_minutes rows: {null_delays} / {counts['trips']} (buses covered: {trip_buses})")
        print("  PRAGMA foreign_key_check: empty (OK)")
        print("  PRAGMA integrity_check: ok")
        return counts
    finally:
        src.close()
        dst.close()


def build_eval_db(
    src_path: Path = DEFAULT_SRC_DB,
    dst_path: Path = DEFAULT_DST_DB,
) -> dict[str, int]:
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src_path, dst_path)

    conn = sqlite3.connect(dst_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executemany(
            "INSERT INTO buses (bus_id, route, total_seats, occupied_seats, driver_name) VALUES (?, ?, ?, ?, ?)",
            NEW_BUSES,
        )
        conn.executemany(
            "INSERT INTO students (student_id, name, bus_id, stop_name) VALUES (?, ?, ?, ?)",
            NEW_STUDENTS,
        )
        conn.executemany(
            "INSERT INTO alerts (alert_id, bus_id, smoke_level, safety_status) VALUES (?, ?, ?, ?)",
            NEW_ALERTS,
        )
        conn.execute(
            """
            CREATE TABLE trips (
                trip_id INTEGER PRIMARY KEY,
                bus_id INTEGER REFERENCES buses(bus_id),
                trip_date TEXT NOT NULL,
                passengers INTEGER NOT NULL,
                delay_minutes INTEGER
            )
            """
        )
        trips = _generate_trips(random.Random(42))
        conn.executemany(
            "INSERT INTO trips (trip_id, bus_id, trip_date, passengers, delay_minutes) VALUES (?, ?, ?, ?, ?)",
            trips,
        )
        conn.commit()
    finally:
        conn.close()

    return verify_eval_db(src_path, dst_path)


if __name__ == "__main__":
    build_eval_db()
