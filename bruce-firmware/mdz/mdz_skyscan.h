#pragma once

#include <MenuItemInterface.h>

class MdzSkyScanMenu : public MenuItemInterface {
public:
    MdzSkyScanMenu() : MenuItemInterface("MDZ SkyScan") {}

    void optionsMenu() override;
    void drawIcon(float scale = 1) override;
    bool hasTheme() override { return false; }
    String themePath() override { return ""; }
};
