import duckdb
import requests
from bs4 import BeautifulSoup
import logging
import re
import json
from typing import List, Dict
import os
import pandas as pd

log_level = os.environ.get("LOG_LEVEL", "INFO").upper() 
logging.basicConfig(
    level = log_level,
    format = "%(asctime)s - %(levelname)s - %(message)s",
    handlers = [logging.FileHandler("real_estate_scrape.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

def getLastPageNumber(city: str, radius: int) -> int:
    """Fetch the last page number for a given city and radius from the real estate website.
    Args:
        city (str): The city to search for properties.
        radius (int): The search radius in kelometers.
    """
    
    url = f'https://www.immoscout24.ch/en/house/buy/city-{city}?r={radius*1000}'
    
    html = requests.get(url)
    soup = BeautifulSoup(html.text, "html.parser")
    buttons = soup.findAll("button")
    
    p = []
    for num in buttons:
        if num.text.isdigit():
            try:
                p.append(int(num.text))
            except:
                pass
    if p:
        last_page = max(p)
    else:
        last_page = 1
    
    logger.info(f"Last page number for city {city} and radius {radius} is {last_page}")
    return last_page


def getProperitiesIDs(city: str, radius: int) -> List[str]:
    """
    Fetch the property IDs for a given city and radius from the real estate website.
    Args:
        city (str): The city to search for properties.
        radius (int): The search radius in kilometers.
    """
    
    last_page = getLastPageNumber(city, radius)
    ids = []
    for pn in range(1, last_page + 1):
        url = f'https://www.immoscout24.ch/en/house/buy/city-{city}?pn={pn}&r={radius*1000}'
        html = requests.get(url)
        soup = BeautifulSoup(html.text, "html.parser")
        for a in soup.find_all("a", href=True):
            if re.search(r"/buy/[0-9]{10}$", a["href"]):
                ids.append(a["href"].split("/")[-1])
                
    logger.info(f"Fetched {len(ids)} property IDs for city {city} and radius {radius}")
    return ids

def getPropertyDetails(property_id: str) -> Dict:
    """
    Fetch the details of a property given its ID from the real estate website.
    Args:
        property_id (str): The ID of the property to fetch details for.
    """
    
    url = f'https://www.immoscout24.ch/buy/{property_id}'
    response = requests.get(url)
    property_details = json.loads(response.text)
    
    logger.info(f"Fetched details for property ID {property_id}")
    return property_details

def getProperityCharacteristics(property_details: Dict, dict_path: List[str]) -> str:
    """
    Extract a specific characteristic from the property details dictionary using a list of keys.
    Args:
        property_details (Dict): The dictionary containing the property details.
        dict_path (List[str]): A list of keys representing the path to the desired characteristic in the dictionary. 
    """    
    
    try:
        for key in dict_path:
            key_value = property_details[key]
    except:
        logger.warning(f"Could not find characteristic at path {dict_path} for property details")
        key_value = None
    
    return key_value

def parsePropertyDetails(property_id: int) -> pd.DataFrame:
    """
    Parse the property details for a given property ID and return a DataFrame with the relevant information.
    Args:
        property_id (int): The ID of the property to parse details for.
    """
    
    try:
        property_details = getPropertyDetails(property_id)
        print(property_details)
        attributes_size_volume = getProperityCharacteristics(
            property_details, ["propertyDetails", "attributesSize", "volume"]
        )
        
        
        
        
        characteristics = {
            "property_id": property_id,
            "price": getProperityCharacteristics(property_details, ["realEstate", "price"]),
            "living_space": getProperityCharacteristics(property_details, ["realEstate", "livingSpace"]),
            "number_of_rooms": getProperityCharacteristics(property_details, ["realEstate", "numberOfRooms"]),
            "postal_code": getProperityCharacteristics(property_details, ["realEstate", "postalCode"]),
            "city": getProperityCharacteristics(property_details, ["realEstate", "city"]),
            "latitude": getProperityCharacteristics(property_details, ["realEstate", "latitude"]),
            "longitude": getProperityCharacteristics(property_details, ["realEstate", "longitude"])
        }
        
    except Exception as e:
        logger.error(f"Error parsing details for property ID {property_id}: {e}")
        characteristics = {
            "property_id": property_id,
            "price": None,
            "living_space": None,
            "number_of_rooms": None,
            "postal_code": None,
            "city": None,
            "latitude": None,
            "longitude": None
        }    
    
    logger.info(f"Parsed details for property ID {property_id}")    
    return pd.DataFrame([characteristics])


def main():
    city = "bern"
    radius = 5
    property_ids = getProperitiesIDs(city, radius)
    
    all_properties_df = pd.DataFrame()
    for property_id in property_ids:
        property_df = parsePropertyDetails(property_id)
        all_properties_df = pd.concat([all_properties_df, property_df], ignore_index=True)
    
    all_properties_df.to_csv("properties.csv", index=False)
    logger.info(f"Saved all property details to properties.csv")

if __name__ == "__main__":
    main()