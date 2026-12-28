# PulseSense

An ESP32-S3-based real-time PC hardware monitoring system exploring adaptive sampling strategies to reduce monitoring overhead while maintaining data accuracy and responsiveness.

## 少讀幾次，螢幕會錯過什麼？

這是一個從桌面硬體監控器延伸的取樣實驗。Windows 主機讀取 CPU、GPU 和記憶體資料，透過 USB 傳給 ESP32-S3。當讀值平穩，主機可以隔久一點再讀；一旦變化加快，就縮短間隔。研究比較這樣做省下多少次讀取，以及使用者會錯過哪些事件。

[研究報告](docs/research.md) · [硬體與使用指南](docs/setup.md) · [WAIT USB 待機動畫](docs/wait-usb.md) · [開發問題紀錄](docs/issues.md) · [原始量測與結果索引](results/README.md)

![模擬的第 41 秒出現 91°C 尖峰，兩次讀取之間螢幕仍顯示 46°C](docs/overview.svg)

### 主要發現

在五種合成情境、150 條各 600 秒的紀錄上，與每秒讀取一次相比，自適應策略少讀取 **35.09%**，序列資料量減少 **33.76%**。以相同讀取次數均勻分配作為對照，CPU 溫度平均絕對誤差從 **0.956°C 降到 0.754°C**，漏報次數卻從 352 增至 384。取樣誤差和漏報率回答的是兩個不同的問題。

| 同一批模擬紀錄 | 主機讀取次數 | 序列資料量（bytes） | CPU 溫度 MAE | 漏報 / 2,166 次事件 |
|---|---:|---:|---:|---:|
| 每秒一次 | 90,000 | 2,294,075 | 0.000°C | 0 |
| 每兩秒一次 | 45,000 | 1,147,122 | 1.305°C | 533 |
| 閾值調整 | 50,800 | 1,330,330 | 1.267°C | 555 |
| 自適應 | 58,417 | 1,519,703 | 0.754°C | 384 |
| 同次數均勻取樣¹ | 58,417 | 1,508,671 | 0.956°C | 352 |

¹ 每條紀錄分別配對。均勻對照需要事後知道整段的取樣次數，只用於分析。完整表格另含每三秒一次、變化觸發傳送與 GPU 指標。

**證據範圍**　原型 v1.2 已在 Ryzen 7 9800X3D、RTX 4070 SUPER 與 2.8 吋 TFT 上運作。上表來自模擬重播。另有 Linux 受控程序實測和虛擬序列埠測試。研究版尚未在該 Windows 主機完成實機比較。LibreHardwareMonitor 仍每秒記錄，不能從傳輸量推算整機省電幅度。

### 不接硬體也能重現

使用 Python 3.11 或 3.12，在專案根目錄執行。重播只需要標準函式庫。

```bash
python -m research.demo --open
python -m research.experiment
python -m research.verify
python -m unittest discover -s tests -v
```

Windows 也可雙擊 [Demo.cmd](Demo.cmd)。先看第 41 秒的尖峰，再切換「固定 1 秒」和「自適應」。每個情境展示一條紀錄，頁面統計對應該條紀錄。全部重播結果另存至 `local/reproduction/`。

### 觸控分頁

[觸控韌體](firmware/PulseSenseTouch/PulseSenseTouch.ino) 在原有 LCD 接線上新增五條觸控線，支援左右滑動、方向校正及 60 秒趨勢圖。原有的電腦端可沿用。請先看[接線與校正步驟](docs/touch.md)。

![總覽、CPU、GPU 和記憶體頁面，示意資料](docs/touch.svg)

### WAIT USB 待機動畫

固定版和觸控版都能在等待電腦資料時循環播放自選 GIF。收到第一筆有效資料後，畫面會切回 `LIVE`。保持供電並停止傳送超過 5 秒，動畫就會從頭播放。

下載[離線轉檔工具](tools/PulseSense_WAIT_USB.html)，用瀏覽器開啟，選擇韌體版本和 GIF，再解壓並上傳工具產生的 Arduino 專案。也可以先用內建的波形範例。原本的 `.ino` 預設維持靜態待機，電腦端程式和接線都可沿用。詳見[操作與測試步驟](docs/wait-usb.md)。

### 接上實體小螢幕

1. 若 v1.2 已能讓螢幕顯示 `LIVE`，只使用固定畫面時可直接沿用原韌體。新板請參考[腳位表與燒錄步驟](docs/setup.md)。
2. 在 Windows 安裝依賴 `python -m pip install -r requirements.txt`。在 LibreHardwareMonitor 勾選 **Options → Log Sensors**，將 **Logging Interval** 設為 1 秒。
3. 先執行 [Check.cmd](Check.cmd) 確認數據，再執行 [Start.cmd](Start.cmd) 讓主機依讀值調整下次取樣時間。若系統未辨識 CH343，可手動指定已確認的埠，例如 `python -m pulsesense.live --port COM6`。
4. 用 [Record.cmd](Record.cmd) 收集五分鐘的本機參考紀錄，完成後會產生七種策略的比較表及離線互動圖。輸出只放在被 Git 忽略的 `local/`。

### 程式導覽

| 問題 | 檔案 |
|---|---|
| 如何決定下一次讀取時間？ | [排程與封包](pulsesense/core.py) |
| 讀到半行 CSV 或拔除 USB 怎麼辦？ | [資料來源](pulsesense/sources.py) · [主機迴圈](pulsesense/live.py) |
| 螢幕收到封包後怎麼更新？ | [ESP32-S3 韌體](firmware/PCMonitor/PCMonitor.ino) |
| 如何界定漏報和延遲？ | [評估程式](research/metrics.py) · [實驗入口](research/experiment.py) |
| 如何回到已在實機使用的版本？ | [原始 v1.2](baseline/v1.2/) · [問題紀錄](docs/issues.md) |

**使用界線**　這個原型用來觀察負載和研究取樣行為。若任務要求捕捉短暫尖峰，應保留足夠快的獨立取樣與保護機制。
