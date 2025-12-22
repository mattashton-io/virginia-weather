from fastmcp import FastMCP
import requests
import google.generativeai as genai
from google.cloud import secretmanager

mcp = FastMCP("test_mcp")

def get_secret(secret_name):
    """Fetch a secret from Secret Manager"""
    client = secretmanager.SecretManagerServiceClient()
    response = client.access_secret_version(request={"name": secret_name})
    return response.payload.data.decode("UTF-8")

def get_maps_api_key():
    return get_secret("projects/396631018769/secrets/stay-classy-sd-v2-weather/versions/latest")

def get_gemini_api_key():
    return get_secret("projects/396631018769/secrets/optics-app-gemini/versions/latest")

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
        api_key = get_maps_api_key()
        lat, lng, formatted_address = geocode_location(location, api_key)
        
        # Query Air Quality API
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
    """Query current temperature using Google Weather API"""
    try:
        api_key = get_maps_api_key()
        lat, lng, formatted_address = geocode_location(location, api_key)

        url = "https://weather.googleapis.com/v1/currentConditions"
        params = {
            "key": api_key,
            "location": f"{lat},{lng}",
            "units": "imperial" 
        }
        
        response = requests.get(url, params=params).json()
        print("Temp = ", response)
        if "error" in response:
            return f"Weather API error: {response['error']['message']}"
            
        return {
            "location": formatted_address,
            "temperature": response.get('currentConditions', {}).get('temperature'),
            "feels_like": response.get('currentConditions', {}).get('feelsLike'),
            "unit": "F",
            "weather_code": response.get('currentConditions', {}).get('iconCode')
        }
    except Exception as e:
        return f"Error querying temperature: {str(e)}"

@mcp.tool("get_pollen")
def get_pollen(location: str):
    """Query pollen count using Google Pollen API""" 
    try:
        api_key = get_maps_api_key()
        lat, lng, formatted_address = geocode_location(location, api_key)
        
        # Google Pollen API
        url = f"https://pollen.googleapis.com/v1/forecast:lookup?key={api_key}&location.latitude={lat}&location.longitude={lng}&days=1"
        resp = requests.get(url).json()
        print("Pollen = ", resp)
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
    """Query UV index using Google Weather API"""
    try:
        api_key = get_maps_api_key()
        lat, lng, formatted_address = geocode_location(location, api_key)
        
        url = "https://weather.googleapis.com/v1/currentConditions"
        params = {
            "key": api_key,
            "location": f"{lat},{lng}"
        }
        
        response = requests.get(url, params=params).json()
        print("UV = ",response)

        if "error" in response:
            return f"Weather API error: {response['error']['message']}"

        uv_index = response.get('currentConditions', {}).get('uvIndex')
            
        return {
            "location": formatted_address,
            "uv_index": uv_index,
            "risk_level": get_uv_risk_level(uv_index)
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
