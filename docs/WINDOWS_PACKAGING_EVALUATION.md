# Đánh giá Đóng gói Desktop trên Windows (M9.5)

Tài liệu này đánh giá trung thực các phương án đóng gói **AI Content Studio** thành ứng dụng desktop trên Windows 10/11 sau khi ứng dụng web cục bộ (`FastAPI + SQLite + FFmpeg + React/Vite`) đã hoạt động ổn định qua toàn bộ M0–M9.

## 1. Kiến trúc hiện tại (Local Web App — Đang khuyến nghị cho MVP cá nhân)
- **Cách chạy**: PowerShell scripts (`scripts/setup-local.ps1`, `scripts/start-local.ps1`, `scripts/stop-local.ps1`), tự động tìm cổng trống nếu cổng 8000/5173 đang bận, kiểm tra `/health`, **không yêu cầu quyền Administrator**.
- **Ưu điểm**:
  - Cập nhật nhanh, dễ sao lưu `data/ai_content_studio.db` + `storage/` bằng công cụ Backup/Restore tích hợp.
  - Không cần cài Rust toolchain hay Visual Studio C++ Build Tools trên máy người dùng.
  - Tương thích hoàn hảo với FFmpeg/FFprobe và môi trường Python venv cục bộ.
  - Có thể mở nhiều tab trình duyệt song song (VD: một tab Storyboard, một tab Báo cáo phân tích video).

## 2. Đánh giá Tauri v2 Desktop Wrapper (Cho giai đoạn phân phối bản cài `.msi`/`.exe`)
- **Kiến trúc dự kiến**: Tauri v2 (WebView2 có sẵn trên Windows 10/11) đóng vai trò cửa sổ desktop nhẹ (~15MB), khởi chạy backend Python sidecar (`uvicorn`) và FFmpeg binary đính kèm.
- **Ưu điểm**: Trải nghiệm ứng dụng native có icon ngoài màn hình, system tray, không mở cửa sổ terminal.
- **Chi phí / Rủi ro**:
  - Cần cài Rust (`rustup`, `cargo`) + MSVC Build Tools để build trên Windows.
  - Cần đóng gói Python sidecar (PyInstaller / Nuitka) tăng kích thước bản cài ~80–150MB và cần ký số (code signing) để tránh cảnh báo Windows SmartScreen.
- **Quyết định kỹ thuật (M9.5)**:
  - **Giữ Local Web App với `start-local.ps1` / `stop-local.ps1` làm phương thức vận hành chính** vì ổn định, minh bạch, dễ bảo trì và không cần quyền admin.
  - Chỉ nên thêm lớp vỏ **Tauri v2** ở bước phân phối rộng rãi sau khi người dùng xác nhận nhu cầu cài đặt không cần Python/Node.
