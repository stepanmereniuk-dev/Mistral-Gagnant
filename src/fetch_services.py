import os
from datetime import date, timedelta

import requests
from dotenv import load_dotenv

load_dotenv()


def fetch_services():
    today = date.today()
    year_ago = today - timedelta(days=365)
    url = os.getenv("API_UPL")
    response = requests.get(url, params={"start_date": year_ago, "end_date": today})
    return response.json()

fetch_services()
