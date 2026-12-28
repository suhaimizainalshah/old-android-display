# Old Android Display

Turn a spare Android phone or tablet into a calm home display.

No account. No tracking. Settings stay on the device.

## What it shows

- Clock and date
- Weather with umbrella advice, cached for offline use
- Photo slideshow from local files
- Optional prayer times and Hijri date
- Optional daily dua / supplication
- Optional second-city clock
- Optional transport arrivals: London TfL or Singapore LTA buses, auto-detected from location with manual override

PDF reader is deliberately not included. This is a display, not a document app.

## Quick start

Open `index.html` in the device browser. On first run, setup asks for:

1. Place name or postcode, or device location
2. Weather on/off
3. Photos on/off
4. Prayer times on/off
5. Dua on/off
6. Transport on/off
7. Optional second city clock

Settings are saved in browser local storage on that device.

## Photos

For a local folder install, add images like:

```text
photos/photo1.jpg
photos/photo2.jpg
photos/photo3.jpg
```

The dashboard checks `photo1.jpg` to `photo20.jpg`. You can also pick photos for the current session from the photo panel.

## Weather

Weather uses Open-Meteo. No API key is required. The last forecast is cached and labelled offline when the device has no internet.

Rain advice:

- Take umbrella: 70%+ rain chance or 1mm+ expected in the next 3 hours
- Standby umbrella: 40%+ or 0.2mm+
- Light jacket is enough: 20%+
- No umbrella needed: below that

## Prayer times

Prayer times are optional. When enabled, the dashboard requests calculated times for the chosen location from Aladhan and caches the last result. Hijri date is shown only when prayer is enabled.

Check your preferred calculation method and local mosque timetable before relying on it for congregation times. This template shows calculated begins times, not mosque jama'ah times.

## Transport

Transport is optional. Provider depends on the display location, with manual override in Settings:

- **London:** TfL StopPoint search and arrivals. Search a stop or station, choose it, then load live arrivals.
- **Singapore:** LTA DataMall bus arrivals. Enter a five-digit bus stop code, optional service number, and your own LTA DataMall AccountKey. The key is stored only in browser local storage on that device and is never included in this repo.

Singapore note: LTA requires an AccountKey header. Some browsers may block direct calls through CORS; if that happens, use a small personal proxy rather than embedding a shared key in public code.

Other cities need their own open transport API. The module is intentionally honest about that rather than pretending global coverage.

## Old-device notes

Built with plain HTML, CSS and older-style JavaScript for weak browsers such as Amazon Silk on old Fire tablets.

Tips:

- Keep the device plugged in.
- Set screen timeout to never while charging if available.
- Use landscape for tablets, portrait or landscape for phones.
- Resize photos to about 1600px wide.
- Do not use an old unsupported device for banking, email or passwords.

## Privacy

- No analytics by default.
- No account.
- No personal template data.
- Location and settings stay in local storage.
- Weather, prayer and transport requests go directly from the device to public APIs.

## Licence

MIT. See `LICENSE`.
## Colours

Settings include colour presets and custom background, card, text and accent colours. The default dark colours are unchanged unless you choose otherwise. A contrast reminder checks text/background pairs: aim for at least 4.5:1 for normal text so the display stays readable across a room and in bright light. Warnings appear below 4.5:1, with a stronger warning below 3:1.
