# TIDE Hong Kong v6 · Judge guide

[繁體中文](CHALLENGE.md) · [Home](../README.en.md) · [Model and evaluation](V6.en.md) · [Results](v6-results.html#en)

## Run a challenge

### 1　Pair the judge with the display

Start [START.bat](../START.bat) on the display computer. Select **Storm drains** or **Water supply**, then **Create challenge**.

| Setting | Display | Judge |
| --- | --- | --- |
| Local demo | Select **Open judge window** | Set the case in the new window. Keep it off the projector |
| Independent judging | Select **Local Wi-Fi** and share the invitation privately | Start a separately checked copy of [JUDGE.bat](../JUDGE.bat) on a second Windows 11 x64 computer and paste the complete link |
| Phone demo | Show the pairing code on a trusted private network | Scan the code. The display provides the web application |

Pairing uses unencrypted HTTP. Use a trusted private network. Two computers with separate copies of the application give the judge independent custody of the settings and receipt.

### 2　Set a private case

Select an existing route on the map, or search for a link and press the plus button. Choose 0–96 sites across districts and set a separate 1–100% severity for each one. Use 2D for close selection, then right-drag or use two fingers to inspect the 3D map.

- **Storm drains**. Try `SWD4061772` and `SWD7061807` at 27% and 3%. Set 90 mm/h, then try local rain cells or a Hong Kong Observatory snapshot.
- **Water supply**. Try `W14129`, `W29317` and `W31107` at 27%, 3% and 82%. The supply graph follows roads. Set demand on the judge device.
- **Sensors**. Start with 100% availability and standard 1× noise. Try 37% and 1.5× next, then 2× for a harder case. Availability determines how many stations respond. The noise multiplier changes the random measurement error.

### 3　Watch the investigation

Select **Seal & start inspection** and keep the judge page open. The display automatically runs the standard inspection. A start failure leaves a **Standard inspection** retry button. The observer selects its own acquisition policy.

| Display | Interpretation |
| --- | --- |
| Purple marker and right panel | Current request, reason and sample timing. Select the link identifier to see its location |
| Estimated faults | A 90% posterior interval calculated from accepted readings. A dash means there is no estimate yet. In a partial scan it covers responding areas plus confirmed mobile findings |
| Confirmed | A direct measurement passed the evidence threshold. The judge has yet to open the answer |
| Responding and estimated noise | Values inferred from returned packets. The judge's settings appear only after opening |
| Evidence trail | Inspect measurements, probability changes, costs, prospective mobile visits and the reason for the next step |

Choose 1×, 2×, 5×, 10× or **Max**. The speed changes only the delay between steps. Readings, validation and costs stay the same. Pause and resume as needed. Select **No reply** to open a cluster, then inspect its striped symbols. Each station covers one or two links.

![An active inspection with the current request, measured evidence and visit count](v6-active-en.png)

### 4　Inspect the forecast before opening the answer

The isolated observer exits after locking the diagnosis. The judge device receives a signed record. The forecast uses only submitted evidence and measured findings. Drainage forecasts keep the current map and show 30 minutes of simulated inundation. Impact and interventions appear on the left, evidence on the right. The supply view opens a leak forecast. Previewing work preserves the score.

On the judge device select **Save receipt**, retain `TIDE-lock-*.json` independently, then **Reveal answer**. This releases the case to the local display records and the verification bundle.

- The **Exact match** shield means the complete set was correct and the pre-reveal evidence met the network-wide thresholds.
- A green **All faults found** check means all faults were found with no false positives, but the evidence was incomplete. Strict scoring counts this as a failure.
- Misses, false alarms and inconclusive decisions stay in the record. The position error uses the original estimated and submitted coordinates. The display snaps markers to their own links.
- An opening that cannot reproduce the readings cannot earn a successful grade. With no readings there is no network-wide clearance or hydraulic forecast.

After a verified opening, select **Apply & recheck**. The simulator applies the recommended work and orders a fresh inspection using new readings. If expected benefit is too small, the recommendation is to keep monitoring. Use **Replay inspections** to step through the original diagnosis.

## Three useful controls

| Set up | What to check |
| --- | --- |
| 0% availability | No readings, no positive finding and no all-clear |
| Compare 99% and 37% availability | Nearby responses can guide an extra paid visit. A large continuous gap can leave no usable signal |
| Swap the reading source in the private setup | Set different cases A and B. Sensors measure B while the primary grade compares against A. Inspect the separate B comparison after reveal |

**Change after scan** and **Repeat unchanged** use the same change detector. The meter controller compares the two sweeps and forwards one unchanged packet to the standard observer. Both sweeps count toward cost. The observer never receives the judge's choice. Small changes may go undetected. These controls and the source swap use full coverage and standard noise.

## Independent replay

Download the PDF and verification ZIP. Extract a trusted bundle and drop your saved `TIDE-lock-*.json` on `Verify.bat`. For untrusted evidence use a checked copy of the matching application and your independently stored receipt. Substitute the example paths below.

```powershell
.\runtime\python\python.exe -I -B -X utf8 -m blind_verify C:\Evidence --receipt C:\Judge\receipt.json
```

PASS means the signatures, order, instrument requests, replay, reconstructed readings, sealed forecast summary and grade agree. Check `exact` for diagnostic success. Reopening a forecast in the full application separately recomputes hydraulics. Use the receipt saved on the judge device at the time of the challenge.

## Trust and storage

One-device demonstrations and code served by the display cannot independently establish trust in the host or the application. Session signatures bind keys without proving personal identity or wall-clock time. The standard Windows AppContainer has a limited public file tree, no added capabilities and a one-process job limit.

The observer knows the public network type, topology, instrument specification and model. Its standard input accepts only integer observations. The judge's weather, rain cells, demand, fault count, locations, severities, availability, noise setting and seed are withheld. Availability or noise may be inferred from the readings. After reveal, the public records contain the answer, instrument settings and random seed. Clear the local judge session after saving evidence. This does not delete previously opened display records. HKO refresh requires a deliberate network request.
