"""Browser tests for Old Android Display.

Run: pip install playwright && playwright install chromium && python3 tests/test_display.py
Every outside service is answered by the test, so no test uses the internet.
Add --shots FOLDER to save pictures of the main screens.
"""
import base64
import datetime as dt
import functools
import http.server
import json
import pathlib
import re
import subprocess
import sys
import threading
import traceback

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
SHOTS = pathlib.Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 28, 13, 0, tzinfo=UTC)
BAD = '<img src=x onerror="window.hacked=1">'
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def stamp(day, hour=0):
    return int((dt.datetime(2026, 12, 28, tzinfo=UTC) + dt.timedelta(days=day, hours=hour)).timestamp())


def forecast(offset=0, zone="Europe/London", rain_hours=(15,)):
    hours = [stamp(0, h) - offset for h in range(144)]
    wet = {stamp(0, h) for h in rain_hours}
    days = [stamp(d) - offset for d in range(6)]
    return {
        "timezone": zone, "utc_offset_seconds": offset,
        "current": {"time": stamp(0, 13), "temperature_2m": 7.4, "apparent_temperature": 4.2, "weather_code": 66, "wind_speed_10m": 20},
        "hourly": {"time": hours, "precipitation_probability": [80 if h in wet else 5 for h in hours], "precipitation": [1.2 if h in wet else 0 for h in hours]},
        "daily": {"time": days, "weather_code": [66, 3, 0, 71, 95, 1], "temperature_2m_max": [8, 9, 10, 3, 6, 7], "temperature_2m_min": [2, 3, 4, -1, 1, 2],
                  "precipitation_probability_max": [80, 10, 0, 60, 90, 5], "sunrise": [d + 29160 for d in days], "sunset": [d + 57480 for d in days]},
    }


