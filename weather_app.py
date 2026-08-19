"""
=====================================================================
 LIVE WEATHER APP  (Desktop App + API Project)
=====================================================================
 Internship / College Mini Project
 Built with: Python + Tkinter (GUI) + Open-Meteo REST API (JSON)
=====================================================================
"""

import sys
import tkinter as tk
from tkinter import ttk, messagebox
import threading
import requests

# ---------------------------------------------------------------
# FIX: Windows screen-scaling (DPI) blur/misalignment fix.
# Without this, the GUI can look blurry, too small, or oddly
# positioned on Windows laptops with 125%/150% display scaling.
# ---------------------------------------------------------------
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

# ---------------------------------------------------------------
# STEP 1: Helper functions that talk to the API
# ---------------------------------------------------------------

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

WEATHER_CODES = {
    0: ("Clear sky", "Sunny"),
    1: ("Mainly clear", "Sunny"),
    2: ("Partly cloudy", "Cloudy"),
    3: ("Overcast", "Cloudy"),
    45: ("Fog", "Fog"),
    48: ("Depositing rime fog", "Fog"),
    51: ("Light drizzle", "Rain"),
    53: ("Moderate drizzle", "Rain"),
    55: ("Dense drizzle", "Rain"),
    61: ("Slight rain", "Rain"),
    63: ("Moderate rain", "Rain"),
    65: ("Heavy rain", "Rain"),
    71: ("Slight snow", "Snow"),
    73: ("Moderate snow", "Snow"),
    75: ("Heavy snow", "Snow"),
    80: ("Rain showers", "Rain"),
    81: ("Moderate showers", "Rain"),
    82: ("Violent showers", "Storm"),
    95: ("Thunderstorm", "Storm"),
    96: ("Thunderstorm + hail", "Storm"),
    99: ("Thunderstorm + hail", "Storm"),
}


