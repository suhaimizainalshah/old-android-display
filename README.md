# Old Android Display

Turn a spare Android phone or tablet into a calm home display.

No account. No tracking. Settings stay on the device.

## What it shows

- Clock and date
- Weather with umbrella advice, sunrise and sunset, and a five-day forecast, cached for offline use
- Photo slideshow, with photos kept on the device
- Optional prayer times with a countdown, and Hijri date
- Optional daily dua / supplication
- Optional second-city clock that follows daylight saving
- Optional household note and countdown to an event
- Optional transport arrivals: London TfL or Singapore buses, auto-detected from location with manual override
- Optional Santander Cycles docking stations in London, nearest three with bikes and spaces. Off by default, and turning it off removes the panel completely
- Optional night darkening, larger text, hidden buttons and keep-awake

PDF reader is deliberately not included. This is a display, not a document app.

## Quick start

Open `index.html` in the device browser. On first run, setup asks for:

1. Place name or postcode, or device location
2. Weather on/off
3. Photos on/off
4. Prayer times on/off
5. Dua on/off
6. Transport and Santander Cycles on/off
7. Optional second city clock

Nothing is sent to any outside service until you press **Save** or search for a place. Later changes also apply only when you press **Save**.

Settings are saved in browser local storage on that device. To set up a second device, use **Show my settings** on the first and **Load this text** on the second.

After one visit over https, the page opens without internet. Browsers that support it can also add it to the home screen as an app.

## Photos

For a local folder install, add images like:

```text
photos/photo1.jpg
photos/photo2.jpg
photos/photo3.jpg
```

The dashboard checks `photo1.jpg` to `photo20.jpg` and skips any that are missing. You can also pick photos in Settings. Picked photos are made smaller and kept in that browser until you remove them. They are used instead of the folder.

Photos in a public repo or on a public website can be seen by anyone. Use the picker for family photos.

## Weather

Weather uses [Open-Meteo](https://open-meteo.com/). No API (application programming interface) key is required. Its free service is for non-commercial use only. The last forecast is cached and labelled offline when the device has no internet.

Rain advice:

- Take umbrella: 70%+ rain chance or 1mm+ expected in the next 3 hours
- Standby umbrella: 40%+ or 0.2mm+
- Light jacket is enough: 20%+
- No umbrella needed: below that

## Prayer times

Prayer times are optional. When enabled, the dashboard requests calculated times for the chosen location from Aladhan and keeps the month for offline use. Hijri date uses the Umm al-Qura calendar and is shown only when prayer is enabled. Local sightings may differ, so you can move it by a day or two.

The default method is Muslim World League. Settings has other methods, both Asr options and a minute adjustment for each prayer.

Check your preferred calculation method and local mosque timetable before relying on it for congregation times. This template shows calculated begins times, not mosque jama'ah times.

## Transport

Transport is optional. Provider depends on the display location, with manual override in Settings:

- **London:** TfL StopPoint search and arrivals. Search a stop or station, choose it, then load live arrivals.
- **Singapore:** Enter a five-digit bus stop code and optional service numbers. No key is needed. Times come from [ArriveLah](https://github.com/cheeaun/arrivelah), an independent service that passes on Land Transport Authority (LTA) data. If it stops, Singapore buses stop too.

Singapore note: LTA's own service refuses requests made from a web page, so the earlier version that asked for an LTA AccountKey could not work. This version does not ask for a key and removes any key saved before.

Other cities need their own open transport API. The module is intentionally honest about that rather than pretending global coverage.

## Santander Cycles

Santander Cycles is optional and off by default. Turn it on in Settings to show the nearest three London docking stations, with bikes, standard and e-bike split where TfL provides it, empty spaces, distance and walking estimate. Turn it off in Settings and the panel is removed from the dashboard layout, its space is reclaimed, and TfL is not contacted for cycle hire.

By default it uses the display place, rounded to about 1 km. Settings can instead hold separate rounded coordinates, or up to five docking station IDs such as `BikePoints_95` if you already know your docks. Do not enter an exact home address. The public template contains no personal location.

TfL has no nearest-dock filter, so the first load asks for the full BikePoint list once, works out the nearest three, then refreshes only those three every five minutes. Last known counts are cached and labelled when offline. No API key is needed.

## Old-device notes

Built with plain HTML, CSS and older-style JavaScript for weak browsers such as Amazon Silk on old Fire tablets.

Tips:

- Keep the device plugged in.
- Set screen timeout to never while charging if available.
- Use landscape for tablets, portrait or landscape for phones.
- Resize photos to about 1600px wide.
- Do not use an old unsupported device for banking, email or passwords.

## Privacy

- No analytics.
- No account.
- No personal template data.
- Location is rounded to about 1 km. Only the first half of a UK postcode is saved.
- Location, settings and picked photos stay in the browser.
- Weather, prayer, transport and Santander Cycles requests go directly from the device to those services. They can see the device's internet address and the rounded location or stop.
- A security policy in the page lets it contact only the services listed in Settings.
- Browser storage is shared by every page on the same web address. If you host this next to other pages, those pages could read it.
- **Delete everything on this device** removes settings, saved data and photos.

## Changing the code

Everything is in `index.html`. The security policy holds a fingerprint of the script, so the page will not run after an edit until you update it:

```text
python3 tests/csp_hash.py --write
```

Then run the browser tests. They answer every outside service themselves, so they need no internet:

```text
pip install playwright
playwright install chromium
python3 tests/test_display.py
```

## Colours

Settings include colour presets and custom background, card, text and accent colours. The default dark colours are unchanged unless you choose otherwise. A contrast reminder checks text/background pairs: aim for at least 4.5:1 for normal text so the display stays readable across a room and in bright light. Warnings appear below 4.5:1, with a stronger warning below 3:1.

## Licence

MIT. See `LICENSE`.