def month(year, number, fajr="06:02", zone="Europe/London"):
    days = (dt.date(year + number // 12, number % 12 + 1, 1) - dt.date(year, number, 1)).days
    times = {"Fajr": fajr, "Sunrise": "08:06", "Dhuhr": "12:02", "Asr": "13:41", "Maghrib": "15:58", "Isha": "17:56"}
    return {"data": [{"timings": {k: v + " (GMT)" for k, v in times.items()}, "meta": {"timezone": zone}} for _ in range(days)]}


def bike(id, name, lat, lon, bikes, standard, ebikes, empty):
    props = [{"key": k, "value": str(v)} for k, v in
             (("NbBikes", bikes), ("NbStandardBikes", standard), ("NbEBikes", ebikes), ("NbEmptyDocks", empty))]
    return {"id": id, "commonName": name, "lat": lat, "lon": lon, "additionalProperties": props}


def settings(**changes):
    base = {"place": "London, United Kingdom", "lat": 51.51, "lon": -0.13, "zone": "Europe/London", "photos": False}
    base.update(changes)
    return base


class Case:
    """One fresh browser profile with pretend services."""

    def __init__(self, browser, port, saved=None, now=NOW, zone="Europe/London", size=(1024, 600), clock=True, storage=None, block_sw=True):
        self.asked, self.answers = [], {}
        self.context = browser.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id=zone, locale="en-GB",
                                           service_workers="block" if block_sw else "allow")
        self.base = f"http://localhost:{port}/"
        self.context.route(lambda url: not url.startswith(self.base) and url.startswith("http"), self.answer)
        self.page = self.context.new_page()
        self.errors = []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("console", lambda m: self.errors.append(m.text) if "Content Security Policy" in m.text else None)
        if clock:
            self.page.clock.install(time=now)
        raw = storage or ({"oldAndroidDisplayConfig": json.dumps(saved)} if saved is not None else {})
        if raw:
            self.page.add_init_script("if(!sessionStorage.seeded){sessionStorage.seeded=1;var s=%s;for(var k in s)localStorage.setItem(k,s[k]);}" % json.dumps(raw))

    def answer(self, route):
        url = route.request.url
        self.asked.append(url)
        for part, reply in self.answers.items():
            if part in url:
                reply = reply(url) if callable(reply) else reply
                if reply is None:
                    return route.abort()
                status, body = reply if isinstance(reply, tuple) else (200, reply)
                return route.fulfill(status=status, body=json.dumps(body), headers={"access-control-allow-origin": "*", "content-type": "application/json"})
        return route.abort()

    def open(self):
        self.page.goto(self.base)
        self.page.wait_for_timeout(300)
        return self.page

    def text(self, name):
        return self.page.inner_text("#" + name)

    def saved(self):
        return self.page.evaluate("JSON.parse(localStorage.getItem('oldAndroidDisplayConfig'))")

    def wait(self, name, part, loops=80):
        self.until("document.getElementById(%s).textContent.indexOf(%s)>=0" % (json.dumps(name), json.dumps(part)), loops)

    def until(self, check, loops=80):
        """Ask again and again from outside, because the page's security policy blocks waiting inside it."""
        for _ in range(loops):
            if self.page.evaluate(check):
                return
            self.page.wait_for_timeout(100)
        raise AssertionError("never happened: " + check)

    def tick(self, seconds):
        self.page.clock.run_for(seconds * 1000)
        self.page.wait_for_timeout(200)

    def close(self):
        assert not self.errors, self.errors
        assert not self.page.evaluate("window.hacked"), "text from outside ran as code"
        self.context.close()


TESTS = []


def test(fn):
    TESTS.append(fn)
    return fn


@test
def page_is_safe_and_simple(_):
    script = re.search(r"<script>(.*?)</script>", HTML, re.S).group(1)
    for word in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert word not in script, word
    assert not re.search(r"<[^>]+\son[a-z]+=", HTML.split("<script>")[0]), "inline handler"
    assert "Content-Security-Policy" in HTML and 'content="no-referrer"' in HTML
    subprocess.run([sys.executable, str(ROOT / "tests" / "csp_hash.py")], check=True, stdout=subprocess.DEVNULL)


@test
def first_run_asks_before_contacting_anyone(new):
    c = new()
    page = c.open()
    assert page.is_visible("#setup") and not page.is_visible("#main") and not page.is_visible("#cancelBtn")
    assert c.asked == [], c.asked
    c.answers = {"api.open-meteo.com": forecast()}
    page.click("#saveBtn")
    c.wait("weather", "7°C")
    assert page.is_visible("#main")
    c.close()


@test
def place_picker_shows_choices_and_saves_only_on_save(new):
    c = new(saved=settings())
    rows = [{"name": "Springfield", "admin1": s, "country": "United States", "latitude": 39.123456, "longitude": -89.654321, "timezone": "America/Chicago"} for s in ("Illinois", BAD)]
    c.answers = {"geocoding-api": {"results": rows}, "api.open-meteo.com": forecast(-21600, "America/Chicago")}
    page = c.open()
    page.click("#settingsBtn")
    page.fill("#placeInput", "Springfield")
    page.click("#saveBtn")
    assert "The place has changed" in c.text("saveStatus") and page.is_visible("#setup")
    page.click("#findBtn")
    page.wait_for_selector("#placeChoices button")
    assert page.locator("#placeChoices button").count() == 2
    assert BAD in page.inner_text("#placeChoices")
    page.locator("#placeChoices button").first.click()
    assert c.saved()["place"].startswith("London"), "changed before Save"
    page.click("#saveBtn")
    s = c.saved()
    assert (s["lat"], s["lon"], s["zone"]) == (39.12, -89.65, "America/Chicago"), s
    c.close()


@test
def uk_postcode_keeps_only_the_first_half(new):
    c = new(saved=settings())
    c.answers = {"postcodes.io/postcodes/ec1a1bb": {"result": {"outcode": "EC1A", "latitude": 51.520167, "longitude": -0.097773, "admin_district": "City of London"}},
                 "postcodes.io/postcodes/zz11zz": (404, {"error": "no"})}
    page = c.open()
    page.click("#settingsBtn")
    page.fill("#placeInput", "zz1 1zz")
    page.click("#findBtn")
    c.wait("placeStatus", "Postcode not found")
    page.fill("#placeInput", "ec1a 1bb")
    page.press("#placeInput", "Enter")
    c.wait("placeStatus", "EC1A, City of London")
    page.click("#saveBtn")
    assert "1BB" not in json.dumps(c.saved()).upper()
    c.close()


@test
def weather_uses_the_place_not_the_device_clock(new):
    # Device in Singapore, place in London. Rain is due 14:00 to 15:00 London time.
    c = new(saved=settings(), zone="Asia/Singapore")
    c.answers = {"api.open-meteo.com": forecast()}
    c.open()
    c.wait("weather", "Take umbrella")
    text = c.text("weather")
    for part in ("7°C", "Freezing rain", "Feels 4°C", "20 km/h", "80%", "1.2 mm", "Sunrise 08:06", "sunset 15:58"):
        assert part in text, (part, text)
    grid = c.text("forecast")
    assert grid.count("Rain") >= 5 and "Today" in grid and "Tue" in grid and "8° / 2°" in grid, grid
    c.close()


@test
def rain_later_than_three_hours_is_not_counted(new):
    c = new(saved=settings())
    c.answers = {"api.open-meteo.com": forecast(rain_hours=(18,))}
    c.open()
    c.wait("weather", "No umbrella needed")
    c.close()


@test
def units_and_twelve_hour_clock(new):
    c = new(saved=settings(units="us", hour12="12", prayer=True))
    c.answers = {"api.open-meteo.com": forecast(), "aladhan": lambda u: month(2026, 12)}
    c.open()
    c.wait("weather", "45°F")
    assert "12 mph" in c.text("weather") and c.text("clock").replace("\n", "").replace(" ", "") == "1:00pm", c.text("clock")
    c.wait("prayers", "1:41 pm")
    c.close()


@test
def weather_errors_are_explained_and_retried(new):
    c = new(saved=settings())
    c.answers = {"api.open-meteo.com": (429, {"error": True})}
    c.open()
    c.wait("weather", "free limit")
    first = len(c.asked)
    c.tick(1200)
    assert len(c.asked) == first, "asked again too soon after a limit"
    c.answers = {"api.open-meteo.com": forecast()}
    c.tick(2340)
    for _ in range(12):  # small steps, so the pretend clock does not run past the 20 second limit
        c.tick(10)
        if len(c.asked) > first:
            break
    c.wait("weather", "7°C")
    c.close()


@test
def weather_from_another_place_is_never_shown(new):
    old = json.dumps({"key": "1.35,103.82", "at": int(NOW.timestamp() * 1000), "data": forecast()})
    c = new(storage={"oldAndroidDisplayConfig": json.dumps(settings()), "oldAndroidDisplayWeather": old})
    c.open()
    c.wait("weather", "No weather yet")
    assert "7°C" not in c.text("weather")
    c.close()


@test
def saved_weather_is_labelled_with_its_age(new):
    old = json.dumps({"key": "51.51,-0.13", "at": int(NOW.timestamp() * 1000) - 5 * 3600000, "data": forecast()})
    c = new(storage={"oldAndroidDisplayConfig": json.dumps(settings()), "oldAndroidDisplayWeather": old})
    c.open()
    c.wait("weather", "No connection to the weather service")
    assert "Last known: 7°C" in c.text("weather") and "5 h ago" in c.text("weather")
    c.close()


@test
def prayer_countdown_moves_and_rolls_to_tomorrow(new):
    c = new(saved=settings(prayer=True, weather=False))
    c.answers = {"/calendar/2026/12": month(2026, 12), "/calendar/2027/1": month(2027, 1, "06:05")}
    c.open()
    c.wait("next", "Next: Asr in 41m")
    assert "method=3" in c.asked[0] and "school=0" in c.asked[0]
    assert "19 Rajab 1448 AH" in c.text("subline"), c.text("subline")
    c.tick(60)
    c.wait("next", "Asr in 40m")
    c.tick(5 * 3600)
    c.wait("next", "Fajr tomorrow 06:02")
    c.close()


@test
def prayer_works_offline_across_new_year(new):
    c = new(saved=settings(prayer=True, weather=False), now=dt.datetime(2026, 12, 31, 20, 0, tzinfo=UTC))
    c.answers = {"/calendar/2026/12": month(2026, 12), "/calendar/2027/1": month(2027, 1, "06:05")}
    c.open()
    c.wait("next", "Fajr tomorrow 06:05")
    c.answers = {}
    c.tick(5 * 3600)
    c.wait("next", "Next: Fajr in 5h")
    c.close()


@test
def prayer_uses_place_time_and_adjustments(new):
    c = new(saved=settings(prayer=True, weather=False, tune=[0, 0, 5, 0, -3], method=11, school=1), zone="Asia/Singapore")
    c.answers = {"aladhan": lambda u: month(2026, 12) if "2026/12" in u else month(2027, 1)}
    c.open()
    c.wait("next", "Next: Asr in 46m")
    assert "13:46" in c.text("prayers") and "17:53" in c.text("prayers")
    assert "where it is 13:00" in c.text("prayerNote") and "your adjustments" in c.text("prayerNote")
    assert "method=11" in c.asked[0] and "school=1" in c.asked[0]
    c.close()


@test
def bad_prayer_data_is_refused(new):
    c = new(saved=settings(prayer=True, weather=False))
    broken = month(2026, 12)
    broken["data"][3]["timings"]["Asr"] = BAD
    c.answers = {"aladhan": broken}
    c.open()
    c.wait("prayerNote", "could not read")
    assert c.text("prayers").strip() == ""
    c.close()


@test
def damaged_settings_never_break_the_page(new):
    for raw in ("null", "5", "[]", "{", '"x"', json.dumps({"place": 5, "lat": "a", "colours": None, "tune": 3}),
                json.dumps(settings(note=BAD, place=BAD, countName=BAD, countDate="2026-12-30", colours={"bg": "red;}"}, textSize=9999, stopId="../x", method=99))):
        c = new(storage={"oldAndroidDisplayConfig": raw})
        c.open()
        assert c.page.is_visible("#setup") or c.page.is_visible("#main"), raw
        if BAD in raw or "note" in raw:
            assert c.text("noteCard") == BAD and BAD + " in 2 days" == c.text("count")
        c.close()


@test
def old_singapore_key_is_removed(new):
    c = new(saved=settings(ltaKey="secret-key", secondOffset=8, secondCity="Singapore"))
    c.open()
    assert "secret-key" not in c.page.evaluate("JSON.stringify(localStorage)")
    assert "Singapore 21:00" in c.text("subline"), c.text("subline")
    c.close()


@test
def second_city_follows_daylight_saving(new):
    for when, want in ((dt.datetime(2026, 12, 28, 13, 0, tzinfo=UTC), "New York 08:00"), (dt.datetime(2026, 7, 1, 13, 0, tzinfo=UTC), "New York 09:00")):
        c = new(saved=settings(weather=False, secondCity="New York", secondZone="America/New_York"), now=when)
        c.open()
        assert want in c.text("subline"), c.text("subline")
        c.close()


@test
def london_stop_search_and_arrivals(new):
    c = new(saved=settings(weather=False, transport=True))
    c.answers = {
        "StopPoint/Search/Barbican": {"matches": [{"id": "940GZZLUBBN", "name": "Barbican Underground Station", "modes": ["tube"]}, {"id": "490000014A", "name": "Barbican Station", "modes": ["bus"], "towards": "Angel " + BAD}, {"id": "../bad", "name": "Bad"}]},
        "940GZZLUBBN/Arrivals": [{"lineName": "Circle", "destinationName": "Hammersmith Underground Station", "platformName": "Westbound - Platform 1", "timeToStation": 330}, None, {"lineName": "Metropolitan", "destinationName": "Aldgate Underground Station", "timeToStation": 20}],
    }
    page = c.open()
    page.fill("#stopSearch", "Barbican")
    page.click("#stopBtn")
    page.wait_for_selector("#stopChoices button")
    assert page.locator("#stopChoices button").count() == 2 and "includeHubs=false" in c.asked[0]
    page.locator("#stopChoices button").first.click()
    c.wait("arrivals", "Circle to Hammersmith")
    rows = page.locator("#arrivals li").all_inner_texts()
    assert "Metropolitan" in rows[0] and "due" in rows[0] and "5 min" in rows[1], rows
    assert c.saved()["stopId"] == "940GZZLUBBN"
    c.answers = {}
    c.tick(120)
    assert "3 min" in c.text("arrivals") or "2 min" in c.text("arrivals"), c.text("arrivals")
    assert "No connection to TfL" in c.text("transportStatus")
    c.tick(400)
    assert c.text("arrivals").strip() == "", "old arrivals still shown"
    c.close()


@test
def singapore_buses_need_no_key(new):
    c = new(saved=settings(place="Singapore", lat=1.35, lon=103.82, zone="Asia/Singapore", weather=False, transport=True, sgBusStopCode="83139", sgServiceNo="15, 31"), zone="Asia/Singapore")
    bus = lambda no, minute, load: {"no": no, "next": {"time": f"2026-12-28T21:{minute:02d}:30+08:00", "load": load}, "next2": None}
    c.answers = {"arrivelah2.busrouter.sg/?id=83139": {"services": [bus("15", 4, "SEA"), bus("31", 1, "LSD"), bus("99", 2, "SDA")]}}
    c.open()
    c.wait("arrivals", "Bus 15")
    rows = c.page.locator("#arrivals li").all_inner_texts()
    assert len(rows) == 2 and "Bus 31" in rows[0] and "nearly full" in rows[0] and "4 min" in rows[1], rows
    c.close()


@test
def santander_off_removes_panel_and_never_fetches(new):
    c = new(saved=settings(weather=False, santander=False))
    page = c.open()
    assert not page.is_visible("#santander")
    assert not any("BikePoint" in url for url in c.asked), c.asked
    page.click("#settingsBtn")
    page.check("#optSantander")
    assert page.is_visible("#santanderSetup")
    c.answers = {"api.tfl.gov.uk/BikePoint": [bike("BikePoints_1", "Near Dock", 51.511, -0.131, 4, 3, 1, 6)]}
    page.click("#saveBtn")
    c.wait("bikes", "Near Dock")
    assert page.is_visible("#santander") and c.saved()["santander"] is True
    page.click("#settingsBtn")
    page.uncheck("#optSantander")
    page.click("#saveBtn")
    assert not page.is_visible("#santander") and c.saved()["santander"] is False
    asked = len(c.asked)
    c.tick(600)
    assert len(c.asked) == asked, "fetched Santander while removed"
    c.close()


@test
def santander_nearest_three_sorted_with_counts(new):
    c = new(saved=settings(weather=False, santander=True))
    c.answers = {"api.tfl.gov.uk/BikePoint": [
        bike("BikePoints_3", "Far Dock", 51.53, -0.15, 9, 9, 0, 2),
        bike("BikePoints_1", "Near " + BAD, 51.511, -0.131, 4, 3, 1, 6),
        bike("BikePoints_2", "Middle Dock", 51.515, -0.135, 1, 0, 1, 1),
        bike("BikePoints_4", "Fourth Dock", 51.54, -0.16, 7, 7, 0, 7),
        {"id": "../bad", "commonName": "Bad", "lat": 51.51, "lon": -0.13, "additionalProperties": []},
    ]}
    page = c.open()
    c.wait("bikes", "Middle Dock")
    rows = page.locator("#bikes .bike").all_inner_texts()
    assert len(rows) == 3 and "Near" in rows[0] and "Middle Dock" in rows[1] and "Far Dock" in rows[2], rows
    assert "4 bikes" in rows[0] and "6 spaces" in rows[0] and "3 standard" in rows[0] and "1 e-bike" in rows[0], rows
    assert "1 bike" in rows[1] and "1 space" in rows[1] and "min walk" in rows[0], rows
    assert "TfL Open Data" in c.text("santanderStatus")
    c.close()


@test
def santander_station_ids_refresh_and_offline_cache(new):
    c = new(saved=settings(weather=False, santander=True, santanderIds=["BikePoints_9", "BikePoints_8"]))
    c.answers = {
        "BikePoint/BikePoints_9": bike("BikePoints_9", "Chosen Far", 51.52, -0.14, 2, 2, 0, 5),
        "BikePoint/BikePoints_8": bike("BikePoints_8", "Chosen Near", 51.511, -0.131, 8, 5, 3, 4),
    }
    page = c.open()
    c.wait("bikes", "Chosen Near")
    assert not any(url.endswith("/BikePoint") for url in c.asked), c.asked
    c.answers = {}
    page.reload()
    c.wait("bikes", "Chosen Near")
    assert "8 bikes" in c.text("bikes")
    c.close()


@test
def santander_coordinates_are_rounded_and_validated(new):
    c = new(saved=settings(weather=False, santander=True, santanderLat=51.520841, santanderLon=-0.09734,
                           santanderIds=["BikePoints_95", "../bad", "x" * 60]))
    c.answers = {"BikePoint/BikePoints_95": bike("BikePoints_95", "Example Dock", 51.520841, -0.09734, 7, 3, 4, 6)}
    page = c.open()
    c.wait("bikes", "Example Dock")
    page.click("#settingsBtn")
    assert page.input_value("#santanderLat") == "51.52" and page.input_value("#santanderLon") == "-0.1"
    assert page.input_value("#santanderIds") == "BikePoints_95"
    c.close()


@test
def colours_preview_but_cancel_puts_them_back(new):
    c = new(saved=settings())
    page = c.open()
    page.click("#settingsBtn")
    page.select_option("#colourPreset", "light")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(247, 243, 232)"
    page.evaluate("var e=document.getElementById('colourText');e.value='#f0f0f0';e.onchange()")
    assert "Strong warning" in c.text("contrastStatus")
    page.click("#cancelBtn")
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(16, 24, 32)"
    page.reload()
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(16, 24, 32)"
    c.close()


@test
def night_dimming_and_hidden_buttons(new):
    c = new(saved=settings(night=True, nightFrom="13:01", nightTo="07:00", nightLevel=65, kiosk=True))
    page = c.open()
    assert not page.is_visible("#dim") and not page.is_visible("#settingsBtn")
    c.tick(61)
    assert page.is_visible("#dim") and page.evaluate("document.getElementById('dim').style.opacity") == "0.65"
    page.mouse.click(300, 60)
    assert page.is_visible("#settingsBtn")
    c.tick(16)
    assert not page.is_visible("#settingsBtn")
    c.close()


@test
def photos_are_kept_and_can_be_removed(new):
    c = new(saved=settings(photos=True), clock=False)
    page = c.open()
    c.wait("caption", "No photos yet", loops=300)
    page.click("#settingsBtn")
    page.set_input_files("#photoPicker", [{"name": f"{i}.png", "mimeType": "image/png", "buffer": PNG} for i in range(2)] + [{"name": "bad.png", "mimeType": "image/png", "buffer": b"no"}])
    c.wait("photoStatus", "2 photos added. 1 could not")
    page.click("#cancelBtn")
    c.wait("caption", "Photo 1 of 2")
    page.reload()
    c.wait("caption", "Photo 1 of 2")
    page.click("#nextBtn")
    c.wait("caption", "Photo 2 of 2")
    page.click("#toggleBtn")
    c.wait("caption", "paused")
    page.click("#settingsBtn")
    page.click("#clearPhotosBtn")
    c.wait("photoStatus", "removed")
    page.click("#cancelBtn")
    c.wait("caption", "No photos yet", loops=300)
    c.close()


@test
def settings_copy_load_and_delete(new):
    c = new(saved=settings(note="Bins", prayer=True))
    page = c.open()
    page.click("#settingsBtn")
    page.click("#exportBtn")
    text = page.input_value("#settingsText")
    assert json.loads(text)["note"] == "Bins"
    page.fill("#settingsText", "hello")
    page.click("#importBtn")
    assert "Nothing was changed" in c.text("dataStatus")
    page.fill("#settingsText", text.replace("Bins", "Milk"))
    page.click("#importBtn")
    page.click("#saveBtn")
    assert c.text("noteCard") == "Milk"
    page.click("#settingsBtn")
    page.click("#wipeBtn")
    assert c.saved() is not None, "deleted on the first tap"
    page.click("#wipeBtn")
    c.wait("dataStatus", "Deleted")
    assert page.evaluate("Object.keys(localStorage).length") == 0
    c.close()


@test
def opens_without_internet_after_one_visit(new):
    c = new(saved=settings(weather=False), clock=False, block_sw=False)
    page = c.open()
    page.evaluate("caches.open('someone-elses-cache')")
    page.evaluate("navigator.serviceWorker.ready.then(()=>1)")
    c.until("!!navigator.serviceWorker.controller")
    c.context.set_offline(True)
    page.reload()
    assert re.match(r"\d\d:\d\d", c.text("clock"))
    assert "someone-elses-cache" in page.evaluate("caches.keys()")
    c.close()


@test
def every_screen_size_fits(new):
    everything = dict(prayer=True, dua=True, transport=True, santander=True, note="Bins out on Tuesday", countName="Flight home", countDate="2027-01-04", secondCity="Singapore", secondZone="Asia/Singapore", stopId="940GZZLUBBN", stopName="Barbican Underground Station · tube", photos=True)
    presets = {"dark": {}, "light": {"preset": "light", "bg": "#f7f3e8", "card": "#ffffff", "text": "#17202a", "muted": "#46525c", "accent": "#8a5a00", "panel2": "#e7dfcf"}}
    for name, size in {"tablet": (1024, 600), "portrait": (600, 1024), "phone": (320, 533)}.items():
        for colour, values in presets.items():
            for hour12, scale in (("24", 100), ("12", 150)):
                c = new(saved=settings(colours=values, hour12=hour12, textSize=scale, **everything), size=size)
                c.answers = {"api.open-meteo.com": forecast(), "aladhan": lambda u: month(2026, 12) if "2026/12" in u else month(2027, 1),
                             "940GZZLUBBN/Arrivals": [{"lineName": "Hammersmith & City", "destinationName": "Hammersmith Underground Station", "platformName": "Westbound - Platform 1", "timeToStation": 330}],
                             "api.tfl.gov.uk/BikePoint": [bike("BikePoints_1", "A very long docking station name near the station", 51.511, -0.131, 4, 3, 1, 6), bike("BikePoints_2", "Middle Dock", 51.515, -0.135, 1, 0, 1, 1), bike("BikePoints_3", "Far Dock", 51.53, -0.15, 9, 9, 0, 2)]}
                page = c.open()
                c.wait("arrivals", "Hammersmith")
                c.wait("weather", "7°C")
                c.wait("bikes", "Middle Dock")
                label = f"{name}-{colour}-{hour12}-{scale}"
                wide = page.evaluate("document.documentElement.scrollWidth-window.innerWidth")
                assert wide <= 0, (label, wide, page.evaluate("[].filter.call(document.querySelectorAll('.wrap *'),e=>e.getBoundingClientRect().right>innerWidth||e.scrollWidth>e.clientWidth+1).map(e=>e.tagName+e.id+'.'+e.className+' '+e.getBoundingClientRect().right+' '+e.scrollWidth+'/'+e.clientWidth)"))
                clipped = page.evaluate("[].filter.call(document.querySelectorAll('.time,.clock,.day b'),e=>e.scrollWidth>e.clientWidth+1).map(e=>e.className+e.textContent)")
                assert not clipped, (label, clipped)
                if SHOTS:
                    page.screenshot(path=str(SHOTS / f"{label}.png"), full_page=True)
                    if scale == 100:
                        page.click("#settingsBtn")
                        page.screenshot(path=str(SHOTS / f"{label}-settings.png"), full_page=True)
                c.close()


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
    failed = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for fn in TESTS:
            name = fn.__name__.replace("_", " ")
            try:
                fn(functools.partial(Case, browser, server.server_port))
                print("ok   ", name)
            except Exception:
                failed += 1
                print("FAIL ", name)
                traceback.print_exc()
        browser.close()
    print(f"{len(TESTS) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
