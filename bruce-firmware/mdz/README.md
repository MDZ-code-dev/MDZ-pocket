# MDZ Pocket firmware overlay

This folder contains MDZ Pocket additions applied to the pinned Bruce ST7735 source checkout by `apply_overlay.py`.

## Build target

- ESP32-S3 N8R8, 8 MB flash and 8 MB PSRAM
- 1.8-inch ST7735, 128 × 160
- Five active-low navigation buttons: UP GPIO 9, SELECT GPIO 11, LEFT GPIO 12, RIGHT GPIO 13, DOWN GPIO 14
- PN532 support is provided by the Bruce firmware's existing RFID menu and library

The overlay selects the 8 MB partition table and moves the generic SPI SS pin to GPIO 47 so it does not share the SELECT button. CC1101 and IR code remain available in Bruce for later modules.

## MDZ SkyScan

SkyScan is a native C++ Bruce menu item and does not use the JavaScript interpreter. It queries the public Airplanes.live v2 point endpoint over Wi-Fi and shows up to five nearby ADS-B/MLAT reports. The default search center is Gatineau, Québec, at 45.4765, -75.7013, with a 40 nautical-mile radius. Change `MDZ_SKYSCAN_LAT`, `MDZ_SKYSCAN_LON`, or `MDZ_SKYSCAN_RADIUS_NM` in `mdz_skyscan.cpp` to customize the search area.

The service is read-only and requires Wi-Fi. Data availability depends on volunteer receiver coverage; no aircraft in the result does not necessarily mean no aircraft are nearby.

## Startup and source

The overlay replaces the generic Bruce title with an MDZ Pocket title and a short radar sweep, while retaining Bruce's remaining boot sequence.

The `upstream` submodule points to `viniciushnf/ESP32-S3-Bruce-ST7735-1.8` commit `2df4564f5493a553b62975e047d3fa3f6bef5106`. Keep its `LICENSE` and copyright notices intact. Bruce source remains under the upstream AGPL-3.0 license; this adaptation does not relicense it.

GitHub Actions builds a single merged flash image and publishes it as a workflow artifact. The checked-in `Bruce-esp32-s3-st7735.bin` is retained as the known-working backup and is not replaced by CI.
