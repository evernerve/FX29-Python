# What the simulated sensor models

`lib/simulator.py` stands in for an FX29 on a Raspberry Pi. It is built from documents, not from measurements, and has never been compared with a real sensor.

## Sources

| Short name | Document | Used for |
|---|---|---|
| FX29 | [TE FX29 datasheet, rev. A5](https://www.mouser.com/datasheet/2/418/8/ENG_DS_FX29_A5-2497876.pdf) | Counts, ranges, address, response times |
| ZSC | [ZSC31014 datasheet, rev. 1.64](https://www.mouser.com/datasheet/2/464/zmdi_zsc31014_data_sheet-940765.pdf) | Status bits, commands, EEPROM, start-up |
| TE note | TE "Changing I2C Slave Address" application note, 04/2019 | Address-change sequence |

The two datasheets were read as extracted text, without their diagrams or the last part of the ZSC datasheet. The TE note was read in full. It is written for TE's digital **pressure** sensors (MS45x5DO and others) and does not list the FX29.

**The FX29 datasheet does not name its signal conditioner.** ZSC31014 is an inference: its command set and EEPROM layout match TE's note and what this driver was originally written to send.

## Covered

| Behaviour | Value | Source |
|---|---|---|
| Output at no load and at rated load | 1000 and 15000 counts, 14 bits | FX29 |
| Ranges and default address | chosen with `range_lbf` (default 50), 0x28 | FX29 |
| Status bits | normal, command mode, stale, diagnostic | ZSC |
| Stale data when nothing new was measured | 3 ms period | ZSC, period from FX29 response time |
| Sleep-mode parts | `sleep_mode=True`, a read starts a measurement, 8.4 ms | ZSC, FX29 |
| Start-up time | 8.4 ms, or 3.2 ms with EEPROM locked | ZSC (4 MHz clock) |
| Command mode only just after power-on | 6 ms, or 1.5 ms with EEPROM locked | ZSC |
| EEPROM read and write | `0x00`-`0x13` answers `0x5A` plus the word, `0x40`-`0x53` writes | ZSC |
| Write time and signature update | 15 ms each. Power lost early leaves a diagnostic state | ZSC |
| Address and lock fields in word `0x02` | a new address applies after a power cycle. Unlocked parts answer any address | ZSC |

## Left out

- Temperature bytes and thermal drift
- Non-linearity (±1 % of span), hysteresis (±0.8 %) and repeatability (±0.8 %). The model adds only small random noise
- Unit-to-unit spread of zero (300 to 1700) and full scale (14300 to 15700)
- Overload, mechanical behaviour, electrical levels, bus clock speed and pull-up resistors
- Several sensors on one bus
- EEPROM words other than `0x02`, and `Write_MR`

## Not settled by the documents read

| Question | What the model does |
|---|---|
| What a chip does with a single register byte, which the driver sends before each read | Ignores it |
| What happens to commands sent while the chip is busy | Ignores them |
| What exactly is lost if power drops during a write | The word keeps its old value |
| Whether the update period equals the quoted response time | Assumes it does |
| Whether your parts are the sleep (code K) or non-sleep (code J) variant | Defaults to non-sleep |

## What this says about the driver

1. **The address change now follows TE's note step by step.** Three things differed: it waited 0.1 ms after power-on (TE's example waits 3 ms, inside the 6 ms limit), it sent an extra register byte before fetching the EEPROM word, and it cleared bits 14:13 of word `0x02`, which TE's code keeps.
2. **The waits after writing were too short.** TE's note gives no wait times here, so this comes from the ZSC datasheet. The driver waited 10 ms after writing and again after leaving command mode, then cut power. Both steps take about 15 ms. It now waits 25 ms.
3. **A possible explanation for the old calibration values.** The saved zero offset had both status bits set, which means a diagnostic condition. An interrupted signature update causes exactly that. This is a hypothesis: a wiring or bridge fault gives the same bits. Reading EEPROM word `0x12` and the status bits on a real sensor would help narrow it down.
4. **Readings are fetched twice.** The driver reads one byte, then writes a register byte and reads two. The documented fetch is a single two-byte read. In the model the second read is therefore flagged stale, although the value is the same. This was left unchanged because the current sequence is the one that has been used with real sensors.
