# crowpanel-epd

Arduino library for the **Elecrow CrowPanel 2.13" e-paper display** (ESP32-S3,
122×250 B/W) — the shared hardware layer behind my
[bus-display](https://github.com/christianalmer/bus-display) and
[bike-display](https://github.com/christianalmer/bike-display) projects.

## What's in it

- **`epd1680.h/.cpp`** — driver for the older panel revision (SSD1680),
  ported from Elecrow's demo flow: full refresh via OTP Mode-1, fast ~700 ms
  partial refresh via the panel's factory OTP Mode-2 waveform, a shadow copy
  of the previous frame kept in MCU RAM so partial diffs are always correct,
  deep-sleep mode 1 between updates. (GxEPD2's partial LUT ghosts on this
  glass; this doesn't.)
- **`jd79661/epd_driver.h/.cpp`** — driver for the newer panel revision
  (JD79661, UC8151-style, inverted BUSY). Same wiring, same buffer format.
  Revision diagnostic: wrong driver ⇒ zero BUSY response ("refresh done in 0 ms");
  right driver ⇒ ~2 s full refresh.
- **`epd_canvas.h`** — `epdCanvasToPanel()`: render into an Adafruit GFX
  `GFXcanvas1(250, 122)` (landscape), translate to the panel's portrait RAM
  layout.
- **`preview/epd_preview.py`** — Python harness that parses the real Adafruit
  GFX font headers and replicates rendering pixel-for-pixel into PNGs, for
  iterating on layouts without flashing.

## Usage

Clone into `~/Documents/Arduino/libraries/` and:

```cpp
#include <epd1680.h>
#include <epd_canvas.h>

GFXcanvas1 canvas(250, 122);
uint8_t buf[EPD_BUF_BYTES];

void draw() {
  canvas.fillScreen(0);
  // ... Adafruit GFX drawing ...
  epdCanvasToPanel(canvas, buf);
  EPD1680_Init();
  EPD1680_DisplayPartial(buf);   // or EPD1680_DisplayFull(buf)
  EPD1680_Sleep();
}
```

Pins (identical across board revisions) are defined in the driver headers.
Depends on Adafruit GFX. See the project repos for complete working firmware,
flashing notes (FQBN, macOS CH340K driver), and layout examples.
