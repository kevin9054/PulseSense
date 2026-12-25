# PulseSense Touch · 左右滑動切頁

適用於 ESP32-S3 N16R8、2.8 吋 240×320 SPI TFT 與背面印有 XPT2046 的電阻式觸控板。螢幕橫放，USB 仍使用 CH343。原本的 PCMON1 八欄格式、Python v1.2 和研究版主機都能沿用。

![由桌面繪圖測試產生的四頁預覽，使用範例資料與替代字型](touch.svg)

上圖使用模擬資料與替代字型，依韌體繪圖指令排版。實際 TFT 的字型、色彩與線寬可能略有差異。

## 1. 斷電，接上五條母對母杜邦線

先停止 Start.cmd，再拔下所有 USB 電源。保留[原來八條 LCD 接線](setup.md)。依紅色板子背面實際印刷文字辨認，從 VCC 起算，第 9 根 SDO (MISO) 留空。觸控使用接下來的五根。下面的 GPIO 編號是這個版本自行指定的接線，與韌體一致。

| LCD 排針 | 模組標示 | ESP32-S3 板上數字 | 功能 |
|---|---|---:|---|
| 10 | T_CLK | 14 | 觸控時脈 |
| 11 | T_CS | 15 | 觸控片選 |
| 12 | T_DIN | 16 | 主機送至觸控晶片 |
| 13 | T_DO | 17 | 觸控晶片送回主機 |
| 14 | T_IRQ | 18 | 按壓時拉低，韌體依此決定何時讀取 |

**注意**　原型板的 GPIO14 靠近 5Vin，GPIO15–18 則排在 GPIO7 後面。請看板上號碼，勿直接數連續五根。T_DO 和 LCD 的 SDO 是不同排針。SD 卡接點維持空接。

顯示器沿用預設 SPI，觸控使用獨立 HSPI。程式中的 `touchBus.begin(14,17,16,15)` 依序為時脈、MISO、MOSI、片選。使用獨立的腳位可避免與已接好的 LCD 線共用接點。參考 [ESP32 多組 SPI](https://docs.espressif.com/projects/arduino-esp32/en/latest/libraries/spi.html) 與 [XPT2046 程式庫](https://github.com/PaulStoffregen/XPT2046_Touchscreen)。

## 2. 燒錄

1. 檢查接線後插回 CH343 端 USB。在 Arduino IDE 的 Library Manager 安裝 **XPT2046_Touchscreen**，作者 **Paul Stoffregen**，建議使用 1.4。保留 Adafruit ILI9341、Adafruit GFX、Adafruit BusIO。Preferences 和 SPI 由 ESP32 開發板套件提供。
2. 在下載並解壓縮的專案中，開啟 [PulseSenseTouch.ino](../firmware/PulseSenseTouch/PulseSenseTouch.ino)。若只下載單一檔案，請放進同名 PulseSenseTouch 資料夾，勿跟舊版 .ino 放在一起。
3. 沿用原本 ESP32S3 Dev Module、16 MB Flash、OPI PSRAM、USB CDC On Boot Disabled，選上次成功的 CH343 序列埠，上傳一次。若埠被占用，請關閉舊傳送器、Serial Monitor 和 Serial Plotter。

## 3. 初次校正及操作

1. 等畫面底部出現 **1/2 TAP LEFT**。用隨附的塑膠觸控筆點左下方圓形十字約 0.2 秒，抬起。
2. 出現 **2/2 TAP RIGHT** 後，再點右下方十字並抬起。成功時顯示四段頁碼。左右點太近或歪斜過大會回第一步。校正只判斷橫向軸與正負方向，結果存入 ESP32 的 Preferences。
3. 即使畫面是 WAIT USB，也可先測試滑動。沿著畫面中段保持輕壓，向左滑約三分之一個螢幕後抬起，即到下一頁。向右回上一頁，首尾循環。每次放開最多切一頁。
4. 關閉序列埠監控視窗，執行電腦端原來的 Start.cmd。顯示 LIVE 後確認數據開始變動。
5. 方向相反或需要重設時，在任意位置原地按住約兩秒，抬起後重新點左右兩側。重新校正不需要再燒錄。

| 頁面 | 顯示內容 |
|---|---|
| 1 · PULSESENSE | CPU、GPU 溫度、負載、功耗，以及 RAM、VRAM 使用率 |
| 2 · CPU | 9800X3D 當前溫度、連線期間最高溫、使用率、功耗及 60 秒溫度圖 |
| 3 · GPU | RTX 4070 SUPER 的同類指標 |
| 4 · MEMORY | RAM、VRAM 各自的當前與最高使用率，以及 60 秒雙曲線 |

曲線右端為最新封包，按實際接收時間排列，兩筆之間保持前值。圖表範圍為 0–100°C 或 0–100%，溫度大於 100°C 時只截斷圖上的高度。PEAK 只計入已收到的有效樣本。缺值顯示雙短線，圖上留空。切頁保留歷史和峰值，超過五秒沒有有效封包則清除並回到 WAIT USB。

## 4. 排查與退回原版

- **校正畫面沒有反應**　用塑膠筆輕壓，確保接觸後抬起。拔電後優先核對 T_IRQ → 18、T_DO → 17、T_DIN → 16，再檢查 T_CS 與 T_CLK。
- **出現 begin 參數錯誤或找不到 XPT2046_Touchscreen.h**　核對程式庫名稱、作者及版本。需支援指定另一組 SPI 的 begin 函式。
- **能切頁，數字一直是雙短線**　檢查是否顯示 LIVE，執行 Check.cmd 驗證資料來源，接著依[主機排查](issues.md)處理。
- **恢復原本的固定畫面**　重新燒錄 [PCMonitor.ino](../firmware/PCMonitor/PCMonitor.ino)。可保留五條額外線，舊韌體不使用觸控。

桌面測試以 C++ 測試替身檢查座標方向、滑動判斷、繪圖範圍、逾時、計時器回繞與原有 601 組封包。測試不涵蓋 Arduino 板端編譯、SPI 電氣訊號、實際觸壓及螢幕反應時間。