def get_coordinates(city_name):
    """Call the geocoding API to turn a city name into (lat, lon)."""
    params = {"name": city_name, "count": 1, "language": "en", "format": "json"}
    response = requests.get(GEOCODE_URL, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    if "results" not in data or len(data["results"]) == 0:
        raise ValueError(f'City "{city_name}" not found. Please check the spelling.')

    result = data["results"][0]
    return {
        "name": result.get("name"),
        "country": result.get("country", ""),
        "lat": result.get("latitude"),
        "lon": result.get("longitude"),
    }


def get_weather(lat, lon):
    """Call the weather API using coordinates and return current weather."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                   "wind_speed_10m,weather_code",
        "timezone": "auto",
    }
    response = requests.get(WEATHER_URL, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()
    return data["current"]


# ---------------------------------------------------------------
# STEP 2: The main GUI application (built as a class)
# ---------------------------------------------------------------

class WeatherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Live Weather App")
        self.root.geometry("460x560")
        self.root.minsize(460, 560)
        self.root.configure(bg="#1E293B")

        # Center the window on screen
        self.root.update_idletasks()
        w, h = 460, 560
        x = (self.root.winfo_screenwidth() // 2) - (w // 2)
        y = (self.root.winfo_screenheight() // 2) - (h // 2)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        self.auto_refresh_job = None
        self._build_widgets()

    def _build_widgets(self):
        outer = tk.Frame(self.root, bg="#1E293B")
        outer.pack(fill="both", expand=True, padx=25, pady=20)

        # ---- Header ----
        header = tk.Label(
            outer, text="Live Weather App",
            font=("Segoe UI", 20, "bold"), bg="#1E293B", fg="white"
        )
        header.pack(pady=(10, 2))

        subtitle = tk.Label(
            outer, text="Powered by Open-Meteo API",
            font=("Segoe UI", 10), bg="#1E293B", fg="#94A3B8"
        )
        subtitle.pack(pady=(0, 20))

        # ---- Search bar (Entry + Button) ----
        search_frame = tk.Frame(outer, bg="#1E293B")
        search_frame.pack(pady=5)

        self.city_var = tk.StringVar()
        self.city_entry = tk.Entry(
            search_frame, textvariable=self.city_var, font=("Segoe UI", 13),
            width=18, relief="flat", bg="#334155", fg="white",
            insertbackground="white", justify="center"
        )
        self.city_entry.insert(0, "Pune")
        self.city_entry.grid(row=0, column=0, ipady=8, padx=(0, 8))
        self.city_entry.bind("<Return>", lambda event: self.fetch_weather())

        self.search_btn = tk.Button(
            search_frame, text="Get Weather", command=self.fetch_weather,
            bg="#3B82F6", fg="white", font=("Segoe UI", 11, "bold"),
            relief="flat", padx=14, pady=8, cursor="hand2",
            activebackground="#2563EB", activeforeground="white",
            bd=0
        )
        self.search_btn.grid(row=0, column=1)

        # ---- Result card ----
        self.card = tk.Frame(outer, bg="#334155", bd=0)
        self.card.pack(pady=25, fill="x")

        self.city_label = tk.Label(
            self.card, text="Search a city", font=("Segoe UI", 16, "bold"),
            bg="#334155", fg="white", wraplength=340
        )
        self.city_label.pack(pady=(25, 5))

        self.condition_label = tk.Label(
            self.card, text="", font=("Segoe UI", 12), bg="#334155", fg="#38BDF8"
        )
        self.condition_label.pack()

        self.temp_label = tk.Label(
            self.card, text="--°C", font=("Segoe UI", 40, "bold"),
            bg="#334155", fg="white"
        )
        self.temp_label.pack(pady=(10, 0))

        self.desc_label = tk.Label(
            self.card, text="", font=("Segoe UI", 12), bg="#334155", fg="#CBD5E1"
        )
        self.desc_label.pack(pady=(0, 20))

        # ---- Extra info grid (feels like / humidity / wind) ----
        info_frame = tk.Frame(self.card, bg="#334155")
        info_frame.pack(pady=(0, 25))
        info_frame.grid_columnconfigure(0, weight=1)
        info_frame.grid_columnconfigure(1, weight=1)
        info_frame.grid_columnconfigure(2, weight=1)

        self.feels_label = self._make_info_box(info_frame, "Feels like", "--°C", 0)
        self.humidity_label = self._make_info_box(info_frame, "Humidity", "--%", 1)
        self.wind_label = self._make_info_box(info_frame, "Wind", "-- km/h", 2)

        # ---- Status / error line ----
        self.status_label = tk.Label(
            outer, text="", font=("Segoe UI", 9), bg="#1E293B", fg="#F87171",
            wraplength=400
        )
        self.status_label.pack(pady=(0, 5))

        # ---- Auto refresh checkbox ----
        self.auto_var = tk.BooleanVar(value=False)
        self.auto_check = tk.Checkbutton(
            outer, text="Auto-refresh every 60 seconds",
            variable=self.auto_var, command=self.toggle_auto_refresh,
            bg="#1E293B", fg="#94A3B8", selectcolor="#334155",
            activebackground="#1E293B", activeforeground="white",
            font=("Segoe UI", 9)
        )
        self.auto_check.pack(pady=5)

    def _make_info_box(self, parent, title, value, col):
        box = tk.Frame(parent, bg="#334155")
        box.grid(row=0, column=col, padx=10)
        tk.Label(box, text=title, font=("Segoe UI", 9), bg="#334155",
                 fg="#94A3B8").pack()
        value_label = tk.Label(box, text=value, font=("Segoe UI", 12, "bold"),
                                bg="#334155", fg="white")
        value_label.pack(pady=(4, 0))
        return value_label

    # ---------------- APP LOGIC ----------------
    def fetch_weather(self):
        city = self.city_var.get().strip()
        if not city:
            self.status_label.config(text="Please type a city name.")
            return

        self.status_label.config(text="Fetching weather...", fg="#38BDF8")
        self.search_btn.config(state="disabled", text="Loading...")

        thread = threading.Thread(target=self._fetch_weather_worker, args=(city,))
        thread.daemon = True
        thread.start()

    def _fetch_weather_worker(self, city):
        try:
            location = get_coordinates(city)
            current = get_weather(location["lat"], location["lon"])
            self.root.after(0, self._update_ui, location, current, None)
        except requests.exceptions.RequestException:
            self.root.after(0, self._update_ui, None, None,
                             "Network error. Please check your internet connection.")
        except ValueError as e:
            self.root.after(0, self._update_ui, None, None, str(e))
        except Exception as e:
            self.root.after(0, self._update_ui, None, None, f"Something went wrong: {e}")

    def _update_ui(self, location, current, error):
        self.search_btn.config(state="normal", text="Get Weather")

        if error:
            self.status_label.config(text=error, fg="#F87171")
            return

        self.status_label.config(text="")

        code = current.get("weather_code", 0)
        description, condition = WEATHER_CODES.get(code, ("Unknown", ""))

        place = location["name"]
        if location["country"]:
            place += f", {location['country']}"

        self.city_label.config(text=place)
        self.condition_label.config(text=condition)
        self.temp_label.config(text=f"{current['temperature_2m']:.0f}°C")
        self.desc_label.config(text=description)
        self.feels_label.config(text=f"{current['apparent_temperature']:.0f}°C")
        self.humidity_label.config(text=f"{current['relative_humidity_2m']:.0f}%")
        self.wind_label.config(text=f"{current['wind_speed_10m']:.0f} km/h")

    def toggle_auto_refresh(self):
        if self.auto_var.get():
            self._schedule_auto_refresh()
        else:
            if self.auto_refresh_job is not None:
                self.root.after_cancel(self.auto_refresh_job)
                self.auto_refresh_job = None

    def _schedule_auto_refresh(self):
        self.fetch_weather()
        self.auto_refresh_job = self.root.after(60000, self._schedule_auto_refresh)


# ---------------------------------------------------------------
# STEP 3: Run the app
# ---------------------------------------------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = WeatherApp(root)
    root.mainloop()