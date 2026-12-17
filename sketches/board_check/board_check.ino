// Level 4, step 3: check an ESP32-S3 N16R8 board before putting a language model on it.
//
// Prints what the chip says about itself (flash and PSRAM size), then measures
// how fast the CPU can read from each kind of memory. Those speeds decide how
// fast a language model can run on this board: every token, the model has to
// read its weights once, so  time per token ~ bytes read / read speed.
//
// Build and upload with arduino-cli (see docs/step4-esp32-tinystories.md).
// Results repeat every 15 seconds, so you can open the serial monitor any time.
//
// Words: SRAM = the chip's own fast memory (512 KB). PSRAM = the extra 8 MB RAM
// chip on the module, slower, reached through a cache. Flash = the 16 MB storage
// chip that holds the program and, later, the model.

#include <Arduino.h>
#include "esp_heap_caps.h"   // heap_caps_malloc: choose SRAM or PSRAM for a buffer
#include "esp_timer.h"       // esp_timer_get_time: microseconds since boot
#include "esp_flash.h"       // esp_flash_get_physical_size: the real flash chip size

static const size_t SRAM_BYTES  = 64 * 1024;        // 64 KB test buffer in SRAM
static const size_t PSRAM_BYTES = 4 * 1024 * 1024;  // 4 MB: far bigger than the cache, so we measure the PSRAM itself
static const size_t DOT_BYTES   = 16 * 1024;        // two 16 KB int8 vectors for the multiply test

static int8_t *sram_buf = nullptr;
static int8_t *psram_buf = nullptr;
static int8_t *dot_a = nullptr;
static int8_t *dot_b = nullptr;
static volatile int32_t sink = 0;  // "volatile" so the compiler can't skip the work

// Read a buffer 'repeats' times, 4 bytes at a time. Returns MB per second.
static float read_speed(const int8_t *buf, size_t n, int repeats) {
  int64_t t0 = esp_timer_get_time();
  int32_t sum = 0;
  for (int r = 0; r < repeats; r++) {
    const int32_t *p = (const int32_t *)buf;
    for (size_t i = 0; i < n / 4; i++) sum += p[i];
  }
  int64_t us = esp_timer_get_time() - t0;
  sink += sum;
  return (float)n * repeats / (float)us;  // bytes per microsecond = MB per second
}

// int8 x int8 -> int32 dot product, the basic operation of a quantized model.
// Returns millions of multiply-adds per second (MMAC/s) on one core.
static float mac_speed(int repeats) {
  int64_t t0 = esp_timer_get_time();
  int32_t acc = 0;
  for (int r = 0; r < repeats; r++) {
    for (size_t i = 0; i < DOT_BYTES; i++) acc += (int32_t)dot_a[i] * (int32_t)dot_b[i];
  }
  int64_t us = esp_timer_get_time() - t0;
  sink += acc;
  return (float)DOT_BYTES * repeats / (float)us;
}

static void *alloc_or_report(size_t n, uint32_t caps, const char *what) {
  void *p = heap_caps_malloc(n, caps);
  if (!p) Serial.printf("FAILED to allocate %u bytes of %s\n", (unsigned)n, what);
  return p;
}

void setup() {
  Serial.begin(115200);
  delay(2000);  // give the PC a moment to open the USB serial port

  sram_buf  = (int8_t *)alloc_or_report(SRAM_BYTES,  MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT, "SRAM");
  psram_buf = (int8_t *)alloc_or_report(PSRAM_BYTES, MALLOC_CAP_SPIRAM, "PSRAM (is PSRAM turned on? see the guide)");
  dot_a     = (int8_t *)alloc_or_report(DOT_BYTES,   MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT, "SRAM");
  dot_b     = (int8_t *)alloc_or_report(DOT_BYTES,   MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT, "SRAM");
  if (sram_buf)  for (size_t i = 0; i < SRAM_BYTES; i++)  sram_buf[i]  = (int8_t)(i & 0x7f);
  if (psram_buf) for (size_t i = 0; i < PSRAM_BYTES; i++) psram_buf[i] = (int8_t)(i & 0x7f);
  if (dot_a && dot_b) {
    for (size_t i = 0; i < DOT_BYTES; i++) { dot_a[i] = (int8_t)(i % 7 - 3); dot_b[i] = (int8_t)(i % 5 - 2); }
  }
}

void loop() {
  uint32_t flash_bytes = 0;
  esp_flash_get_physical_size(NULL, &flash_bytes);
  size_t psram_bytes = ESP.getPsramSize();

  Serial.println();
  Serial.println("=== Level 4 board check ===");
  Serial.printf("chip    : %s rev %d, %d cores, %lu MHz\n", ESP.getChipModel(), ESP.getChipRevision(),
                ESP.getChipCores(), (unsigned long)ESP.getCpuFreqMHz());
  Serial.printf("flash   : %.1f MB\n", flash_bytes / 1048576.0);
  Serial.printf("PSRAM   : %.1f MB (free %.1f MB)\n", psram_bytes / 1048576.0,
                heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1048576.0);
  Serial.printf("SRAM    : free %u KB\n", (unsigned)(heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024));

  if (sram_buf)  Serial.printf("read    : SRAM  %6.0f MB/s\n", read_speed(sram_buf, SRAM_BYTES, 64));
  if (psram_buf) Serial.printf("read    : PSRAM %6.0f MB/s\n", read_speed(psram_buf, PSRAM_BYTES, 2));
  if (dot_a && dot_b) Serial.printf("int8 MAC: %6.0f million per second (one core, plain C)\n", mac_speed(64));

  bool ok = flash_bytes >= 16u * 1024 * 1024 && psram_bytes >= 7u * 1024 * 1024;
  Serial.println(ok ? "result  : OK, this board can hold the Level 4 model"
                    : "result  : NOT OK, need 16 MB flash and 8 MB PSRAM (check the board and the PSRAM setting)");
  delay(15000);
}
