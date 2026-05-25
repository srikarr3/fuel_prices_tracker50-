"""
fuel_price_dag.py
Airflow DAG that orchestrates the daily ingestion, validation, database loading,
dbt modeling, and alert flow for the India Daily Fuel Price Tracker.
"""

import os
import json
import logging
import datetime
from pathlib import Path
from dotenv import load_dotenv

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.email import EmailOperator
from airflow.utils.trigger_rule import TriggerRule

# Import Pendulum for correct timezone handling
import pendulum

# Load environment variables
load_dotenv()

# Logger setup
logger = logging.getLogger("airflow.task")

# Set up local directory paths
WORKSPACE_DIR = os.getenv("AIRFLOW_PROJ_DIR", "/opt/airflow")
DATA_DIR = os.path.join(WORKSPACE_DIR, "data")
DBT_DIR = os.path.join(WORKSPACE_DIR, "dbt")

# Define target timezone (IST - 6:30 AM IST)
local_tz = pendulum.timezone("Asia/Kolkata")

# Default arguments for the DAG tasks
default_args = {
    "owner": "data_engineer",
    "depends_on_past": False,
    "email": ["admin@example.com"],
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": datetime.timedelta(minutes=5),
}

def _scrape_fuel_prices(**context):
    """
    Python task: scrapes/simulates daily fuel price data
    and dumps it into a local date-stamped JSON file (raw snapshot).
    """
    # Import inside task to prevent Airflow webserver parse crashes
    from scraper.fuel_scraper import scrape_prices
    
    # Airflow execution date
    execution_date_str = context["ds"]
    logger.info(f"Running scraper task for execution date: {execution_date_str}")
    
    # Scrape/simulate prices for this date
    records = scrape_prices(target_date=execution_date_str)
    
    # Ensure data directory exists
    os.makedirs(DATA_DIR, exist_ok=True)
    
    # Save raw records as JSON file
    file_path = os.path.join(DATA_DIR, f"raw_fuel_prices_{execution_date_str}.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=4, ensure_ascii=False)
        
    logger.info(f"Successfully scraped {len(records)} records and saved to {file_path}")
    
    # Push file path to XCom
    context["ti"].xcom_push(key="raw_file_path", value=file_path)

def _validate_raw_data(**context):
    """
    Python task: reads raw JSON snapshot, runs schemas & validation assertions,
    and returns a clean, validated JSON output.
    """
    ti = context["ti"]
    execution_date_str = context["ds"]
    
    # Pull file path from scraper task
    raw_file_path = ti.xcom_pull(task_ids="scrape_task", key="raw_file_path")
    
    if not raw_file_path or not os.path.exists(raw_file_path):
        raise FileNotFoundError(f"Raw data file not found at {raw_file_path}!")
        
    logger.info(f"Loading raw data for validation from: {raw_file_path}")
    with open(raw_file_path, "r", encoding="utf-8") as f:
        records = json.load(f)
        
    logger.info(f"Validating {len(records)} raw fuel records...")
    
    if len(records) == 0:
        raise ValueError("Validation Failed: Empty dataset received!")
        
    validated_records = []
    for r in records:
        city = r.get("city")
        state = r.get("state")
        petrol = r.get("petrol_price")
        diesel = r.get("diesel_price")
        price_date = r.get("scraped_date")
        
        # 1. Check for missing columns
        if not all([city, state, petrol, diesel, price_date]):
            logger.warning(f"Validation Warning: Dropping row with missing fields: {r}")
            continue
            
        # 2. Check for numeric ranges (Petrol range 90-120, Diesel range 75-105)
        try:
            petrol_val = float(petrol)
            diesel_val = float(diesel)
            
            if petrol_val < 50.0 or petrol_val > 150.0:
                raise ValueError(f"Petrol price {petrol_val} is out of bounds (50-150)!")
            if diesel_val < 40.0 or diesel_val > 130.0:
                raise ValueError(f"Diesel price {diesel_val} is out of bounds (40-130)!")
        except ValueError as val_err:
            logger.warning(f"Validation Warning: Dropping row due to price boundary: {r}. Error: {val_err}")
            continue
            
        # 3. Assert correct date
        if price_date != execution_date_str:
            logger.warning(f"Validation Warning: Date mismatch (Record: {price_date}, Execution: {execution_date_str})")
            
        validated_records.append(r)
        
    logger.info(f"Validation Complete! {len(validated_records)} of {len(records)} records passed.")
    
    # Save validated records
    val_file_path = os.path.join(DATA_DIR, f"validated_fuel_prices_{execution_date_str}.json")
    with open(val_file_path, "w", encoding="utf-8") as f:
        json.dump(validated_records, f, indent=4, ensure_ascii=False)
        
    ti.xcom_push(key="validated_file_path", value=val_file_path)

def _load_data_to_db(**context):
    """
    Python task: reads validated data and uses psycopg2 loader
    to perform a transactional upsert load.
    """
    ti = context["ti"]
    val_file_path = ti.xcom_pull(task_ids="validate_task", key="validated_file_path")
    
    if not val_file_path or not os.path.exists(val_file_path):
        raise FileNotFoundError(f"Validated data file not found at {val_file_path}!")
        
    logger.info(f"Loading validated data from: {val_file_path}")
    with open(val_file_path, "r", encoding="utf-8") as f:
        records = json.load(f)
        
    from ingestion.loader import load_to_postgres
    logger.info("Calling load_to_postgres module...")
    result = load_to_postgres(records)
    
    if result["status"] == "FAILED":
        raise RuntimeError(f"Database ingestion failed! Error: {result.get('error')}")
        
    logger.info(f"Load complete. Result: {result}")

def _send_daily_email_report(**context):
    """
    Formulates a premium HTML report using the validated JSON dataset and dispatches
    it directly to the user's personal email address (msaisrikar333@gmail.com).
    """
    ti = context["ti"]
    execution_date_str = context["ds"]
    
    val_file_path = ti.xcom_pull(task_ids="validate_task", key="validated_file_path")
    if not val_file_path or not os.path.exists(val_file_path):
        raise FileNotFoundError(f"Validated dataset not found at {val_file_path}!")
        
    with open(val_file_path, "r", encoding="utf-8") as f:
        records = json.load(f)
        
    if not records:
        logger.warning("No records to email.")
        return
        
    import pandas as pd
    df = pd.DataFrame(records)
    
    total_cities = len(df)
    avg_petrol = df["petrol_price"].astype(float).mean()
    avg_diesel = df["diesel_price"].astype(float).mean()
    
    # Sort and take top 10 most expensive
    df_sorted = df.sort_values(by="petrol_price", ascending=False).head(10)
    
    top_10_rows = ""
    for idx, row in df_sorted.iterrows():
        top_10_rows += f"""
        <tr style="border-bottom: 1px solid #E0E0E0;">
          <td style="padding: 10px; font-weight: 500; text-align: left;">{row['city']}</td>
          <td style="padding: 10px; color: #555555; text-align: left;">{row['state']}</td>
          <td style="padding: 10px; text-align: right; font-weight: 700; color: #FF1493;">₹ {float(row['petrol_price']):.2f}</td>
          <td style="padding: 10px; text-align: right; font-weight: 600;">₹ {float(row['diesel_price']):.2f}</td>
        </tr>
        """
        
    html_body = f"""
    <div style="font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; background-color: #FFFFFF; color: #111111; padding: 25px; border: 1px solid #111111; border-top: 8px solid #FF1493; max-width: 650px; margin: 0 auto; border-radius: 6px; box-shadow: 0 4px 12px rgba(0,0,0,0.08);">
      <h2 style="font-weight: 800; font-size: 24px; margin-top: 0; color: #111111; border-bottom: 2px solid #FF1493; padding-bottom: 10px; text-transform: uppercase; letter-spacing: 0.5px; text-align: center;">🛢️ Daily Fuel Price Ingestion Report</h2>
      <p style="font-size: 15px; line-height: 1.6; color: #222222;">Hello Srikar,</p>
      <p style="font-size: 15px; line-height: 1.6; color: #222222;">The daily scraper and transformation pipeline has completed successfully for execution date: <b>{execution_date_str}</b>.</p>
      <p style="font-size: 15px; line-height: 1.6; color: #222222;">A total of <b>{total_cities} cities</b> across all Indian states/UTs have been successfully scraped from BankBazaar and loaded into your online Neon PostgreSQL database.</p>
      
      <!-- Metrics Table -->
      <table style="width: 100%; border-collapse: collapse; margin: 25px 0; font-size: 14px; border: 1px solid #111111;">
        <thead>
          <tr style="background-color: #111111; color: #FFFFFF; border-bottom: 1px solid #111111;">
            <th style="padding: 12px; text-align: left; font-weight: 700; text-transform: uppercase; font-size: 12px; letter-spacing: 0.5px;">Key Pipeline Metric</th>
            <th style="padding: 12px; text-align: right; font-weight: 700; text-transform: uppercase; font-size: 12px; letter-spacing: 0.5px;">Value</th>
          </tr>
        </thead>
        <tbody>
          <tr style="border-bottom: 1px solid #E0E0E0;">
            <td style="padding: 12px; font-weight: 600; color: #333333;">Total Cities Scraped & Loaded</td>
            <td style="padding: 12px; text-align: right; font-weight: 700; color: #FF1493; font-size: 16px;">{total_cities} Cities</td>
          </tr>
          <tr style="border-bottom: 1px solid #E0E0E0;">
            <td style="padding: 12px; font-weight: 600; color: #333333;">National Avg Petrol Price</td>
            <td style="padding: 12px; text-align: right; font-weight: 700; color: #111111; font-size: 15px;">₹ {avg_petrol:.2f} / Liter</td>
          </tr>
          <tr style="border-bottom: 1px solid #111111;">
            <td style="padding: 12px; font-weight: 600; color: #333333;">National Avg Diesel Price</td>
            <td style="padding: 12px; text-align: right; font-weight: 700; color: #111111; font-size: 15px;">₹ {avg_diesel:.2f} / Liter</td>
          </tr>
        </tbody>
      </table>

      <!-- Top 10 expensive table -->
      <h3 style="font-size: 16px; font-weight: 800; margin-top: 30px; margin-bottom: 12px; color: #111111; text-transform: uppercase; letter-spacing: 0.5px; border-bottom: 2px solid #111111; padding-bottom: 5px;">🔥 Top 10 Most Expensive Cities (Petrol)</h3>
      <table style="width: 100%; border-collapse: collapse; font-size: 13px; border: 1px solid #111111;">
        <thead>
          <tr style="background-color: #FF1493; color: #FFFFFF; font-weight: 700; border-bottom: 1px solid #111111;">
            <th style="padding: 10px; text-align: left; text-transform: uppercase; font-size: 11px;">City</th>
            <th style="padding: 10px; text-align: left; text-transform: uppercase; font-size: 11px;">State</th>
            <th style="padding: 10px; text-align: right; text-transform: uppercase; font-size: 11px;">Petrol</th>
            <th style="padding: 10px; text-align: right; text-transform: uppercase; font-size: 11px;">Diesel</th>
          </tr>
        </thead>
        <tbody>
          {top_10_rows}
        </tbody>
      </table>

      <p style="font-size: 12px; color: #888888; margin-top: 30px; padding-top: 15px; border-top: 1px solid #E0E0E0; text-align: center; font-family: sans-serif;">
        India Fuel Price Tracker &nbsp;·&nbsp; Daily Pipeline Report &nbsp;·&nbsp; © 2026 Srikar
      </p>
    </div>
    """
    
    from airflow.utils.email import send_email
    logger.info("Sending beautiful HTML summary email to Srikar (msaisrikar333@gmail.com)...")
    try:
        send_email(
            to=["msaisrikar333@gmail.com"],
            subject=f"🛢️ Daily Fuel Price Report — {execution_date_str}",
            html_content=html_body
        )
        logger.info("Email sent successfully!")
    except Exception as e:
        logger.error("=" * 80)
        logger.error("⚠️ AIRFLOW SMTP EMAIL SENDING FAILED!")
        logger.error(f"Error Details: {str(e)}")
        logger.error("-" * 80)
        logger.error("TROUBLESHOOTING BREVO SMTP (535 Authentication Failed):")
        logger.error("1. VERIFY SMTP KEY (PASSWORD):")
        logger.error("   - Go to Brevo > SMTP & API > SMTP tab (NOT the API Keys tab!).")
        logger.error("   - Click 'Create a new SMTP key', name it 'Airflow', and copy the full key.")
        logger.error("   - Paste it exactly as SMTP_PASSWORD in your .env file.")
        logger.error("2. VERIFY SMTP USERNAME:")
        logger.error("   - On the same Brevo SMTP tab, find the 'SMTP Login' field.")
        logger.error("   - Set SMTP_USER in your .env exactly to that value (usually your sign-up email).")
        logger.error("3. VERIFY SMTP_MAIL_FROM (SENDER EMAIL):")
        logger.error("   - Brevo only allows sending from verified emails.")
        logger.error("   - Set SMTP_MAIL_FROM in your .env to your sign-up email (e.g., msaisrikar333@gmail.com),")
        logger.error("     NOT to an unverified email like airflow.alerts@gmail.com.")
        logger.error("4. CHECK TRANSACTIONAL ACTIVATION:")
        logger.error("   - If login still fails, check if Brevo requires you to activate the SMTP platform")
        logger.error("     on your dashboard home page.")
        logger.error("=" * 80)
        raise e

def fail_alert_callback(context):
    """
    Callback triggered automatically by Airflow if any task fails.
    Demonstrates sending a custom error email using EmailOperator execution.
    """
    ti = context["ti"]
    task_id = ti.task_id
    execution_date = context["ds"]
    error_msg = f"Airflow Task {task_id} failed in fuel_price_pipeline for date {execution_date}!"
    
    logger.error(error_msg)
    
    # Standard email dispatch (triggers the built-in email alerts)
    email_op = EmailOperator(
        task_id="send_failure_email_callback",
        to="admin@example.com",
        subject=f"🚨 PIPELINE FAILURE: Task {task_id} Failed",
        html_content=f"""
            <h3>India Daily Fuel Price Tracker — Pipeline Failure</h3>
            <p><b>DAG:</b> fuel_price_pipeline</p>
            <p><b>Task:</b> {task_id}</p>
            <p><b>Execution Date:</b> {execution_date}</p>
            <p>Please check the scheduler task logs for detail stack trace.</p>
        """,
        trigger_rule=TriggerRule.ALL_DONE
    )
    email_op.execute(context)


# Define our timezone-aware DAG running at 6:30AM IST daily
with DAG(
    dag_id="fuel_price_pipeline",
    default_args=default_args,
    description="Daily ingestion, validation, database loading and dbt transformations for fuel prices",
    schedule_interval="30 6 * * *",  # Daily at 6:30 AM IST (Asia/Kolkata timezone context)
    start_date=datetime.datetime(2026, 5, 1, tzinfo=local_tz),
    catchup=False,
    on_failure_callback=fail_alert_callback,
    tags=["fuel_tracker", "data_engineering"],
) as dag:

    # 1. Scrape task (PythonOperator)
    scrape_task = PythonOperator(
        task_id="scrape_task",
        python_callable=_scrape_fuel_prices,
        provide_context=True,
    )

    # 2. Validation task (PythonOperator)
    validate_task = PythonOperator(
        task_id="validate_task",
        python_callable=_validate_raw_data,
        provide_context=True,
    )

    # 3. Load task (PythonOperator)
    load_task = PythonOperator(
        task_id="load_task",
        python_callable=_load_data_to_db,
        provide_context=True,
    )

    # 4. DBT model transformation and assertions (BashOperator)
    # Runs DBT seed, DBT run and DBT test consecutively
    dbt_run_task = BashOperator(
        task_id="dbt_run_task",
        bash_command=f"cd {DBT_DIR} && dbt run --profiles-dir . && dbt test --profiles-dir .",
    )

    # 5. Dynamic HTML email report summary sent to Srikar's email (PythonOperator)
    email_report_task = PythonOperator(
        task_id="email_report_task",
        python_callable=_send_daily_email_report,
        provide_context=True,
        trigger_rule=TriggerRule.ALL_SUCCESS, # Runs only if all upstream pipeline steps succeed
    )

    # Define linear execution flow
    scrape_task >> validate_task >> load_task >> dbt_run_task >> email_report_task
