from fastmcp import FastMCP
import requests
import json
import google.generativeai as genai
from google.cloud import secretmanager, bigquery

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
        print("Air Quality = ", weather_resp)
        return {
            "location": formatted_address,
            "coordinates": {"lat": lat, "lng": lng},
            "air_quality_data": weather_resp
        }
        
    except Exception as e:
        return f"Error querying air quality data: {str(e)}"

def get_current_conditions(location: str):
    """Helper to get current weather conditions from Google Weather API"""
    api_key = get_maps_api_key()
    lat, lng, formatted_address = geocode_location(location, api_key)
    
    url = f"https://weather.googleapis.com/v1/currentConditions:lookup?key={api_key}&location.latitude={lat}&location.longitude={lng}"
    resp_obj = requests.get(url)
    
    try:
        response = resp_obj.json()
    except Exception as e:
        raise Exception(f"Failed to parse weather JSON: {str(e)}. Raw: {resp_obj.text[:100]}")

    if "error" in response:
        raise Exception(f"Weather API error: {response.get('error', {}).get('message', 'Unknown error')}")
    
    return formatted_address, response

@mcp.tool("get_temperature")
def get_temperature(location: str):
    """Query current temperature using Google Weather API."""
    try:
        formatted_address, conditions = get_current_conditions(location)
        print("Temperature = ", conditions)
        return {
            "location": formatted_address,
            "temp_data": conditions
        }
    except Exception as e:
        return {"error": str(e)}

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
    """Query UV index using Google Weather API."""
    try:
        formatted_address, conditions = get_current_conditions(location)
        print("UV = ", conditions)
        return {
            "location": formatted_address,
            "uv_data": conditions
        }
    except Exception as e:
        return {"error": str(e)}

def get_uv_risk_level(uv_index):
    if uv_index is None: return "Unknown"
    if uv_index <= 2: return "Low"
    if uv_index <= 5: return "Moderate"
    if uv_index <= 7: return "High"
    if uv_index <= 10: return "Very High"
    return "Extreme"

@mcp.tool("get_forecast")
def get_forecast(location: str):
    """Query weather forecast from BigQuery weathernext_2 dataset for a location."""
    try:
        api_key = get_maps_api_key()
        lat, lng, formatted_address = geocode_location(location, api_key)
        
        client = bigquery.Client()
        
        # Create a small bounding box (approx 1km) to optimize spatial join
        delta = 0.01 # ~ ±1km
        poly_wkt = f"POLYGON(({lng-delta} {lat-delta}, {lng+delta} {lat-delta}, {lng+delta} {lat+delta}, {lng-delta} {lat+delta}, {lng-delta} {lat-delta}))"
        
        table_id = "pytutoring-dev.weathernext_2.weathernext_2_0_0"
        query = f"""
        SELECT
            t1.geography_polygon,
            t2.time AS time,
            e_id,
            e.`2m_temperature`,
        FROM
            `{table_id}` AS t1, 
            t1.forecast as t2, 
            UNNEST(t2.ensemble) as e WITH OFFSET as e_id
        WHERE ST_INTERSECTS(t1.geography_polygon, ST_GEOGFROMTEXT('{poly_wkt}'))
          AND t1.init_time = TIMESTAMP('2025-10-03 00:00:00 UTC') 
        ORDER BY t2.time
        """
        
        query_job = client.query(query)
        results = query_job.result()
        
        forecast_data = []
        for row in results:
            # Convert Kelvin to Fahrenheit for consistency with project style
            temp_f = round((row['2m_temperature'] - 273.15) * 9/5 + 32, 1)
            forecast_data.append({
                "time": row.time.isoformat() if hasattr(row.time, 'isoformat') else str(row.time),
                "temp": temp_f
            })
            
        return {
            "location": formatted_address,
            "forecast": forecast_data
        }
    except Exception as e:
        return {"error": f"BigQuery error: {str(e)}"}

if __name__ == "__main__":
    mcp.run(transport="http")
