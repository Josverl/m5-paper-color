# SHT40 temperature and humidity

## Hardware and documents

Schematic part: `SHT40I-AD1B-R2`; internal I2C address **0x44**, SDA GPIO3,
SCL GPIO2, supply on 3V3_L2.

- [Sensirion SHT40 product page](https://sensirion.com/products/catalog/SHT40).
- [SHT4x datasheet](https://sensirion.com/media/documents/33FD6951/6A7C10A0/HT_DS_Datasheet_SHT4x_V7.3.pdf).
- [Board pin map](https://docs.m5stack.com/en/core/PaperColor).

## Driver candidates

| Candidate | Source | Assessment |
| --- | --- | --- |
| UiFlow2 `driver.sht4x` | [Original](https://github.com/m5stack/uiflow-micropython/blob/master/m5stack/libs/driver/sht4x.py), [local](../../upstream/m5stack/uiflow-micropython/m5stack/libs/driver/sht4x.py) | Preferred first inspection: MIT Python implementation, CRC checks, precision/heater modes, I2C object injection |
| Sensirion embedded I2C SHT4x | [Original](https://github.com/Sensirion/embedded-i2c-sht4x), [local](../../upstream/sensirion/embedded-i2c-sht4x) | BSD-3-Clause C reference; authoritative commands, conversions, CRC |
| CheckMIM `MicroPython_SHT4X` | [Package entry](https://checkmim.com/packages/jposada202020+MicroPython_SHT4X), [local](../../upstream/micropython/micropython-sht4x) | MIT, explicitly archived/deprecated; historical reference, not a maintained default |
| GitLab `thiesw/sht3x4x` | [Original](https://gitlab.com/thiesw/sht3x4x), [local](../../upstream/gitlab/sht3x4x) | Python driver plus `crc8.py`; informal license statement needs review |
| Codeberg `yvo/micropython-shtx` | [Original](https://codeberg.org/yvo/micropython-shtx) | SHT3x/SHT4x Python alternative, GPL-3.0-or-later; link-only alternative |

The vendor's [hardware wrapper](../../upstream/m5stack/uiflow-micropython/m5stack/libs/hardware/sht4x.py)
is distinct from the lower-level driver. Prefer the latter when avoiding
firmware-specific convenience APIs.

The ROMFS `sht4x` module keeps that low-level behavior without UiFlow
dependencies:

```python
import papercolor
from sht4x import SHT4X

sensor = SHT4X(papercolor.i2c())
temperature, humidity = sensor.measure()
```

Construction has no I2C side effect. Each reading uses one command and one
read, checks both CRC bytes, and reports I2C address failures without retries.
Heater measurements require `allow_heater=True`; only datasheet commands are
accepted, and this driver instance enforces 90% off-time after each command
to stay below the 10% duty-cycle limit. Lifetime duty remains the application's
responsibility across resets.

## Porting and validation notes

The UiFlow2 low-level source uses a supplied I2C object and has an optional
`typing.Tuple` import. Check annotation behavior and module dependencies on the
selected MicroPython build rather than assuming an unchanged file will load.

Use non-heated measurements first. Verify both CRC bytes, serial-number reads,
conversion formulae, command-specific delays, and behavior on a disconnected
sensor. Heater operation changes the measured temperature and consumes
substantially more power; enforce the datasheet's duty-cycle limits.

Use the fitted SHT40 variant's accuracy, not the best SHT45 figures from the
family datasheet. Compare readings against a reference away from CPU/display
self-heating.
