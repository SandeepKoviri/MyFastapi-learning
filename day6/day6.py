from pathlib import Path
from dotenv import dotenv_values
import mysql.connector

env_file = Path(__file__).resolve().with_name(".env")
if not env_file.exists():
    raise SystemExit(f"{env_file} not found")

config = dotenv_values(env_file)
#print(config)
required = ("DB_USER", "DB_PASSWORD", "DB_NAME")
missing = [key for key in required if not config.get(key)]
if missing:
    raise SystemExit(f"Missing required environment variables: {', '.join(missing)}")
try:
    with mysql.connector.connect(
        host=config.get("DB_HOST"),
        port=int(config.get("DB_PORT")),
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        database=config["DB_NAME"]
    ) as connection:
        print("Connected to the database successfully!")

        with connection.cursor(dictionary=True) as cursor:
            cursor.execute("SELECT database() as database_name;")
            database = cursor.fetchone()
            print(f"Connected to database which is: {database['database_name']}")
            cursor.execute("SHOW TABLES;")
            tables = [row[f'Tables_in_{config["DB_NAME"]}'] for row in cursor.fetchall()]
            print(f"Tables in the database: {tables}")

except mysql.connector.Error as err:
    raise SystemExit(f"Error connecting to the database: {err}")
