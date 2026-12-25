# 開發與驗證 · Development and checks

## 本機啟動 · Local launch

Use a writable folder on Windows 10 or 11 x64 with Windows PowerShell, `tar.exe` and a WebGL 2 browser. Extract the whole archive. `START.bat` opens Traditional Chinese and `START-EN.bat` opens English. For a dedicated Chrome or Edge window that requests the high-performance GPU, use `START-RTX.bat` or `START-RTX.bat --lang en`. The actual adapter depends on the system.

首次啟動會驗證及解壓隨附的 Python 與相依套件。預設只開放本機。連接埠被佔用時可執行 `START.bat --port 0`。關閉命令視窗或按 Ctrl+C 即可停止。

## 驗證 · Verification

Run these in the repository root. Only the optional browser tests and frontend development require Node.js.

| Command | Purpose |
| --- | --- |
| `START.bat --check --port 0` | Prepare the offline runtime, test the local server and exit. |
| `START-RTX.bat --check --port 0` | Report the active WebGL 2 adapter as well. |
| `VERIFY.bat` | Check bundled dependencies, run the Python tests, verify the original board model and check its report. The first run builds three reference tables locally. |
| `SERVICE.bat` | Replay the synthetic water scenarios and check whether identical observations give identical decisions across hidden setups. |

## 原始碼 · From source

The browser build is included. To rebuild it, use Node.js 22.12+ and npm in `frontend/`.

```sh
npm ci
npm run check
npm test
npm run build
```

For a Python development environment, activate a virtual environment with Python 3.11+ and run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
cd app
python -m harbour.server --open --lang en
```

## 模擬範圍 · What is simulated

[Supply](../app/harbour/supply.py) and [drainage](../app/harbour/flood/dispatch.py) use separate physical models. The operator chooses the hidden scenario. The [decision process](../app/harbour/decision.py) receives sensor responses, selects inspections and can report uncertainty. The city displays the predicted outcome before the operator confirms an intervention. A fresh check then measures the simulated result.

The [recorded trials](../reports/) and [board benchmark](../app/docs/RESULTS.md) describe different tasks. The city, weather and sensors are synthetic. No municipal telemetry or live weather feed is involved.
