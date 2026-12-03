
USE agrotime;

SELECT user_id, full_name, email FROM app_user ORDER BY user_id;
SET @user_id = 1;
SET @station_id = (
    SELECT station_id
    FROM user_station
    WHERE user_id = @user_id
    ORDER BY station_id
    LIMIT 1
);

SELECT f.site_name AS farm_name, s.station_code, s.station_name
FROM user_station AS us
JOIN sensor_station AS s ON s.station_id = us.station_id
JOIN farm_site AS f ON f.site_id = s.site_id
WHERE us.user_id = @user_id;

SELECT r.recorded_at, r.temperature_c, r.humidity_pct,
       r.soil_moisture_pct, r.rainfall_mm
FROM sensor_reading AS r
JOIN user_station AS us ON us.station_id = r.station_id
WHERE us.user_id = @user_id
ORDER BY r.recorded_at DESC;

SELECT recorded_at, temperature_c, humidity_pct, soil_moisture_pct, rainfall_mm
FROM sensor_reading
WHERE station_id = @station_id
ORDER BY recorded_at DESC
LIMIT 1;

SELECT recorded_at, temperature_c, humidity_pct, soil_moisture_pct, rainfall_mm
FROM sensor_reading
WHERE station_id = @station_id
  AND recorded_at >= CURRENT_DATE - INTERVAL 6 DAY
  AND recorded_at < CURRENT_DATE + INTERVAL 1 DAY
ORDER BY recorded_at;

SELECT DATE(recorded_at) AS reading_day,
       ROUND(AVG(temperature_c), 1) AS average_temperature_c,
       ROUND(AVG(soil_moisture_pct), 1) AS average_soil_moisture_pct,
       ROUND(SUM(rainfall_mm), 1) AS total_rainfall_mm
FROM sensor_reading
WHERE station_id = @station_id
GROUP BY DATE(recorded_at)
ORDER BY reading_day;

FROM sensor_reading
WHERE station_id = @station_id AND soil_moisture_pct < 30
ORDER BY recorded_at DESC;

SELECT *
FROM v_daily_station_summary
WHERE station_id = @station_id
ORDER BY reading_day DESC;

EXPLAIN
SELECT recorded_at, soil_moisture_pct
FROM sensor_reading
WHERE station_id = @station_id
  AND recorded_at >= NOW() - INTERVAL 7 DAY
ORDER BY recorded_at;
