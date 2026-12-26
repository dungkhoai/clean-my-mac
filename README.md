# clean-my-mac

Skill cho [Claude Code](https://claude.com/claude-code) để dọn dung lượng ổ đĩa máy Mac của lập trình viên: folder build (Swift, Rust, Flutter, Android, Next.js), `node_modules`, `venv`, Xcode DerivedData, iOS Simulator, XCTestDevices, Android Emulator và image Docker không dùng.

## Cài đặt

```bash
git clone https://github.com/dungkhoai/clean-my-mac.git ~/.claude/skills/clean-my-mac
mkdir -p ~/.config/clean-my-mac
cat > ~/.config/clean-my-mac/config.json <<'JSON'
{
  "roots": ["~/Projects"],
  "keep": ["ten-project-can-giu"]
}
JSON
```

Sau đó nói với Claude "clean máy" hoặc gõ `/clean-my-mac`.

## Chạy trực tiếp

```bash
python3 scripts/clean.py scan                           # chỉ đọc
python3 scripts/clean.py clean --group build --dry-run  # thử, không xóa
python3 scripts/clean.py clean --group build            # xóa thật
```

Cần macOS và Python 3.9 trở lên.

## An toàn

Script kiểm tra lại từng mục ngay trước khi xóa. Nó bỏ qua folder có file đã commit vào git hoặc không nằm trong `.gitignore`, bản phát hành (`.xcarchive`, `.ipa`, `.aab`), project và simulator đang chạy. Nó không xóa volume Docker.

Xóa là không khôi phục được, nên hãy chạy `--dry-run` trước.
