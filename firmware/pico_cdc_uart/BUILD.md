# RP2040 物理链路桥固件：编译与限制

## 依赖
- 官方 Raspberry Pi Pico SDK（含 TinyUSB 子模块），`arm-none-eabi-gcc`、CMake、Ninja。
- 将官方 `pico_sdk_import.cmake` 复制到本目录，或者从 `PICO_SDK_PATH/external/pico_sdk_import.cmake` 引入，随后执行 `cmake -S . -B build -DPICO_BOARD=pico && cmake --build build`。
- 固件生成 `build/dsxn_pico_cdc_uart.uf2` 后，按住 Pico BOOTSEL 插电脑，拷贝 UF2。
- **当前交付未在真实 Pico / USB-C 线路上编译、烧录或示波器测试。不能标为实物验证完成。**

## 接线（每个电脑一套 Pico + USB-UART 模块）
- Pico USB 口 → 电脑的 USB 口（由电脑供电）。
- Pico GPIO0/UART0 TX → 中央控制器 USB-UART 模块 RXD（3.3V TTL）。
- Pico GPIO1/UART0 RX ← USB-UART TXD（3.3V TTL）。
- Pico GPIO2/UART0 CTS ← USB-UART RTS（硬件流控，必须模块有该引脚）。
- Pico GPIO3/UART0 RTS → USB-UART CTS。
- Pico GND ↔ USB-UART GND。**禁止**把双方 5V/VBUS/VCC 相连。
- 以尽可能短的线束布线；严禁连接 RS-232 ±12V 电平模块！
- Pico 和网购 USB-UART 之间有信号共地；**并非电气隔离产品**。
- 生产版必须使用带隔离或故障保护的跨主机接口板，以及 ESD / VBUS 反灌保护。

## 重要限制
- 此 MCU 只转发字节，不保存密钥，不拥有 U 盘。认证由电脑客户端和中央控制器完成。
- 必须使用支持 RTS/CTS 硬件流控的 USB-UART 模块；不支持流控的低价模块不应以 460800 波特率投入生产。
- 每块 Pico 预置 USB 序列号只是开发用常量，**生产时必须唯一编号**。
- USB VID/PID 为示例开发 ID，商用上市须使用合法分配的 VID/PID 并重新做驱动兼容验证。
