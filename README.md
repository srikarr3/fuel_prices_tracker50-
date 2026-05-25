# 🛢️ India Fuel Price Tracker

An automated end-to-end data pipeline that scrapes daily petrol and diesel prices for **97 Indian cities**, ingests them into **Neon PostgreSQL**, performs modeling with **dbt Core**, and visualizes insights on a premium **Streamlit** dashboard.

The entire pipeline runs completely **serverless** in the cloud for free using **GitHub Actions** daily at 6:30 AM IST, sending a daily email summary to your inbox!

---

## 🏗️ System Flow

```text
BankBazaar (Scrapes 97 cities) ──> Python Ingestion (Upsert) ──> Neon PostgreSQL
                                                                        │
Streamlit Dashboard (Visualizes) <── Brevo SMTP Report <── dbt Core (Models & Tests)
```

---

## 📂 Folder Structure

```text
fuel-price-tracker/
├── .github/workflows/        # GitHub Actions scheduled workflow
├── scraper/                  # Live BankBazaar scraper
├── ingestion/                # psycopg2 loader (idempotent upserts)
├── database/                 # Schema DDL (schema.sql)
├── dbt/                      # dbt Core profiles & models
├── dags/                     # Airflow DAG (Alternative local orchestrator)
├── dashboard/                # Montserrat-styled Streamlit app
├── docker-compose.yml        # Local Airflow environment setup
└── local_pipeline.py         # Unified script to execute entire pipeline
```

---

## 🚀 Quick Start (Local Setup)

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
2. **Configure environment (`.env`)**:
   Add your Neon DB and Brevo SMTP settings into a `.env` file at the root.
3. **Execute the pipeline**:
   ```bash
   python local_pipeline.py
   ```
4. **Start Streamlit Dashboard**:
   ```bash
   streamlit run dashboard/app.py
   ```

---

## ☁️ Serverless Cloud Deployment

### 1. Daily Pipeline Automation (GitHub Actions)
1. Push this directory to your GitHub repository.
2. Add your database and SMTP connection details as **Actions Secrets** in your GitHub repository settings under:
   `Settings` -> `Secrets and variables` -> `Actions` -> `New repository secret`
   - DB credentials: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE`
   - SMTP alerts: `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_MAIL_FROM`
3. Trigger manually via the **Actions** tab, or let the automated cron job schedule handle runs daily at **6:30 AM IST**.

### 2. Live Dashboard Hosting (Streamlit Cloud)
1. Log in to [share.streamlit.io](https://share.streamlit.io) with GitHub and deploy a new app.
2. Set your repository branch and point the main file path to `dashboard/app.py`.
3. In the **Advanced settings -> Secrets**, paste your database credentials in TOML format:
   ```toml
   DB_HOST = "your-neon-host"
   DB_PORT = "5432"
   DB_NAME = "neondb"
   DB_USER = "neondb_owner"
   DB_PASSWORD = "your-password"
   DB_SSLMODE = "require"
   ```
4. Click **Deploy!** Your dashboard is now online 24/7.
