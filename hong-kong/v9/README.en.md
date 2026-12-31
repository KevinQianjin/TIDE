# TIDE HK V9 · Blind drainage diagnosis and overflow forecasts

[繁體中文](README.md) · **English** · [Methods and results](RESULTS.en.md) · [Machine-readable evidence](results/)

V9 uses the local measurement and the hydraulic response already observed in the same drainage component to estimate **how severely an already confirmed link is blocked**. The 30-minute preview uses that estimate before the judge opens the answers. It preserves the original findings, proof, visit order and scores. A full installation can recompute each signed forecast frame.

**Recovery at silent stations stayed at 8.56% on paired cases, short of the 12% target.** The measured gains concern severity and simulated routing. Drainage geometry comes from Hong Kong Drainage Services Department records. Stations, outages, readings and obstructions are synthetic. The findings apply to this simulation and do not establish performance for real flood warnings.

## Run on Windows

Keep this source directory complete and retain the original file bytes. You need 64-bit Windows, PowerShell, Windows AppContainer support and the [original TIDE Hong Kong V6 ZIP](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v6.0.0/TIDE-Hong-Kong-v6-Windows-x64.zip). It supplies the published runtime, maps, physics assets and interface. Leave the ZIP compressed. Existing installations remain separate.

Open PowerShell in `hong-kong\v9` and set the path to the downloaded ZIP. The default build creates a new `TIDE-HK-v9` directory. It stops if the destination already exists.

```powershell
$base = 'C:\Downloads\TIDE-Hong-Kong-v6-Windows-x64.zip'
.\Build-V9.ps1 -BaseZip $base
.\TIDE-HK-v9\TIDE-V9.bat
```

The build runs offline. It checks the archive and source hashes, reconstructs the hydraulic response table from public inputs, verifies the installation and observer fingerprint, then runs 21 offline tests. To verify inputs alone, use `.\Build-V9.ps1 -BaseZip $base -VerifyOnly`. This skips installation, table reconstruction and launch tests.

| Task | Command in the new installation |
|---|---|
| Open the operator map | `TIDE-V9.bat` |
| Start a separate judge workstation | `TIDE-V9-JUDGE.bat` |
| Check installed files and run 21 offline tests | `VERIFY-V9.bat` |
| Replay a complete, opened challenge | `REPLAY-V9.bat "challenge folder"` |
| Also compare an independent judge receipt | `REPLAY-V9.bat "challenge folder" "receipt.json"` |

Select storm drains, place the challenge on mapped links and choose availability, noise and rainfall. Start the inspection. Once the AI locks its findings and the judge acknowledges the receipt, preview the forecast before revealing the setup. Unverified locations remain unknown. The operator does not need to choose an algorithm.

The local development copy retains its previous front end. This build uses the published V6 web assets. Some screen and console labels still refer to earlier versions. Check the version, `Central estimate ... True` and the observer digest from `VERIFY-V9.bat`. Water supply uses the original controller. This directory leaves the virtual city untouched.

## 3,456 fresh paired cases

| Metric | Paired reference | V9 |
|---|---:|---:|
| Blockages recovered at silent stations | 782 / 9,138 | 782 / 9,138 |
| Recall across all blockages | 47.72% | 47.72% |
| Matching location sets | 36.57% | 36.57% |
| Strict fully verified successes | 0 | 0 |
| Mean site visits per case | 11.068 | 11.068 |
| False positives | 0 | 0 |
| Mean absolute severity error on the 782 confirmed silent links | 0.6013 percentage points | **0.4565 percentage points** |

The conditional severity error fell **24.1%**. Of the 782 estimates, 555 improved, 203 worsened and 24 stayed the same. The original evidence still determines the official score.

| Reduction in absolute 30-minute spill error | 90 mm/h | 180 mm/h |
|---|---:|---:|
| Entire network in all 3,456 cases, including misses and fully silent components | **0.366%** | **0.285%** |
| Components with a confirmed silent blockage in 544 cases | 29.1% | 28.3% |

The [network-wide check](RESULTS.en.md#network-wide-effect) and the local comparison share the same synthetic hydraulic model. Only 544 cases had a confirmed blockage at a silent station, which limits the overall gain.

![Confirmed, linked but unconfirmed, and fully unresponsive components under scattered and clustered outages](results/coverage.en.svg)

## Check what the observer could see

Run `.\TIDE-HK-v9\runtime\python\python.exe -I -B Check-Results.py` in this source folder to check the published hashes, group totals, gates and reported arithmetic offline. This checks consistency of the published evidence. Use the replay or independent draw in a full installation to test the model itself.

- The judge holds the setup and answers. The isolated process receives the public network type, fixed public models and permitted integer measurement packets. It can infer signal quality and which stations responded.
- The 1×, 1.5× and 2× noise regimes, 0.999 posterior gate, 4.75 independent contrast, protected inspection prefix and per-case resource checks remain in force. Uncertain findings receive no recovery credit.
- Inspect the [frozen protocol](results/locked.json), [qualification gate](results/qualification.json), [fresh results](results/fresh.json) and [resource and coverage breakdown](results/findings.json). The [replication guide](RESULTS.en.md#replication) launches a new private draw in a built installation. This source directory excludes the original private draws, answers, individual readings and room records.

Observer SHA-256 `f4479808adec768e06ca6389425b6f8a848df29be7810e31c59e16c05808dc29`

Base ZIP SHA-256 `69a98f5ec3b856741075224395abc183679044edfbf8b5409d805af914a9d619`

[Drainage records](https://data.gov.hk/en-data/dataset/hk-dsd-dsd_psi_1-drainage-record) · [Data sources and scope](../docs/SOURCES.md) · [Hong Kong edition](../README.en.md)
