# Opening the local demo / 開啟本機示範

If the browser reports that `127.0.0.1` refused the connection, start with the
terminal that runs TIDE. A saved local URL works only while that server is
running at that address. This page applies to the **Virtual City** edition.
For the Hong Kong edition, use its own launcher and printed URL.

若瀏覽器顯示 `127.0.0.1` 拒絕連線，請先查看啟動 TIDE 的命令視窗。
本機網址只會在對應服務仍然運行時有效。這份說明適用於**虛擬城市版**；
香港版請使用該版本的啟動器及其顯示的網址。

For the separate source-build frontend, see [play the development preview](RENDERER-STARTUP.md#play-the-built-preview).
原始碼建置的網頁另見[開發預覽啟動方式](RENDERER-STARTUP.md#play-the-built-preview)。

## Start and keep running / 啟動並保持運行

From the extracted `virtual-city` folder, run:

```powershell
.\START-EN.bat --port 0
```

For Traditional Chinese, use `START.bat --port 0`. Leave that terminal open and
copy the **complete URL printed by this launch**, including its port, into
Chrome or Edge on the same computer. The port can change after a restart.
Use this new URL instead of an old bookmark or a link from a previous session.

在解壓後的 `virtual-city` 資料夾執行 `START.bat --port 0`。
保留命令視窗，將**這次啟動顯示的完整網址**（包括連接埠）複製到同一台電腦的
Chrome 或 Edge。重新啟動後連接埠可能不同，請勿沿用上次的書籤或網址。

The first launch verifies and extracts the included runtime. Wait for it to
finish. If the launcher reports an error and stops, use that message to resolve
the startup failure; refreshing a browser cannot restart the server. Keep the
whole extracted package together in a writable folder.

首次啟動會核對並解壓內附的執行環境，請等待完成。若啟動器顯示錯誤後停止，
請依照命令視窗的訊息處理；重新整理瀏覽器不會重啟服務。
請將完整解壓的檔案保留在可寫入的資料夾內。

## Test startup separately / 單獨測試啟動

```powershell
.\START-EN.bat --check --port 0
```

This starts a temporary local server, checks the bundled web assets and initial
public data, prints `PASS`, and **stops the server**. Its URL is not a continuing
demo. After a successful check, run the normal command above without `--check`.
The check does not certify rendering, GPU acceleration or physical accuracy.

這個指令會啟動暫時的本機服務、檢查網頁檔案及初始公開資料，顯示 `PASS` 後
**停止服務**。檢查時的網址不能當作持續運行的示範。
檢查成功後，請使用上方不含 `--check` 的一般啟動指令。
這項檢查不能證明畫面渲染、GPU 加速或物理準確度。

## Another window or another device / 其他視窗或裝置

- **Busy port:** the default launch can choose another port automatically.
  An explicitly requested busy port stops with an error. `--port 0` requests
  an available port; use the URL it prints.
- **Another computer or phone:** `127.0.0.1` always refers to the device opening
  the link. For a trusted local network, start the app with `--lan` and use the
  application's pairing controls to obtain the device link.
- **After closing TIDE:** launch it again and use its new URL. Closing the
  browser tab alone does not stop the server; closing the terminal or pressing
  `Ctrl+C` does.

- **連接埠被佔用：**預設啟動可以自動改用其他連接埠；明確指定已被佔用的
  連接埠則會報錯並停止。`--port 0` 會選擇可用連接埠，請使用顯示的新網址。
- **其他電腦或手機：**`127.0.0.1` 指向開啟網址的裝置本身。
  若要在信任的區域網路配對，請以 `--lan` 啟動，再使用應用程式的配對操作取得裝置連結。
- **關閉 TIDE 後：**重新啟動並使用新網址。只關閉瀏覽器分頁不會停止服務；
  關閉命令視窗或按 `Ctrl+C` 則會停止。

[Quick start / 快速開始](../README.en.md#quick-start) ·
[開發與驗證 / Development checks](VALIDATION.md)
