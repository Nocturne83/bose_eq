# Hardware test results

Device: Bose QC Ultra Headphones (2nd Gen), colour Driftwood Sand, Windows product ID `PID&4082`
Firmware: 10.12.14+gde0210e (bosectl was tested on 8.2.20)
PC: Windows 11 Enterprise, Intel Core i7-1355U, Windows Python from PowerShell (not WSL)
Connection: Bluetooth RFCOMM, channel 2, Python standard library only

## 2 November 2026 – read test (`connection_test.py`)

Result: 7 of 7 answered.

| Question | Address | Reply | Decoded |
| --- | --- | --- | --- |
| Product name | 1.2 | `00 53 75 69 27 73 20 51 43 20 55 6c 74 72 61 20 49 49` | Sui's QC Ultra II (user-set name) |
| Firmware | 0.5 | ASCII | 10.12.14+gde0210e |
| Battery | 2.2 | `1e ff ff 00` | 30% |
| Current mode | 31.3 | `01` | Aware |
| Noise cancelling | 1.5 | `0b 0a 03` | level 10 of 10, where 0 = most cancelling |
| EQ | 1.7 | `f6 0a 02 00 f6 0a 05 01 f6 0a 02 02` | 3 bands, range −10 to +10: Bass +2, Mid +5, Treble +2 |
| Voice prompts | 1.3 | `41 00 00 81 02 00 00` | off, US English (confirmed by owner) |

## 2 November 2026 – write test (`write_test.py`)

Result: mode change works, EQ change works, settings restored.

| Action | Command | Reply |
| --- | --- | --- |
| Mode Aware → Quiet | START 31.3 `00 00` | RESULT `1f 03 06 01 00` |
| Bass +2 → +3 | SETGET 1.7 `03 00` | STATUS with full EQ, Bass +3 |
| Mode back to Aware | START 31.3 `01 00` | RESULT `1f 03 06 01 01` |
| Bass back to +2 | SETGET 1.7 `02 00` | STATUS with full EQ, Bass +2 |

No Bose cloud login was needed.

## 14 December 2026 – listening test (`listen_test.py`)

Start state: Quiet, live level 0, spatial off, wind off, ANC on, EQ Bass +5 / Mid +2 / Treble +4 (owner changed the EQ in the Bose app since 2 Nov). Voice prompts are off, so no announcements played (expected).

| Step | Written and read back | Heard |
| --- | --- | --- |
| 1 Quiet | yes | "Background noise gone" (already in Quiet: no real change) |
| 2 Aware | yes | "Hear background noise": **mode switch audible** |
| 3 Aware + live level 0 (max cancelling) | yes | "Not much change?": **not applied in Aware** |
| 4 Spatial head tracking (Aware) | yes | "It's quiet, music quality is good": inconclusive |
| 5 EQ Bass +10 / Treble −10 | yes | "Not sure": inconclusive |

Restored: YES.

Conclusions so far:
- Mode switching works audibly from Windows.
- Live register [31.10] is stored but does not seem to apply in the Aware preset on firmware 10.12.
- EQ and spatial need an A/B test (`ab_test.py`) to judge by ear.

### Second run, same day

| Step | Heard |
| --- | --- |
| 1 Quiet | "No audible background noises" |
| 2 Aware | "Hear background noises": mode switch audible again |
| 3 Aware + live level 0 | "No audible difference": confirmed, not applied |
| 4 Spatial head tracking (same level 0 sent again) | "Background noise barely audible, seems to be some effect": possibly the level applied on the second write |
| 5 EQ Bass +10 / Treble −10 | "**Yes, lots of bass, almost no treble**": **EQ change audible** |

Updated conclusions: mode and EQ changes are audible. The live noise level may need a second write or a combined change; `ab_test.py` sections D and E test this.

## Not tested yet

Noise level 0–10, wind block, spatial audio and custom modes (all via AudioSettings 31.10 or ModeConfig 31.6), voice prompts on/off, shortcut button, auto-pause, multipoint.

## Design notes from the tests

- The device's noise scale is reversed (0 = most cancelling). Hush shows 10 = most cancelling and converts internally.
- The device reports the user's own name, not the model name. Show both (own name large, model name small).
