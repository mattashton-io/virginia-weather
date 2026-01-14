# Virginia Weather App

A modern weather application for the Commonwealth of Virginia, powered by Google Maps, Google Weather, Google Pollen, and BigQuery.

## Features
- **Real-time Air Quality**: Fetched from Google Air Quality API.
- **Current Temperature & UV Index**: Integrated with Google Weather API V1.
- **Pollen Count**: Detailed pollen information from Google Pollen API.
- **24-Hour Forecast**: Powered by BigQuery `weathernext_2` dataset.
- **AI Insights**: Ask Gemini-powered AI about Virginia's weather and history.

## Architecture
- **MCP Server (`mcp_server.py`)**: A FastMCP server exposing weather tools.
- **Flask App (`app.py`)**: The web backend that acts as an MCP client and serves the UI.
- **Frontend (`templates/index.html`)**: A responsive UI built with Tailwind CSS.

## Setup & Running

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Google Cloud
Ensure you have the necessary permissions and that a Secret Manager secret named `optics-app-gemini` (in project `396631018769`) exists with your Gemini API key. Also ensure `stay-classy-sd-v2-weather` secret exists for Maps/Weather API keys.

### 3. Run the MCP Server
```bash
python3 mcp_server.py
```
(Starts on http://127.0.0.1:8000/mcp by default)

### 4. Run the Flask App
```bash
python3 app.py
```
(Starts on http://localhost:5003)

Navigate to `http://localhost:5003` in your browser.
