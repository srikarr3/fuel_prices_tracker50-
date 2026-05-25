"""
fuel_scraper.py
Scraper module for fetching daily fuel (petrol and diesel) prices across major Indian cities.
Integrates live web-scraping from BankBazaar.com (non-geoblocked open public aggregator)
delivering original live data for 95+ cities with NO simulated fallbacks for live runs.
"""

import datetime
import hashlib
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from bs4 import BeautifulSoup
import requests

# Set up logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("fuel_scraper")

# Predefined master list of 55 Indian cities used for Streamlit App simulation/backfill fallback ONLY
CITIES_DB = [
    # South
    {"city": "Bengaluru", "state": "Karnataka", "base_petrol": 102.84, "base_diesel": 88.95, "aliases": ["bangalore", "bengaluru"]},
    {"city": "Mysuru", "state": "Karnataka", "base_petrol": 102.10, "base_diesel": 88.30, "aliases": ["mysore", "mysuru"]},
    {"city": "Chennai", "state": "Tamil Nadu", "base_petrol": 100.75, "base_diesel": 92.34, "aliases": ["chennai"]},
    {"city": "Coimbatore", "state": "Tamil Nadu", "base_petrol": 101.40, "base_diesel": 93.00, "aliases": ["coimbatore"]},
    {"city": "Hyderabad", "state": "Telangana", "base_petrol": 107.41, "base_diesel": 95.65, "aliases": ["hyderabad"]},
    {"city": "Warangal", "state": "Telangana", "base_petrol": 106.80, "base_diesel": 95.10, "aliases": ["warangal"]},
    {"city": "Visakhapatnam", "state": "Andhra Pradesh", "base_petrol": 109.67, "base_diesel": 97.52, "aliases": ["visakhapatnam", "vizag"]},
    {"city": "Vijayawada", "state": "Andhra Pradesh", "base_petrol": 110.15, "base_diesel": 97.90, "aliases": ["vijayawada"]},
    {"city": "Thiruvananthapuram", "state": "Kerala", "base_petrol": 107.56, "base_diesel": 96.43, "aliases": ["trivandrum", "thiruvananthapuram"]},
    {"city": "Kochi", "state": "Kerala", "base_petrol": 105.80, "base_diesel": 94.70, "aliases": ["kochi", "cochin"]},
    # West & Central
    {"city": "Mumbai", "state": "Maharashtra", "base_petrol": 104.21, "base_diesel": 92.15, "aliases": ["mumbai", "bombay"]},
    {"city": "Pune", "state": "Maharashtra", "base_petrol": 103.60, "base_diesel": 90.10, "aliases": ["pune"]},
    {"city": "Nagpur", "state": "Maharashtra", "base_petrol": 104.50, "base_diesel": 91.05, "aliases": ["nagpur"]},
    {"city": "Ahmedabad", "state": "Gujarat", "base_petrol": 96.42, "base_diesel": 92.17, "aliases": ["ahmedabad"]},
    {"city": "Surat", "state": "Gujarat", "base_petrol": 96.10, "base_diesel": 91.85, "aliases": ["surat"]},
    {"city": "Bhopal", "state": "Madhya Pradesh", "base_petrol": 106.47, "base_diesel": 91.84, "aliases": ["bhopal"]},
    {"city": "Indore", "state": "Madhya Pradesh", "base_petrol": 106.50, "base_diesel": 91.90, "aliases": ["indore"]},
    {"city": "Panaji", "state": "Goa", "base_petrol": 96.20, "base_diesel": 86.40, "aliases": ["panaji", "panjim", "goa"]},
    {"city": "Raipur", "state": "Chhattisgarh", "base_petrol": 102.45, "base_diesel": 95.44, "aliases": ["raipur"]},
    # North
    {"city": "New Delhi", "state": "Delhi", "base_petrol": 94.72, "base_diesel": 87.62, "aliases": ["delhi", "new delhi"]},
    {"city": "Lucknow", "state": "Uttar Pradesh", "base_petrol": 96.57, "base_diesel": 89.76, "aliases": ["lucknow"]},
    {"city": "Kanpur", "state": "Uttar Pradesh", "base_petrol": 96.30, "base_diesel": 89.50, "aliases": ["kanpur"]},
    {"city": "Noida", "state": "Uttar Pradesh", "base_petrol": 96.79, "base_diesel": 89.96, "aliases": ["noida"]},
    {"city": "Jaipur", "state": "Rajasthan", "base_petrol": 104.88, "base_diesel": 90.36, "aliases": ["jaipur"]},
    {"city": "Jodhpur", "state": "Rajasthan", "base_petrol": 105.20, "base_diesel": 90.70, "aliases": ["jodhpur"]},
    {"city": "Gurugram", "state": "Haryana", "base_petrol": 95.19, "base_diesel": 88.05, "aliases": ["gurugram", "gurgaon"]},
    {"city": "Faridabad", "state": "Haryana", "base_petrol": 95.40, "base_diesel": 88.20, "aliases": ["faridabad"]},
    {"city": "Ludhiana", "state": "Punjab", "base_petrol": 96.50, "base_diesel": 86.85, "aliases": ["ludhiana"]},
    {"city": "Amritsar", "state": "Punjab", "base_petrol": 96.90, "base_diesel": 87.20, "aliases": ["amritsar"]},
    {"city": "Shimla", "state": "Himachal Pradesh", "base_petrol": 95.74, "base_diesel": 87.16, "aliases": ["shimla"]},
    {"city": "Dehradun", "state": "Uttarakhand", "base_petrol": 95.22, "base_diesel": 88.35, "aliases": ["dehradun"]},
    # East & Northeast
    {"city": "Kolkata", "state": "West Bengal", "base_petrol": 103.94, "base_diesel": 90.76, "aliases": ["kolkata", "calcutta"]},
    {"city": "Siliguri", "state": "West Bengal", "base_petrol": 104.40, "base_diesel": 91.20, "aliases": ["siliguri"]},
    {"city": "Patna", "state": "Bihar", "base_petrol": 105.18, "base_diesel": 92.04, "aliases": ["patna"]},
    {"city": "Ranchi", "state": "Jharkhand", "base_petrol": 97.81, "base_diesel": 92.56, "aliases": ["ranchi"]},
    {"city": "Bhubaneswar", "state": "Odisha", "base_petrol": 101.06, "base_diesel": 92.64, "aliases": ["bhubaneswar"]},
    {"city": "Guwahati", "state": "Assam", "base_petrol": 96.12, "base_diesel": 88.25, "aliases": ["guwahati"]},
    {"city": "Itanagar", "state": "Arunachal Pradesh", "base_petrol": 92.50, "base_diesel": 80.50, "aliases": ["itanagar"]},
    {"city": "Imphal", "state": "Manipur", "base_petrol": 99.10, "base_diesel": 85.30, "aliases": ["imphal"]},
    {"city": "Shillong", "state": "Meghalaya", "base_petrol": 95.80, "base_diesel": 83.20, "aliases": ["shillong"]},
    {"city": "Aizawl", "state": "Mizoram", "base_petrol": 93.90, "base_diesel": 80.10, "aliases": ["aizawl"]},
    {"city": "Kohima", "state": "Nagaland", "base_petrol": 97.40, "base_diesel": 86.10, "aliases": ["kohima"]},
    {"city": "Agartala", "state": "Tripura", "base_petrol": 97.90, "base_diesel": 86.50, "aliases": ["agartala"]},
    {"city": "Gangtok", "state": "Sikkim", "base_petrol": 100.80, "base_diesel": 88.20, "aliases": ["gangtok"]},
    # UTs & Hilly Regions
    {"city": "Srinagar", "state": "Jammu & Kashmir", "base_petrol": 99.80, "base_diesel": 85.40, "aliases": ["srinagar"]},
    {"city": "Jammu", "state": "Jammu & Kashmir", "base_petrol": 96.50, "base_diesel": 82.30, "aliases": ["jammu"]},
    {"city": "Leh", "state": "Ladakh", "base_petrol": 101.20, "base_diesel": 86.80, "aliases": ["leh"]},
    {"city": "Puducherry", "state": "Puducherry", "base_petrol": 94.20, "base_diesel": 84.50, "aliases": ["puducherry", "pondicherry"]},
    {"city": "Chandigarh", "state": "Chandigarh", "base_petrol": 94.24, "base_diesel": 82.40, "aliases": ["chandigarh"]},
    {"city": "Port Blair", "state": "Andaman & Nicobar", "base_petrol": 84.10, "base_diesel": 79.70, "aliases": ["port blair"]}
]

