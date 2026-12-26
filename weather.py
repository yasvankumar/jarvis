"""Weather for the standby screen, from Open-Meteo (free, no API key, no account).

Only the city name (for its coordinates, once) and those coordinates are sent. Nothing about you.
Cached: refreshed every 20 minutes at most. If it can't be reached, the last reading is shown with its time,
and nothing is ever made up.
"""
import json
import threading
import time
import urllib.parse
import urllib.request

GEO = "https://geocoding-api.open-meteo.com/v1/search?"
FORECAST = "https://api.open-meteo.com/v1/forecast?"

# WMO weather codes -> (words, icon)
CODES = {0: ("Clear", "clear"), 1: ("Mostly clear", "clear"), 2: ("Partly cloudy", "partly"), 3: ("Overcast", "cloud"),
         45: ("Fog", "fog"), 48: ("Fog", "fog"), 51: ("Light drizzle", "rain"), 53: ("Drizzle", "rain"), 55: ("Heavy drizzle", "rain"),
         56: ("Freezing drizzle", "rain"), 57: ("Freezing drizzle", "rain"), 61: ("Light rain", "rain"), 63: ("Rain", "rain"),
         65: ("Heavy rain", "rain"), 66: ("Freezing rain", "rain"), 67: ("Freezing rain", "rain"), 71: ("Light snow", "snow"),
         73: ("Snow", "snow"), 75: ("Heavy snow", "snow"), 77: ("Snow grains", "snow"), 80: ("Light showers", "rain"),
         81: ("Showers", "rain"), 82: ("Violent showers", "rain"), 85: ("Snow showers", "snow"), 86: ("Snow showers", "snow"),
         95: ("Thunderstorm", "storm"), 96: ("Thunderstorm, hail", "storm"), 99: ("Thunderstorm, hail", "storm")}
WARN = {65: "Heavy rain", 67: "Freezing rain", 75: "Heavy snow", 82: "Violent showers", 95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Thunderstorm with hail"}


def _get(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "Jarvis-desktop/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


class Weather:
    def __init__(self, get_city, on_update=None, fetch=_get, every=20 * 60):
        self.get_city, self.on_update, self.fetch, self.every = get_city, on_update, fetch, every
        self.data, self.place, self.lock = None, None, threading.Lock()
        self.last_try = 0.0
        self.error = None

    def _locate(self, city):
        if self.place and self.place["query"] == city:
            return self.place
        r = self.fetch(GEO + urllib.parse.urlencode({"name": city, "count": 1, "language": "en", "format": "json"}))
        hits = r.get("results") or []
        if not hits:
            raise LookupError(f"I couldn't find a place called {city}.")
        h = hits[0]
        self.place = {"query": city, "name": h.get("name", city), "lat": h["latitude"], "lon": h["longitude"]}
        return self.place

    def refresh(self, force=False):
        city = (self.get_city() or "").strip()
        if not city:
            with self.lock:
                self.data, self.error = None, None
            return None
        if not force and time.time() - self.last_try < self.every and self.data and self.data.get("query") == city:
            return self.data
        self.last_try = time.time()
        try:
            pl = self._locate(city)
            r = self.fetch(FORECAST + urllib.parse.urlencode({
                "latitude": pl["lat"], "longitude": pl["lon"], "timezone": "auto", "forecast_days": 1,
                "current": "temperature_2m,weather_code,is_day",
                "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code"}))
            cur, day = r["current"], r["daily"]
            code = int(cur["weather_code"])
            words, icon = CODES.get(code, ("", "cloud"))
            if icon == "clear" and not cur.get("is_day", 1):
                icon = "night"
            if icon == "partly" and not cur.get("is_day", 1):
                icon = "night-cloud"
            dcode = int((day.get("weather_code") or [code])[0])
            data = {"query": city, "city": pl["name"], "temp": round(cur["temperature_2m"]), "condition": words, "icon": icon,
                    "high": round(day["temperature_2m_max"][0]), "low": round(day["temperature_2m_min"][0]),
                    "rain": (day.get("precipitation_probability_max") or [None])[0],
                    "warning": WARN.get(code) or WARN.get(dcode), "updated": time.time(), "stale": False}
            with self.lock:
                self.data, self.error = data, None
        except Exception as ex:
            with self.lock:
                self.error = str(ex)[:120]
                if self.data:
                    self.data["stale"] = True
        if self.on_update:
            try:
                self.on_update()
            except Exception:
                pass
        return self.data

    def snapshot(self):
        with self.lock:
            if self.data and self.data.get("query") == (self.get_city() or "").strip():
                return dict(self.data)
            if (self.get_city() or "").strip():
                return {"unavailable": True, "error": self.error} if self.error else {"loading": True}
            return None

    def run_forever(self, stop):
        while not stop.is_set():
            try:
                self.refresh()
            except Exception:
                pass
            stop.wait(60)          # refresh() itself only calls the service every 20 minutes
