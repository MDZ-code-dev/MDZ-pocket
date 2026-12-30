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
                 "-DSPI_FREQUENCY=4000000 ; MDZ prototype display wiring")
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
    for name in ("mdz_skyscan.h", "mdz_skyscan.cpp"):
        (skyscan_dir / name).write_text((overlay / name).read_text(encoding="utf-8"),
                                        encoding="utf-8")

    menu_header = source / "src/core/main_menu.h"
    replace_once(menu_header, '#include "menu_items/AppsMenu.h"',
                 '#include "menu_items/AppsMenu.h"\n#include "../modules/mdz/mdz_skyscan.h"')
    replace_once(menu_header, "    AppsMenu appsMenu;", "    AppsMenu appsMenu;\n    MdzSkyScanMenu mdzSkyScanMenu;")

    menu_source = source / "src/core/main_menu.cpp"
    replace_once(menu_source, "        &gpsMenu,", "        &gpsMenu,\n        &mdzSkyScanMenu,")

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
    tft.fillScreen(bruceConfig.bgColor);
    tft.setTextColor(bruceConfig.priColor, bruceConfig.bgColor);
    tft.setTextSize(FM);
    tft.drawCentreString("MDZ POCKET", tftWidth / 2, 8, 1);
    tft.setTextSize(FP);
    tft.drawCentreString("F/A-18 HORNET", tftWidth / 2, 25, 1);
}

static void mdzJetFrame(int x, int y, int scale) {
    // Original 33 x 29 pixel-art F/A-18 silhouette. Render runs, no framebuffer.
    static const char pixels[29][34] = {
        "................m................",
        "................m................",
        "...............mmm...............",
        "...............mmm...............",
        "...............mcm...............",
        "..............mmcmm..............",
        "..............mcccm..............",
        "..............mcccm..............",
        "..............mcccm..............",
        ".............mmcccmm.............",
        "............mmmcccmmm............",
        "...........sbmmcccmmbs...........",
        "..........sbbmmmcmmmbbs..........",
        ".........ssbbmmmmmmmbbss.........",
        "........ssmbbmmmmmmmbbmss........",
        "......sssmmmmmmmmmmmmmmmsss......",
        ".....sssmmmmbmmmmmmmbmmmmsss.....",
        "....sssmmmmbbmmmmmmmbbmmmmsss....",
        "...sssmmmmmbbmmmmmmmbbmmmmmsss...",
        "..sssmmmmsmbbmmmmmmmbbmsmmmmsss..",
        "..ssmms...bbbmmmmmmmbbm..ssmmss..",
        "..ss.....sbbbmmmmmmmbbbs.....ss..",
        "........ssbbbmmmmmmmbbbss........",
        ".......sssbbmmmmmmmmmbbsss.......",
        ".......sssbbmmmmmmmmmbssss.......",
        ".......ssssbbbbmmmbbbmssss.......",
        ".......ss..mbbb...bbbm..ss.......",
        "............bbb...bbb............",
        "................................."
    };
    for (int row = 0; row < 29; ++row) {
        int col = 0;
        while (col < 33) {
            const char shade = pixels[row][col];
            int end = col + 1;
            while (end < 33 && pixels[row][end] == shade) ++end;
            if (shade != '.') {
                const uint16_t color = shade == 'm' ? 0xE75D :
                    shade == 's' ? 0x8C92 : shade == 'c' ? 0x5D3B : 0x39E7;
                const int py = y + row * scale;
                if (py >= 39 && py < tftHeight)
                    tft.fillRect(x + col * scale, py, (end-col)*scale,
                                 min(scale, int(tftHeight) - py), color);
            }
            col = end;
        }
    }
}

static void mdzJetAnimation() {
    const int maxScale = max(1, min(int(tftWidth) / 33, (int(tftHeight) - 42) / 29));
    const int finalY = 39 + (int(tftHeight) - 39 - 29 * maxScale) / 2;
    const int frames = 12;
    for (int frame = 0; frame < frames; ++frame) {
        if (check(AnyKeyPress)) break;
        const int y = finalY + (int(tftHeight) - finalY) * (frames - 1 - frame) / (frames - 1);
        tft.fillRect(0, 39, tftWidth, tftHeight - 39, bruceConfig.bgColor);
        mdzJetFrame((int(tftWidth) - 33 * maxScale) / 2, y, maxScale);
        delay(48);
    }
    // Hold completed illustration briefly; any key skips it.
    for (int i = 0; i < 20 && !check(AnyKeyPress); ++i) delay(25);
    tft.fillScreen(bruceConfig.bgColor);
}'''
    replace_once(main_cpp, old_splash, new_splash)

    # Keep user-supplied boot images, but replace the built-in shark sequence.
    replace_once(main_cpp,
                 "    if (bruceConfig.theme.boot_img) boot_img = 5; // override others",
                 """    if (bruceConfig.theme.boot_img) boot_img = 5; // override others
    if (!boot_img) {
        mdzJetAnimation();
        return;
    }""")
    replace_once(main_cpp, '''#if !defined(LITE_VERSION)
        if (!boot_img && (millis() - i > 2200) && (millis() - i) < 2700)
            tft.drawRect(2 * tftWidth / 3, tftHeight / 2, 2, 2, bruceConfig.priColor);
        if (!boot_img && (millis() - i > 2700) && (millis() - i) < 2900)
            tft.fillRect(0, 45, tftWidth, tftHeight - 45, bruceConfig.bgColor);
        if (!boot_img && (millis() - i > 2900) && (millis() - i) < 3400)
            tft.drawXBitmap(
                2 * tftWidth / 3 - 30,
                5 + tftHeight / 2,
                bruce_small_bits,
                bruce_small_width,
                bruce_small_height,
                bruceConfig.bgColor,
                bruceConfig.priColor
            );
        if (!boot_img && (millis() - i > 3400) && (millis() - i) < 3600) tft.fillScreen(bruceConfig.bgColor);
        if (!boot_img && (millis() - i > 3600))
            tft.drawXBitmap(
                (tftWidth - 238) / 2,
                (tftHeight - 133) / 2,
                bits,
                bits_width,
                bits_height,
                bruceConfig.bgColor,
                bruceConfig.priColor
            );
