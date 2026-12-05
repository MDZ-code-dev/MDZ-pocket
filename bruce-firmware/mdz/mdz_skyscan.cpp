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
constexpr uint8_t MAX_AIRCRAFT_ON_SCREEN = 24;
constexpr uint16_t MDZ_SKY_BG=0x0843, MDZ_SKY_CYAN=0x5FFE, MDZ_SKY_GRID=0x234C, MDZ_SKY_GREEN=0x87F0, MDZ_SKY_WHITE=0xEFFF;
uint32_t lastRequest=0;
bool requested=false;
uint32_t retryInterval=180000UL;
struct Contact { String flight, type, reg, alt, speed, hex, squawk; float range, bearing, track; };
Contact contacts[MAX_AIRCRAFT_ON_SCREEN];
int count=0, selected=0;
String statusText;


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

bool fetchContacts() {
    if(requested && millis()-lastRequest<retryInterval) return false;
    requested=true; lastRequest=millis(); retryInterval=180000UL;
    if (WiFi.status() != WL_CONNECTED) {
        retryInterval=10000UL;
        statusText="Connect WiFi";
        return false;
    }

    statusText="Loading";
    WiFiClientSecure client;
    client.setInsecure(); // Public, read-only aircraft data; no credentials are sent.

    HTTPClient http;
    String url = "https://api.adsb.lol/v2/lat/" + String(MDZ_SKYSCAN_LAT, 4) + "/lon/" +
                 String(MDZ_SKYSCAN_LON, 4) + "/dist/" + String(MDZ_SKYSCAN_RADIUS_NM);
    http.setTimeout(12000);
    http.useHTTP10(false);
    http.addHeader("Accept-Encoding", "identity");
    if (!http.begin(client, url)) {
        statusText="Connection error";
        return false;
    }

    const int status = http.GET();
    Serial.printf("SkyScan HTTP status: %d\n", status);
    if (status != HTTP_CODE_OK) {
        http.end();
        statusText="HTTP "+String(status);
        return false;
    }

    JsonDocument filter;
    filter["ac"][0]["flight"] = true;
    filter["ac"][0]["alt_baro"] = true;
    filter["ac"][0]["gs"] = true;
    filter["ac"][0]["lat"] = true;
    filter["ac"][0]["lon"] = true;
    for(const char* key : {"t","r","hex","squawk","track","dir","dst"}) filter["ac"][0][key]=true;
    JsonDocument response;
    DeserializationError error = deserializeJson(response, http.getString(), DeserializationOption::Filter(filter));
    http.end();
    if (error) {
        Serial.printf("SkyScan JSON error: %s\n", error.c_str());
        statusText="Invalid data";
        return false;
    }


    JsonArrayConst aircraft=response["ac"].as<JsonArrayConst>();
    if(aircraft.isNull()){statusText="Invalid response";return false;}
    count=0;
    for(JsonVariantConst item:aircraft){
        if(item["lat"].isNull() || item["lon"].isNull()) continue;
        double lat=item["lat"].as<double>(), lon=item["lon"].as<double>();
        float range=distanceNm(lat,lon);
        if(range>MDZ_SKYSCAN_RADIUS_NM) continue;
        double p1=MDZ_SKYSCAN_LAT*DEG_TO_RAD,p2=lat*DEG_TO_RAD,dl=(lon-MDZ_SKYSCAN_LON)*DEG_TO_RAD;
        float bearing=fmodf(360+atan2(sin(dl)*cos(p2),cos(p1)*sin(p2)-sin(p1)*cos(p2)*cos(dl))*RAD_TO_DEG,360);
        Contact c;
        c.hex=jsonValueAsText(item["hex"]);
        c.flight=jsonValueAsText(item["flight"],"");c.flight.trim();if(!c.flight.length())c.flight=c.hex;
        c.type=jsonValueAsText(item["t"]);c.reg=jsonValueAsText(item["r"]);
        c.alt=jsonValueAsText(item["alt_baro"]);c.speed=jsonValueAsText(item["gs"]);
        c.squawk=jsonValueAsText(item["squawk"]);c.range=range;c.bearing=bearing;c.track=item["track"]|-1.0f;
        int pos=count; if(pos>=MAX_AIRCRAFT_ON_SCREEN)pos=MAX_AIRCRAFT_ON_SCREEN-1;
        if(count==MAX_AIRCRAFT_ON_SCREEN && range>=contacts[pos].range)continue;
        while(pos>0 && contacts[pos-1].range>range){contacts[pos]=contacts[pos-1];--pos;}
        contacts[pos]=c;if(count<MAX_AIRCRAFT_ON_SCREEN)++count;
    }
    selected=0; statusText=count ? "LIVE" : "No aircraft";return true;
}
void txt(int x,int y,String str,uint16_t color=MDZ_SKY_CYAN){tft.setTextColor(color,MDZ_SKY_BG);tft.setCursor(x,y);tft.print(str);}
void render(bool detail){
    tft.fillScreen(MDZ_SKY_BG);tft.setTextSize(1);tft.setTextFont(1);tft.setTextDatum(0);
    tft.drawRect(0,0,160,128,MDZ_SKY_CYAN);txt(3,4,"MDZ SKYSCAN");txt(120,4,detail?"INFO":"RADAR");
    tft.drawFastHLine(0,15,160,MDZ_SKY_CYAN);tft.drawFastHLine(0,113,160,MDZ_SKY_CYAN);
    if(!detail || !count){
        const int x=47,y=64,R=39;
        for(int r=13;r<=39;r+=13)tft.drawCircle(x,y,r,MDZ_SKY_GRID);
        tft.drawFastHLine(x-R,y,2*R+1,MDZ_SKY_GRID);tft.drawFastVLine(x,y-R,2*R+1,MDZ_SKY_GRID);txt(44,17,"N");txt(44,105,"S");
        tft.drawFastVLine(94,16,97,MDZ_SKY_CYAN);txt(97,18,String(count)+" CONTACTS");
        for(int i=0;i<count;i++){
            float a=contacts[i].bearing*DEG_TO_RAD;float d=R*contacts[i].range/MDZ_SKYSCAN_RADIUS_NM;
            int px=x+roundf(d*sinf(a)),py=y-roundf(d*cosf(a));
            tft.fillCircle(px,py,i==selected?3:2,i==selected?MDZ_SKY_WHITE:MDZ_SKY_GREEN);
            if(i==selected)tft.drawCircle(px,py,5,MDZ_SKY_CYAN);
        }
        int start=(selected/4)*4;
        for(int j=0;j<4 && start+j<count;j++){int i=start+j,yy=30+j*20;
            if(i==selected)tft.drawRect(95,yy-1,64,19,MDZ_SKY_CYAN);
            txt(98,yy,contacts[i].flight.substring(0,9),i==selected?MDZ_SKY_WHITE:MDZ_SKY_CYAN);
            txt(98,yy+9,String(contacts[i].range,1)+"nm",MDZ_SKY_GREEN);
        }
        if(!count){txt(98,45,statusText=="No aircraft"?"NO PLANES":"NO DATA");}
        txt(3,116,"< > INFO");txt(65,116,statusText.substring(0,15),MDZ_SKY_GREEN);
    }else{
        Contact &c=contacts[selected];tft.setTextSize(2);txt(4,20,c.flight.substring(0,8),MDZ_SKY_GREEN);tft.setTextSize(1);
        txt(4,40,c.type+" "+c.reg);txt(4,51,"ALT "+c.alt+"ft",MDZ_SKY_WHITE);txt(4,62,"SPD "+c.speed+"kt",MDZ_SKY_WHITE);
        txt(4,73,"RNG "+String(c.range,1)+"nm",MDZ_SKY_GREEN);txt(4,84,"BRG "+String(c.bearing,0)+"deg");
        txt(4,95,"HEX "+c.hex);txt(4,104,"SQ "+c.squawk);
        for(int gx=111;gx<158;gx+=9)tft.drawFastVLine(gx,43,46,MDZ_SKY_GRID);
        for(int gy=43;gy<90;gy+=9)tft.drawFastHLine(111,gy,46,MDZ_SKY_GRID);
        if(c.track>=0){float a=c.track*DEG_TO_RAD;int dx=roundf(18*sinf(a)),dy=-roundf(18*cosf(a));
            tft.drawLine(134-dx/2,66-dy/2,134+dx,66+dy,MDZ_SKY_CYAN);tft.fillCircle(134+dx,66+dy,3,MDZ_SKY_GREEN);
            txt(112,94,String(c.track,0)+"deg");
        }else txt(113,60,"N/A");
        txt(3,116,"< > RADAR");txt(105,116,String(selected+1)+"/"+String(count));
    }
}
void showScan(){
    bool detail=false;
    tft.fillScreen(MDZ_SKY_BG);txt(4,4,"SkyScan loading...");
    fetchContacts();render(detail);
    while(digitalRead(11)==LOW)delay(10);
    bool left=false,right=false,sel=false;uint32_t down=0;bool changed=false;
    for(;;){
        bool l=digitalRead(12)==LOW,r=digitalRead(13)==LOW,k=digitalRead(11)==LOW;
        if(k&&!sel)down=millis();
        if(k&&millis()-down>=750){while(digitalRead(11)==LOW)delay(10);break;}
        if(!k&&sel){detail=!detail;changed=true;}
        if(count && l&&!left){selected=(selected+count-1)%count;changed=true;}
        if(count && r&&!right){selected=(selected+1)%count;changed=true;}
        left=l;right=r;sel=k;
        if(millis()-lastRequest>=retryInterval){fetchContacts();changed=true;}
        if(changed){render(detail);changed=false;}
        delay(40);
    }
    tft.fillScreen(bruceConfig.bgColor);
    AnyKeyPress=false;SelPress=false;PrevPress=false;NextPress=false;EscPress=false;DownPress=false;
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
