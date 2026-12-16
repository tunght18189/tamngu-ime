# Tam Ngữ IME

Bộ gõ 3 ngôn ngữ cho Windows, viết bằng Python, dùng cá nhân:

| Chế độ | Biểu tượng | Cách gõ |
|---|---|---|
| **English** | `EN` (xám) | Gõ bình thường, bộ gõ không can thiệp |
| **Tiếng Việt** | `VI` (đỏ) | Telex: `aa`→â, `aw`→ă, `ow`→ơ, `uw`/`w`→ư, `dd`→đ, dấu `s f r x j`, xoá dấu `z` |
| **中文 Pinyin** | `中` / `繁` (xanh lá) | Gõ pinyin → chọn chữ bằng số `1-9` hoặc `Space`. Có giản thể và phồn thể |

## Cài đặt

### Cách 1: tải file .exe (không cần cài Python)

1. Vào [Releases](https://github.com/tunght18189/tamngu-ime/releases/latest) → tải **TamNgu.exe** ở mục *Assets*.
2. Chạy `TamNgu.exe`. Biểu tượng bộ gõ xuất hiện ở khay hệ thống (góc phải taskbar, có thể nằm trong mũi tên `^`).
3. Windows SmartScreen có thể cảnh báo vì file chưa ký số: bấm **More info → Run anyway**.

### Cách 2: chạy từ mã nguồn

```bat
git clone https://github.com/tunght18189/tamngu-ime.git
cd tamngu-ime
py -m pip install -r requirements.txt
pyw main.py
```

> Hãy đặt bàn phím Windows ở **English (US)** và tắt Unikey/EVKey/bộ gõ khác để không bị gõ chồng.

## Bảng điều khiển

Chuột phải vào biểu tượng ở khay hệ thống → **Bảng điều khiển…** (giống bảng của Unikey). Có 6 thẻ:

| Thẻ | Nội dung |
|---|---|
| **Chung** | Ngôn ngữ khi khởi động, khởi động cùng Windows, cách ghi nhớ ngôn ngữ khi chuyển cửa sổ, thông báo |
| **Phím tắt** | Đặt phím chuyển ngôn ngữ (xem dưới) |
| **Tiếng Việt** | Kiểu đặt dấu hòa/hoà, w → ư, tự khôi phục từ tiếng Anh |
| **Tiếng Trung** | Giản thể / phồn thể, số chữ mỗi trang, cỡ chữ, dấu câu kiểu Trung |
| **Ứng dụng** | Ứng dụng luôn dùng một ngôn ngữ cố định; xem và xoá các ứng dụng đã tự ghi nhớ |
| **Ô nhập liệu** | Ngôn ngữ theo từng ô trong ứng dụng (Thunderbird: To/Subject English, nội dung Tiếng Việt) |

Nút **OK / Huỷ / Áp dụng / Mặc định** như Unikey. Thay đổi có hiệu lực ngay, không cần khởi động lại.

## Phím tắt

Mặc định:

| Phím | Tác dụng |
|---|---|
| `Ctrl + Shift + Space` | Xoay vòng EN → VI → 中 |
| `Alt + Z` | Bật/tắt nhanh tiếng Việt (VI ↔ EN) |
| `Ctrl + Shift + F` | Giản thể ↔ phồn thể (khi đang ở chế độ 中) |
| Bấm chuột trái vào biểu tượng khay | Xoay vòng chế độ |

Đổi trong **Bảng điều khiển → Phím tắt**:

- **Bật/tắt tiếng Việt** chọn nhanh **Ctrl + Shift** hoặc **Alt + Z** như Unikey, hoặc **Khác** để tự đặt.
- Mỗi việc (xoay vòng, sang English, sang Tiếng Việt, sang 中文, giản/phồn thể, mở bảng điều khiển) có ô riêng: bấm **Đặt…** rồi nhấn tổ hợp phím muốn dùng. `Esc` để huỷ, `Backspace` để bỏ phím tắt, **Xoá** để không dùng.
- Phím tắt có thể chỉ gồm phím bổ trợ như **Ctrl + Shift**, **Alt + Shift**: nhấn rồi thả, không bấm phím nào khác. Vì vậy `Ctrl + Shift + T` (mở lại tab) hay `Ctrl + Shift + Space` vẫn hoạt động bình thường.
- Bảng điều khiển báo đỏ nếu hai việc trùng một phím tắt.

Khi đang gõ pinyin:

| Phím | Tác dụng |
|---|---|
| `1`–`9` | Chọn chữ theo số |
| `Space` | Chọn chữ đang tô xanh |
| `Enter` | Gõ ra nguyên chữ cái latinh |
| `-` `=` / `PgUp` `PgDn` | Lật trang |
| `←` `→` `↑` `↓` | Di chuyển ô chọn |
| `'` | Ngắt âm tiết (`xi'an` → 西安) |
| `Esc` | Huỷ |
| `Backspace` | Xoá một chữ cái pinyin |

Gõ tắt chữ đầu cũng được: `bjdx` → 北京大学. Gõ dài như `nihaoshijie` thì chọn dần từng cụm. Từ bạn hay chọn sẽ tự lên đầu danh sách.
Ở chế độ 中, dấu câu tự đổi sang kiểu Trung Quốc: `,`→`，` `.`→`。` `?`→`？` `!`→`！` …

## Ghi nhớ ngôn ngữ theo ứng dụng / cửa sổ

Bộ gõ nhớ bạn dùng ngôn ngữ nào ở đâu và tự đổi khi bạn chuyển cửa sổ: nhắn Zalo bằng tiếng Việt, chuyển sang VS Code là về English, mở WeChat lại thành 中文. Biểu tượng khay và thông báo nhỏ giữa màn hình cho biết chế độ hiện tại.

Chọn trong menu khay → **Ghi nhớ ngôn ngữ**, hoặc **Bảng điều khiển → Chung**:

| Lựa chọn | Cách hoạt động |
|---|---|
| **Theo từng ứng dụng** (mặc định) | Mọi cửa sổ của cùng một ứng dụng dùng chung ngôn ngữ dùng lần gần nhất. Được lưu lại sau khi tắt máy. |
| **Theo từng cửa sổ** | Mỗi cửa sổ nhớ riêng (vd hai cửa sổ Chrome khác nhau). Cửa sổ mới lấy theo lần gần nhất của ứng dụng đó. Phần nhớ theo cửa sổ mất khi thoát bộ gõ. |
| **Tắt** | Dùng chung một chế độ cho mọi nơi. |

- Ứng dụng chưa từng dùng thì giữ nguyên chế độ hiện tại.
- Từ đang gõ dở bị huỷ khi chuyển cửa sổ, không nối sang cửa sổ mới.
- Taskbar, Alt+Tab, menu Start… được bỏ qua, không làm đổi chế độ.
- Ứng dụng Store (UWP) được nhận đúng tên thật, không bị gộp chung.
- **Quên tất cả đã ghi nhớ** trong cùng menu để xoá sạch.
- Muốn một ứng dụng **luôn** dùng một chế độ (vd game luôn English), thêm ở **Bảng điều khiển → Ứng dụng** (hoặc `app_rules` trong file cấu hình). Ứng dụng có quy tắc cố định thì không bị ghi đè khi bạn đổi tạm chế độ.

Dữ liệu ghi nhớ nằm ở `%APPDATA%\TamNgu\app_modes.json` (tên ứng dụng → `en`/`vi`/`zh`), có thể sửa tay.

## Ngôn ngữ theo từng ô nhập liệu (vd soạn thư Thunderbird)

Trong cùng một cửa sổ, bộ gõ đổi ngôn ngữ theo ô bạn đang nhập. Cài sẵn cho **Thunderbird**:

| Ô | Ngôn ngữ |
|---|---|
| To, Cc, Bcc, Subject (ô một dòng) | English – gõ địa chỉ email không bị thành chữ Việt |
| Nội dung thư (vùng soạn thảo) | Tiếng Việt |

- Đổi ngôn ngữ bằng phím tắt khi đang ở một ô thì bộ gõ **nhớ riêng ô đó** (vd muốn Subject gõ tiếng Việt: bấm vào Subject, đổi sang tiếng Việt một lần là xong).
- Thêm ứng dụng khác hoặc đổi ngôn ngữ mặc định ở **Bảng điều khiển → Ô nhập liệu**.
- Bộ gõ nhận biết ô qua tính năng trợ năng (accessibility) của Windows. Lần đầu mở Thunderbird sau khi bật bộ gõ, có thể cần bấm vào một ô một lần để bộ gõ bắt đầu nhận diện.
- Ứng dụng không cung cấp thông tin trợ năng thì không phân biệt được từng ô; khi đó vẫn dùng ghi nhớ theo ứng dụng/cửa sổ như bình thường.

Đã kiểm tra tự động với Thunderbird thật trên máy Windows của GitHub Actions (`tests/test_thunderbird.py`).

## Tiếng Việt – vài điểm hay

- Gõ dấu tự do: `tieengs`, `tieesng`, `tiengse` đều ra **tiếng**.
- Tự khôi phục từ tiếng Anh: `class`, `windows`, `string`, `google` giữ nguyên.
- Gõ lặp để huỷ: `ass` → `as`, `aaa` → `aa`, `ddd` → `dd`, `ww` → `w`.
- `xoong` gõ là `xooong`.
- Kiểu đặt dấu cũ (**hòa, thúy**) hoặc mới (**hoà, thuý**): đổi trong menu khay.

## Cấu hình nâng cao

Mọi tuỳ chọn đều chỉnh được trong Bảng điều khiển. Nếu muốn sửa tay: menu khay → **Mở file cấu hình (nâng cao)** (`%APPDATA%\TamNgu\config.json`), sửa xong chọn **Tải lại cấu hình**.

```jsonc
{
  "start_mode": "vi",            // en | vi | zh
  "remember_mode": true,         // nhớ chế độ dùng lần cuối
  "tone_style": "old",           // old = hòa | new = hoà
  "w_as_u": true,                // w đứng riêng thành ư
  "vi_auto_restore": true,       // tự khôi phục từ không phải tiếng Việt
  "zh_traditional": false,       // true = phồn thể
  "zh_fullwidth_punct": true,    // dấu câu kiểu Trung Quốc
  "zh_page_size": 7,             // số chữ mỗi trang (1-9)
  "zh_font_size": 14,
  "show_osd": true,              // hiện thông báo khi đổi chế độ
  "show_settings_on_start": false, // mở bảng điều khiển khi khởi động
  "remember_per": "app",         // app | window | off – ghi nhớ ngôn ngữ
  "osd_on_focus": true,          // báo khi tự đổi chế độ lúc chuyển cửa sổ
  "app_rules": {                 // ứng dụng luôn dùng một chế độ cố định
    "valorant.exe": "en",
    "wechat.exe": "zh"
  },
  "field_apps": {                // ngôn ngữ theo ô nhập: single = ô một dòng, multi = vùng soạn thảo
    "thunderbird.exe": {"single": "en", "multi": "vi"}
  },
  "hotkeys": {
    "cycle": "ctrl+shift+space",
    "english": "", "vietnamese": "", "chinese": "",
    "toggle_vi_en": "alt+z",       // hoặc "ctrl+shift" như Unikey
    "toggle_traditional": "ctrl+shift+f",
    "settings": ""                 // mở bảng điều khiển
  }
}
```

Phím tắt viết dạng `ctrl+alt+shift+win+<phím>` hoặc chỉ phím bổ trợ như `ctrl+shift`, phím là `a`–`z`, `0`–`9`, `space`, `f1`–`f12`, `` ` ``, `tab`… Để `""` nếu không dùng.

Nhật ký lỗi: `%APPDATA%\TamNgu\tamngu.log`. Nếu thấy gõ bị trễ, mở file này: bộ gõ ghi lại mỗi lần một phím xử lý quá 40 ms, mỗi lần tự cài lại hook bàn phím, và thống kê thời gian xử lý phím khi thoát.

## Cách hoạt động

Bộ gõ dùng *low-level keyboard hook* của Windows (giống Unikey): bắt từng phím, tính lại chữ, rồi xoá ký tự cũ bằng Backspace và gửi chữ mới bằng `SendInput` dạng Unicode.

```
main.py
tamngu/
  telex.py       engine Telex (không phụ thuộc Windows)
  pinyin.py      engine Pinyin + từ điển + ghi nhớ từ hay dùng
  controller.py  quyết định chặn phím / gửi chữ cho từng chế độ
  keys.py        mã phím, phân tích phím tắt
  win32.py       hook bàn phím/chuột, theo dõi cửa sổ đang dùng, SendInput (ctypes)
  a11y.py        nhận biết ô đang nhập qua Windows Accessibility (MSAA)
  ui.py          cửa sổ chọn chữ Hán, thông báo đổi chế độ (Tkinter)
  settings.py    Bảng điều khiển (Tkinter)
  tray.py        biểu tượng khay hệ thống (pystray)
  app.py         ghép mọi thứ lại, khởi động cùng Windows
data/pinyin.tsv.gz   ~110.000 từ/chữ Hán kèm tần suất, giản thể + phồn thể
tools/build_dict.py  tạo lại từ điển
tests/               test (phần Windows chỉ chạy trên Windows)
```

## Phát triển

```bat
py -m pip install -r requirements-dev.txt
py -m pytest -q
```

Tạo lại từ điển (nguồn: [jieba](https://github.com/fxsjy/jieba) cho tần suất từ, [pypinyin](https://github.com/mozillazg/python-pinyin) cho phiên âm, [OpenCC](https://github.com/yichen0831/opencc-python) cho phồn thể):

```bat
py tools\build_dict.py --min-freq 10
```

Mỗi lần push lên `main`, GitHub Actions chạy test trên Linux và Windows rồi build `TamNgu.exe`.

**Ra bản phát hành mới:**

1. Tăng `__version__` trong `tamngu/__init__.py` (vd `0.3.0`) và push lên `main`.
2. Trên GitHub: **Releases → Draft a new release** → *Choose a tag* gõ `v0.3.0` → *Create new tag* → viết ghi chú → **Publish release**.
3. Khoảng 1–2 phút sau, GitHub Actions tự build và gắn `TamNgu.exe` vào bản phát hành đó.

## Giới hạn đã biết

- Không gõ được vào cửa sổ chạy quyền Administrator trừ khi chạy bộ gõ bằng quyền Administrator.
- Một số ô có tự hoàn thành (thanh địa chỉ trình duyệt) đôi khi nuốt ký tự khi bộ gõ xoá–gõ lại; nếu gặp, gõ tiếp hoặc tắt tiếng Việt tạm thời.
- Game và phần mềm điều khiển từ xa có thể không nhận ký tự Unicode gửi giả lập.
- Phần mềm diệt virus có thể cảnh báo vì chương trình dùng keyboard hook (giống mọi bộ gõ kiểu Unikey).
- Vị trí cửa sổ chọn chữ Hán lấy theo con trỏ soạn thảo; ứng dụng nào không báo vị trí con trỏ thì cửa sổ hiện cạnh chuột.

## Giấy phép

MIT. Từ điển được tạo từ dữ liệu của jieba (MIT), pypinyin (MIT) và OpenCC (Apache-2.0).
