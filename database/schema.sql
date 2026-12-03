CREATE DATABASE IF NOT EXISTS agrotime
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE agrotime;

-- Login accounts.
CREATE TABLE IF NOT EXISTS app_user (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(254) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_app_user_email (email)
) ENGINE=InnoDB;


CREATE TABLE IF NOT EXISTS farm_site (
    site_id INT AUTO_INCREMENT PRIMARY KEY,
    site_name VARCHAR(100) NOT NULL,
    location VARCHAR(150) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_farm_site_name (site_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sensor_station (
    station_id INT AUTO_INCREMENT PRIMARY KEY,
    site_id INT NOT NULL,
    station_code VARCHAR(20) NOT NULL,
    station_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_station_code (station_code),
    CONSTRAINT fk_station_site
        FOREIGN KEY (site_id) REFERENCES farm_site(site_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS user_station (
    user_id INT NOT NULL,
    station_id INT NOT NULL,
    PRIMARY KEY (user_id, station_id),
    UNIQUE KEY uq_user_station_station (station_id),
    CONSTRAINT fk_user_station_user
        FOREIGN KEY (user_id) REFERENCES app_user(user_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_user_station_station
        FOREIGN KEY (station_id) REFERENCES sensor_station(station_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sensor_reading (
    reading_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    station_id INT NOT NULL,
    recorded_at DATETIME NOT NULL,
    temperature_c DECIMAL(5,2) NOT NULL,
    humidity_pct DECIMAL(5,2) NOT NULL,
    soil_moisture_pct DECIMAL(5,2) NOT NULL,
    rainfall_mm DECIMAL(7,2) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_station_recorded_at (station_id, recorded_at),
    KEY idx_reading_recorded_at (recorded_at),
    CONSTRAINT fk_reading_station
        FOREIGN KEY (station_id) REFERENCES sensor_station(station_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE OR REPLACE VIEW v_daily_station_summary AS
SELECT
    s.station_id,
    s.station_code,
    DATE(r.recorded_at) AS reading_day,
    ROUND(AVG(r.temperature_c), 1) AS average_temperature_c,
    ROUND(AVG(r.humidity_pct), 1) AS average_humidity_pct,
    ROUND(AVG(r.soil_moisture_pct), 1) AS average_soil_moisture_pct,
    ROUND(SUM(r.rainfall_mm), 1) AS total_rainfall_mm,
    COUNT(*) AS reading_count
FROM sensor_reading AS r
JOIN sensor_station AS s ON s.station_id = r.station_id
GROUP BY s.station_id, s.station_code, DATE(r.recorded_at);
