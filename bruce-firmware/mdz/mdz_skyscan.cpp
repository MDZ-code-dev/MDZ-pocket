#include "mdz_skyscan.h"

#include "core/display.h"
#include "core/utils.h"
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <globals.h>
#include <math.h>
#include <atomic>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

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
constexpr uint16_t MDZ_SKY_BG=0x0062, MDZ_SKY_CYAN=0x877F, MDZ_SKY_GRID=0x21C9, MDZ_SKY_GREEN=0xA797, MDZ_SKY_WHITE=0xE79E, MDZ_SKY_PANEL=0x08C4, MDZ_SKY_MUTED=0x8D57, MDZ_SKY_YELLOW=0xFEB1;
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
    http.setConnectTimeout(15000);
    client.setHandshakeTimeout(20);
    http.setTimeout(15000);
    http.useHTTP10(false);
    http.addHeader("Accept-Encoding", "identity");
    if (!http.begin(client, url)) {
        retryInterval=15000UL;
        statusText="Connection error";
        return false;
    }

    const int status = http.GET();
    Serial.printf("SkyScan HTTP status: %d\n", status);
    if (status != HTTP_CODE_OK) {
        http.end();
        retryInterval=15000UL;
        Serial.printf("SkyScan transport: %s, WiFi RSSI: %d, free heap: %u\n", HTTPClient::errorToString(status).c_str(), WiFi.RSSI(), (unsigned)ESP.getFreeHeap());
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
        retryInterval=15000UL;
        statusText="Invalid data";
        return false;
    }


    JsonArrayConst aircraft=response["ac"].as<JsonArrayConst>();
    if(aircraft.isNull()){retryInterval=15000UL;statusText="Invalid response";return false;}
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
// The network task owns the original contact buffer. The display owns a separate
// snapshot, so HTTPS and JSON parsing never prevent navigation or EXIT.
Contact visible[MAX_AIRCRAFT_ON_SCREEN];
int visibleCount=0, visibleSelected=0;
String visibleStatus="CONNECT";
std::atomic<int> fetchState{0}; // 0 idle, 1 running, 2 ready
uint32_t nextFetch=0;
bool hasSnapshot=false;

