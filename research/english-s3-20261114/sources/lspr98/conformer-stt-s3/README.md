# Automatic Speech Recognition on the ESP32S3
This project brings a distilled and quantized version of the 13M parameter [nvidia/stt_en_conformer_ctc_small model](https://huggingface.co/nvidia/stt_en_conformer_ctc_small) convolution transformer (*conformer*) to the ESP32S3. The distilled model is 13.1M parameters large and capable of transcribing english speech into lower-case text, which is useful for voice-controlled applications. Running the model on a microcontroller is of course slower as on a beefy server but it also has some advantages:
- lower power consumption, especially for long idle times which are typical for voice-controlled applications
- ultimate privacy: the audio data never leaves the device but is processed directly on the device
- battery-powered edge-devices located in areas without network coverage

## Demo
### Different phrases
https://github.com/user-attachments/assets/5f3ee1fd-fb09-492f-85ed-bb546b965324
### Repetition of same phrase
https://github.com/user-attachments/assets/43d3a46d-e517-4f9d-a7af-f7f0a3a80038

## Performance

### Word Error Rate (WER)
The word error rate metric is the percentage of words transcribed incorrectly across a certain dataset. The distilled model is evaluated on the individual subsets of [this dataset](https://huggingface.co/datasets/hf-audio/open-asr-leaderboard) to be comparable with other models on the [open asr leaderboard](https://huggingface.co/spaces/hf-audio/open_asr_leaderboard):

| Subset | Average WER [%] |
| --- | --- |
| AMI-Cleaned | 20.2 |
| Earnings22 | 21.4 |
| Gigaspeech-Cleaned | 16.6 |
| LS Clean | 5.6 |
| LS Other | 11.1 |
| SPGISpeech | 9.3 |
| Voxpopuli-AA-Cleaned | 7.0 |

### Inference Speed
The inference speed varies depending on which RAM and flash your ESP has. Below are the inference times for the two boards I have (see section [Hardware instructions](#hardware-instructions) for more details):

| Audio Chunks | Audio length [ms] | Inference Time [ms] (DevKitC-1) | Inference Time [ms] (XIAO S3 Plus) |
| --- | --- | --- | --- |
| 3 | 1080 | 1263 | 1485 |
| 6 | 2160 | 2551 | 2778 |
| 9 | 3240 | 3963 | 4198 |
| 11 | 3960 | 5022 | 5260 |
| 14 | 5040 | 6788 | 7032 |
| 17 | 6120 | 8756 | 9015 |
| 20 | 7200 | 10970 | 11229 |
| 23 | 8280 | 13391 | 13659 |

Audio inputs exceeding 23 chunks will not fit into the 256kb SRAM memory pool, more specifically, the `p` and `key` matrices of the attention layer are getting too large. Putting them in PSRAM is an option but will increase inference time.

At 23 chunks, a complete forward pass of the model requires 259,072 bytes of SRAM and 3,932,416 bytes of PSRAM.

## Voice Activity Configuration
Since the model is not realtime capable, some sort of voice activity detection is necessary to decide which sections of the incoming audio stream are worth transcribing. This project uses a simple mechanism to do so (essentially detecting any sound activity, not only voice). All values described here can be configured in [config.h](./libs/config/inc_esp32s3/config.h).

The audio stream from the I2S microphone is recorded as mono `int16_t` audio at 16kHz sampling rate. The recording is split into chunks, each 5760 samples long (=360ms). To check if an audio chunk contains any significant sound that may be voice, the mean of the absolute values inside a chunk is calculated. If that mean is above `kActivityThreshold`, it is considered as "contains voice". This will work best in a quiet environment.

As soon as an incomming audio chunk is classified as "contains voice", every new chunk is stored for inference. This continues until either `kMaxChunks` chunks are recorded or `kEOSChunks` consecutive chunks do not contain voice. If at least `kMinChunks` stored chunks contain voice, model inference is triggered. Otherwise, the stored chunks are thrown away and we start over.

The value `kGain` determines the power-of-two scale for the raw microphone recording. Decreasing `kGain` by one multiplies the raw microphone recording by 2, increasing `kGain` by one divides by 2.

## Building Instructions

### Hardware Instructions
To run the model as it is configured, you need **256KB of SRAM** and **4MB of PSRAM** dedicated exclusively as memory pools for the model. Additionally, **14MB of flash memory** is required to store the model file. The following dev boards were tested during development:
| Name | RAM | FLASH |
| --- | --- | --- |
| ESP32-S3-DevKitC-1-N32R16V | 16MB octal-SPI | 32MB octal-SPI |
| Seeed Studio XIAO ESP32-S3 Plus | 8MB octal-SPI | 16MB quad-SPI |

The project comes pre-configured for the XIAO S3 Plus. If you use a different board, you need to reconfigure the project accordingly using `idf.py menuconfig` (don't forget to rebuild afterwards).

To identify your board, you can use the `esptool flash-id` command (which comes with the ESP IDF, see [Software instructions](#software-instructions)). This should print something like:
```
Connected to ESP32-S3 on /dev/ttyACM0:
Chip type:          ESP32-S3 (QFN56) (revision v0.2)
Features:           Wi-Fi, BT 5 (LE), Dual Core + LP Core, 240MHz, Embedded PSRAM 16MB (AP_1v8)
Crystal frequency:  40MHz
USB mode:           USB-Serial/JTAG
MAC:                XX:XX:XX:XX:XX:XX

Stub flasher running.

Flash Memory Information:
=========================
Manufacturer: c2
Device: XXXX
Detected flash size: 32MB
Flash type set in eFuse: octal (8 data lines)
Flash voltage set by eFuse: 1.8V
```
where the important parts are `Embedded PSRAM 16MB` and `Detected flash size: 32MB`.

Audio is captured using an I2S microphone. Out of the box, the INMP441 I2S microphone is supported. Other I2S microphones may require some modifications of the code. The I2S microphone is supposed to be wired as follows:
| ESP pin | INMP441 pin |
| --- | --- |
| GPIO_3 | WS |
| GPIO_2 | SCK |
| GPIO_1 | SD |
| GND | L/R |

The pinning can be changed in [config.h](./libs/config/inc_esp32s3/config.h).

The internal 3.3V regulator of my XIAO S3 Plus is unable to keep a steady 3.3V when the CPU is hit with model execution. Since part of the model is executed in parallel to audio recording, this leads to very audible artifacts in the recorded audio, even with the recommended 100 nF ceramic capacitor (see [INMP441 datasheet](https://product.tdk.com/system/files/dam/doc/product/sw_piezo/mic/mems-mic/data_sheet/inmp441.pdf)). I found 800 nF to be sufficient to filter out the interference. Refer to the datasheet on how to connect the capacitor. **Without proper filtering, the detection accuracy is degraded severely due to the added noise.** Below you can see some recordings from the INMP441 connected to the XIAO S3 Plus for different sizes of capacitors. The interference is clearly audible as an annoying "beep" every 360 ms (which is exactly the gap between two audio chunk preprocessing operations).

<p align="middle" >
    <img src="doc/microphone_noise.png" width="50%" />
</p>


### Software Instructions
This project requires the ESP-IDF to build the firmware and flash it onto the ESP. It was developed using ESP-IDF v6.1. There are multiple options to install it, I am running the ESP-IDF inside a podman container:
```
podman run --rm -it --device <YOUR_ESP_PORT> --group-add keep-groups -v $PWD:/projects docker.io/espressif/idf:release-v6.1 /bin/bash
```
- `--device <YOUR_ESP_PORT>` flag passes the serial port of your ESP to the container (provide the actual port, e.g. `/dev/ttyACM0`)
- `--group-add keep-groups` transfers current user groups to the user inside the container (your user needs to be part of the dialout group to access the serial port)
- `-v $PWD:/projects` mounts the current working directory at `/projects` in the container (execute this command inside the cloned repository folder)

Inside the container, build and flash the application:
```
cd projects
idf.py build flash
```
Afterwards, flash the model file onto the ESP:
```
make upload <YOUR_ESP_PORT> checkpoints/model.bin
```
Finally, attach a serial monitor:
```
idf.py monitor
```
Use Ctrl + 5 to exit the serial monitor when done.

For debugging purposes, parts of this project can also be built for a generic architecture by running `make compile`. This will use the main function from `main_64`.

## Performance Optimizations
For those who are interested, this section contains a summary of optimizations that were done to increase inference speed.

### SIMD Instructions
The ESP32S3 offers an extended instruction set with instructions specifically for "AI and DSP algorithms". The two most interesting ones are `EE.VLD.128.IP` and `EE.VMULAS.S8.ACCX.LD.IP`. A short description is given below (refer to the [TRM](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf) for the full description, some details are omitted here):
| Instruction | Description |
| --- | --- |
| `EE.VLD.128.IP` | Loads 128 bytes (e.g. 16 `int8_t` values) from a data pointer and increments the data pointer by 16. |
| `EE.VMULAS.S8.ACCX.LD.IP` | Calculates the dot-product between two vectors of 16 `int8_t` values and adds the result to a 40bit accumulation register. While doing that, it simultaneuously performs the same operations as in `EE.VLD.128.IP`. |

Since matrix multiplications are simply a lot of dot-products, these two instructions allow to speed-up the matrix multiplication of `int8_t` values (e.g. quantized weights and activations).

Using these SIMD instructions poses two restrictions:
1. The inner dimension of the matrix multiplication has to be a multiple of 16, since each instruction operates on 16 `int8_t` values. Due to this restriction, some model modifications had to be made and some layers fall back to floating point matrix multiplication.
2. The address at which the matrix data is located needs to be 16 byte aligned. This restriction is handled by specialized memory management during runtime (see section [memory management](#memory-management)).

### Quantization
Espressif themselves do not recommend to rely on the FPU if speed is of priority ([see here](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/performance/speed.html#improving-overall-speed)). Instead, it is recommended to rely on fixed point (integer) representations to perform the calculation. The ESP32S3 has single-instruction-multiple-data (SIMD) instructions for some common integer math like the multiply-accumulate operation, which allow to speed up calculations.

As a quantization scheme, power-of-two quantization was chosen due to the following beneficial properties for this specific application:
- integer representation enables use of SIMD instructions for calculations
- quantizing 32-bit float values to 8-bit integers brings down model size and makes memory-bandwidth limitations less severe
- since the quantization is symmetric, some activation functions (such as ReLu) can be applied without dequantization or lookup-tables, allowing efficient operator fusion
- a change of quantization scale can be realized by a simple bitshift

To quantize a floating point value `x_f` with the shift `s`:
```
x_q = clamp(round(s**2 * x_f), INT_MIN, INT_MAX)
```
where `INT_MIN` and `INT_MAX` depend on the chosen integer bitwidth. To dequantize a quantized fixed point value `x_q` with the shift `s`:
```
x_f = x_q / s**2
```
Weights and activations are quantized as 8-bit signed integers to be able to use the 16x multiply-accumulate SIMD instruction. Their scales are limited to `[2**0, 2**7]`. The reason for that is that the matrix multiplication result of `a` and `b` with scales `2**a_s` and `2**b_s` will have a scale of `2**(a_s+b_s)`. The value `a_s+b_s` must not exceed `15`, as that is the largest value supported by the `FLOAT.S` instruction of the CPU ([see LX7 ISA](https://www.cadence.com/content/dam/cadence-www/global/en_US/documents/tools/silicon-solutions/compute-ip/isa-summary.pdf)). This instruction allows to perform the dequantization operation as a single instruction and hence offers an additional speed-up. The scale is passed to `FLOAT.S` as an immutable value (hard coded), which is the reason why for each possible shift `0..14`, there exist a separate assembly implementation for operations that perform dequantization.

Biases are quantized as 32-bit integers. Their scale has to match the scale of the matrix multiplication result to be able to add the bias without further computation.

Only linear, convolution and ReLu operators are quantized. All other operators are executed in 32-bit floating point precision. There are some matrix multiplication operations which are not performed as quantized:
- application of mel-spectrogram filters: Quantizing the mel filterbanks as well as the STFT spectrogram lead to a strong degradation of detection accuracy
- key-query batched multiplications in the attention layer: The head dimension is not a multiple of 16, thus the 16x MAC instruction cannot be used without implementing some special handling of the remainder in assembly
- score-value batched multiplications in the attention layer: The sequence length also isn't a multiple of 16. This could theoretically be enforced by appropriately increasing the chunk size, however, this is practically not possible as the larger chunk would exceed the available SRAM during the forward pass through the 2D convolution layers.

Quantization of the model is performed after the distillation stage. Since weights and activations need to be quantized to have the benefits listed above, a small observation phase on a calibration dataset is performed before doing quantization-aware-training (QAT) to determine the scales. The scales are chosen in such a way that at least 99% of all observed activation values are covered by the chosen scale. During QAT, the scales stay constant and the quantization error is simulated using floating point values and straight-through-estimation.

### Memory Management
The usage of SIMD instructions imposes a 16 byte alignment requirement on tensor data. For that reason, the heap and flash modules are designed in such a way that all tensor data is always 16 byte aligned, without having to perform any copy operation.

#### Heap Management
The data buffers for all tensors that are created during runtime are allocated inside a static memory pool and are guaranteed to be 16 byte aligned with respect to the starting address of the memory pool. The memory pool is provided through `tlib::heap::Initialize`. Allocated data buffers are tracked using a linked list. Once a buffer is allocated, it cannot be moved or resized. It can only be freed. The 16 byte alignment is achieved by simply rounding up the pool offset address of a buffer to a multiple of 16 before allocation. Since there are only a few large tensor buffers allocated at a time, there is no risk of memory fragmentation happening and allocating large buffers can be performed efficiently. The `tlib::heap` module supports two heaps for dynamic tensor allocation, one in SRAM and one in PSRAM. This allows for fine granular control and management of the limited memory (see section [Matrix Multiplication](#matrix-multiplication) why this is important).

#### Flash Management
The model file is created in such a way that all tensor data inside the model file is 16 byte aligned with respect to the starting address of the model file. In combination with memory mapping, tensor data mapped from flash into virtual address space is guaranteed to be 16 byte aligned and can be directly fed into SIMD operations without having to load them into RAM first (though technically, the CPU reads flash through a cache in SRAM anyways).

### Multiprocessing
The ESP32S3 has two cores and each core has dedicated silicon for SIMD instructions. The project supports multiprocessing for matrix multiplications, which means that linear and convolution operators are multiprocessing-enabled. Only the actual computation is done by both cores. Fetching the tensor data from flash is only done by one core. The compute load is distributed equally, which means core 1 computes rows `0...n/2-1` of the output tensor while core 2 computes rows `n/2...n-1`.

Synchronization is done via FreeRTOS synchronization primitives (task notifications and event bits). The "main worker" task (`InferenceTask`) coordinates shared execution while the "co worker" task (`CoInferenceTask`) listens for requests to be executed. To ensure that both tasks run on separate cores, they are created with `xTaskCreatePinnedToCore`. The sequence of events is as follows:
1. `CoInferenceTask` registers itself as a co worker and waits for a task notification containing a pointer to a `OperatorExecutionRequest`
2. `InferenceTask` has to execute a linear operator end enables shared execution.
3. `InferenceTask` checks if shared inference is available (which is true if `CoInferenceTask` has registered itself as a co worker and shared execution is enabled)
4. `InferenceTask` creates an `OperatorExecutionRequest` which contains all necessary information for the co worker
5. `InferenceTask` sends the `OperatorExecutionRequest` via a task notification to `CoInferenceTask`
6. Both tasks execute their portion of the matrix multiplication
7. Once a task is finished, it calls `synchronize` to set its event bit and wait for the other event bit
8. Once both are finished, `InferenceTask` continues normally and `CoInferenceTask` waits for the next task notification.

Multiprocessing can simply be disabled through `tlib::ops::shared::DisableSharedExecution` or simply not starting the `CoInferenceTask`.

### Matrix Multiplication
By far the most common operation that needs to be performed for a forward pass through the conformer model is the matrix multiplication. It is the base of every linear and convolution layer. Accelerating the matrix multiplication is hence the biggest leverage on bringing inference time down. 

The table below shows the speed-up for each incremental optimization described above. The board used for the benchmark is the ESP32-S3-DevKitC-1-N32R16V configured to run at 240MHz with octal-SPI flash @ 80 MHz and octal-SPI PSRAM @ 80 MHz, compiled with `-O2` optimization flag. For the following benchmarks, the time for multiplying a `256*512` matrix `A` with a `512*256` matrix `B` is measured (`A * B = y`). The data buffer of result `y` is always located in PSRAM.

| Incremental Optimization | Compute time (ms) |
| --- | ---: |
| baseline, floating point, `A` and `B` in PSRAM | 2354 |
| + int8 quantization of `A` and `B` | 1489 |
| + SIMD acceleration | 559 |
| + right-side (`B`) in SRAM | 34 |
| + left-side (`A`) in SRAM | 30 |
| + multiprocessing | 15 |

Compute times vary significatly based on location of the tensors:

| Location of `A` | Location of `B` | Compute time (ms) |
| --- | --- | ---: |
| flash | flash | 371 |
| PSRAM | flash | 367 |
| SRAM | flash | 348 |
| flash | PSRAM | 301 |
| PSRAM | PSRAM | 297 |
| SRAM | PSRAM | 278 |
| flash | SRAM | 18 |
| PSRAM | SRAM | 19 |
| SRAM | SRAM | 15 |

It is crucial to keep the right-side matrix `B` for the matrix multiplication in SRAM. This is because for each row of the output matrix, all elements of `B` need to be accessed once, while only a single row of `A` needs to be accessed multiple times. Since the CPU accesses external memory (PSRAM and flash) through the cache ([see here](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/flash_psram_config.html)), multiple accesses to a single row of `A` are caught by SRAM cache. For the right-side matrix `B` this is often not the case, as the cache is usually insufficient to keep the complete matrix cached.

### Operator Fusion
Most of the operator results are written into a buffer in PSRAM. Without operator fusion, this often leads to the following pattern when executing the model (linear + ReLu taken as an example):
```
load data -> linear -> store result -> load data -> ReLu -> store result
```
This is inefficient, especially if the result is written into external PSRAM. A more efficient solution is to fuse the operators:
```
load data -> linear + ReLu -> store result
```
The following operators are fused (note that some individual operators are not implemented in `tlib_ops`, it is purpose-built for the conformer model):
| Fused Operator | Individual Operators |
| --- | --- |
| `tlib::ops::linear_relu` | `tlib::ops::linear`, `tlib::ops::relu` |
| `tlib::ops::linear_relu_deq` | `tlib::ops::linear`, `tlib::ops::relu`, `tlib::ops::dequantize` |
| `tlib::ops::conv1d_dw_deq` | 1D depthwise convolution (not implemented), `tlib::ops::dequantize` |
| `tlib::ops::conv2d_relu` | 2D convolution (not implemented), `tlib::ops::relu` |
| `tlib::ops::add_scale` | `tlib::ops::add`, scale by scalar factor (not implemented) |
| `tlib::ops::add_scale_b` | scale by scalar factor (not implemented), `tlib::ops::add` |

Fused operators based on the linear operator also support [multiprocessing](#multiprocessing).

### Model Execution
To further improve inference time, evaluating the model is split into two phases. The preprocessing phase already evaluates parts of the model which are not dependent on global context to reduce the time taken in the inference phase. This happens in parallel while the audio is still being recorded.

#### Recording + Preprocessing phase
If significant audio input is detected (see section [Voice Activity Configuration](#voice-activity-configuration)), audio is recorded in chunks and afterwards preprocessed. Recording audio from the I2S microphone is performed by the `RecordingTask` while preprocessing is performed by the `InferenceTask`. Both tasks have access to two buffers and both tasks run on different cores to avoid interference.

At any time, the `RecordingTask` writes audio data into one buffer, while the `InferenceTask` reads audio data from the other buffer. Once the recording task has recorded a full audio chunk, the buffers are swapped. It is hence necessary that the `InferenceTask` finishes preprocessing of one chunk before the `RecordingTask` finishes recording a chunk. For that reason, the chunk size needs to be chosen carefully.

Preprocessing consists of calculating the normalized log-mel-spectrogram from the raw audio chunk and afterwards executing the `PreEncode` module. The `PreEncode` module can be executed without having access to the full audio, as it does not contain any self attention layers that would require full context. This saves some time when executing the rest of the model later on in the inference phase.

For each audio chunk, the `InferenceTask` determines if there is any significant sound activity inside that audio chunk to check if it is worth transcribing. If no sound activity is detected anymore and the number of recorded chunks is sufficiently large, it switches to the inference phase.

During preprocessing, multiprocessing is disabled to avoid interference between the `RecordingTask` and the `CoInferenceTask`.

#### Inference phase
The `InferenceTask` concatenates all preprocessed chunks into a single tensor and then performs a forward pass through the remaining model. The output logits are afterwards decoded by the tokenizer using greedy-decoding and the resulting transcription is printed to the console. Once inference is finished, the `InferenceTask` switches back to the recording + preprocessing phase. 

During inference, multiprocessing is enabled, which often blocks the `RecordingTask` while the `CoInferenceTask` is running. For that reason, audio chunks recorded during inference are thrown away and the `RecordingTask` stops sending task notifications to the `InferenceTask`.
