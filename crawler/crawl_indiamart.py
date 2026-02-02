
import requests
import json
import re
import pandas as pd
import time
import os
from bs4 import BeautifulSoup

# List of categories to scrape
CATEGORIES = {
    "Lathe Machine": "https://dir.indiamart.com/impcat/lathe-machine.html",
    "Drilling Machine": "https://dir.indiamart.com/impcat/drilling-machine.html",
    "Milling Machine": "https://dir.indiamart.com/impcat/milling-machines.html",
    "Grinding Machine": "https://dir.indiamart.com/impcat/grinding-machines.html",
    "CNC Machine": "https://dir.indiamart.com/impcat/cnc-machine.html",
    "Power Press": "https://dir.indiamart.com/impcat/power-press.html",
    "Hydraulic Press": "https://dir.indiamart.com/impcat/hydraulic-press.html",
    "Bandsaw Machine": "https://dir.indiamart.com/impcat/bandsaw-machine.html"
}

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36'
}

DATA_DIR = "data"
OUTPUT_FILE = os.path.join(DATA_DIR, "indiamart_machines.csv")

def scrape_category(category_name, url):
    print(f"Scraping {category_name} from {url}...")
    try:
        response = requests.get(url, headers=HEADERS)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Extract the script containing window.__INITIAL_STATE__
        script_content = None
        for script in soup.find_all('script'):
            if script.string and 'window.__INITIAL_STATE__' in script.string:
                script_content = script.string
                break
        
        if not script_content:
            print(f"Could not find data script for {category_name}")
            return []
            
        # Extract JSON string
        match = re.search(r'window\.__INITIAL_STATE__\s*=\s*({.*});?', script_content)
        if not match:
            print(f"Could not Regex match JSON for {category_name}")
            return []
            
        json_str = match.group(1)
        data = json.loads(json_str)
        
        products = data.get('data', [])
        
        parsed_products = []
        for p in products:
            # Extract attributes
            specs = {}
            if 'isq' in p and isinstance(p['isq'], list):
                for item in p['isq']:
                    if 'MASTER_DESC' in item and 'OPTIONS_DESC' in item:
                        specs[item['MASTER_DESC']] = item['OPTIONS_DESC']
            
            product_info = {
                "Category": category_name,
                "Product Name": p.get('p_nm') or p.get('f_nm'),
                "Price": p.get('pr'),
                "Company Name": p.get('CMP'),
                "City": p.get('city'),
                "State": p.get('g_s'),
                "Country": p.get('g_c'),
                "Product URL": p.get('p_url'),
                "Company URL": p.get('s_url'),
                "Rating": p.get('wt_avg'),
                "Reviews": p.get('tr_c'),
                "Specs": json.dumps(specs) # Store specs as JSON string
            }
            parsed_products.append(product_info)
            
        print(f"Found {len(parsed_products)} products for {category_name}")
        return parsed_products

    except Exception as e:
        print(f"Error scraping {category_name}: {e}")
        return []

def main():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        
    all_products = []
    
    for name, url in CATEGORIES.items():
        products = scrape_category(name, url)
        all_products.extend(products)
        time.sleep(2) # Be polite
        
    if all_products:
        df = pd.DataFrame(all_products)
        df.to_csv(OUTPUT_FILE, index=False)
        print(f"Successfully saved {len(all_products)} records to {OUTPUT_FILE}")
    else:
        print("No data collected.")

if __name__ == "__main__":
    main()