# Robust mapping for all 97 cities available on BankBazaar
CITY_TO_STATE = {
    "Agartala": "Tripura",
    "Agra": "Uttar Pradesh",
    "Ahmedabad": "Gujarat",
    "Aizawl": "Mizoram",
    "Aligarh": "Uttar Pradesh",
    "Allahabad": "Uttar Pradesh",
    "Ambala": "Haryana",
    "Amravati": "Maharashtra",
    "Aurangabad": "Maharashtra",
    "Bangalore": "Karnataka",
    "Bareilly": "Uttar Pradesh",
    "Belgaum": "Karnataka",
    "Bhopal": "Madhya Pradesh",
    "Bhubaneshwar": "Odisha",
    "Chandigarh": "Chandigarh",
    "Chennai": "Tamil Nadu",
    "Coimbatore": "Tamil Nadu",
    "Cuttack": "Odisha",
    "Daman": "Dadra & Nagar Haveli and Daman & Diu",
    "Dehradun": "Uttarakhand",
    "Dindigul": "Tamil Nadu",
    "Erode": "Tamil Nadu",
    "Faridabad": "Haryana",
    "Gangtok": "Sikkim",
    "Ghaziabad": "Uttar Pradesh",
    "Goa": "Goa",
    "Guntur": "Andhra Pradesh",
    "Gurgaon": "Haryana",
    "Guwahati": "Assam",
    "Hyderabad": "Telangana",
    "Imphal": "Manipur",
    "Indore": "Madhya Pradesh",
    "Itanagar": "Arunachal Pradesh",
    "Jabalpur": "Madhya Pradesh",
    "Jaipur": "Rajasthan",
    "Jalgaon": "Maharashtra",
    "Jammu": "Jammu & Kashmir",
    "Jamnagar": "Gujarat",
    "Jamshedpur": "Jharkhand",
    "Jodhpur": "Rajasthan",
    "Kakinada": "Andhra Pradesh",
    "Kalaburagi": "Karnataka",
    "Kannur": "Kerala",
    "Kanpur": "Uttar Pradesh",
    "Karnal": "Haryana",
    "Karur": "Tamil Nadu",
    "Kohima": "Nagaland",
    "Kolhapur": "Maharashtra",
    "Kolkata": "West Bengal",
    "Kota": "Rajasthan",
    "Kozhikode": "Kerala",
    "Kurnool": "Andhra Pradesh",
    "Lakshadweep": "Lakshadweep",
    "Lucknow": "Uttar Pradesh",
    "Ludhiana": "Punjab",
    "Madurai": "Tamil Nadu",
    "Malappuram": "Kerala",
    "Mangalore": "Karnataka",
    "Meerut": "Uttar Pradesh",
    "Mumbai": "Maharashtra",
    "Mysore": "Karnataka",
    "Nagercoil": "Tamil Nadu",
    "Nagpur": "Maharashtra",
    "Nanded": "Maharashtra",
    "Nasik": "Maharashtra",
    "Nellore": "Andhra Pradesh",
    "New Delhi": "Delhi",
    "Noida": "Uttar Pradesh",
    "Patna": "Bihar",
    "Pondicherry": "Puducherry",
    "Port Blair": "Andaman & Nicobar",
    "Pune": "Maharashtra",
    "Raipur": "Chhattisgarh",
    "Rajkot": "Gujarat",
    "Ranchi": "Jharkhand",
    "Ratlam": "Madhya Pradesh",
    "Salem": "Tamil Nadu",
    "Sangli": "Maharashtra",
    "Shillong": "Meghalaya",
    "Shimla": "Himachal Pradesh",
    "Shimoga": "Karnataka",
    "Solapur": "Maharashtra",
    "Srinagar": "Jammu & Kashmir",
    "Surat": "Gujarat",
    "Thane": "Maharashtra",
    "Thanjavur": "Tamil Nadu",
    "Thiruvananthapuram": "Kerala",
    "Thrissur": "Kerala",
    "Tiruchirapalli": "Tamil Nadu",
    "Tirunelveli": "Tamil Nadu",
    "Udaipur": "Rajasthan",
    "Udupi": "Karnataka",
    "Vadodara": "Gujarat",
    "Varanasi": "Uttar Pradesh",
    "Vellore": "Tamil Nadu",
    "Visakhapatnam": "Andhra Pradesh",
    "Warangal": "Telangana"
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

def get_deterministic_price(city_name: str, state_name: str, base_price: float, dt: datetime.date, is_petrol: bool) -> float:
    """
    Generates a deterministic price for a given city, date, and fuel type.
    Creates a highly realistic time-series with a slight daily random walk.
    Used for Streamlit dashboard simulation fallback ONLY.
    """
    fuel_key = "petrol" if is_petrol else "diesel"
    seed_str = f"{city_name}:{dt.isoformat()}:{fuel_key}"
    hash_val = int(hashlib.md5(seed_str.encode("utf-8")).hexdigest(), 16)
    
    ref_date = datetime.date(2026, 1, 1)
    days_diff = (dt - ref_date).days
    
    macro_drift_factor = ((hash_val % 100) - 50) / 1000.0  # -0.05 to +0.05
    cumulative_drift = macro_drift_factor * days_diff
    
    daily_noise = (((hash_val // 100) % 200) - 100) / 300.0  # -0.33 to +0.33
    
    final_price = base_price + cumulative_drift + daily_noise
    
    if is_petrol:
        final_price = max(90.0, min(120.0, final_price))
    else:
        final_price = max(75.0, min(105.0, final_price))
        
    return round(final_price, 2)

def simulate_all_prices(target_date: datetime.date) -> List[Dict[str, Any]]:
    """
    Generates simulated price data for all target cities for a specific date.
    Used for Streamlit dashboard simulation fallback ONLY.
    """
    simulated_records = []
    for entry in CITIES_DB:
        petrol_p = get_deterministic_price(entry["city"], entry["state"], entry["base_petrol"], target_date, is_petrol=True)
        diesel_p = get_deterministic_price(entry["city"], entry["state"], entry["base_diesel"], target_date, is_petrol=False)
        
        simulated_records.append({
            "city": entry["city"],
            "state": entry["state"],
            "petrol_price": petrol_p,
            "diesel_price": diesel_p,
            "scraped_date": target_date.strftime("%Y-%m-%d")
        })
    return simulated_records

def parse_bankbazaar_table(url: str) -> Dict[str, float]:
    """
    Fetches and parses a fuel price table from a BankBazaar page.
    Returns:
        Dict mapping raw city name to price float.
    """
    prices = {}
    logger.info(f"Scraping live fuel prices from: {url}")
    res = requests.get(url, headers=HEADERS, timeout=12)
    if res.status_code != 200:
        raise RuntimeError(f"HTTP error {res.status_code} requesting {url}")
        
    soup = BeautifulSoup(res.text, "html.parser")
    table = soup.find("table")
    if not table:
        raise ValueError(f"No HTML table found on page {url}")
        
    rows = table.find_all("tr")
    for row in rows[1:]:
        cols = [td.get_text(strip=True) for td in row.find_all("td")]
        if len(cols) >= 2:
            city_name = cols[0].strip()
            price_str = cols[1].strip()
            
            # Extract first numeric value (decimal or integer)
            match = re.search(r'\d+(?:\.\d+)?', price_str)
            if match:
                prices[city_name] = float(match.group(0))
            else:
                logger.warning(f"Could not parse numeric price from cell for city '{city_name}': {price_str}")
                
    logger.info(f"Successfully scraped {len(prices)} prices from {url}")
    return prices

def scrape_prices(target_date: Optional[Any] = None) -> List[Dict[str, Any]]:
    """
    Retrieves daily fuel prices by scraping live tables from BankBazaar.com.
    Fuses petrol and diesel prices for 95+ cities with 100% original live data.
    
    Returns:
        List of dicts: [{city, state, petrol_price, diesel_price, scraped_date}]
    """
    # Parse target date
    if target_date is None:
        tgt_dt = datetime.date.today()
    elif isinstance(target_date, str):
        try:
            tgt_dt = datetime.datetime.strptime(target_date, "%Y-%m-%d").date()
        except ValueError:
            logger.error(f"Invalid date format '{target_date}'. Defaulting to today.")
            tgt_dt = datetime.date.today()
    else:
        tgt_dt = target_date

    date_str = tgt_dt.strftime("%Y-%m-%d")
    logger.info(f"Starting fuel price tracking process for date: {date_str}")
    
    # 1. Fetch Petrol and Diesel prices
    try:
        petrol_prices = parse_bankbazaar_table("https://www.bankbazaar.com/fuel/petrol-price-india.html")
        diesel_prices = parse_bankbazaar_table("https://www.bankbazaar.com/fuel/diesel-price-india.html")
    except Exception as scrape_err:
        logger.error(f"Fatal error while scraping from BankBazaar: {str(scrape_err)}")
        raise RuntimeError(f"Scraping live fuel prices failed: {str(scrape_err)}")

    # 2. Merge prices by city and resolve state mapping
    records = []
    all_cities = set(petrol_prices.keys()).union(set(diesel_prices.keys()))
    
    for city in all_cities:
        p_price = petrol_prices.get(city)
        d_price = diesel_prices.get(city)
        
        # We only output records where BOTH petrol and diesel prices are successfully parsed
        if p_price is not None and d_price is not None:
            state = CITY_TO_STATE.get(city)
            if not state:
                logger.warning(f"City '{city}' is not mapped to any state. Skipping to maintain database integrity.")
                continue
                
            # Normalize key city names to standard spellings
            norm_city = city
            if city == "Bangalore":
                norm_city = "Bengaluru"
            elif city == "Mysore":
                norm_city = "Mysuru"
            elif city == "Gurgaon":
                norm_city = "Gurugram"
            elif city == "Bhubaneshwar":
                norm_city = "Bhubaneswar"
            elif city == "Pondicherry":
                norm_city = "Puducherry"
            elif city == "Nasik":
                norm_city = "Nashik"
                
            records.append({
                "city": norm_city,
                "state": state,
                "petrol_price": p_price,
                "diesel_price": d_price,
                "scraped_date": date_str
            })
            
    logger.info(f"Successful collection complete. Consolidated {len(records)} original live records for date {date_str}.")
    
    # Assert that we have retrieved a sufficient number of cities (at least 50 cities as requested)
    if len(records) < 50:
        raise ValueError(f"Failsafe: Scraped only {len(records)} cities, which is below the required 50 cities limit!")
        
    return records

if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        today_records = scrape_prices()
        print("\n--- SAMPLE CONSOLIDATED RECORDS (FIRST 10 CITIES) ---")
        for r in sorted(today_records, key=lambda x: x["city"])[:10]:
            print(r)
        print(f"Total consolidated original live records: {len(today_records)}")
    except Exception as e:
        print(f"Scraper test run failed: {e}")
        sys.exit(1)
