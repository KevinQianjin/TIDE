# Map guide review / 地圖操作審閱

This development proposal adds a bilingual guide in the display's existing
instruction panel and the judge's existing **Data and limitations** dialog.
It adds no permanent map-toolbar button. The direct 2D/3D toggle remains a
single action. The guide explains movement, zoom, rotation and precise selection;
it does not change challenge state or expose private setup information.

Keyboard users can focus **Map controls** and press Enter. Escape or Close
returns focus to that entry. In the judge view, closing the child guide leaves
the parent dialog open; closing the parent returns focus to its original entry.
The native modal scrolls on short screens so its final instruction remains
reachable. The shared dialog prevents a child's Escape event from propagating
through the React portal and closing its parent.

## Browser reproduction

From V6, build `node ui/bundle-blind.cjs --preview`, start an isolated server
with `--port 8909 --no-browser --test-records`, and run:

```powershell
$env:TIDE_TEST_PORT='8909'
$env:TIDE_PREVIEW='1'
$env:TIDE_BROWSER='C:\Program Files\Google\Chrome\Application\chrome.exe'
node tools/map_help.cjs
```

The test creates and pairs through the visible UI, checks English and Traditional
Chinese in both roles, checks keyboard opening and focus restoration, checks
dialog bounds and final-paragraph reachability, and checks the direct depth
toggle. It closes each challenge through authenticated operator cleanup.
Viewport emulation is not evidence of usability on physical touch devices.

## Screenshots

These screenshots show empty paired development challenges. No faults were
placed, and the display invitation link was absent before capture. They contain
no judge answers, credentials or private receipts. Short-screen images show the
initial scroll position; the remaining instructions are reached by scrolling.

| Surface | Desktop entry | Narrow entry | Desktop guide | Narrow guide |
| --- | --- | --- | --- | --- |
| Display | [Entry](map-guide/display-entry-desktop.png) | [Entry](map-guide/display-entry-mobile.png) | [Guide](map-guide/display-guide-desktop.png) | [Guide](map-guide/display-guide-mobile.png) |
| Judge | [Entry](map-guide/judge-entry-desktop.png) | [Entry](map-guide/judge-entry-mobile.png) | [Guide](map-guide/judge-guide-desktop.png) | [Guide](map-guide/judge-guide-mobile.png) |
