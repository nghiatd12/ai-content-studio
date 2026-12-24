# Free-Only Audio Generation Architecture & Provider Registry

> **Chính sách hiện hành:** `AUDIO_MODE=FREE_ONLY` · `ALLOW_PAID_PROVIDERS=false` · `ALLOW_PAID_API_CALLS=false` · `ENABLE_AUTO_BILLING=false`  
> **Nguyên tắc tuyệt đối:** Không phát sinh bất kỳ khoản phí API nào, không yêu cầu nạp credit, không bật Cloud Billing, không tự chuyển sang provider trả phí khi lỗi, không dùng TTS giả lập giọng hát, và không tự bịa timestamp lời bài hát.

---

## 1. Phân loại kiểm soát chi phí (Cost Control Classification)

Mọi tác vụ âm thanh & âm nhạc trong hệ thống đều được gắn nhãn rõ ràng:
- **`FREE_LOCAL`**: Xử lý 100% cục bộ trên Windows (`LocalAudioProvider`, `ManualVoiceRecordingProvider`, `LocalTTSProvider`, phân tích DSP bằng FFmpeg/FFprobe + Python + Librosa, render bằng Remotion & FFmpeg).
- **`FREE_WEB_MANUAL`**: Quy trình human-in-the-loop miễn phí trên trình duyệt cá nhân (`ManualMusicProvider` xuất lời + prompt phối khí cho Suno Free / công cụ web, `ExternalTTSManualImportProvider`, sao chép prompt sáng tác lời sang Google AI Studio). Không scraping, không browser automation, không vượt hạn chế tải xuống.
- **`PAID_DISABLED`**: Tất cả các nhà cung cấp có API trả phí / yêu cầu prepaid credits / Cloud Billing — **bị khóa cứng ở backend**, tuyệt đối không thực thi và không gửi bất kỳ HTTP request nào trong chế độ `FREE_ONLY`.

---

## 2. Bảng Registry Nhà cung cấp Âm nhạc & Giọng đọc (Minh bạch 7 tiêu chí)

### A. Danh sách ACTIVE trong `FREE_ONLY` mode

| Provider | Phân loại | Is Free | Requires Subscription | Requires Prepaid Credits | Requires API Billing | Commercial Usage Allowed | Download Allowed | API Available | Ghi chú |
|---|---|---|---|---|---|---|---|---|---|
| **`ManualMusicProvider`** *(Chính)* | `FREE_WEB_MANUAL` | Có | Không | Không | Không | **Phụ thuộc điều khoản nguồn** *(Suno Free chỉ thử nghiệm phi thương mại)* | Có *(chỉ nhập file hợp pháp người dùng sở hữu/được phép)* | Không *(Handoff thủ công)* | Xuất lyrics + music prompt + arrangement (genre, tempo, mood, nhạc cụ), mở web ngoài & nhập MP3/WAV. |
| **`LocalAudioProvider`** | `FREE_LOCAL` | Có | Không | Không | Không | Có *(tài sản tự sở hữu/bản quyền tự do)* | Có | Local | Nhập MP3/WAV, vocal recording, instrumental recording, xem sóng âm & metadata FFprobe/Librosa. |
| **`ManualVoiceRecordingProvider`** | `FREE_LOCAL` | Có | Không | Không | Không | Có *(giọng người dùng tự thu)* | Có | Local | Ghi âm trực tiếp từ microphone trình duyệt hoặc tải tệp thu âm cá nhân. |
| **`ExternalTTSManualImportProvider`** | `FREE_WEB_MANUAL` | Có | Không | Không | Không | Phụ thuộc điều khoản công cụ nguồn | Có | Không *(Handoff thủ công)* | Sao chép lời thuyết minh tiếng Việt ra công cụ TTS miễn phí bên ngoài và nhập tệp WAV/MP3 vào dự án. |
| **`LocalTTSProvider`** | `FREE_LOCAL` | Có | Không | Không | Không | Có | Có | Local *(chỉ kích hoạt khi máy có giọng tiếng Việt SAPI5 `vi-VN` hoặc model Piper `vi_VN`)* | Kiểm tra thực tế máy hiện tại: Windows SAPI5 hiện chỉ cài giọng `en-US` (chưa có `Microsoft An vi-VN`), nên ưu tiên ghi âm trực tiếp / nhập file giọng đọc hoặc cài thêm Piper `vi_VN`. |

### B. Danh sách DISABLED (`PAID_DISABLED`) trong `FREE_ONLY` mode (chỉ lưu trữ kiến trúc)

| Provider | Phân loại | Is Free | Requires Subscription | Requires Prepaid Credits | Requires API Billing | Commercial Usage Allowed | Download Allowed | API Available | Lý do khóa |
|---|---|---|---|---|---|---|---|---|---|
| `GoogleLyriaMusicProvider` | `PAID_DISABLED` | Không | Không | Không | **Có** | Có (Paid API) | Có | Có (`v1beta`) | Yêu cầu Gemini API Paid Tier Billing. |
| `ElevenLabsMusicProvider` | `PAID_DISABLED` | Không *(Free không thương mại)* | **Có** | Không | **Có** | Chỉ trên gói trả phí | Có | Có | Yêu cầu gói trả phí / API billing. |
| `MurekaMusicProvider` | `PAID_DISABLED` | Không | Không | **Có** (\$30+) | **Có** | Có (Paid API) | Có | Có | Yêu cầu nạp tiền trước (Prepaid Credits). |

---

## 3. Phân tích âm thanh cục bộ (Audio DSP Analyzer — `FREE_LOCAL`)
Chạy 100% offline bằng **FFmpeg + FFprobe + Python + Librosa**:
- Đọc metadata thực tế: `duration_ms`, `sample_rate`, `channels`, `codec`.
- Tính **RMS Waveform** (`librosa.feature.rms`), **Onset Detection** (`librosa.onset.onset_detect`), **Beat Tracking & BPM Estimation** (`librosa.beat.beat_track`), và **Audio Segmentation** (phân vùng đoạn hoạt động/nghỉ dựa trên RMS & năng lượng phổ).
- Provenance rõ ràng: `PROVIDER_SYNCED` | `AUDIO_ANALYSIS_DRAFT` | `USER_EDITED` — không bao giờ tự nhận timestamp tạo từ BPM là đồng bộ chính xác.