void fetchTask(void *) {
    fetchContacts();
    fetchState.store(2, std::memory_order_release);
    vTaskDelete(nullptr);
}
void startFetch() {
    if(fetchState.load(std::memory_order_acquire)!=0) return;
    fetchState.store(1,std::memory_order_release);
    if(xTaskCreate(fetchTask,"sky-net",24576,nullptr,1,nullptr)!=pdPASS){
        fetchState.store(0,std::memory_order_release);
        visibleStatus="NO MEMORY";
        nextFetch=millis()+10000;
    }
}
bool receiveSnapshot() {
    if(fetchState.load(std::memory_order_acquire)!=2) return false;
    String oldHex=visibleCount?visible[visibleSelected].hex:String();
    visibleCount=count; visibleSelected=0;
    for(int i=0;i<count;++i){
        visible[i]=contacts[i];
        if(oldHex.length() && oldHex==visible[i].hex) visibleSelected=i;
    }
    visibleStatus=statusText; hasSnapshot=true;
    nextFetch=millis()+retryInterval;
    lastRequest=millis();
    fetchState.store(0,std::memory_order_release);
    return true;
}
TFT_eSprite skyCanvas(nullptr);
void txt(int x,int y,String str,uint16_t color=MDZ_SKY_CYAN,uint16_t bg=MDZ_SKY_BG){
    skyCanvas.setTextColor(color,bg);skyCanvas.setCursor(x,y);skyCanvas.print(str);
}
void aircraftIcon(int x,int y,float heading,uint16_t color){
    float a=(heading<0?0:heading)*DEG_TO_RAD;
    float sn=sinf(a),cs=cosf(a);
    auto X=[&](float u,float v){return x+roundf(u*cs-v*sn);};
    auto Y=[&](float u,float v){return y+roundf(u*sn+v*cs);};
    skyCanvas.fillTriangle(X(0,-5),Y(0,-5),X(-2,4),Y(-2,4),X(2,4),Y(2,4),color);
    skyCanvas.drawLine(X(-5,1),Y(-5,1),X(5,1),Y(5,1),color);
}
void render(bool detail){
    skyCanvas.fillSprite(MDZ_SKY_BG);skyCanvas.setTextSize(1);skyCanvas.setTextFont(1);skyCanvas.setTextDatum(0);
    skyCanvas.fillRect(0,0,160,16,MDZ_SKY_PANEL);
    skyCanvas.drawFastHLine(0,0,160,MDZ_SKY_CYAN);
    txt(3,4,"MDZ SKYSCAN",MDZ_SKY_CYAN,MDZ_SKY_PANEL);
    txt(115,4,detail?"INFO":"RADAR",MDZ_SKY_GREEN,MDZ_SKY_PANEL);
    if(!detail || !visibleCount){
        const int x=46,y=65,R=38;
        skyCanvas.drawRect(1,18,91,94,MDZ_SKY_GRID);
        skyCanvas.drawRect(94,18,65,94,MDZ_SKY_GRID);
        for(int r=12;r<=36;r+=12)skyCanvas.drawCircle(x,y,r,MDZ_SKY_GRID);
        skyCanvas.drawFastHLine(x-R,y,2*R+1,MDZ_SKY_GRID);
        skyCanvas.drawFastVLine(x,y-R,2*R+1,MDZ_SKY_GRID);
        txt(43,20,"N",MDZ_SKY_MUTED);txt(3,103,String(MDZ_SKYSCAN_RADIUS_NM)+" NM",MDZ_SKY_MUTED);
        txt(97,21,String(visibleCount)+" CONTACT",MDZ_SKY_MUTED);
        for(int i=0;i<visibleCount;i++){
            float a=visible[i].bearing*DEG_TO_RAD,d=R*visible[i].range/MDZ_SKYSCAN_RADIUS_NM;
            int px=x+roundf(d*sinf(a)),py=y-roundf(d*cosf(a));
            aircraftIcon(px,py,visible[i].track,i==visibleSelected?MDZ_SKY_CYAN:MDZ_SKY_GREEN);
        }
        int start=(visibleSelected/4)*4;
        for(int j=0;j<4 && start+j<visibleCount;j++){
            int i=start+j,yy=33+j*19;
            skyCanvas.fillRect(96,yy,61,18,MDZ_SKY_PANEL);
            if(i==visibleSelected)skyCanvas.drawFastVLine(96,yy,18,MDZ_SKY_CYAN);
            txt(99,yy,visible[i].flight.substring(0,9),MDZ_SKY_CYAN,MDZ_SKY_PANEL);
            txt(99,yy+9,String(visible[i].range,1)+" NM",MDZ_SKY_GREEN,MDZ_SKY_PANEL);
        }
        if(!visibleCount){txt(97,44,"NO DATA",MDZ_SKY_MUTED);}
    }else{
        Contact &c=visible[visibleSelected];
        skyCanvas.fillRect(2,18,156,30,MDZ_SKY_PANEL);
        skyCanvas.setTextSize(2);txt(5,20,c.flight.substring(0,8),MDZ_SKY_CYAN,MDZ_SKY_PANEL);skyCanvas.setTextSize(1);
        txt(5,38,(c.type+" "+c.reg).substring(0,25),MDZ_SKY_MUTED,MDZ_SKY_PANEL);
        const char *labels[]={"ALTITUDE","SPEED","DISTANCE","BEARING","ICAO HEX","SQUAWK"};
        String values[]={c.alt+" ft",c.speed+" kt",String(c.range,1)+" NM",String(c.bearing,0)+" deg",c.hex,c.squawk};
        for(int i=0;i<6;i++){
            int x=2+(i%2)*79,y=50+(i/2)*21;
            skyCanvas.fillRect(x,y,77,20,MDZ_SKY_PANEL);
            txt(x+3,y+1,labels[i],MDZ_SKY_MUTED,MDZ_SKY_PANEL);
            txt(x+3,y+11,values[i].substring(0,11),i==2?MDZ_SKY_GREEN:MDZ_SKY_WHITE,MDZ_SKY_PANEL);
        }
    }
    skyCanvas.drawFastHLine(0,114,160,MDZ_SKY_GRID);
    txt(2,118,"OK:MODE",MDZ_SKY_MUTED);
    txt(51,118,visibleStatus.substring(0,10),visibleStatus=="LIVE"?MDZ_SKY_GREEN:MDZ_SKY_YELLOW);
    txt(132,118,"EXIT",MDZ_SKY_MUTED);
    tft.pushImage(0, 0, 160, 128, static_cast<uint16_t *>(skyCanvas.getPointer()));
}
void showScan(){
    // Four-button wiring: LEFT=9, RIGHT=14, OK=11, EXIT=12.
    skyCanvas.setColorDepth(16);
    if(!skyCanvas.createSprite(160,128)){displayTextLine("SkyScan: no memory",true);return;}
    bool detail=false;
    receiveSnapshot();
    if(!hasSnapshot || (int32_t)(millis()-nextFetch)>=0)startFetch();
    if(fetchState.load()==1 && !hasSnapshot)visibleStatus="LOADING";
    render(detail);
    bool left=digitalRead(9)==LOW,right=digitalRead(14)==LOW,sel=digitalRead(11)==LOW;
    EscPress=false;
    uint32_t okSince=0;
    bool okArmed=!sel;
    uint32_t lastInput=millis();
    for(;;){
        bool l=digitalRead(9)==LOW,r=digitalRead(14)==LOW,k=digitalRead(11)==LOW,e=digitalRead(12)==LOW;
        if(e || EscPress){Serial.println("SkyScan EXIT");break;}
        if(!k){okArmed=true;okSince=0;}
        else if(okArmed){
            if(!okSince)okSince=millis();
            if(millis()-okSince>=800){Serial.println("SkyScan long OK EXIT");break;}
        }
        bool changed=receiveSnapshot();
        if(millis()-lastInput>=30){
            if(k&&!sel){detail=!detail;changed=true;lastInput=millis();}
            if(visibleCount && l&&!left){visibleSelected=(visibleSelected+visibleCount-1)%visibleCount;changed=true;lastInput=millis();}
            if(visibleCount && r&&!right){visibleSelected=(visibleSelected+1)%visibleCount;changed=true;lastInput=millis();}
            left=l;right=r;sel=k;
        }
        if(fetchState.load()==0 && (int32_t)(millis()-nextFetch)>=0){
            startFetch();if(!hasSnapshot){visibleStatus="LOADING";changed=true;}
        }
        if(changed)render(detail);
        delay(10);
    }
    const uint32_t releasedAt=millis();
    while((digitalRead(12)==LOW || digitalRead(11)==LOW) && millis()-releasedAt<1500)delay(10);
    skyCanvas.deleteSprite();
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
