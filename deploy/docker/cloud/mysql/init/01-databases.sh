#!/bin/sh

# MySQL runs this once, only while initializing an empty data directory.
for name in D_DB_PASSWORD M1_DB_PASSWORD M2_DB_PASSWORD M3_DB_PASSWORD; do
  value=$(printenv "$name" || true)
  if ! printf '%s' "$value" | grep -Eq '^[0-9a-f]{48}$'; then
    echo "Invalid $name: expected 48 lowercase hex characters" >&2
    exit 1
  fi
done

if [ -z "${MYSQL_ROOT_PASSWORD:-}" ]; then
  echo "MYSQL_ROOT_PASSWORD is required" >&2
  exit 1
fi

MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot <<SQL
CREATE DATABASE IF NOT EXISTS campus_d CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS campus_m1 CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS campus_m2 CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS campus_m3 CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER IF NOT EXISTS 'd_user'@'%' IDENTIFIED BY '$D_DB_PASSWORD';
CREATE USER IF NOT EXISTS 'm1_user'@'%' IDENTIFIED BY '$M1_DB_PASSWORD';
CREATE USER IF NOT EXISTS 'm2_user'@'%' IDENTIFIED BY '$M2_DB_PASSWORD';
CREATE USER IF NOT EXISTS 'm3_user'@'%' IDENTIFIED BY '$M3_DB_PASSWORD';
GRANT ALL PRIVILEGES ON campus_d.* TO 'd_user'@'%';
GRANT ALL PRIVILEGES ON campus_m1.* TO 'm1_user'@'%';
GRANT ALL PRIVILEGES ON campus_m2.* TO 'm2_user'@'%';
GRANT ALL PRIVILEGES ON campus_m3.* TO 'm3_user'@'%';
SQL
