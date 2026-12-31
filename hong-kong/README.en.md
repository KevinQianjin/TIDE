# TIDE Hong Kong

[繁體中文](README.md) · **English** · [Compare editions](../README.en.md) · [Data sources](docs/SOURCES.md)

**[Download V9 for Windows x64 · 523 MB](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/TIDE-Hong-Kong-v9-Windows-x64.zip)** · [Release notes](https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v9.0.0) · [SHA-256](https://github.com/KevinQianjin/TIDE/releases/download/hong-kong-v9.0.0/SHA256SUMS.txt)

Extract the entire ZIP to a short, writable path. Double-click `TIDE-HK-v9\TIDE-V9.bat`. The download includes the maps, data and runtime. No separate V6 installation is needed. Use Windows 11 x64 with AppContainer support and a WebGL 2 browser.

![Victoria Harbour and Central, with drainage, flood forecasts and leak localisation](v6/docs/hong-kong.gif)

## Try a challenge

1. Open `TIDE-V9-JUDGE.bat`. Pick several drainage segments, set the blockage at each site and choose the rainfall and station availability.
2. Seal the case and watch the model choose where to inspect. After it locks its answer, preview the next 30 minutes of flooding. Reveal the case and check the result.
3. Run `VERIFY-V9.bat` to check the installation and run 21 offline tests. Some labels in the shared interface still say V6.

## Versions and development

| Goal | Start here |
| --- | --- |
| Review V9 severity estimation and overflow forecasts | [V9 source and build](v9/README.en.md) · [Evaluation](v9/RESULTS.en.md) · [Published data](v9/results/) |
| Reproduce the V6 supply and drainage baseline | [V6 source](v6/README.en.md) · [Judge guide](v6/docs/CHALLENGE.en.md) · [V6 release](https://github.com/KevinQianjin/TIDE/releases/tag/hong-kong-v6.0.0) |
| Check hydraulic behaviour | [Analytical routing and input checks](v6/docs/DEVELOPMENT-CHECKS.md) · [Constant-inflow controls](v6/docs/CONSTANT-CONTROLS.md) |
| Check map provenance and usage rights | [Source list](v6/data/sources.csv) · [Model assumptions](v6/docs/SOURCES.md) · [Licences](v6/licenses/README.md) |

To build V9 from source, follow the [build guide](v9/README.en.md) with the original V6 ZIP still compressed. Running `v6\START.bat` launches V6.

V9 improved severity estimates for confirmed blockages at silent stations. Recovery at silent stations remained **8.56%**. See [results and limits](v9/RESULTS.en.md). Hong Kong maps and drainage geometry come from public records. Water supply routes are inferred. Faults, sensor readings and hydraulic results are synthetic and intended for research and demonstration.
