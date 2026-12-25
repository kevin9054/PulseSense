# 資料來源與複現指令

[研究報告](../docs/research.md) · [硬體操作](../docs/setup.md)

## 可重現的分析

在儲存庫根目錄用 Python 3.12 執行。原分析使用 CPython 3.12.16，在固定輸入下可逐位元組核對結果。可在其他 Python 版本執行，但亂數工具與浮點運算版本差異可能影響結果。

```bash
python -m unittest discover -s tests -v
python -m research.experiment
python -m research.verify
python -m research.cost_summary
python -m research.demo --open
```

- experiment 在 `local/reproduction/` 建立五份 CSV。verify 在暫存目錄另跑一次，比對下面五份已提交的表。兩者都只讀取已經記錄的 worker 資料。
- 測試預設使用 Python 標準函式庫。有 g++ 時，另編譯含原始 Arduino 程式的桌面測試替身，送入 601 組有效封包及多種錯誤輸入，檢查回讀、心跳和逾時。沒有 g++ 時這項會跳過。
- demo 從同一套程式取得讀取時刻，產生本機 HTML，不必上網。若修改演算法或資料，請先檢查新結果，再以 `python -m research.figure` 從已提交的 summary 表與對應種子重新產生首頁圖。

| 表格 | 每列代表什麼 |
|---|---|
| [summary.csv](summary.csv) | 150 條合成紀錄的總計，或單條 worker 紀錄的比較，按策略與訊號分類 |
| [scenarios.csv](scenarios.csv) | 個別情境的 30 條紀錄按策略、訊號加總 |
| [pairs.csv](pairs.csv) | 每個情境和種子的讀取預算、adaptive 減 matched 的配對差 |
| [intervals.csv](intervals.csv) | 各項配對差的平均和 95% 分層 bootstrap 區間 |
| [sensitivity.csv](sensitivity.csv) | 關閉單點偏移後，其他條件及亂數序列相同的合成實驗 |

**欄位**　ticks 為參考點數，reads 為取得樣本的次數，frames 是傳送幀數。payload_bytes 包含 LF，saved_pct 與同情境的 fixed1 比較。這些欄位在每個 signal 上重複，勿跨欄位加總。mae、rmse、peak_loss 的單位依訊號為 °C 或百分點。short_events 為持續不到三個刻度的事件數。miss_pct 為 missed / events 乘 100。detected_p95_s 僅含成功偵測者。空白代表沒有可計算的分母或延遲。

## 兩個需要重新量測的實驗

[worker.csv](../data/worker.csv) 是 300 筆 Linux 程序使用率實測。wall_ms 是觀測窗長度、target_pct 是刻意設定的負載，cpu_load 是實際程序 CPU 時間除以經過時間再乘 100。重跑約五分鐘，會刻意讓一個執行緒產生高低負載。此指令在新路徑寫檔，不覆寫原始紀錄。

```bash
python -m research.worker --seconds 300 --out local/worker.csv
```

[cost.csv](cost.csv) 是 180 秒、五個程序共 558 次 Linux 虛擬序列傳送的原始觀測。tick 是排定秒數，source_tick 來自模擬 CSV，next_s 為預定下次間隔，bytes 是封包長度，work_us 和 cpu_us 分別是該次讀取、排程、送出工作的經過時間與程序 CPU 時間，rss_kib 是該時刻的歷史峰值。skew 為兩個刻度不同的次數。此實驗需要 Linux、psutil 與 PTY，無需 ESP32。

```bash
python -m pip install psutil==7.2.2
python -m research.cost --seconds 180 --out local/cost.csv
python -m research.cost_summary local/cost.csv
```

重新量測的數值會隨主機與排程改變。上述兩項實測均未讀取個人 LHM 原始日誌。若要對自己的 Windows 資料進行相同策略評分，請依[擷取操作](../docs/setup.md)產生獨立結果。
