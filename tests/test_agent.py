import unittest
from unittest.mock import patch

from project.agent import fetch_weather, format_search_results, make_web_search_tool


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict[str, object]:
        return self.payload


class WeatherToolTests(unittest.TestCase):
    def test_rejects_empty_city_without_requesting_weather(self) -> None:
        with patch("project.agent.httpx.get") as get:
            with self.assertRaisesRegex(ValueError, "Enter a city"):
                fetch_weather("  ")

        get.assert_not_called()

    def test_returns_message_when_city_cannot_be_found(self) -> None:
        with patch(
            "project.agent.httpx.get",
            return_value=FakeResponse({"results": []}),
        ):
            result = fetch_weather("Not a real place")

        self.assertIn("No location found", result)

    def test_formats_current_weather_for_geocoded_city(self) -> None:
        responses = [
            FakeResponse(
                {
                    "results": [
                        {
                            "name": "London",
                            "admin1": "England",
                            "country": "United Kingdom",
                            "latitude": 51.5,
                            "longitude": -0.1,
                        }
                    ]
                }
            ),
            FakeResponse(
                {
                    "current": {
                        "weather_code": 0,
                        "temperature_2m": 14,
                        "apparent_temperature": 13,
                        "relative_humidity_2m": 60,
                        "wind_speed_10m": 8,
                        "precipitation": 0,
                    }
                }
            ),
        ]
        with patch("project.agent.httpx.get", side_effect=responses):
            result = fetch_weather("London")

        self.assertIn("London, England, United Kingdom", result)
        self.assertIn("clear sky", result)
        self.assertIn("14°C", result)


class SearchFormattingTests(unittest.TestCase):
    def test_formats_search_results_with_clickable_sources(self) -> None:
        result = format_search_results(
            {
                "results": [
                    {
                        "title": "Example source",
                        "url": "https://example.com/article",
                        "content": "Relevant details.",
                    }
                ]
            }
        )

        self.assertIn("[Example source](https://example.com/article)", result)
        self.assertIn("Relevant details.", result)

    def test_rejects_empty_query_without_calling_search_provider(self) -> None:
        with patch.dict("os.environ", {"TAVILY_API_KEY": "test-only-placeholder"}):
            search_tool = make_web_search_tool()
            with self.assertRaisesRegex(ValueError, "Enter a search query"):
                search_tool.invoke({"query": "  "})


if __name__ == "__main__":
    unittest.main()
