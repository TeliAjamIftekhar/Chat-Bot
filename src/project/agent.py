import json
import os

import httpx
from langchain.agents import create_agent
from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from langchain_tavily import TavilySearch

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT = 10.0
MAX_QUERY_LENGTH = 500
MAX_CITY_LENGTH = 100

WEATHER_CODES = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "fog",
    48: "depositing rime fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    56: "light freezing drizzle",
    57: "dense freezing drizzle",
    61: "slight rain",
    63: "moderate rain",
    65: "heavy rain",
    66: "light freezing rain",
    67: "heavy freezing rain",
    71: "slight snow fall",
    73: "moderate snow fall",
    75: "heavy snow fall",
    77: "snow grains",
    80: "slight rain showers",
    81: "moderate rain showers",
    82: "violent rain showers",
    85: "slight snow showers",
    86: "heavy snow showers",
    95: "thunderstorm",
    96: "thunderstorm with slight hail",
    99: "thunderstorm with heavy hail",
}


def fetch_weather(city: str) -> str:
    city = city.strip()
    if not city:
        raise ValueError("Enter a city name.")
    if len(city) > MAX_CITY_LENGTH:
        raise ValueError(f"City names must be {MAX_CITY_LENGTH} characters or fewer.")

    try:
        geocoding_response = httpx.get(
            GEOCODING_URL,
            params={"name": city, "count": 1, "language": "en", "format": "json"},
            timeout=REQUEST_TIMEOUT,
        )
        geocoding_response.raise_for_status()
        locations = geocoding_response.json().get("results", [])
        if not locations:
            return f"No location found for '{city}'. Try a nearby larger city."

        location = locations[0]
        forecast_response = httpx.get(
            FORECAST_URL,
            params={
                "latitude": location["latitude"],
                "longitude": location["longitude"],
                "current": (
                    "temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "precipitation,weather_code,wind_speed_10m"
                ),
                "timezone": "auto",
                "forecast_days": 1,
            },
            timeout=REQUEST_TIMEOUT,
        )
        forecast_response.raise_for_status()
    except httpx.HTTPError as exc:
        raise RuntimeError("The weather service request failed. Please try again.") from exc

    current = forecast_response.json()["current"]
    weather = WEATHER_CODES.get(current["weather_code"], "unknown conditions")
    place = ", ".join(
        part
        for part in (location.get("name"), location.get("admin1"), location.get("country"))
        if part
    )
    return (
        f"Current weather for {place}: {weather}; "
        f"{current['temperature_2m']}°C, feels like {current['apparent_temperature']}°C; "
        f"humidity {current['relative_humidity_2m']}%; "
        f"wind {current['wind_speed_10m']} km/h; "
        f"precipitation {current['precipitation']} mm."
    )


@tool
def get_weather(city: str) -> str:
    """Get current weather for a city using Open-Meteo."""
    return fetch_weather(city)


def format_search_results(response: object) -> str:
    if isinstance(response, str):
        response = json.loads(response)
    if not isinstance(response, dict):
        raise RuntimeError("The web search service returned an unexpected response.")

    results = response.get("results", [])
    if not results:
        return "No web search results were found."

    formatted = []
    for result in results[:5]:
        title = result.get("title", "Search result")
        url = result.get("url")
        snippet = result.get("content", "").strip()
        if url:
            formatted.append(f"- [{title}]({url})\n  {snippet}")
    return "\n".join(formatted) or "No linkable web search results were found."


def make_web_search_tool() -> BaseTool:
    if not os.environ.get("TAVILY_API_KEY", "").strip():
        raise ValueError("A Tavily API key is required to enable web search.")

    search = TavilySearch(
        max_results=5,
        search_depth="basic",
        include_answer=False,
        include_raw_content=False,
    )

    @tool
    def web_search(query: str) -> str:
        """Search the web for current information and return linked sources."""
        query = query.strip()
        if not query:
            raise ValueError("Enter a search query.")
        if len(query) > MAX_QUERY_LENGTH:
            raise ValueError(
                f"Search queries must be {MAX_QUERY_LENGTH} characters or fewer."
            )
        return format_search_results(search.invoke({"query": query}))

    return web_search


def build_agent(
    api_key: str,
    model: str,
    base_url: str | None = None,
):
    tools: list[BaseTool] = [get_weather]
    if os.environ.get("TAVILY_API_KEY", "").strip():
        tools.append(make_web_search_tool())

    chat_model = ChatOpenAI(
        model=model,
        temperature=0.7,
        api_key=api_key,
        base_url=base_url,
        timeout=30,
        max_retries=0,
    )
    return create_agent(
        model=chat_model,
        tools=tools,
        system_prompt=(
            "You are a helpful assistant. Use the weather tool for current weather "
            "questions and web search for up-to-date factual questions when that "
            "tool is available. For web search answers, cite the returned sources "
            "using their exact Markdown links. Never invent sources or URLs. "
            "If a tool fails, explain the issue and do not make up its result."
        ),
    )
