#ifndef EPD_CANVAS_H
#define EPD_CANVAS_H

#include <Adafruit_GFX.h>

/*
 * Translate a landscape 250x122 GFXcanvas1 (bit set = black) into the
 * CrowPanel 2.13" panel's portrait RAM layout: 250 rows x 16 bytes,
 * matching Elecrow's EPD_DrawPoint with USE_HORIZONTIAL == 2.
 * Both the SSD1680 and JD79661 drivers consume this layout (the SSD1680
 * driver inverts on the wire; JD79661 takes it as-is).
 *
 * buf must be EPD_BUF_BYTES (4000) bytes.
 */
inline void epdCanvasToPanel(GFXcanvas1& canvas, uint8_t* buf) {
  memset(buf, 0x00, 16 * 250);
  for (int16_t y = 0; y < 122; y++) {
    for (int16_t x = 0; x < 250; x++) {
      if (!canvas.getPixel(x, y)) continue;
      buf[(uint32_t)(249 - x) * 16 + (y >> 3)] |= 0x80 >> (y & 7);
    }
  }
}

#endif
