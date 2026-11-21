# Leokani

High-quality, natural text to speech that runs entirely on your ESP32. Your text never leaves the board.

- The same natural voice as [Leokani-tts 7M](https://huggingface.co/spaces/milliwattlabs/leokani-tts-7M-demo) on Hugging Face.
- Streams sentence by sentence.
- 8-bit voice for the best quality, 4-bit for smaller flash.
- Runs on the ESP32-P4 and ESP32-S3.

## Install

- **Arduino IDE:** Library Manager, search for Leokani.
- **Zip:** download a release, then Sketch → Include Library → Add .ZIP Library.
- **PlatformIO:** `lib_deps = milliwattlabs/Leokani`

It needs the ESP32 Arduino core 3.x.

## Boards

| Board | Flash | PSRAM | Voice | Arduino settings |
| --- | --- | --- | --- | --- |
| ESP32-P4 | 16 MB or more | 32 MB | 8-bit or 4-bit | ESP32P4 Dev Module, Flash Size: 16MB or more, PSRAM: Enabled |
| ESP32-S3 N16R8 | 16 MB | 8 MB | 8-bit | ESP32S3 Dev Module, Flash Size: 16MB, PSRAM: OPI PSRAM |

Known issue: the 4-bit voice on the ESP32-S3 is not recommended in 1.1.0. It is unverified there and leaves under
1 MB of PSRAM free. Use the 8-bit voice.

Each example has a `partitions.csv`, which the core picks up from the sketch folder. For your own sketch, copy
`extras/partitions/leokani_16mb.csv` into it as `partitions.csv`.

## Upload the voice

The voice lives in its own flash partition, so upload it once per board, after the sketch:

    python3 tools/leokani-upload.py --port PORT --sketch path/to/sketch

`tools/` is in the library folder (in the Arduino IDE, `Documents/Arduino/libraries/Leokani`). The script
downloads the voice and the text data from
[Hugging Face](https://huggingface.co/milliwattlabs/leokani-tts-7M/tree/main/arduino), checks them and writes them
with the core's esptool.

- `--voice 8bit` uploads the 8-bit voice instead of the 4-bit one. It is larger and faster. Use it on the ESP32-S3.
- `--model FILE` and `--text FILE` use files you already have.

With PlatformIO, add `extra_scripts = post:.pio/libdeps/<env>/Leokani/tools/platformio_upload.py` and run
`pio run -t uploadmodel`.

## Hello

```cpp
#include <Leokani.h>

Leokani tts;

void setup() {
  LeokaniConfig cfg;
  cfg.output = LeokaniOutput::max98357a(5, 6, 7);  // BCLK, LRCLK, DIN
  tts.begin(cfg);
  tts.speak("Hello");
}

void loop() {}
```

## Audio out

```cpp
cfg.output = LeokaniOutput::max98357a(BCLK, LRCLK, DIN);
cfg.output = LeokaniOutput::es8311(Wire, SDA, SCL, MCLK, BCLK, WS, DOUT, PA);
cfg.output = LeokaniOutput::i2s(BCLK, WS, DOUT);
cfg.output = LeokaniOutput::callback(onPcm, ctx);  // 24 kHz mono int16_t samples
```

On the Waveshare ESP32-P4 round display board, `#define LEOKANI_BOARD_WAVESHARE_P4_ROUND` before
`#include <Leokani.h>` sets its codec pins.

## Speed

| Board, 2 cores | 8-bit voice | 4-bit voice |
| --- | --- | --- |
| ESP32-P4 360 MHz, Arduino core 3.3.3, L2 cache 128 KB (default) | 0.85× real time | 0.62× real time |
| ESP32-P4 360 MHz, Arduino core 3.3.3, L2 cache 256 KB | 0.92× real time | 0.64× real time |
| ESP32-P4 360 MHz, [ESP-IDF](https://github.com/Milliwatt-Labs/leokani-esp-idf) | 1.11× real time | — |
| ESP32-S3 240 MHz, Arduino core 3.3.3 | 0.41× real time | 0.38× real time (not recommended) |

First audio on Arduino: on the ESP32-P4, 136–164 ms with the 8-bit voice and 222–241 ms with 4-bit; on the ESP32-S3,
387 ms with the 8-bit voice. Below 1× real time the 8-bit voice still plays without gaps on the ESP32-P4; the 4-bit
voice can pause in long sentences. On the ESP32-S3, speech has pauses.

### Why it's slower on Arduino

The voice sits in PSRAM, and speaking reads it over and over through the ESP32-P4's L2 cache. The prebuilt Arduino
core makes that cache smaller (128 KB with 64-byte lines), which keeps the P4 below real time: 0.85× with the 8-bit
voice on the stock core, 0.92× with the cache patched to 256 KB. The ESP-IDF build uses 256 KB with 128-byte lines
and runs at 1.11×. A sketch can't change the cache: its size is fixed when the core's libraries are built.

For real-time speech on the ESP32-P4, use [Leokani for ESP-IDF](https://github.com/Milliwatt-Labs/leokani-esp-idf).

`extras/arduino-core-l2` adds Tools → L2 Cache to arduino-esp32 3.3.3, with libraries rebuilt at 256 KB. The stock
128 KB stays the default.

`tts.stats().l2CacheKB` reports the cache size in use.

## Licence

Library code: MIT (`LICENSE`).

The voice and text data are downloaded separately and have their own licences:

- Voice: Leokani-tts 7M by Milliwatt Labs, [CC BY-NC 4.0](https://huggingface.co/milliwattlabs/leokani-tts-7M/blob/main/LICENSE),
  non-commercial use only. For a commercial licence, email hello@milliwattlabs.com.
- Text data: Leokani G2P by Milliwatt Labs, CC BY 4.0. See `NOTICE.md`.
