#include "PCEDisplay.h"
#include <QCoreApplication>
#include <array>
#include <iostream>

int main(int argc, char** argv) {
    QCoreApplication app(argc, argv);
    PCEDisplay::Host host;
    std::array<uint32_t, 256*192> top{}, bottom{};
    top.fill(0xffff0000); bottom.fill(0xff0000ff);
    if (!host.publish(QString(64, 'b'), top.data(), bottom.data())) return 2;
    std::cout << "ready" << std::endl;
    bool received = false;
    const auto start = GetTickCount64();
    while (GetTickCount64() - start < 10000) {
        auto input = host.readInput();
        if (!received && input.active && input.mask) {
            received = true;
            std::cout << "input " << input.mask << " " << input.x << " " << input.y << std::endl;
        }
        if (received && !input.active && !input.mask && !input.touch) {
            std::cout << "released" << std::endl;
            return 0;
        }
        Sleep(5);
    }
    return 3;
}
