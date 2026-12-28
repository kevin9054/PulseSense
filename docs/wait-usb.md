# WAIT USB 待機動畫

[回首頁](../README.md) · [離線轉檔工具](../tools/PulseSense_WAIT_USB.html) · [原型接線](setup.md) · [觸控校正](touch.md)

`WAIT USB` 表示裝置正在等有效的硬體監控資料。只要 ESP32-S3 有供電，即使電腦的傳送程式還沒啟動，螢幕也能播放動畫。GIF 在電腦上完成轉檔，動畫隨韌體寫進 Flash，無需 SD 卡或額外的 GIF 函式庫。

## 第一次使用

1. 在 GitHub 開啟[工具檔案](../tools/PulseSense_WAIT_USB.html)，按 **Download raw file** 將 HTML 存到電腦。如果已下載整份專案，直接用 Chrome 或 Edge 開啟 `tools/PulseSense_WAIT_USB.html`。轉檔全程可離線進行。
2. 依目前的螢幕選版本。畫面標示 `PC MONITOR`、無滑動切頁時選「固定版」。有接 XPT2046 且可以左右滑動時選「觸控版」。
3. 先試用內建波形，或選擇一段 1～4 秒的 GIF。建議從 160 或 240 px、10 FPS 開始。確認預覽後按「下載 Arduino 專案（ZIP）」。
4. 將 ZIP 解壓到新目錄。用 Arduino IDE 開啟 `PCMonitorGIF.ino` 或 `PulseSenseTouchGIF.ino`，同一層的 `src` 資料夾需保留 `WaitPlayer.h` 和 `WaitFrames.h`。保留原專案，方便還原。
5. 關閉 `Start.cmd`、序列埠監控視窗和繪圖器。沿用[已成功的開發板、程式庫和連接埠設定](setup.md)。觸控版另需[觸控接線與程式庫](touch.md)。按「驗證」，成功後按「上傳」。

## 確認畫面切換

| 操作 | 預期結果 |
|---|---|
| 僅供電，暫不啟動傳送程式 | 動畫循環播放。觸控版保留底部的校正提示或頁碼 |
| 開啟 `Start.cmd`，收到第一筆有效的八欄資料 | 動畫停止，完整重畫目前的監控頁並顯示 `LIVE` |
| 按 Ctrl+C 停止傳送，保持供電 | 距離最後一筆有效資料超過 5 秒，回到 `WAIT USB` 並從第一幀播放 |
| 重新啟動傳送程式 | 恢復即時監控。觸控版仍可滑動切頁 |

## 換圖與排查

- **換圖**　重新轉檔並燒錄。如果已修改過工具匯出的韌體，可只替換同一版本的 `src/WaitFrames.h`。這個檔案含有畫面資料，分享原始碼前請確認素材可以公開。
- **沒有動畫**　確認開啟的是 ZIP 內名稱含 `GIF` 的專案。直接燒錄儲存庫中原有的兩份 `.ino` 會保留靜態待機。若傳送程式在背景執行，螢幕會很快進入 `LIVE`。
- **畫面偏小或編譯提示程式過大**　工具保留長寬比，最高 168 px，超過 512 KiB 的動畫資料會自動縮小。可縮短片段或降低幀率，讓每幀保留更多像素。若仍超出應用程式分區，降低輸出寬度再轉一次。最終用量以 Arduino IDE 編譯結果為準。
- **停在 WAIT USB**　關閉其他占用 COM 埠的程式，再依[連線排查指南](issues.md)檢查序列埠與資料來源。

## 維護與測試

工具會在匯出的專案啟用 `PULSESENSE_WAIT_GIF`。瀏覽器先合成 GIF 各幀，再把顯示時間及按列壓縮的 RGB565 像素寫入 `WaitFrames.h`。[播放器](../firmware/WaitPlayer.h) 每輪主迴圈最多繪製 8 行，讓韌體有機會處理序列埠、心跳及觸控。播放時間由 `millis()` 控制，實際更新速度受 SPI 傳輸影響。

修改兩份韌體或播放器後，在儲存庫根目錄執行下列指令，將程式同步至可單獨下載的 HTML 並跑測試。

```bash
python tools/sync_wait_usb.py
python -m unittest discover -s tests -v
```

同步檢查只需 Python。匯出測試另用 Node.js 18 以上及 g++，從合成 GIF 產生兩個 ZIP，再以桌面模擬的 LCD 和序列埠檢查像素、幀長、逾時、重連與計時器回繞。實際板端編譯、顯示效果及觸控反應仍需用硬體確認。
