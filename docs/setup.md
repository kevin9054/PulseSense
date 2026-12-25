# 實機與離線操作

[回首頁](../README.md) · [故障紀錄](issues.md) · [研究報告](research.md)

所有指令都從解壓縮後含 README 的目錄執行。建議使用 Windows 和 Python 3.11。離線重播另測過 Linux 上的 Python 3.12。

## 1. 已有可用的 PC Monitor v1.2

使用固定畫面時不必重新接線或燒錄。要以手勢切換四個頁面，請先依[觸控版指南](touch.md)加接五條線並上傳新版韌體。先關閉正在使用相同 COM 埠的舊版傳送器、Arduino 序列埠監控視窗及繪圖器。讓 LibreHardwareMonitor（LHM）保持執行。

```cmd
python -m pip install -r requirements.txt
python -m serial.tools.list_ports -v
```

在 [LHM 0.9.6](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases/tag/v0.9.6) 的 Options 選單中，將 Logging Interval 設為 1 秒並勾選 Log Sensors。程式會持續寫入磁碟，長時間使用請留意檔案大小。結束實驗後可取消記錄。

| 入口 | 操作 |
|---|---|
| [Demo.cmd](../Demo.cmd) | 離線瀏覽五種模擬情境與一條受控程序紀錄。毋須序列埠 |
| [Check.cmd](../Check.cmd) | 固定每秒檢查感測器，不占用 USB。看到 csv 和有效溫度後可用 Ctrl+C 停止 |
| [Start.cmd](../Start.cmd) | 以 adaptive 執行。也能將 LHM 的 CSV 拖到這個檔案上，指定搜尋資料夾 |
| [Record.cmd](../Record.cmd) | 不開啟 USB，擷取五分鐘 1 Hz 參考資料並自動產生報表。也能拖入 CSV |
| [原版 Start.cmd](../baseline/v1.2/Start.cmd) | 僅在需要復原已驗證的原型時使用，預設 COM6。請先停止研究版 |

主機目標為 CH343。在只有一個名稱含 343 的序列裝置時自動選擇，開啟後仍須收到 `PCMON1` 才傳送。遇到多個匹配或描述未顯示晶片名稱時，請核對 Arduino IDE 成功上傳的埠號再指定。

```cmd
python -m pulsesense.live --policy adaptive --port COM6
python -m pulsesense.live --check --policy fixed1 --log-dir "C:\PCMonitor\LibreHardwareMonitor"
```

兩行為獨立範例。COM6 是原型使用的埠號，重新插拔後有可能變動。未指定埠號時，研究版遇到序列埠讀寫錯誤會嘗試釋放並重新搜尋，程式必須保持執行。若選定的埠未通過握手，程式會停止。USB 熱插拔仍需在實機確認。

## 2. 從零組裝

原型是 ESP32-S3 N16R8 搭配 CH343、背板標示 `2.8 TFT SPI 240X320 V1.2` 的觸控模組、母對母杜邦線及 USB-C 資料線。以 ILI9341 程式庫成功顯示，橫向 320×240。以下接法只對應此原型；不同模組的電源、LED 驅動與穩壓設計請依實物規格確認。

**拔除 USB 後再接線。** 按印刷標示辨認腳位。RESET 接 GPIO4，開發板上的 RST 保持空接。

| LCD | ESP32-S3 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| CS | GPIO10 |
| RESET | GPIO4 |
| DC | GPIO9 |
| SDI (MOSI) | GPIO11 |
| SCK | GPIO12 |
| LED | 另一個 3V3 |

原版 PCMonitor 只寫入 LCD。SDO、觸控排針與 SD 卡皆留空。連接 CH343 的 USB 轉串口，使用單條 USB 線供電與傳輸。

1. 在 Arduino IDE 依 [Espressif 安裝說明](https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html) 加入 esp32 開發板套件。安裝 Adafruit GFX、[Adafruit ILI9341](https://github.com/adafruit/Adafruit_ILI9341) 和 Adafruit BusIO。
2. 選 ESP32S3 Dev Module。N16R8 原型使用 16 MB Flash、OPI PSRAM、USB CDC On Boot Disabled，透過 UART 上傳。
3. 開啟 [PCMonitor.ino](../firmware/PCMonitor/PCMonitor.ino)，上傳後應顯示 `WAIT USB`。關閉序列埠監控視窗，再執行 Start.cmd。成功收到有效封包時顯示 `LIVE`。

## 3. 開始一次個人量測

建議先執行一段待機，再重新執行一段平常會用到的遊戲或工作負載。每次只改一項條件，記下版本和情境。可用下列指令將每段改為 600 秒。

```cmd
python -m research.capture --seconds 600 --open
```

每次建立 `local/YYYYMMDD-HHMMSS/`，內含相對時間與八欄讀值的 `trace.csv`、全段指標 `summary.csv` 及離線互動圖 `replay.html`。不讀取 COM 埠。重播使用整秒刻度；若任一參考點為備援模式、缺少 CPU 溫度或使用率、缺少 GPU 溫度、實際相鄰間隔超出 0.5–1.5 秒，或重複時間戳占比超過 10%，會拒絕評分。這些過濾條件無法消除所有時間誤差，擷取的 1 Hz 讀值只是可觀察參考。

手動重播已保存的資料時，以實際目錄替換下例中的 session。

```cmd
python -m research.experiment --trace local/session/trace.csv --out local/session/comparison
python -m research.demo --trace local/session/trace.csv --open
```

## 4. PCMON1 通訊協定

序列埠 115200、8N1。ESP32 約每秒送出一行 `PCMON1`。主機首度握手後單向送出 ASCII 行，每行以 LF 結尾。韌體容許 CRLF。範例封包如下。

```text
M,52,2,38,46,0,12,55,32
```

順序為 CPU 溫度（°C）、CPU 使用率（%）、CPU 功耗（W）、GPU 溫度、GPU 使用率、GPU 功耗、RAM 使用率（%）、VRAM 使用率（%）。值取整，0 有效，−1 表示缺值。RAM 由 psutil 提供。缺少 LHM 資料時以 psutil 補 CPU 使用率，並嘗試用 NVIDIA-SMI 取得 4070 系列讀值。沒有 CPU 溫度與功耗時顯示雙短線。韌體中的兩個型號標籤為原型固定文字。

原版只重繪變動欄位，觸控版另更新趨勢圖和切換後的畫面。超過 5 秒未收到有效幀會清除數字並顯示等待狀態。心跳用來辨識裝置，並不能證明 LCD 已完成繪製。
