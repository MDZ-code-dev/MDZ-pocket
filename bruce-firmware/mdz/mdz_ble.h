#pragma once
#include <MenuItemInterface.h>

class MdzBleMenu : public MenuItemInterface {
public:
    MdzBleMenu() : MenuItemInterface("MDZ Bluetooth Lab") {}
    void optionsMenu() override;
    void drawIcon(float scale = 1) override;
    bool hasTheme() override { return false; }
    String themePath() override { return ""; }
};
