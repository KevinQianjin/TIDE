# 開發指南 · Contributing to TIDE

[繁體中文首頁](README.md) · [English home](README.en.md)

## 找到對應版本 · Choose the edition

| 開發內容 / Work | 程式 / Source | 驗證 / Checks |
| --- | --- | --- |
| 香港 V9 失聯管段及溢流 / Silent stations and overflow | [V9](hong-kong/v9/) · [建置](hong-kong/v9/README.md) · [Build](hong-kong/v9/README.en.md) | [Tests](hong-kong/v9/tests/) · [Results](hong-kong/v9/RESULTS.en.md) |
| 香港 V6 供排水基線與水力對照 / Baseline and hydraulics | [App](hong-kong/v6/app/) · [UI](hong-kong/v6/ui/) · [Tools](hong-kong/v6/tools/) | [Tests](hong-kong/v6/tests/) · [Developer checks](hong-kong/v6/docs/DEVELOPMENT-CHECKS.md) |
| 虛擬城市 / Virtual City | [Model](virtual-city/app/) · [3D scene](virtual-city/frontend/src/scene/) · [Experiments](virtual-city/experiments/) | [Tests](virtual-city/tests/) · [Validation](virtual-city/docs/VALIDATION.md) · [Reports](virtual-city/reports/) |

## 路徑變更 · Path changes

| 舊路徑 / Previous checkout | 新路徑 / Current checkout |
| --- | --- |
| `hong-kong/{app,data,docs,licenses,native,reports,tests,tools,ui,web}/` | `hong-kong/v6/` 下的同名資料夾 / Same directory under `hong-kong/v6/` |
| `hong-kong/START.bat`, `JUDGE.bat`, `VERIFY.bat`, `GET-ASSETS.cmd` | [`hong-kong/v6/`](hong-kong/v6/) |
| `hong-kong/v9/` | 原位置 / Unchanged |
| `virtual-city/{FLOOD,MAPS,REPRODUCE,RESEARCH,SERVICE}.bat` | [`virtual-city/experiments/`](virtual-city/experiments/README.md) |
| `virtual-city/INSTALL.bat` | [`virtual-city/scripts/INSTALL.bat`](virtual-city/scripts/INSTALL.bat) |

舊分支同步後，請檢查新加的香港版檔案、指令與工作目錄。新檔可能仍留在舊路徑。已發佈的 ZIP 保留原來的目錄結構。

After updating an older branch, check new files, commands and working directories. Git may leave newly added files at their old paths. Published ZIPs keep their original layouts.

## 提交前 · Before opening a pull request

在 Git 工作目錄根部執行以下檢查。需要 Git 和 Python 3.10 或以上，無需下載城市資產。新檔案需已加入 Git 索引。

Run from a Git checkout using Git and Python 3.10 or newer. The check reads tracked paths, including staged additions, and current working files. It needs no downloaded city assets.

```sh
python -B tools/check_layout.py
git diff --check
git diff --cached --check
```

- **香港版 / Hong Kong**　V6 依 [清單](hong-kong/v6/SHA256SUMS.txt) 還原及核對資產。V9 依 [建置鎖定檔](hong-kong/v9/V9-LOCK.json) 使用指定的 V6 原裝 ZIP。Keep published checksums and results intact. Report any new evaluation separately with its own inputs and scoring rules.
- **虛擬城市 / Virtual City**　一般驗證用 `virtual-city\VERIFY.bat`，重播方法見[實驗索引](virtual-city/experiments/README.md)。Use the replay that matches the policy being reviewed.
- **盲測 / Blind runs**　請勿提交封存答案、未揭曉情境、私人收據、執行紀錄或本機工作目錄。Keep judge inputs, private receipts and local runs outside commits. Share public aggregates and the checks you ran in the pull request.
