# TIDE

[繁體中文](README.md) · **English**

Hide leaks and blockages in a 3D harbour city. Watch the AI track them down using sensor readings alone. Scrub through the next 30 minutes to see how much flooding a repair could prevent.

![A harbour at dusk, a district scan, three leaks and a verified repair](docs/media/inspection-en.gif)

## Quick start

**Windows x64** · [Download ZIP](https://github.com/KevinQianjin/TIDE/archive/refs/heads/main.zip)

Extract the ZIP, run **`START-EN.bat`** and keep the terminal open. The bundled runtime works offline. Use Chrome or Edge with WebGL 2. To request the high-performance GPU, run `START-RTX.bat --lang en`.

| Flood forecast and clearance | Around the harbour |
| :---: | :---: |
| ![Overflow at D10, the forecast timeline and the street after clearance](docs/media/storm-en.gif) | ![A ferry at dusk, a bus kicking up spray and a pedestrian with an umbrella](docs/media/city.gif) |

## Try these scenes

- **Supply** — Set `J03` to Small, `J07` to Medium and `J11` to Large. Set demand to `112%`. Select **Start AI check**, then click a red marker for a street-level view.
- **Drains** — Set rain to `140 mm/h` across all areas and blockage at `D10` to `82%`. Run the check, compare options and select **Clear & verify**.
- **Explore** — Press `P` to follow a bus, ferry or pedestrian. Press `H` to hide the controls. Use the clock to change the time of day.

TIDE builds on [BLACK BOX](https://github.com/RioluMeltan/MTTWorldModel). The city and sensor readings are synthetic. Do not use these simulations for real flood warnings.

[Development and checks](docs/VALIDATION.md) · [MIT license](LICENSE) · [Credits](licenses/README.md)
