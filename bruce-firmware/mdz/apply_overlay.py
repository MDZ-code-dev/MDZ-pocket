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



def install_mdz_icons(source, menu_source):
    """Compile original 32px MDZ badges into horizontal spans in flash."""
    import re
    from math import hypot
    iface = source / "include/MenuItemInterface.h"
    # Keep upstream positioning, external image themes, captions and arrows.
    replace_once(iface, "void draw(float scale = 1) {",
                 "void draw(float scale = 1, const unsigned char *badge = nullptr) {")
    replace_once(iface, "            drawIcon(scale);", """            if (badge) {
                const int px = iconAreaW >= 64 ? 2 : 1;
                const uint16_t ink[] = {0x2945, 0x632C, 0xA514, 0xE75D, 0xFFFF};
                while (*badge != 255) {
                    tft.fillRect(iconCenterX + (int(badge[0])-16)*px,
                                 iconCenterY + (int(badge[1])-16)*px,
                                 badge[2]*px, px, ink[badge[3]]);
                    badge += 4;
                }
            } else drawIcon(scale);""")
    # Names refer to menu objects, independent of translated labels or hidden items.
    code = menu_source.read_text(encoding="utf-8")
    listing = code.split("_menuItems = {", 1)[1].split("};", 1)[0]
    names = re.findall(r"&(\w+)Menu,", listing)
    arrays = []
    for name in names:
        pixels = {}
        def box(x, y, w, h, c=3):
            for j in range(y, y+h):
                for i in range(x, x+w):
                    pixels[i,j] = c
        def path(*pts, c=3, w=2):
            for (x,y),(u,v) in zip(pts,pts[1:]):
                n = max(abs(u-x), abs(v-y), 1)
                for a in range(n+1):
                    box(round(x+(u-x)*a/n), round(y+(v-y)*a/n), w, w, c)
        def ring(x,y,r,c=3,w=2):
            for i in range(x-r,x+r+1):
                for j in range(y-r,y+r+1):
                    if r-w+.5 <= hypot(i-x,j-y) < r+.5:
                        box(i,j,1,1,c)
        # Chamfered shell, split highlights and three diagonal cuts.
        for j in range(32):
            d = max(0, 7-j, j-24)
            box(d,j,32-2*d,1,0)
        path((0,16),(0,7),(7,0),(24,0),(31,7),(31,16),c=1,w=1)
        path((0,17),(0,24),(7,31),(24,31),(31,24),(31,17),c=1,w=1)
        path((0,11),(0,7),(7,0),(13,0),c=3,w=1)
        path((31,19),(31,24),(24,31),(20,31),c=2,w=1)
        for i in range(3):
            path((10+4*i,30),(12+4*i,27),c=2+i)
        if name == "wifi":
            for k in range(3):
                path((4+3*k,12+4*k),(9+3*k,7+4*k),(21-3*k,7+4*k),(26-3*k,12+4*k),c=4-k)
            box(14,22,4,3,4)
        elif name == "ble":
            path((9,10),(21,20),(15,25),(15,5),(21,10),(9,20))
            box(6,14,3,3,2); box(24,14,3,3,2)
        elif name == "ethernet":
            path((6,8),(24,8),(24,19),(20,19),(20,22),(10,22),(10,19),(6,19),(6,8))
            for i in range(10,22,3): box(i,11,2,5,2)
        elif name == "rf":
            for i,h in enumerate([2,5,3,8,10,4,6,3,1]):
                box(3+3*i,15-h,2,2*h+1,4 if i in (3,4) else 2)
        elif name == "rfid":
            path((5,10),(18,10),(18,22),(5,22),(5,10))
            box(8,13,4,4,2); box(8,19,7,1,4)
            for i in (0,4): path((21+i,11-i//2),(23+i,14-i//2),(23+i,18+i//2),(21+i,21+i//2),c=3-i//4)
        elif name == "ir":
            path((6,19),(13,12),(19,18),(12,25),(6,19))
            box(11,18,3,3,4)
            for i in (0,4): path((16+i,9-i),(19+i,9-i),(22+i,12-i),(22+i,15-i),c=3-i//4)
        elif name == "fm":
            path((7,12),(20,5),c=2)
            path((5,12),(25,12),(25,23),(5,23),(5,12))
            ring(11,18,3); box(17,16,6,2,2); box(17,20,4,1,4)
        elif name == "file":
            path((5,21),(5,8),(12,8),(15,11),(24,11),(24,14),c=2)
            for j in range(9): box(9-j//3,14+j,19,1,4 if j<2 else 3)
            box(10,19,6,2,1)
        elif name == "gps":
            ring(15,15,8); ring(15,15,2,4,3)
            for i in (4,21): box(i,14,6,3,2); box(14,i,3,6,2)
        elif name == "mdzSkyScan":
            for j,h in enumerate([0,1,1,1,1,2,2,3,4,5,7,9,10,10,6,3,2,3,4,5,5]):
                box(15-h,5+j,2*h+2,1,2 if j>13 else 3)
            box(15,6,2,16,4); box(15,10,2,4,1)
            for x in (11,19): box(x,21,2,4,4)
        elif name == "nrf24":
            for i in (10,15,20):
                box(i,5,2,21,2); box(5,i,21,2,2)
            box(8,8,16,16); box(10,10,12,12,0)
            path((12,18),(12,12),(18,18),(18,12),c=4)
        elif name == "scripts":
            path((10,10),(5,15),(10,20)); path((20,10),(25,15),(20,20))
            path((13,23),(17,7),c=2)
        elif name == "apps":
            for x,y in [(7,8),(7,17),(16,17)]: box(x,y,7,7,3)
            path((20,5),(24,9),(20,13),(16,9),(20,5),c=4)
        elif name == "lora":
            path((10,24),(15,11),(20,24)); box(12,20,7,2,2)
            for x,s in [(10,-1),(20,1)]:
                for i in (0,4): path((x+s*i,7-i//2),(x+s*(i+2),11),(x+s*i,15+i//2),c=3-i//4)
            box(14,9,4,4,4)
        elif name == "clock":
            ring(15,15,10,2); path((15,8),(15,15),(20,18),c=4)
            box(14,14,4,4)
        elif name == "connect":
            path((12,13),(18,7),(23,7),(26,10),(26,14),(20,20),c=2)
            path((18,17),(12,23),(7,23),(4,20),(4,16),(10,10))
            path((11,19),(19,11),c=4)
        elif name == "others":
            path((5,12),(10,12),(13,15),(25,15),(25,23),(5,23),(5,12))
            for x in (9,14,19): box(x,18,3,2,4)
            box(14,7,9,2,2); box(17,4,3,8,2)
        elif name == "config":
            for x,y in [(10,8),(20,15),(13,22)]:
                box(5,y,21,2,2); box(x-2,y-2,6,6,4); box(x,y,2,2,0)
        else:
            raise ValueError("Missing MDZ badge for "+name)
        assert all(0<=x<32 and 0<=y<32 and 0<=c<=4 for (x,y),c in pixels.items())
        spans = []
        for y in range(32):
            x = 0
            while x < 32:
                start = x
                c = pixels.get((x,y))
                while x < 32 and pixels.get((x,y)) == c:
                    x += 1
                if c is not None: spans.extend([start,y,x-start,c])
        arrays.append("static const unsigned char mdz_"+name+"[] = {"+
                      ",".join(map(str,spans))+",255};")
    # Mirror build guards so optional menus never change icon assignment.
    table = re.sub(r"&(\w+)Menu,", r"mdz_\1,", listing)
    replace_once(menu_source, "MainMenu::MainMenu() {",
                 "\n".join(arrays)+"\nstatic const unsigned char *const mdzBadges[] = {"+
                 table+"};\n\nMainMenu::MainMenu() {")
    replace_once(iface, "    virtual ~MenuItemInterface() = default;",
                 "    const unsigned char *mdzBadge = nullptr;\n    virtual ~MenuItemInterface() = default;")
    replace_once(menu_source, "    _totalItems = _menuItems.size();",
                 """    _totalItems = _menuItems.size();
    for (int slot = 0; slot < _totalItems; ++slot)
        _menuItems[slot]->mdzBadge = mdzBadges[slot];""")
    replace_once(menu_source, "obj->draw(scale);", "obj->draw(scale, obj->mdzBadge);")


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

    # ESP8266SAM 1.1.1 uses yield(void). Rename the definition along with
    # the calls, keeping compatibility with earlier yield() releases.
    replace_once(source / "patch_library_conflicts.py",
                 r"static void yield\(\)", r"static void yield\((?:void)?\)")
    replace_once(source / "patch_library_conflicts.py",
                 "static void sam_yield()", "static void sam_yield(void)")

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

static void mdzJetFrame(int x, int y, int width) {
    // Original front-facing 75 x 41 pixel-art Hornet. Faceted ordered dithering
    // and seven cold-blue shades suggest 3D depth without a framebuffer.
    static const char pixels[41][76] = {
        "...........................................................................",
        ".........................75......................3.........................",
        ".........................765....................34.........................",
        "..........................75...................324.........................",
        "..........................756..................34..........................",
        "..........................575.................334..........................",
        "...........................755...............3334..........................",
        "...........................575...............334...........................",
        "...........................5755.............4334...........................",
        "............................754.............3334...........................",
        "............................5754...........34334...........................",
        "............................57454...565....4334............................",
        ".............................574557676765443434............................",
        ".............................555566722224434344............................",
        "........................545455557672522124434344444........................",
        "...................5454545454545662712111434333434343434...................",
        "..................545454545454657522212121434343444444444..................",
        "..5.................36565444445566521111113433333355532....................",
        ".56576767676767676767676744445656521112111433343336665666566656665666564...",
        ".555555555555555555555555435455655111111133433443344444444444444444444443..",
        ".564555455545554555225545365556565512111234343544344444224444444444444444..",
        "55533323332333233323334445411655554511143434331144343434343434343433232344.",
        "65....33333333333333333335511565656544544343331144323232323232323232.....4.",
        "5...................23234511155555555545443333111423232....................",
        "........................54212155656575545443312124.........................",
        ".........................4311255565565454433321144.........................",
        ".........................3412125656665555443212144.........................",
        "..........................33321555565555443312343..........................",
        "...........................343356566545454434444...........................",
        "...............................5565655443433...............................",
        "...............................5656655544343...............................",
        "...............................5555655454433...............................",
        "...............................5656665545432...............................",
        "...............................5555565444433...............................",
        "................................55657554433................................",
        "................................55554544332................................",
        "................................55555454433................................",
        ".................................545444433.................................",
        "..................................5544433..................................",
        "....................................563....................................",
        "..........................................................................."
    };
    static const uint16_t palette[7] = {0x08A5, 0x21CA, 0x32AF, 0x53D4, 0x7519, 0xA67D, 0xEFBF};
    const int height = 41 * width / 75;
    for (int row = 0; row < 41; ++row) {
        const int py = y + row * height / 41;
        const int nextY = y + (row + 1) * height / 41;
        if (nextY <= py || py < 39 || py >= tftHeight) continue;
        int col = 0;
        while (col < 75) {
            const char shade = pixels[row][col];
            int end = col + 1;
            while (end < 75 && pixels[row][end] == shade) ++end;
            const int px = x + col * width / 75;
            const int nextX = x + end * width / 75;
            if (shade != '.' && nextX > px)
                tft.fillRect(px, py, nextX - px, min(nextY, int(tftHeight)) - py,
                             palette[shade - '1']);
            col = end;
        }
    }
}

static void mdzJetAnimation() {
    const int finalWidth = max(1, min(int(tftWidth) - 8, (int(tftHeight) - 41) * 75 / 41));
    const int firstWidth = max(1, finalWidth / 5);
    const int frames = 13;
    for (int frame = 0; frame < frames; ++frame) {
        if (check(AnyKeyPress)) break;
        const int width = firstWidth + (finalWidth - firstWidth) * frame * frame / ((frames-1)*(frames-1));
        const int height = 41 * width / 75;
        const int y = 39 + (int(tftHeight) - 39 - height) / 2;
        tft.fillRect(0, 39, tftWidth, tftHeight - 39, bruceConfig.bgColor);
        mdzJetFrame((int(tftWidth) - width) / 2, y, width);
        delay(50);
    }
    // Hold the fully visible jet; any key skips the remainder.
    for (int i = 0; i < 28 && !check(AnyKeyPress); ++i) delay(25);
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

    # Maintain Bruce's menu navigation and callbacks; only change drawing.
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
    install_mdz_icons(source, menu_source)
    # Matching cold-silver palette for SkyScan; aircraft data and controls unchanged.
    scan = skyscan_dir / "mdz_skyscan.cpp"
    replace_once(scan,
                 "MDZ_SKY_BG=0x0062, MDZ_SKY_CYAN=0x877F, MDZ_SKY_GRID=0x21C9, MDZ_SKY_GREEN=0xA797, MDZ_SKY_WHITE=0xE79E, MDZ_SKY_PANEL=0x08C4, MDZ_SKY_MUTED=0x8D57, MDZ_SKY_YELLOW=0xFEB1;",
                 "MDZ_SKY_BG=0x1082, MDZ_SKY_CYAN=0xE75D, MDZ_SKY_GRID=0x39E7, MDZ_SKY_GREEN=0xB5D7, MDZ_SKY_WHITE=0xEF7D, MDZ_SKY_PANEL=0x2945, MDZ_SKY_MUTED=0x9CF3, MDZ_SKY_YELLOW=0xFEB1;")

    print("MDZ Stealth overlay applied: original board configuration, silver UI, native SkyScan.")


if __name__ == "__main__":
    main()
