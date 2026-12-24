# VIETNAMESE LOCAL CPU TTS BENCHMARK REPORT (KorvaTTS vs ZeroTTS)

**Hardware Tested:** Windows 11 Pro · CPU ONNX Runtime (4 threads) · Intel UHD 730 (No NVIDIA GPU) · 16 GB RAM  
**Isolation Policy:** Each provider ran inside its own isolated child Python process and exited before the next provider started (ZERO simultaneous model loading).  
**Cost:** `$0.00` (`FREE_LOCAL` ONNX CPU).

## Selection Decision
- **PRIMARY Local Vietnamese TTS:** `korvatts`
- **OPTIONAL Secondary Provider:** `zerotts` (lazy-loaded on demand only, never loaded alongside PRIMARY)

## Summary Comparison Table

| Metric | KorvaTTS (`korvatts`) | ZeroTTS (`zerotts`) |
|---|---|---|
| Status | PASS | PASS |
| License | Apache-2.0 | MIT |
| Built-in Voices | 10 (bao_kim, gia_bao, hoang_nam, huu_dat, khanh_vy, ngoc_huyen, phuong_linh, quang_huy, quynh_nhu, thanh_phong) | 8 (baotrang, giahuy, hamy, huuduc, kimoanh, maichi, quangminh, tiendat) |
| Benchmarked Voice | `bao_kim` | `baotrang` |
| Model Load Time (CPU) | 1.586 s | 4.81 s |
| Peak Process RSS RAM | 675.7 MB | 1920.5 MB |
| Total Audio Generated (10 sentences) | 95.88 s | 71.92 s |
| Total CPU Inference Time | 41.02 s | 70.3 s |
| Average Real-Time Factor (RTF, lower=faster) | **0.428x** | **0.977x** |
| Sample Rate | 44100 Hz | 48000 Hz |
| Clipped Samples (total) | 0 | 0 |
| Avg RMS Loudness | -16.68 dBFS | -22.79 dBFS |

## Listening Comparison Files (Real WAV Outputs)

- **KorvaTTS Full 10-Sentence Listening Sample:** `C:\My Project\ai-content-studio\storage\benchmarks\vietnamese_tts\korvatts_all_10_sentences.wav`
- **ZeroTTS Full 10-Sentence Listening Sample:** `C:\My Project\ai-content-studio\storage\benchmarks\vietnamese_tts\zerotts_all_10_sentences.wav`
- **Individual Per-Sentence WAV Directory:** `C:\My Project\ai-content-studio\storage\benchmarks\vietnamese_tts`

## Per-Sentence Benchmark Breakdown (10 Vietnamese Categories)

| # | Category | KorvaTTS (Infer / Dur / RTF / Peak dBFS) | ZeroTTS (Infer / Dur / RTF / Peak dBFS) |
|---|---|---|---|
| 1 | Giao tiếp đời thường (Everyday speech) | 3.331s / 7.431s / 0.448x / -1.21 dBFS | 4.777s / 4.96s / 0.963x / -5.94 dBFS |
| 2 | Thuyết minh dài (Long-form narration) | 5.302s / 13.202s / 0.402x / -0.14 dBFS | 10.539s / 10.16s / 1.037x / -5.34 dBFS |
| 3 | Thuật ngữ kỹ thuật tiếng Việt (Technical terminology) | 3.834s / 7.875s / 0.487x / -1.79 dBFS | 6.15s / 6.24s / 0.986x / -5.56 dBFS |
| 4 | Số liệu và ngày tháng (Numbers & dates) | 4.638s / 12.155s / 0.382x / -0.96 dBFS | 8.897s / 8.96s / 0.993x / -5.41 dBFS |
| 5 | Xen kẽ thuật ngữ tiếng Anh (English code-switching) | 3.799s / 8.937s / 0.425x / -0.48 dBFS | 8.512s / 8.4s / 1.013x / -8.7 dBFS |
| 6 | Câu hỏi có ngữ điệu (Questions) | 4.086s / 9.036s / 0.452x / -1.17 dBFS | 6.437s / 6.4s / 1.006x / -2.47 dBFS |
| 7 | Thuyết minh truyền cảm (Emotional narration) | 3.766s / 8.479s / 0.444x / -0.4 dBFS | 5.956s / 6.4s / 0.931x / -3.62 dBFS |
| 8 | Câu ngắn dứt khoát (Short sentences) | 2.171s / 4.189s / 0.518x / -0.4 dBFS | 2.857s / 3.04s / 0.94x / -2.9 dBFS |
| 9 | Câu phức dài (Long complex sentence) | 5.238s / 12.863s / 0.407x / -0.57 dBFS | 8.695s / 9.52s / 0.913x / -4.48 dBFS |
| 10 | Ngắt nghỉ tự nhiên (Natural pauses) | 4.85s / 11.708s / 0.414x / -0.72 dBFS | 7.48s / 7.84s / 0.954x / -4.81 dBFS |

## Pronunciation & Human Listening Review Notes
- Automated Audio QA verified sample rate, clipping, loudness, silence ratio, and duration on all generated WAV files.
- Human ear review is recommended on the two stitched 10-sentence WAV files above for final subjective preference on regional tone, English code-switching (`Remotion`, `FastAPI`, `ONNX Runtime`, `H.264`), and emotional cadence.
- Neither model is claimed to be universally best without human listening sign-off; both remain selectable in Voice Studio (one at a time via isolated sidecar).
