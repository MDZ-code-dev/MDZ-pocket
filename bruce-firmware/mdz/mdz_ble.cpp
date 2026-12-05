#include "mdz_ble.h"
#include <NimBLEDevice.h>
#include <globals.h>
#include "core/display.h"
#include "core/utils.h"

// MDZ Bluetooth Lab: passive advertisement discovery.
// Add your own authorized BLE experiments here.
namespace {
struct Device {
    String name, address;
    int rssi;
};
Device devices[20];
int count = 0, selected = 0;
void line(int x, int y, const String &s) {
    tft.setCursor(x,y);
    tft.print(s);
}
void render(bool info) {
    tft.fillScreen(TFT_BLACK);
    tft.setTextFont(1);
    tft.setTextSize(1);
    tft.setTextColor(TFT_CYAN,TFT_BLACK);
    line(3,3,"MDZ BLUETOOTH LAB");
    tft.drawFastHLine(0,15,160,TFT_CYAN);
    if (!count) line(3,35,"No advertisements");
    else if(info) {
        const auto &d = devices[selected];
        line(3,22,d.name.substring(0,24));
        line(3,40,d.address);
        line(3,56,"RSSI: "+String(d.rssi)+" dBm");
        int strength = constrain(d.rssi+100,0,70);
        tft.drawRect(4,76,144,12,TFT_CYAN);
        tft.fillRect(6,78,strength*2,8,TFT_GREEN);
    } else {
        int start=(selected/5)*5;
        for(int i=start;i<count && i<start+5;++i) {
            int y=20+(i-start)*18;
            tft.setTextColor(i==selected?TFT_GREEN:TFT_CYAN,TFT_BLACK);
            line(3,y,devices[i].name.substring(0,17));
            line(112,y,String(devices[i].rssi));
        }
    }
    tft.setTextColor(TFT_CYAN,TFT_BLACK);
    line(3,115,"< > Info / Hold exit");
}
void scanNearby() {
    tft.fillScreen(TFT_BLACK);
    tft.setTextFont(1);
    tft.setTextSize(1);
    tft.setTextColor(TFT_CYAN,TFT_BLACK);
    line(3,5,"Passive BLE scan...");
    NimBLEDevice::init("MDZ Pocket");
    auto *scan=NimBLEDevice::getScan();
    scan->setActiveScan(false);
    scan->setMaxResults(20);
    scan->clearResults();
    auto results=scan->getResults(4000,false);
    count=0;selected=0;
    for(int i=0;i<results.getCount() && count<20;++i) {
        const auto *d=results.getDevice(i);
        if(!d) continue;
        String addr(d->getAddress().toString().c_str());
        String name(d->getName().c_str());
        if(!name.length()) name=addr;
        devices[count++]={name,addr,d->getRSSI()};
    }
    scan->clearResults();
    bool info=false;
    render(info);
    while(digitalRead(11)==LOW) delay(10);
    bool left=false,right=false,key=false;
    uint32_t pressed=0;
    for(;;) {
        bool l=digitalRead(12)==LOW,r=digitalRead(13)==LOW,k=digitalRead(11)==LOW;
        bool redraw=false;
        if(k&&!key) pressed=millis();
        if(k&&millis()-pressed>=750) {while(digitalRead(11)==LOW) delay(10);break;}
        if(!k&&key) {info=!info;redraw=true;}
        if(count&&l&&!left) {selected=(selected+count-1)%count;redraw=true;}
        if(count&&r&&!right) {selected=(selected+1)%count;redraw=true;}
        left=l;right=r;key=k;
        if(redraw) render(info);
        delay(40);
    }
    AnyKeyPress=false;SelPress=false;PrevPress=false;NextPress=false;EscPress=false;DownPress=false;
    tft.fillScreen(bruceConfig.bgColor);
}
}
void MdzBleMenu::optionsMenu() {
    options={{"Scan BLE devices", [](){scanNearby();}}};
    addOptionToMainMenu();
    loopOptions(options,MENU_TYPE_SUBMENU,"MDZ Bluetooth Lab");
}
void MdzBleMenu::drawIcon(float scale) {
    clearIconArea();
    int r=static_cast<int>(scale*20);
    int x=iconCenterX,y=iconCenterY;
    auto c=bruceConfig.priColor;
    tft.drawLine(x,y-r,x,y+r,c);
    tft.drawLine(x,y-r,x+r/2,y-r/2,c);
    tft.drawLine(x+r/2,y-r/2,x-r/2,y+r/2,c);
    tft.drawLine(x-r/2,y-r/2,x+r/2,y+r/2,c);
    tft.drawLine(x+r/2,y+r/2,x,y+r,c);
}
