import os
import sys
import subprocess
import datetime
from dotenv import load_dotenv

# Ensure we can import from local project directories
root_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(root_dir)

# Ensure console supports utf-8
sys.stdout.reconfigure(encoding='utf-8')

# Load the connection variables
env_path = os.path.join(root_dir, ".env")
load_dotenv(dotenv_path=env_path)

def run_step(name, func):
    print(f"\n--- 🚀 Running Step: {name} ---")
    try:
        res = func()
        print(f"✅ Step '{name}' completed successfully!")
        return res
    except Exception as e:
        print(f"❌ Step '{name}' failed: {e}", file=sys.stderr)
        sys.exit(1)

def run_dbt_command(dbt_cmd):
    dbt_dir = os.path.join(root_dir, "dbt")
    print(f"Executing: {dbt_cmd}")
    res = subprocess.run(dbt_cmd, shell=True, cwd=dbt_dir, env=os.environ)
    if res.returncode != 0:
        raise RuntimeError(f"dbt command failed with exit code: {res.returncode}")

# ==============================================================================
# Pipeline Step Functions
# ==============================================================================

def scrape_and_validate():
    from scraper.fuel_scraper import scrape_prices
    
    # 1. Scrape
    print("Scraping 97 cities live fuel prices from BankBazaar...")
    records = scrape_prices()
    print(f"Scraped {len(records)} raw cities successfully.")
    
    # 2. Validate
    print("Validating bounds for petrol and diesel prices...")
    validated_records = []
    execution_date_str = datetime.date.today().strftime("%Y-%m-%d")
    
    for r in records:
        city = r.get("city")
        state = r.get("state")
        petrol = r.get("petrol_price")
        diesel = r.get("diesel_price")
        price_date = r.get("scraped_date")
        
        if not all([city, state, petrol, diesel, price_date]):
            continue
            
        try:
            petrol_val = float(petrol)
            diesel_val = float(diesel)
            
            # Boundary assertions
            if petrol_val < 50.0 or petrol_val > 150.0:
                continue
            if diesel_val < 40.0 or diesel_val > 130.0:
                continue
        except ValueError:
            continue
            
        validated_records.append(r)
        
    print(f"Validation successful. {len(validated_records)} of {len(records)} records passed.")
    return validated_records

def load_data(records):
    from ingestion.loader import load_to_postgres
    res = load_to_postgres(records)
    if res["status"] == "FAILED":
        raise RuntimeError(f"Postgres ingestion failed: {res.get('error')}")
    return res

def run_dbt():
    print("Running dbt models on Neon PostgreSQL...")
    run_dbt_command("dbt run --profiles-dir .")
    
    print("\nRunning dbt integrity & uniqueness tests...")
    run_dbt_command("dbt test --profiles-dir .")

def send_email_report(records):
    smtp_host = os.getenv("SMTP_HOST").strip() if os.getenv("SMTP_HOST") else None
    smtp_port = os.getenv("SMTP_PORT").strip() if os.getenv("SMTP_PORT") else None
    smtp_user = os.getenv("SMTP_USER").strip() if os.getenv("SMTP_USER") else None
    smtp_password = os.getenv("SMTP_PASSWORD").strip() if os.getenv("SMTP_PASSWORD") else None
    smtp_mail_from = os.getenv("SMTP_MAIL_FROM").strip() if os.getenv("SMTP_MAIL_FROM") else None
    
    if not all([smtp_host, smtp_port, smtp_user, smtp_password, smtp_mail_from]):
        print("\n⚠️ SMTP Credentials not fully configured. Skipping daily email report.")
        print("To enable daily email reports, please set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, and SMTP_MAIL_FROM in your environment.")
        return
        
    print("\n--- 🚀 Running Step: Sending Daily HTML Email Report ---")
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart
    import pandas as pd
    
    try:
        df = pd.DataFrame(records)
        total_cities = len(df)
        
        # Ensure price columns are numeric
        df["petrol_price"] = pd.to_numeric(df["petrol_price"], errors="coerce")
        df["diesel_price"] = pd.to_numeric(df["diesel_price"], errors="coerce")
        
        avg_petrol = df["petrol_price"].mean()
        avg_diesel = df["diesel_price"].mean()
        
        # Sort and take top 10 most expensive petrol cities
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
            
        execution_date_str = datetime.date.today().strftime("%Y-%m-%d")
        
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
        
        msg = MIMEMultipart()
        msg["From"] = smtp_mail_from
        msg["To"] = "msaisrikar333@gmail.com"
        msg["Subject"] = f"🛢️ Daily Fuel Price Ingestion Report — {execution_date_str}"
        msg.attach(MIMEText(html_body, "html"))
        
        port = int(smtp_port)
        use_ssl = os.getenv("SMTP_SSL", "False").lower() in ("true", "1", "yes")
        use_starttls = os.getenv("SMTP_STARTTLS", "True").lower() in ("true", "1", "yes")
        
        print(f"Connecting to SMTP server {smtp_host}:{port}...")
        if use_ssl:
            server = smtplib.SMTP_SSL(smtp_host, port)
        else:
            server = smtplib.SMTP(smtp_host, port)
            
        if not use_ssl and use_starttls:
            server.ehlo()
            server.starttls()
            server.ehlo()
            
        server.login(smtp_user, smtp_password)
        server.sendmail(smtp_mail_from, ["msaisrikar333@gmail.com"], msg.as_string())
        server.quit()
        print("✅ Daily HTML Email Report sent successfully to msaisrikar333@gmail.com!")
    except Exception as e:
        print(f"❌ Failed to send Daily HTML Email Report: {e}", file=sys.stderr)

# ==============================================================================
# MAIN PIPELINE EXECUTION
# ==============================================================================

if __name__ == "__main__":
    print("==============================================================================")
    print("      INDIA DAILY FUEL PRICE TRACKER - LOCAL PIPELINE EXECUTION ENGINE        ")
    print("==============================================================================")
    
    # 1. Scrape & Validate
    validated_records = run_step("Scrape & Validate Data", scrape_and_validate)
    
    # 2. Database Load
    run_step("Load to Neon PostgreSQL", lambda: load_data(validated_records))
    
    # 3. Transform with dbt
    run_step("dbt Models & Tests", run_dbt)
    
    # 4. Ingest and send Daily HTML Email Report
    run_step("Send Daily HTML Email Report", lambda: send_email_report(validated_records))
    
    print("\n==============================================================================")
    print(" 🎉 SUCCESS! The entire data pipeline executed successfully! ")
    print(" Your online Neon database is now populated and fully up-to-date. ")
    print("==============================================================================")
