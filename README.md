# AgroTime

**Time-series storage for smart agriculture** — a small DBMS course project that stores time-stamped farm sensor readings in MySQL and displays them in a local web dashboard.

The first version uses a manual web form and clearly labeled simulated readings. It does not require physical sensors or an internet connection for the dashboard itself. The 30% soil-moisture value is a configurable demonstration threshold, not a general farming recommendation.

## What the project includes

- A MySQL database with an `app_user` account table and three agriculture tables: `farm_site`, `sensor_station`, and `sensor_reading`.
- Sign-up and sign-in; passwords are stored as hashes.
- Primary keys, foreign keys, unique constraints, and time-based indexes.
- A daily summary view and example SQL queries for the DBMS presentation.
- A Flask web app with sign-in/sign-up, a two-option home screen, a manual input form, and a farm-specific readings table with date filters.
- An optional script that creates two unassigned demo stations and 112 simulated readings. Signed-in farms never see those demo readings.

## Requirements

- MySQL 8 or a compatible MariaDB installation
- Python 3.10 or newer

## Setup on Windows

1. Start the MySQL server. In MySQL Workbench, open `database/schema.sql` and run the full script. This creates the `agrotime` database, tables, and view. Whenever the schema file changes, run it again; `CREATE TABLE IF NOT EXISTS` keeps existing readings.
2. Open Command Prompt in this project folder and create a Python environment:

   ```cmd
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. Set the MySQL connection settings for this Command Prompt window. Use the password configured for your MySQL account:

   ```cmd
   set "MYSQL_HOST=127.0.0.1"
   set "MYSQL_PORT=3307"
   set "MYSQL_USER=root"
   set "MYSQL_PASSWORD=your-mysql-password"
   set "MYSQL_DATABASE=agrotime"
   ```

   Replace `your-mysql-password` with the password you set during MySQL configuration. If the local MySQL account has no password, use `set "MYSQL_PASSWORD="`. Keep this Command Prompt window open so the settings remain active.

4. Start the web app and open `http://127.0.0.1:5000` in a browser:

   ```cmd
   .\.venv\Scripts\python.exe app.py
   ```

Keep the Command Prompt window open while using the local dashboard. Press `Ctrl+C` there to stop the app.

## How to use the demo

1. Sign up with your name, farm name, email, and password, then sign in. The account gets its own sensor station.
2. Choose **Enter data** to add a reading, or **View all data** to view the stored records.
3. The readings page shows every record for the signed-in farm; date fields can narrow the list. Other accounts' data and unassigned sample stations are excluded.
4. To demonstrate duplicate protection, try adding another reading for the same station and exact same timestamp.

For a separate SQL-only demo dataset, run `database/schema.sql` first and then `.\.venv\Scripts\python.exe seed_data.py`. The generated station readings are unassigned, so they do not appear in a signed-in farm's dashboard.

## Database explanation for the presentation

- `app_user` stores each account and a password hash; email is unique.
- `farm_site` stores each farm or demo site once; the farm name entered at sign-up becomes its site name.
- `sensor_station.site_id` is a foreign key to `farm_site.site_id`; one farm can have several stations.
- `user_station` links a signed-in account to its own sensor station. Unassigned demo stations are excluded from that account's dashboard.
- `sensor_reading.station_id` is a foreign key to `sensor_station.station_id`; one station can have readings at many timestamps.
- `reading_id` is the primary key for a reading. `uq_station_recorded_at` prevents two readings for the same station at the same timestamp.
- `idx_reading_recorded_at` helps database queries that search readings by time. The unique station/time key also supports lookups for one station over time.
- `v_daily_station_summary` groups readings by station and calendar date and calculates averages and total rainfall.

Run `database/queries.sql` in MySQL Workbench to show joins, a time range filter, `GROUP BY`, an aggregate view, the demo moisture threshold, and `EXPLAIN` for a time-based query.

## Project scope

The app is a classroom data-storage and reporting demo. Measurements are entered by a person or loaded as simulated data. A physical IoT device, automatic irrigation, and crop-specific advice are outside this first version. A future sensor could send readings to the same database through an API.
