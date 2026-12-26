# Judge guide

[繁體中文](CHALLENGE.md) · [Home](../README.en.md) · [Measurements and validation](ADAPTIVE.md)

## First run

1. On the main display, create a challenge. For a demo use **Open judge window**. For independent judging, connect two Windows 11 x64 machines to a trusted LAN. Select **Local Wi-Fi**. Start a separately checked copy of `JUDGE.bat` on the judge computer and paste the private invitation. A QR link also works, but its web code comes from the display.
2. Keep the answer private. For drainage, search for `SWD4061772` and `SWD7061807`, add the links and set 27% and 3%. Choose rainfall or an HKO snapshot. For leaks, try `W29317`, `W14129` and `W31107`. Pins and per-link severities can span districts.
3. Set availability and noise independently. Start with 100% and 1×. Then try 99% availability. One missing station can leave two links unobserved even when the predicted set later matches the answer.
4. Select **Seal answer**. Keep the judge window open. On the display select **Standard inspection**. Inspect the evidence trail for the requests, readings, changing probabilities and costs. Pausing preserves request order.
5. The observer exits and the judge saves the signed lock. Once the forecast is sealed, preview the 30-minute hydraulic impact and the intervention alternatives. The flood view keeps the map and camera. The left panel summarises impact and the right panel shows measurement evidence.
6. On the judge device, use **Save receipt** and retain that JSON independently. Select **Reveal answer**. Inspect hits, misses, false alarms and estimated position errors. Applying an intervention and rechecking the simulated network require a verified opening.

## Watch the model choose its inspections

Try **37% availability and 1.5× noise**. Press **Standard inspection** again. The panel reports what the instruments returned. Compare these estimates with the sealed settings after the reveal.

- **Responding** counts stations. **Network reach** counts responding links and their immediate neighbours. A nearby signal can guide a visit. It cannot establish a fault.
- **Estimated noise** comes from the first readings and can differ slightly from the judge's chosen setting. Compare runs with similar availability and different spatial coverage.
- Open an evidence entry to see the local strategy, assignments across hydraulic groups, changes of strategy, mean lag and number of distinct epochs. Buffered duplicates count once. The change proxy includes real changes in water flow.
- **Mobile inspection** means a link missed the first survey. A hydraulic change at responding stations can prompt an independent measurement there. The cap is three visits per link. The 24 mobile readings count toward the overall 204 actions.
- Graph scores order inspections. The **Model selection** page in the PDF summarises the decisions. The verification bundle includes every step in `Decisions.jsonl`.

## Find silent stations

After the first valid regional readings arrive, choose **No reply** to toggle the missing stations. The number counts stations. Select a cluster to zoom in, then a slashed marker to inspect its ID and the dashed links it covers. Step through stations with the arrows. A station covers one or two links. Missing observations alone cannot establish a fault. The control disappears when all stations reply.

![A selected silent station, its links and navigation controls](quiet-station.png)

Right-drag or use two fingers to adjust the camera. Choose **2D** to separate nearby routes from above and **3D** to return to the same challenge. Noise settings of 1×, 1.5× and 2× affect the dispersion of readings. Availability controls which stations respond.

## What an inconclusive result means

Missing readings are unknown. The display gives the number of silent stations and affected links. An interrupted stream leaves unfinished checks. Zero availability yields no diagnosis or flow forecast.

A repeated local check appears by link ID if the negative reading still fails the weak-fault exclusion test after three visits. For a full-network conclusion, the joint confidence must reach 95% and the modelled risk of a miss must be at most 0.5%. Independent confirmation, consistency, negative controls and the inspection budget still apply. No full-network probability is shown for incomplete coverage.

A green check after reveal means every fault ID matches, with no extras. A green shield means the study also accepts the diagnosis as conclusive. The recorded fields are `matched` and `exact` respectively.

## Controls

Try 0% availability. The observer must abstain. Under **Private setup**, **Swap readings** grades against A while measuring B, with a separate B comparison after reveal. **Change after scan** and **Repeat unchanged** apply the same change detector. Small changes can go undetected. The paired controls use full availability and standard noise.

## Independent replay

Download the PDF and verification ZIP. Extract a trusted bundle and drop your saved `TIDE-lock-*.json` on `Verify.bat`. For untrusted evidence use a checked copy of the matching application and your independently stored receipt. Substitute the example paths below.

```powershell
.\runtime\python\python.exe -I -B -X utf8 -m blind_verify C:\Evidence --receipt C:\Judge\receipt.json
```

PASS means the signatures, order, instrument requests, replay, reconstructed readings, sealed forecast summary and grade agree. Check `exact` for diagnostic success. Reopening a forecast in the full application separately recomputes hydraulics. Retain the original judge receipt rather than relying on a later copy from the main display.

## Trust and storage

Pairing uses unencrypted HTTP. Use a trusted private LAN. One-device demonstrations and code served by the display cannot independently establish trust in the host or the application. Session signatures bind keys without proving personal identity or wall-clock time. The standard Windows AppContainer has a limited public file tree, no added capabilities and a one-process job limit.

The observer receives numeric packets. It can infer availability or dispersion from those readings. After reveal, the public records contain the answer, instrument settings and random seed. Clear the local judge session after saving evidence. This does not delete previously opened display records. HKO refresh requires a deliberate network request.
