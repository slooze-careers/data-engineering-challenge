
import requests

headers = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36'
}

url = "https://dir.indiamart.com/impcat/lathe-machine.html"

try:
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    
    with open("crawler/page_dump.html", "w", encoding="utf-8") as f:
        f.write(response.text)
        
    print(f"Successfully saved page content. Length: {len(response.text)}")
    
except Exception as e:
    print(f"Error fetching page: {e}")