#endif''',
                 "        // Built-in animation is handled by mdzJetAnimation above.")

    # Apply the Stealth palette after the saved theme is read. This is a
    # runtime default only: do not erase configuration or modify pin settings.
    replace_once(main_cpp,
                 "    bruceConfig.openThemeFile(bruceConfig.themeFS(), bruceConfig.themePath, false);",
                 """    bruceConfig.openThemeFile(bruceConfig.themeFS(), bruceConfig.themePath, false);
    bruceConfig.bgColor = 0x1082;   // dark charcoal
    bruceConfig.priColor = 0xE75D;  // cool silver
    bruceConfig.secColor = 0x8C92;  // muted slate
    bruceConfig.theme.border = true; // retain familiar screen boundaries
    tft.fillScreen(bruceConfig.bgColor);""")

    # Maintain Bruce's menu navigation, icons, and callbacks; only change drawing.
    display = source / "src/core/display.cpp"
    replace_once(display,
                 "        tft.drawRoundRect(0, 0, tftWidth, tftHeight, 5, bruceConfig.priColor); // VHNF-alt",
                 "        tft.drawRoundRect(0, 0, tftWidth, tftHeight, 5, 0x39E7); // MDZ Stealth")
    replace_once(display,
                 "tft.drawLine(0, 20, tftWidth, 20, bruceConfig.priColor);               // VHNF-alt",
                 "tft.drawFastHLine(0, 20, tftWidth, 0x39E7); // MDZ Stealth separator")
    replace_once(display,
                 """    tft.fillRect(1, middle - FP * LH / 2 - 1, tftWidth - 2, FP * LH + 5, bruceConfig.bgColor); // VHNF-alt
    tft.drawCentreString(options[index].label, tftWidth / 2, middle - selectedTextSize * LH / 2, SMOOTH_FONT);
    tft.drawFastHLine(
        tftWidth / 2 - strlen(options[index].label.c_str()) * selectedTextSize * LW / 2,
        middle + selectedTextSize * LH / 2 + 1,
        strlen(options[index].label.c_str()) * selectedTextSize * LW,
        bruceConfig.priColor
    );""",
                 """    const int cardY = middle - FP * LH / 2 - 4;
    const int cardH = FP * LH + 13;
    tft.fillRect(2, cardY, tftWidth - 7, cardH, bruceConfig.bgColor);
    tft.fillRoundRect(6, cardY, tftWidth - 12, cardH, 5, 0x2945);
    tft.drawRoundRect(6, cardY, tftWidth - 12, cardH, 5, 0x6B6D);
    tft.drawFastVLine(9, cardY + 4, cardH - 8, bruceConfig.priColor);
    tft.setTextColor(bruceConfig.priColor, 0x2945);
    tft.drawCentreString(options[index].label, tftWidth / 2, middle - selectedTextSize * LH / 2, SMOOTH_FONT);""")

    # Clear the main menu on each icon update to avoid remnants of the last icon.
    replace_once(menu_source, "                     drawMainBorder(false);",
                 "                     drawMainBorder(true);")
    # Matching cold-silver palette for SkyScan; aircraft data and controls unchanged.
    scan = skyscan_dir / "mdz_skyscan.cpp"
    replace_once(scan,
                 "MDZ_SKY_BG=0x0062, MDZ_SKY_CYAN=0x877F, MDZ_SKY_GRID=0x21C9, MDZ_SKY_GREEN=0xA797, MDZ_SKY_WHITE=0xE79E, MDZ_SKY_PANEL=0x08C4, MDZ_SKY_MUTED=0x8D57, MDZ_SKY_YELLOW=0xFEB1;",
                 "MDZ_SKY_BG=0x1082, MDZ_SKY_CYAN=0xE75D, MDZ_SKY_GRID=0x39E7, MDZ_SKY_GREEN=0xB5D7, MDZ_SKY_WHITE=0xEF7D, MDZ_SKY_PANEL=0x2945, MDZ_SKY_MUTED=0x9CF3, MDZ_SKY_YELLOW=0xFEB1;")

    print("MDZ Stealth overlay applied: original board configuration, silver UI, native SkyScan.")


if __name__ == "__main__":
    main()
