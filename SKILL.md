---
name: clean-my-mac
description: Dọn dung lượng ổ đĩa trên máy Mac này - folder build của các project (Swift, Rust, Flutter, Android, Next.js), node_modules, venv, iOS Simulator, XCTestDevices, Android Emulator, Docker/Kiri. Dùng ngay khi user nói "clean máy", "dọn máy", "máy đầy", "hết dung lượng", "xóa folder build", "xóa cache", "reset simulator", "clean project", "dọn docker", "free up disk space", "clean my mac", kể cả khi không nhắc tên skill. Không dùng cho clean code/refactor hay build lỗi của một project.
---

# Clean my Mac

Các chỗ tốn dung lượng đã được tìm sẵn và nằm trong script, nên không cần dò lại ổ đĩa. Không đọc code của project: script nhận biết ngôn ngữ qua file cấu hình.

## Quy trình

1. **Quét** (chỉ đọc):
   ```bash
   python3 -I ~/.claude/skills/clean-my-mac/scripts/clean.py scan
   ```
   Script tự tìm các thư mục project thường gặp trong home. Thiếu thì thêm `--roots ~/duong-dan,~/khac`. Nếu có `~/.config/clean-my-mac/notes.md` thì đọc, đó là ghi chú riêng của máy.
2. **Hỏi user một lần, trước khi xóa**, gồm hai ý:
   - Xóa nhóm nào? Kèm dung lượng và xóa thì mất gì.
   - **Giữ lại project nào?** Đưa danh sách project ở cuối kết quả quét, nêu project có dấu `có thể đang làm` lên đầu và gợi ý giữ chúng. Hỏi lại mỗi lần chạy, không dùng câu trả lời của lần trước, vì project đang làm thay đổi theo thời gian.

   Ý nào user đã nói rõ trong yêu cầu lần này thì không hỏi lại ý đó.
3. **Xóa** các nhóm hoặc mục user chọn:
   ```bash
   python3 -I ~/.claude/skills/clean-my-mac/scripts/clean.py clean --group build,xctest --keep app-a,app-b
   python3 -I ~/.claude/skills/clean-my-mac/scripts/clean.py clean --ids 3,7 --keep none
   ```
   `--keep` là bắt buộc và nhận một phần tên project hoặc tên simulator. Chỉ dùng `none` khi user nói không cần giữ gì. Tên không khớp mục nào thì script dừng, không xóa.

   Script tự kiểm tra lại từng mục ngay trước khi xóa, nên không cần tự verify thêm. Thêm `--dry-run` để chỉ thử. Lệnh có thể lâu: đặt timeout 600000.
4. **Báo kết quả** bằng số `df` trước và sau, cùng các mục `SKIP` và lý do. Không cố xóa mục bị `SKIP` bằng cách khác; nói cho user quyết định.

## Các nhóm

| Nhóm | Gồm | Xóa thì |
|---|---|---|
| `build` | `.build`, `target`, `.next`, cache Xcode/Flutter/Gradle trong `build` | Build lại lâu hơn. Flutter cần `flutter pub get` |
| `deps` | `node_modules`, `.venv`, `venv` | Phải cài lại package |
| `derived` | Xcode DerivedData, chung cho mọi project nên `--keep` không tách ra được: nói rõ điều này nếu user có project cần giữ | Build lại lâu hơn. Phải tắt Xcode trước |
| `xctest` | Simulator bản sao do UI test song song tạo ra | Không mất gì đáng kể, Xcode tự tạo lại |
| `sim` | Simulator đang tắt | Mất app và dữ liệu test trong máy đó |
| `avd` | Android Emulator (giữ `sdcard.img`) | Mất app và dữ liệu test |
| `docker-images` | Image không container nào dùng | Tải lại; image ghi `local build` phải build lại |
| `report` | Chỗ chỉ báo số, script không xóa | Xem bên dưới |

## Những chỗ cần cẩn thận

- **Không xóa volume Docker**: không chạy `docker volume prune` hay `docker system prune --volumes`, vì volume không gắn container vẫn có thể là database của project. Script dùng context Docker đang chọn, có thể là Docker Desktop, Kiri, OrbStack..., nên xem `docker context ls` trước khi kết luận dữ liệu nằm ở đâu.
- **Folder có file đã commit vào git** thì script bỏ qua. Muốn xóa phải hỏi user và nói rõ git sẽ báo file bị xóa. Với venv, lưu danh sách phiên bản thư viện trước.
- **Bản phát hành** (`.xcarchive`, `.ipa`, `.aab`), `release-*`, `debug-info`, video và screenshot trong folder build được giữ, vì dSYM cần để đọc crash log và không tạo lại y hệt được.
- **Dung lượng simulator bị tính trùng** do APFS dùng chung vùng đĩa: con số quét được là mức tối đa. Đừng hứa trước, chỉ báo theo `df`. Ổ trống có thể tăng dần trong vài phút.
- Kiểm tra tiến trình bằng `pgrep -f` dễ khớp nhầm chính lệnh đang chạy; script so theo tên chương trình để tránh việc này.

## Cập nhật

Phát hiện chỗ tốn dung lượng mới thì thêm vào `scripts/clean.py`. Thông tin riêng của máy chỉ ghi vào `~/.config/clean-my-mac/notes.md`, không ghi vào skill.
