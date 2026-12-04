#include "mdz_skyscan.h"

#include "core/display.h"
#include "core/utils.h"
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <globals.h>
#include <math.h>

#ifndef MDZ_SKYSCAN_LAT
#define MDZ_SKYSCAN_LAT 45.4765
#endif
#ifndef MDZ_SKYSCAN_LON
#define MDZ_SKYSCAN_LON -75.7013
#endif
#ifndef MDZ_SKYSCAN_RADIUS_NM
#define MDZ_SKYSCAN_RADIUS_NM 40
#endif

namespace {
constexpr uint8_t MAX_AIRCRAFT_ON_SCREEN = 5;

double distanceNm(double lat, double lon) {
    constexpr double earthRadiusNm = 3440.065;
    const double toRadians = 0.017453292519943295;
    const double lat1 = MDZ_SKYSCAN_LAT * toRadians;
    const double lat2 = lat * toRadians;
    const double deltaLat = (lat - MDZ_SKYSCAN_LAT) * toRadians;
    const double deltaLon = (lon - MDZ_SKYSCAN_LON) * toRadians;
    const double a = sin(deltaLat / 2) * sin(deltaLat / 2) +
                     cos(lat1) * cos(lat2) * sin(deltaLon / 2) * sin(deltaLon / 2);
    return earthRadiusNm * 2 * atan2(sqrt(a), sqrt(1 - a));
}

String jsonValueAsText(JsonVariantConst value, const char *fallback = "?") {
    if (value.is<const char *>()) return String(value.as<const char *>());
    if (value.is<int>()) return String(value.as<int>());
    if (value.is<double>()) return String(value.as<double>(), 0);
    return String(fallback);
}

void showScan() {
    if (WiFi.status() != WL_CONNECTED) {
        displayTextLine("Connect to Wi-Fi first", true);
        return;
    }

    displayTextLine("MDZ SkyScan: loading", false);
    WiFiClientSecure client;
    client.setInsecure(); // Public, read-only aircraft data; no credentials are sent.

    HTTPClient http;
    String url = "https://api.adsb.lol/v2/lat/" + String(MDZ_SKYSCAN_LAT, 4) + "/lon/" +
                 String(MDZ_SKYSCAN_LON, 4) + "/dist/" + String(MDZ_SKYSCAN_RADIUS_NM);
    http.setTimeout(12000);
    http.useHTTP10(false);
    http.addHeader("Accept-Encoding", "identity");
    if (!http.begin(client, url)) {
        displayTextLine("SkyScan: connection error", true);
        return;
    }

    const int status = http.GET();
    Serial.printf("SkyScan HTTP status: %d\n", status);
    if (status != HTTP_CODE_OK) {
        http.end();
        if (status == 429) displayTextLine("SkyScan: daily limit reached", true);
        else displayTextLine("SkyScan HTTP " + String(status), true);
        return;
    }

    JsonDocument filter;
    filter["ac"][0]["flight"] = true;
    filter["ac"][0]["alt_baro"] = true;
    filter["ac"][0]["gs"] = true;
    filter["ac"][0]["lat"] = true;
    filter["ac"][0]["lon"] = true;
    JsonDocument response;
    DeserializationError error = deserializeJson(response, http.getString(), DeserializationOption::Filter(filter));
    http.end();
    if (error) {
        Serial.printf("SkyScan JSON error: %s\n", error.c_str());
        displayTextLine("SkyScan: invalid data", true);
        return;
    }

    JsonArrayConst aircraft = response["ac"].as<JsonArrayConst>();
    tft.fillScreen(bruceConfig.bgColor);
    tft.setTextColor(bruceConfig.priColor, bruceConfig.bgColor);
    tft.setTextSize(FP);
    tft.setCursor(2, 2);
    tft.println("MDZ SKYSCAN");
    tft.setTextColor(bruceConfig.secColor, bruceConfig.bgColor);
    tft.printf("Gatineau / %d nm\n", MDZ_SKYSCAN_RADIUS_NM);

    Serial.printf("SkyScan aircraft: %u\n", (unsigned)aircraft.size());
    if (aircraft.isNull() || aircraft.size() == 0) {
        tft.println("No aircraft reported");
    } else {
        uint8_t shown = 0;
        for (JsonVariantConst item : aircraft) {
            if (shown >= MAX_AIRCRAFT_ON_SCREEN) break;
            const String callsign = jsonValueAsText(item["flight"], "Unknown");
            const String altitude = jsonValueAsText(item["alt_baro"]);
            const String speed = jsonValueAsText(item["gs"]);
            const double lat = item["lat"] | 0.0;
            const double lon = item["lon"] | 0.0;
            const double range = (lat == 0.0 && lon == 0.0) ? -1.0 : distanceNm(lat, lon);

            String row = callsign;
            row.trim();
            if (row.length() > 8) row = row.substring(0, 8);
            row += " " + altitude + "ft";
            if (speed != "?") row += " " + speed + "kt";
            tft.println(row);
            if (range >= 0) {
                tft.setTextColor(bruceConfig.secColor, bruceConfig.bgColor);
                tft.printf("  %.1f nm\n", range);
                tft.setTextColor(bruceConfig.priColor, bruceConfig.bgColor);
            }
            shown++;
        }
    }
    tft.setTextColor(bruceConfig.secColor, bruceConfig.bgColor);
    tft.println("Data: ADSB.lol");
    displayTextLine("Press any button to return", true);
}
} // namespace

void MdzSkyScanMenu::optionsMenu() {
    options = {
        {"Scan nearby aircraft", []() { showScan(); }},
        {"About SkyScan", []() { displayTextLine("Public live aircraft data", true); }}
    };
    addOptionToMainMenu();
    loopOptions(options, MENU_TYPE_SUBMENU, "MDZ SkyScan");
}

void MdzSkyScanMenu::drawIcon(float scale) {
    clearIconArea();
    const int radius = static_cast<int>(scale * 25);
    tft.drawCircle(iconCenterX, iconCenterY, radius, bruceConfig.priColor);
    tft.drawCircle(iconCenterX, iconCenterY, radius * 2 / 3, bruceConfig.secColor);
    tft.drawCircle(iconCenterX, iconCenterY, radius / 3, bruceConfig.secColor);
    tft.drawLine(iconCenterX, iconCenterY, iconCenterX + radius / 2, iconCenterY - radius / 2,
                 bruceConfig.priColor);
    tft.fillCircle(iconCenterX, iconCenterY, 3, bruceConfig.priColor);
}
