"""Add repeatable, clearly simulated sample data for the AgroTime demo."""

from datetime import datetime, timedelta
import math

from db import get_connection


def main():
    connection = get_connection()
    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO farm_site (site_name, location)
            VALUES (%s, %s)
            ON DUPLICATE KEY UPDATE location = VALUES(location)
            """,
            ("Demo Farm", "Gazipur, Bangladesh"),
        )
        cursor.execute("SELECT site_id FROM farm_site WHERE site_name = %s", ("Demo Farm",))
        site_id = cursor.fetchone()[0]

        stations = [
            ("AG-01", "North Field Station"),
            ("AG-02", "South Field Station"),
        ]
        station_ids = []
        for code, name in stations:
            cursor.execute(
                """
                INSERT INTO sensor_station (site_id, station_code, station_name)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE station_name = VALUES(station_name), site_id = VALUES(site_id)
                """,
                (site_id, code, name),
            )
            cursor.execute("SELECT station_id FROM sensor_station WHERE station_code = %s", (code,))
            station_ids.append(cursor.fetchone()[0])

        now = datetime.now()
        end_at = now.replace(hour=18, minute=0, second=0, microsecond=0)
        if end_at > now:
            end_at -= timedelta(days=1)

        rows = []
        for station_number, station_id in enumerate(station_ids):
            phase = station_number * 0.9
            for index in range(56):
                recorded_at = end_at - timedelta(hours=(55 - index) * 6)
                temperature = 25 + 4.5 * math.sin(index * 0.23 + phase)
                humidity = 65 - 13 * math.sin(index * 0.19 + phase)
                soil_moisture = 39 + 19 * math.sin(index * 0.17 + phase) + 5 * math.sin(index * 0.51)
                rainfall = max(0, 2.8 * (math.sin(index * 0.41 + phase) - 0.25))
                rows.append((
                    station_id,
                    recorded_at,
                    round(temperature, 2),
                    round(humidity, 2),
                    round(soil_moisture, 2),
                    round(rainfall, 2),
                ))

        cursor.executemany(
            """
            INSERT INTO sensor_reading
                (station_id, recorded_at, temperature_c, humidity_pct, soil_moisture_pct, rainfall_mm)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                temperature_c = VALUES(temperature_c),
                humidity_pct = VALUES(humidity_pct),
                soil_moisture_pct = VALUES(soil_moisture_pct),
                rainfall_mm = VALUES(rainfall_mm)
            """,
            rows,
        )
        connection.commit()
        print(f"Sample data added: {len(station_ids)} stations, {len(rows)} readings.")
        print("Note: This data is synthetic and does not represent real sensor measurements.")
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    main()
