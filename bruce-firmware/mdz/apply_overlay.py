#!/usr/bin/env python3
"""Apply the MDZ Pocket overlay to the pinned Bruce ST7735 source checkout."""

from pathlib import Path
import argparse


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    if old not in text:
        raise SystemExit(f"Expected Bruce source marker missing: {path}: {old[:60]!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--overlay", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve()
    overlay = args.overlay.resolve()

    required = [
        source / "LICENSE",
        source / "platformio.ini",
        source / "src/main.cpp",
        source / "src/core/main_menu.h",
        source / "src/core/main_menu.cpp",
        source / "boards/esp32-s3-st7735/interface.cpp",
        source / "boards/esp32-s3-st7735/esp32-s3-st7735.ini",
    ]
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise SystemExit("Upstream Bruce source is incomplete: " + ", ".join(missing))

    # N8 flash is 8 MB. Keep the original 16 MB build table out of this target.
    board_ini = source / "boards/esp32-s3-st7735/esp32-s3-st7735.ini"
    replace_once(board_ini, "board_build.partitions = custom_16Mb.csv",
                 "board_build.partitions = custom_8Mb.csv")
    replace_once(board_ini, "-DSPI_SS_PIN=11 ; Just so it's not empty.",
                 "-DSPI_SS_PIN=47 ; Keep the generic SPI SS off the navigation button.")
    # Physical display passed the standalone ST7735 Black Tab full-screen test.
    replace_once(board_ini, "-DST7735_GREENTAB3", "-DST7735_BLACKTAB")
    # Use a conservative SPI clock for the long prototype jumper wires.
    replace_once(board_ini, "-DSPI_FREQUENCY=27000000 ; Original",
                 "-DSPI_FREQUENCY=1000000 ; MDZ prototype display wiring")
    replace_once(board_ini, "-DSPI_READ_FREQUENCY=16000000",
                 "-DSPI_READ_FREQUENCY=1000000")
    # FP is a Bruce font-size macro, but defining it on the compiler command
    # line leaks it into every dependency and breaks FastLED's fixed-point FP type.
    replace_once(board_ini, "-DFP=1 ; Text size",
                 "; FP is defined by Bruce after dependency headers are parsed.")

    # Match the proven Black Tab diagnostic's complete address setup.
    replace_once(board_ini, "-DTFT_RGB_ORDER=TFT_BGR", "-DTFT_RGB_ORDER=TFT_RGB")
    replace_once(board_ini, "-DSPI_FREQUENCY=1000000 ; MDZ prototype display wiring",
                 "-DSPI_FREQUENCY=500000 ; MDZ prototype display wiring")
    init = source / "lib/TFT_eSPI/TFT_Drivers/ST7735_Init.h"
    replace_once(init, "120,            //     500 ms delay",
                 "255,            //     500 ms delay")
    replace_once(init, """} else if (tabcolor == INITR_BLACKTAB) {
            writecommand(ST7735_MADCTL);""",
                 """} else if (tabcolor == INITR_BLACKTAB) {
            commandList(Rcmd2red);
            colstart = 0;
            rowstart = 0;
            writecommand(ST7735_MADCTL);""")
    # No radio module or SD card is installed on this prototype. Avoid probing
    # the display's shared SPI bus during startup, before it is fully initialized.
    startup = source / "src/main.cpp"
    replace_once(startup, "bool checkFS = setupSdCard();",
                 "bool checkFS = false; // MDZ prototype: no SD card at boot")
    replace_once(startup, """#if TFT_MOSI > 0
    if (bruceConfigPins.CC1101_bus.mosi""",
                 """#if 0 // MDZ prototype: no CC1101 at boot
#if TFT_MOSI > 0
    if (bruceConfigPins.CC1101_bus.mosi""")
    replace_once(startup, "else initCC1101once(NULL);",
                 "else initCC1101once(NULL);\n#endif // MDZ prototype")
    replace_once(startup, "    tft.init();\n    tft.setRotation(bruceConfigPins.rotation);",
                 "    delay(300);\n    tft.init(INITR_BLACKTAB);\n    tft.setRotation(1);")
    replace_once(startup, """    tft.setRotation(bruceConfigPins.rotation); // sometimes it misses the first command
    tft.invertDisplay(bruceConfig.colorInverted);
    tft.setRotation(bruceConfigPins.rotation);""",
                 """    bruceConfigPins.rotation = 1;
    bruceConfig.colorInverted = 0;
    tft.setRotation(1);
    delay(20);
    tft.invertDisplay(false);
    tft.fillScreen(TFT_BLACK);""")

    # GPIO 9/11/12/13/14 are the documented five-button layout.
    (source / "boards/esp32-s3-st7735/interface.cpp").write_text(
        (overlay / "esp32-s3-st7735-interface.cpp").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    pins = source / "boards/esp32-s3-st7735/pins_arduino.h"
    replace_once(pins, "#define SPI_SS_PIN 11", "#define SPI_SS_PIN 47")

    # Add native C++ menu support. This does not rely on Bruce's JS interpreter.
    skyscan_dir = source / "src/modules/mdz"
    skyscan_dir.mkdir(parents=True, exist_ok=True)
    for name in ("mdz_skyscan.h", "mdz_skyscan.cpp", "mdz_ble.h", "mdz_ble.cpp"):
        (skyscan_dir / name).write_text((overlay / name).read_text(encoding="utf-8"),
                                        encoding="utf-8")

    menu_header = source / "src/core/main_menu.h"
    replace_once(menu_header, '#include "menu_items/AppsMenu.h"',
                 '#include "menu_items/AppsMenu.h"\n#include "../modules/mdz/mdz_skyscan.h"\n#include "../modules/mdz/mdz_ble.h"')
    replace_once(menu_header, "    AppsMenu appsMenu;", "    AppsMenu appsMenu;\n    MdzSkyScanMenu mdzSkyScanMenu;\n    MdzBleMenu mdzBleMenu;")

    menu_source = source / "src/core/main_menu.cpp"
    replace_once(menu_source, "        &gpsMenu,", "        &gpsMenu,\n        &mdzSkyScanMenu,\n        &mdzBleMenu,")

    # Keep Bruce's boot sequence, replacing its generic title with a short radar sweep.
    main_cpp = source / "src/main.cpp"
    old_splash = '''void boot_screen() {
    tft.setTextColor(bruceConfig.priColor, bruceConfig.bgColor);
    tft.setTextSize(FM);
    tft.drawPixel(0, 0, bruceConfig.bgColor);
    tft.drawCentreString("Bruce", tftWidth / 2, 10, 1);
    tft.setTextSize(FP);
    tft.drawCentreString(BRUCE_VERSION, tftWidth / 2, 25, 1);
    tft.setTextSize(FM);
    tft.drawCentreString(
        "PREDATORY FIRMWARE", tftWidth / 2, tftHeight + 2, 1
    ); // will draw outside the screen on non touch devices
}'''
    new_splash = '''void boot_screen() {
    // MDZ passive buzzer diagnostic: bounded software square wave, no LEDC resource conflicts.
    constexpr uint8_t buzzerPin = 2;
    pinMode(buzzerPin, OUTPUT);
    digitalWrite(buzzerPin, LOW);
    for (int beep = 0; beep < 3; ++beep) {
        for (int cycle = 0; cycle < 180; ++cycle) {
            digitalWrite(buzzerPin, HIGH);
            delayMicroseconds(250);
            digitalWrite(buzzerPin, LOW);
            delayMicroseconds(250);
        }
        delay(70);
    }
    digitalWrite(buzzerPin, LOW);
    const int cx = tftWidth / 2;
    const int cy = tftHeight * 2 / 3;
    const int radius = min(tftWidth, tftHeight) / 4;
    tft.setTextColor(bruceConfig.priColor, bruceConfig.bgColor);
    tft.fillScreen(bruceConfig.bgColor);
    tft.setTextSize(FM);
    tft.drawCentreString("MDZ POCKET", cx, 10, 1);
    tft.setTextSize(FP);
    tft.drawCentreString("BRUCE FIRMWARE", cx, 25, 1);
    for (int sweep = 0; sweep < 12; ++sweep) {
        tft.fillRect(0, 42, tftWidth, tftHeight - 42, bruceConfig.bgColor);
        tft.drawCircle(cx, cy, radius, bruceConfig.secColor);
        tft.drawCircle(cx, cy, radius * 2 / 3, bruceConfig.secColor);
        tft.drawCircle(cx, cy, radius / 3, bruceConfig.secColor);
        const float angle = (sweep * 30 - 90) * 0.0174532925f;
        const int x = cx + cosf(angle) * radius;
        const int y = cy + sinf(angle) * radius;
        tft.drawLine(cx, cy, x, y, bruceConfig.priColor);
        tft.fillCircle(cx, cy, 2, bruceConfig.priColor);
        delay(35);
    }
}'''
    replace_once(main_cpp, old_splash, new_splash)

    print("MDZ overlay applied: 8 MB layout, five buttons, MDZ splash and native SkyScan.")


if __name__ == "__main__":
    main()
