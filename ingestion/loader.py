"""
loader.py
Ingestion module that loads parsed daily fuel prices into a PostgreSQL (Neon) database.
Utilizes psycopg2, provides SSL configuration, automatically sets up tables,
and performs safe, idempotent bulk UPSERT operations.
"""

import os
import time
import logging
from typing import Any, Dict, List, Tuple
from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import execute_values

# Load environment variables
load_dotenv()

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("ingestion_loader")

def get_db_connection():
    """
    Establishes and returns a connection to the PostgreSQL database.
    Configures SSL for compatibility with online hosts like Neon.
    """
    host = os.getenv("DB_HOST", "localhost").strip()
    port = os.getenv("DB_PORT", "5432").strip()
    dbname = os.getenv("DB_NAME", "fuel_tracker").strip()
    user = os.getenv("DB_USER", "postgres").strip()
    password = os.getenv("DB_PASSWORD", "postgres").strip()
    sslmode = os.getenv("DB_SSLMODE", "require").strip()

    logger.info(f"Connecting to database {dbname} on {host}:{port} (SSL: {sslmode})...")
    
    return psycopg2.connect(
        host=host,
        port=port,
        dbname=dbname,
        user=user,
        password=password,
        sslmode=sslmode
    )

def initialize_database_schema(conn) -> None:
    """
    Checks if database tables exist and initializes them using schema.sql if missing.
    """
    try:
        with conn.cursor() as cur:
            # Check if table exists
            cur.execute("""
                SELECT EXISTS (
                    SELECT FROM information_schema.tables 
                    WHERE table_name = 'raw_fuel_prices'
                );
            """)
            exists = cur.fetchone()[0]
            
            if not exists:
                logger.info("Database tables not found. Initializing schema from schema.sql...")
                schema_path = os.path.join(
                    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "database", "schema.sql"
                )
                
                if os.path.exists(schema_path):
                    with open(schema_path, "r") as f:
                        schema_sql = f.read()
                    
                    cur.execute(schema_sql)
                    conn.commit()
                    logger.info("Database schema initialized successfully!")
                else:
                    logger.error(f"schema.sql not found at {schema_path}! Setup aborted.")
            else:
                logger.info("Database schema already initialized.")
    except Exception as e:
        logger.error(f"Error during schema initialization: {str(e)}")
        conn.rollback()
        raise

def log_pipeline_run(conn, status: str, records_loaded: int, error_message: str = None) -> None:
    """
    Inserts a record of the pipeline run into the pipeline_runs table.
    """
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO pipeline_runs (status, records_loaded, error_message)
                VALUES (%s, %s, %s);
            """, (status, records_loaded, error_message))
            conn.commit()
            logger.info(f"Logged pipeline run status: {status} ({records_loaded} records).")
    except Exception as e:
        logger.error(f"Failed to log pipeline run: {str(e)}")

def load_to_postgres(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Inserts or updates a batch of daily fuel prices in the database.
    This operation is completely idempotent, relying on a composite primary/unique key.
    
    Args:
        records: A list of dicts with keys: city, state, petrol_price, diesel_price, scraped_date
        
    Returns:
        A dictionary summarizing the load operations.
    """
    if not records:
        logger.warning("No records passed to load_to_postgres. Ingestion aborted.")
        return {"status": "SKIPPED", "records_loaded": 0}

    conn = None
    start_time = time.time()
    records_count = len(records)
    
    try:
        conn = get_db_connection()
        # Ensure database is prepared
        initialize_database_schema(conn)
        
        # Prepare list of tuples for insertion
        # (city, state, petrol_price, diesel_price, scraped_date)
        values_to_insert = [
            (
                r["city"],
                r["state"],
                float(r["petrol_price"]),
                float(r["diesel_price"]),
                r["scraped_date"]
            )
            for r in records
        ]
        
        insert_query = """
            INSERT INTO raw_fuel_prices (city, state, petrol_price, diesel_price, scraped_date)
            VALUES %s
            ON CONFLICT (city, scraped_date) 
            DO UPDATE SET 
                petrol_price = EXCLUDED.petrol_price,
                diesel_price = EXCLUDED.diesel_price,
                created_at = CURRENT_TIMESTAMP;
        """
        
        with conn.cursor() as cur:
            logger.info(f"Loading {records_count} records via bulk upsert query...")
            execute_values(cur, insert_query, values_to_insert)
            conn.commit()
            
        elapsed_time = round(time.time() - start_time, 2)
        logger.info(f"Successfully loaded {records_count} records into Postgres in {elapsed_time}s!")
        
        # Log successful run
        log_pipeline_run(conn, "SUCCESS", records_count)
        
        return {
            "status": "SUCCESS",
            "records_loaded": records_count,
            "elapsed_seconds": elapsed_time
        }
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Fatal error occurred during database load: {error_msg}")
        
        # Log failure
        if conn:
            try:
                log_pipeline_run(conn, "FAILED", 0, error_message=error_msg)
            except Exception as inner_e:
                logger.error(f"Could not write failure log: {str(inner_e)}")
                
        return {
            "status": "FAILED",
            "records_loaded": 0,
            "error": error_msg
        }
        
    finally:
        if conn:
            conn.close()
            logger.info("Database connection closed.")

if __name__ == "__main__":
    # Test loading using dummy records
    test_records = [
        {
            "city": "Bengaluru",
            "state": "Karnataka",
            "petrol_price": 102.84,
            "diesel_price": 88.95,
            "scraped_date": "2026-05-22"
        },
        {
            "city": "Mumbai",
            "state": "Maharashtra",
            "petrol_price": 104.21,
            "diesel_price": 92.15,
            "scraped_date": "2026-05-22"
        }
    ]
    print("\n--- DATABASE LOAD INGESTION RUN ---")
    res = load_to_postgres(test_records)
    print("Result Summary:", res)
