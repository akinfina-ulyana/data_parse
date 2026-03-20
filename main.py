import os
from dotenv import load_dotenv
import logging

import requests
import time
import json
import clickhouse_connect

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("app.log"),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

URL = os.getenv("API_URL")

MAX_RETRIES = int(os.getenv("MAX_RETRIES", 5))
BASE_DELAY = int(os.getenv("BASE_DELAY", 1))


def init_db(client):
    client.command("""
    CREATE TABLE IF NOT EXISTS raw_table
    (
        data String,
        _inserted_at DateTime DEFAULT now()
    )
    ENGINE = MergeTree
    ORDER BY _inserted_at
    """)

    client.command("""
    CREATE TABLE IF NOT EXISTS people
    (
        name String,
        craft String,
        _inserted_at DateTime
    )
    ENGINE = ReplacingMergeTree()
    ORDER BY (name, craft)
    """)

    try:
        client.command("""
        CREATE MATERIALIZED VIEW mv_people
        TO people
        AS
        SELECT
            JSONExtractString(person, 'name') AS name,
            JSONExtractString(person, 'craft') AS craft,
            _inserted_at
        FROM raw_table
        ARRAY JOIN JSONExtractArrayRaw(data, 'people') AS person
        """)
    except Exception as e:
        if "already exists" in str(e):
            logger.error("MV already exists")
        else:
            raise


def fetch_data():
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(URL, timeout=5)

            if response.status_code == 200:
                logger.info("Data fetched successfully")
                return response.json()

            elif response.status_code == 429:
                delay = BASE_DELAY * (2 ** attempt)
                logger.warning(f"[Retry {attempt}] 429 received. Sleep {delay}s")
                time.sleep(delay)

            else:
                logger.error(f"HTTP error: {response.status_code}")
                raise Exception(f"HTTP error: {response.status_code}")

        except requests.RequestException as e:
            delay = BASE_DELAY * (2 ** attempt)
            logger.warning(f"[Retry {attempt}] Error: {e}. Sleep {delay}s")
            time.sleep(delay)

    logger.error("Max retries exceeded")
    raise Exception("Max retries exceeded")


def insert_raw(client, data):
    json_str = json.dumps(data)

    client.insert(
        "raw_table",
        [[json_str]],
        column_names=["data"]
    )


def main():
    client = clickhouse_connect.get_client(
        host=os.getenv("CLICKHOUSE_HOST", "localhost"),
        port=int(os.getenv("CLICKHOUSE_PORT", 8123)),
        user=os.getenv("CLICKHOUSE_USER", "default"),
        password=os.getenv("CLICKHOUSE_PASSWORD"))


    logger.info("Init DB...")
    init_db(client)

    logger.info("Fetching data...")
    data = fetch_data()

    logger.info("Inserting raw data...")
    insert_raw(client, data)

    logger.info("Running OPTIMIZE...")
    client.command("OPTIMIZE TABLE people FINAL")  # пояснение в README.md

    logger.info("Done")

    if __name__ == "__main__":
        main()
