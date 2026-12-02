// Five active-low navigation buttons for the MDZ Pocket enclosure.
#include "../src/modules/others/battery_information.h"
#include "core/powerSave.h"
#include "core/utils.h"
#include <Arduino.h>
#include <globals.h>

#ifndef MDZ_BUTTON_UP
#define MDZ_BUTTON_UP 9
#define MDZ_BUTTON_SELECT 11
#define MDZ_BUTTON_LEFT 12
#define MDZ_BUTTON_RIGHT 13
#define MDZ_BUTTON_DOWN 14
#endif
#ifndef TFT_BL
#define TFT_BL 4
#endif

namespace {
constexpr uint32_t debounceMs = 35;
const uint8_t buttonPins[] = {MDZ_BUTTON_UP, MDZ_BUTTON_SELECT, MDZ_BUTTON_LEFT,
                              MDZ_BUTTON_RIGHT, MDZ_BUTTON_DOWN};
bool stablePressed[5] = {};
bool lastReading[5] = {};
uint32_t changedAt[5] = {};

bool pressedEdge(size_t index, uint32_t now) {
    const bool reading = digitalRead(buttonPins[index]) == LOW;
    if (reading != lastReading[index]) {
        lastReading[index] = reading;
        changedAt[index] = now;
    }
    if (now - changedAt[index] < debounceMs || reading == stablePressed[index]) return false;
    stablePressed[index] = reading;
    return reading;
}
} // namespace

void _setup_gpio() {
    for (uint8_t pin : buttonPins) pinMode(pin, INPUT_PULLUP);
    pinMode(TFT_BL, OUTPUT);
    digitalWrite(TFT_BL, HIGH);
    bruceConfig.colorInverted = 0;
    bruceConfigPins.rotation = 1;
}

void _post_setup_gpio() {}
int getBattery() { return Battery_information::getBatteryPercentage(); }
void _setBrightness(uint8_t brightval) { analogWrite(TFT_BL, brightval); }

void InputHandler(void) {
    const uint32_t now = millis();
    const bool up = pressedEdge(0, now);
    const bool select = pressedEdge(1, now);
    const bool left = pressedEdge(2, now);
    const bool right = pressedEdge(3, now);
    const bool down = pressedEdge(4, now);
    if (!(up || select || left || right || down)) return;

    AnyKeyPress = true;
    SelPress = select;
    if (menuOptionLabel == "Main Menu") {
        PrevPress = up || left;
        NextPress = down || right;
    } else {
        PrevPress = up;
        NextPress = down;
        EscPress = left;
        DownPress = right;
    }
}

void powerOff() {}
void checkReboot() {}
void goToDeepSleep() {}
bool isCharging() { return false; }
