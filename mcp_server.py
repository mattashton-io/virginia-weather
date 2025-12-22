from fastmcp import FastMCP
import requests
from google.cloud import secretmanager

mcp = FastMCP("test_mcp")

def get_api_key(secret_id):
    """Fetch the Google Maps API key from Secret Manager"""
    client = secretmanager.SecretManagerServiceClient()
    # Using the project ID from app.py
    name = "projects/396631018769/secrets/stay-classy-sd-v2-weather/versions/latest"
    response = client.access_secret_version(request={"name": name})
    return response.payload.data.decode("UTF-8")

@mcp.tool("test_func")
def test_func():
    """Returns my favorite number"""
    return 4

def geocode_location(location: str, api_key: str):
    """Helper to geocode a location string"""
    geocode_url = f"https://maps.googleapis.com/maps/api/geocode/json?address={location}&key={api_key}"
    geo_resp = requests.get(geocode_url).json()
    
    if geo_resp['status'] != 'OK':
        raise Exception(f"Geocoding error: {geo_resp.get('status')}")
        
    if not geo_resp['results']:
        raise Exception("Location not found")
        
    lat = geo_resp['results'][0]['geometry']['location']['lat']
    lng = geo_resp['results'][0]['geometry']['location']['lng']
    formatted_address = geo_resp['results'][0]['formatted_address']
    
    return lat, lng, formatted_address

@mcp.tool("get_weather")
def get_weather(location: str):
    """Query the Air Quality for a specific location using Google Maps Air Quality API"""
    try:
        api_key = get_api_key("stay-classy-sd-v2-secrets-geocoding") 
        lat, lng, formatted_address = geocode_location(location, api_key)
        
        # Query Air Quality API
        api_key = get_api_key("stay-classy-sd-v2-weather")
        aq_url = f"https://airquality.googleapis.com/v1/currentConditions:lookup?key={api_key}"
        payload = {
            "location": {
                "latitude": lat,
                "longitude": lng
            }
        }
        
        headers = {"Content-Type": "application/json"}
        weather_resp = requests.post(aq_url, json=payload, headers=headers).json()
        
        return {
            "location": formatted_address,
            "coordinates": {"lat": lat, "lng": lng},
            "air_quality_data": weather_resp
        }
        
    except Exception as e:
        return f"Error querying air quality data: {str(e)}"

@mcp.tool("get_temperature")
def get_temperature(location: str):
    """Query current temperature for a specific location using Open-Meteo"""
    try:
        api_key = get_api_key() # Still needed for geocoding
        lat, lng, formatted_address = geocode_location(location, api_key)
        
        # Open-Meteo API (Free, no key needed)
        # Using Fahrenheit as it's US (Virginia)
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}&current=temperature_2m,apparent_temperature,weather_code&temperature_unit=fahrenheit"
        resp = requests.get(url).json()
        
        if 'error' in resp:
            return f"Error from weather provider: {resp.get('reason')}"
            
        current = resp.get('current', {})
        return {
            "location": formatted_address,
            "temperature": current.get('temperature_2m'),
            "feels_like": current.get('apparent_temperature'),
            "unit": "F",
            "weather_code": current.get('weather_code')
        }
    except Exception as e:
        return f"Error querying temperature: {str(e)}"

@mcp.tool("get_pollen")
def get_pollen(location: str):
    """Query pollen count using Google Pollen API""" 
    try:
        api_key = get_api_key("weather-secrets-pollen-api")
        lat, lng, formatted_address = geocode_location(location, api_key)
        print("lat:" + str(lat) + "\nlng: " + str(lng))

        # Google Pollen API
        url = f"https://pollen.googleapis.com/v1/forecast:lookup?key={api_key}&location.latitude={lat}&location.longitude={lng}&days=1"
        resp = requests.get(url).json()
        print("resp: " , resp)
        # If Google Pollen API is not enabled or fails, might return error.
        # But assuming it works since we have the key.
        return {
            "location": formatted_address,
            "pollen_data": resp
        }
    except Exception as e:
        return f"Error querying pollen data: {str(e)}"

@mcp.tool("get_uv")
def get_uv(location: str):
    """Query UV index using Open-Meteo (as proxy for Solar data request)"""
    try:
        api_key = get_api_key()
        lat, lng, formatted_address = geocode_location(location, api_key)
        
        # Open-Meteo for UV
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lng}&current=uv_index&daily=uv_index_max"
        resp = requests.get(url).json()
        
        current = resp.get('current', {})
        return {
            "location": formatted_address,
            "uv_index": current.get('uv_index'),
            "risk_level": get_uv_risk_level(current.get('uv_index', 0))
        }
    except Exception as e:
        return f"Error querying UV data: {str(e)}"

def get_uv_risk_level(uv_index):
    if uv_index is None: return "Unknown"
    if uv_index <= 2: return "Low"
    if uv_index <= 5: return "Moderate"
    if uv_index <= 7: return "High"
    if uv_index <= 10: return "Very High"
    return "Extreme"

if __name__ == "__main__":
    mcp.run(transport="http")
