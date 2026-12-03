"""AgroTime: a small Flask + MySQL time-series demo for smart agriculture."""

import os
import re
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
import mysql.connector
from mysql.connector import Error, IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3307")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "agrotime"),
}


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Please sign in to continue."}), 401
            return redirect(url_for("signin"))
        return view(*args, **kwargs)
    return wrapped


def json_safe(value):
    """Convert MySQL date/decimal values into values Flask can serialize."""
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, (datetime, date)):
        return value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def db_error(error):
    return jsonify({
        "error": "Could not connect to the database. Make sure MySQL is running and database/schema.sql has been executed.",
        "detail": str(error),
    }), 503


def parse_station_id(raw_value):
    if raw_value in (None, ""):
        return None
    try:
        station_id = int(raw_value)
        if station_id < 1:
            raise ValueError
        return station_id
    except (TypeError, ValueError):
        raise ValueError("Select a valid sensor station.")


def parse_date(raw_value, label):
    if not raw_value:
        return None
    try:
        return datetime.strptime(raw_value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError(f"Enter the {label} date in YYYY-MM-DD format.")


def parse_decimal(payload, field, label, minimum, maximum):
    raw_value = payload.get(field)
    try:
        value = Decimal(str(raw_value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Enter a number for {label}.")
    if not value.is_finite() or value < minimum or value > maximum:
        raise ValueError(f"{label} must be between {minimum} and {maximum}.")
    return value


def create_farm_station(cursor, user_id, farm_name):
    """Create or reuse the farm site, then give this account a private station."""
    cursor.execute(
        "INSERT IGNORE INTO farm_site (site_name, location) VALUES (%s, %s)",
        (farm_name, "Not specified"),
    )
    cursor.execute("SELECT site_id FROM farm_site WHERE site_name = %s", (farm_name,))
    site = cursor.fetchone()
    if not site:
        raise Error("Could not create the farm site")
    site_id = site[0]

    station_code = f"U{user_id:06d}"
    cursor.execute(
        "INSERT INTO sensor_station (site_id, station_code, station_name) VALUES (%s, %s, %s)",
        (site_id, station_code, "Main Sensor Station"),
    )
    station_id = cursor.lastrowid
    cursor.execute(
        "INSERT INTO user_station (user_id, station_id) VALUES (%s, %s)",
        (user_id, station_id),
    )


@app.get("/")
def index():
    return redirect(url_for("home" if session.get("user_id") else "signin"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if session.get("user_id"):
        return redirect(url_for("home"))
    error = None
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        farm_name = request.form.get("farm_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        if len(full_name) < 2 or len(full_name) > 100:
            error = "Name must be between 2 and 100 characters."
        elif len(farm_name) < 2 or len(farm_name) > 100:
            error = "Farm name must be between 2 and 100 characters."
        elif not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            error = "Enter a valid email address."
        elif len(password) < 8:
            error = "Password must be at least 8 characters long."
        elif password != confirm_password:
            error = "The passwords do not match."
        else:
            connection = None
            cursor = None
            try:
                connection = get_connection()
                cursor = connection.cursor()
                cursor.execute(
                    "INSERT INTO app_user (full_name, email, password_hash) VALUES (%s, %s, %s)",
                    (full_name, email, generate_password_hash(password)),
                )
                user_id = cursor.lastrowid
                create_farm_station(cursor, user_id, farm_name)
                connection.commit()
                flash("Account created. Sign in with your email and password.", "success")
                return redirect(url_for("signin"))
            except IntegrityError:
                if connection:
                    connection.rollback()
                error = "An account with this email already exists. Please sign in."
            except Error:
                if connection:
                    connection.rollback()
                error = "The account could not be created. Check the MySQL connection and schema."
            finally:
                if cursor:
                    cursor.close()
                if connection and connection.is_connected():
                    connection.close()
    return render_template("auth.html", mode="signup", error=error)


@app.route("/signin", methods=["GET", "POST"])
def signin():
    if session.get("user_id"):
        return redirect(url_for("home"))
    error = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        connection = None
        cursor = None
        try:
            connection = get_connection()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                """
                SELECT u.user_id, u.full_name, u.password_hash,
                       (SELECT f.site_name
                        FROM user_station AS us
                        JOIN sensor_station AS s ON s.station_id = us.station_id
                        JOIN farm_site AS f ON f.site_id = s.site_id
                        WHERE us.user_id = u.user_id
                        ORDER BY s.station_id
                        LIMIT 1) AS farm_name
                FROM app_user AS u
                WHERE u.email = %s
                """,
                (email,),
            )
            user = cursor.fetchone()
            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session["user_id"] = user["user_id"]
                session["user_name"] = user["full_name"]
                if not user["farm_name"]:
                    return redirect(url_for("farm_setup"))
                session["farm_name"] = user["farm_name"]
                return redirect(url_for("home"))
            error = "The email or password is incorrect."
        except Error:
            error = "Could not connect to MySQL. Make sure the server is running."
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()
    return render_template("auth.html", mode="signin", error=error)


@app.route("/farm-setup", methods=["GET", "POST"])
@login_required
def farm_setup():
    if session.get("farm_name"):
        return redirect(url_for("home"))
    error = None
    if request.method == "POST":
        farm_name = request.form.get("farm_name", "").strip()
        if len(farm_name) < 2 or len(farm_name) > 100:
            error = "Farm name must be between 2 and 100 characters."
        else:
            connection = None
            cursor = None
            try:
                connection = get_connection()
                cursor = connection.cursor()
                create_farm_station(cursor, session["user_id"], farm_name)
                connection.commit()
                session["farm_name"] = farm_name
                return redirect(url_for("home"))
            except Error:
                if connection:
                    connection.rollback()
                error = "The farm could not be created. Make sure the updated schema.sql has been executed."
            finally:
                if cursor:
                    cursor.close()
                if connection and connection.is_connected():
                    connection.close()
    return render_template("farm_setup.html", user_name=session.get("user_name", "User"), error=error)


@app.post("/signout")
@login_required
def signout():
    session.clear()
    return redirect(url_for("signin"))


@app.get("/home")
@login_required
def home():
    if not session.get("farm_name"):
        return redirect(url_for("farm_setup"))
    return render_template(
        "home.html",
        user_name=session.get("user_name", "User"),
        farm_name=session.get("farm_name", "My Farm"),
    )


@app.get("/input")
@login_required
def reading_input():
    if not session.get("farm_name"):
        return redirect(url_for("farm_setup"))
    return render_template(
        "input.html",
        user_name=session.get("user_name", "User"),
        farm_name=session.get("farm_name", "My Farm"),
    )


@app.get("/readings")
@login_required
def readings_page():
    if not session.get("farm_name"):
        return redirect(url_for("farm_setup"))
    return render_template(
        "index.html",
        user_name=session.get("user_name", "User"),
        farm_name=session.get("farm_name", "My Farm"),
    )


@app.get("/api/stations")
@login_required
def stations():
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT s.station_id, s.station_code, s.station_name, f.site_name
            FROM user_station AS us
            JOIN sensor_station AS s ON s.station_id = us.station_id
            JOIN farm_site AS f ON f.site_id = s.site_id
            WHERE us.user_id = %s
            ORDER BY s.station_id
            """,
            (session["user_id"],),
        )
        return jsonify(json_safe(cursor.fetchall()))
    except Error as error:
        return db_error(error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@app.get("/api/dashboard")
@login_required
def dashboard():
    connection = None
    cursor = None
    try:
        requested_station = parse_station_id(request.args.get("station_id"))
        connection = get_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT s.station_id, s.station_code, s.station_name, f.site_name
            FROM user_station AS us
            JOIN sensor_station AS s ON s.station_id = us.station_id
            JOIN farm_site AS f ON f.site_id = s.site_id
            WHERE us.user_id = %s
            ORDER BY s.station_id
            """,
            (session["user_id"],),
        )
        station_rows = cursor.fetchall()
        if not station_rows:
            return jsonify({"station": None, "summary": {}, "trend": [], "recent": []})

        selected = next(
            (row for row in station_rows if row["station_id"] == requested_station),
            station_rows[0] if requested_station is None else None,
        )
        if selected is None:
            return jsonify({"error": "Sensor station not found."}), 404

        station_id = selected["station_id"]
        cursor.execute(
            """
            SELECT recorded_at, temperature_c, humidity_pct, soil_moisture_pct, rainfall_mm
            FROM sensor_reading
            WHERE station_id = %s
            ORDER BY recorded_at DESC
            LIMIT 1
            """,
            (station_id,),
        )
        latest = cursor.fetchone()

        cursor.execute(
            """
            SELECT COUNT(*) AS reading_count,
                   ROUND(AVG(temperature_c), 1) AS average_temperature,
                   ROUND(AVG(soil_moisture_pct), 1) AS average_soil_moisture,
                   SUM(CASE WHEN soil_moisture_pct < 30 THEN 1 ELSE 0 END) AS dry_reading_count
            FROM sensor_reading
            WHERE station_id = %s
              AND recorded_at >= NOW() - INTERVAL 7 DAY
            """,
            (station_id,),
        )
        summary = cursor.fetchone()

        cursor.execute(
            """
            SELECT DATE(recorded_at) AS reading_day,
                   ROUND(AVG(temperature_c), 1) AS average_temperature,
                   ROUND(AVG(humidity_pct), 1) AS average_humidity,
                   ROUND(AVG(soil_moisture_pct), 1) AS average_soil_moisture,
                   ROUND(SUM(rainfall_mm), 1) AS total_rainfall
            FROM sensor_reading
            WHERE station_id = %s
              AND recorded_at >= NOW() - INTERVAL 7 DAY
            GROUP BY DATE(recorded_at)
            ORDER BY reading_day
            """,
            (station_id,),
        )
        trend = cursor.fetchall()

        cursor.execute(
            """
            SELECT recorded_at, temperature_c, humidity_pct, soil_moisture_pct, rainfall_mm
            FROM sensor_reading
            WHERE station_id = %s
            ORDER BY recorded_at DESC
            LIMIT 8
            """,
            (station_id,),
        )
        recent = cursor.fetchall()

        return jsonify(json_safe({
            "station": selected,
            "latest": latest,
            "summary": summary,
            "trend": trend,
            "recent": recent,
        }))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except Error as error:
        return db_error(error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@app.get("/api/readings")
@login_required
def readings():
    connection = None
    cursor = None
    try:
        station_id = parse_station_id(request.args.get("station_id"))
        from_date = parse_date(request.args.get("from"), "start")
        to_date = parse_date(request.args.get("to"), "end")
        if from_date and to_date and from_date > to_date:
            raise ValueError("The start date cannot be after the end date.")

        conditions = ["us.user_id = %s"]
        parameters = [session["user_id"]]
        if station_id is not None:
            conditions.append("r.station_id = %s")
            parameters.append(station_id)
        if from_date:
            conditions.append("r.recorded_at >= %s")
            parameters.append(from_date)
        if to_date:
            conditions.append("r.recorded_at < %s")
            parameters.append(to_date + timedelta(days=1))

        where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
        query = """
            SELECT r.reading_id, r.station_id, s.station_code, s.station_name,
                   r.recorded_at, r.temperature_c, r.humidity_pct,
                   r.soil_moisture_pct, r.rainfall_mm
            FROM sensor_reading AS r
            JOIN user_station AS us ON us.station_id = r.station_id
            JOIN sensor_station AS s ON s.station_id = r.station_id
        """ + where_clause + " ORDER BY r.recorded_at DESC"

        connection = get_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, tuple(parameters))
        return jsonify(json_safe(cursor.fetchall()))
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except Error as error:
        return db_error(error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@app.post("/api/readings")
@login_required
def add_reading():
    connection = None
    cursor = None
    try:
        payload = request.get_json(silent=True) or {}
        raw_time = payload.get("recorded_at", "")
        try:
            recorded_at = datetime.fromisoformat(raw_time)
        except (TypeError, ValueError):
            raise ValueError("Enter a valid date and time.")

        temperature = parse_decimal(payload, "temperature_c", "temperature", Decimal("-50"), Decimal("80"))
        humidity = parse_decimal(payload, "humidity_pct", "air humidity", Decimal("0"), Decimal("100"))
        soil_moisture = parse_decimal(payload, "soil_moisture_pct", "soil moisture", Decimal("0"), Decimal("100"))
        rainfall = parse_decimal(payload, "rainfall_mm", "rainfall", Decimal("0"), Decimal("1000"))

        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT station_id FROM user_station WHERE user_id = %s ORDER BY station_id LIMIT 1",
            (session["user_id"],),
        )
        station_row = cursor.fetchone()
        if not station_row:
            raise ValueError("No sensor station is linked to this account. Sign out and sign in again.")
        station_id = station_row[0]
        cursor.execute(
            """
            INSERT INTO sensor_reading
                (station_id, recorded_at, temperature_c, humidity_pct, soil_moisture_pct, rainfall_mm)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (station_id, recorded_at, temperature, humidity, soil_moisture, rainfall),
        )
        connection.commit()
        return jsonify({"message": "Reading saved successfully.", "reading_id": cursor.lastrowid}), 201
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    except IntegrityError:
        if connection:
            connection.rollback()
        return jsonify({"error": "A reading already exists for this station at that time. Choose a different time."}), 409
    except Error as error:
        if connection:
            connection.rollback()
        return db_error(error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


if __name__ == "__main__":
    app.run(debug=True)
