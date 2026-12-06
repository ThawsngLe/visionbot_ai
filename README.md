# VISION BOT AI (extension OhStem App)

Khối hỏi AI cho robot VISION BOT (ORC Hub, Yolo UNO). Robot gọi máy chủ AI Vision Bot qua WiFi bằng thư viện `vb_ai.py` (async). Bản thử đợt B, tên cuối cùng của extension và của khối sẽ chốt sau.

Repo: https://github.com/ThawsngLe/visionbot_ai

## Thêm extension vào OhStem App

1. Mở https://app.ohstem.vn, chọn **Yolo UNO**, **Lập trình**.
2. Cuối cột khối, bấm **MỞ RỘNG**.
3. Trong ô tìm kiếm, dán `https://github.com/ThawsngLe/visionbot_ai`, bấm Enter. Thẻ **VISION BOT AI** hiện ra.
4. Bấm vào thẻ. App hỏi "Tải thư viện" (nạp `vb_ai.py` lên mạch): chọn **Bỏ qua** nếu mạch đã có thư viện, hoặc **Tải** để nạp (app ghi đè các file thư viện lên mạch).
5. Thêm cả extension **VISION BOT** (`https://github.com/rnd-kdi/visionbot_espcam`), vì khối "AI lái tới vật" và các ví dụ dùng khối động cơ, cảm biến góc của VISION BOT.
6. Danh mục **VISION BOT AI** xuất hiện cuối cột khối, gồm 9 nhóm: Kết nối, Quyết định, Nhìn ảnh, Kiểm việc, Tìm và tới vật, Sa bàn, Lệnh bằng lời, Sự kiện, Hỏi chữ.

Cách nhanh cho lớp học: nhập một file ví dụ trong `vi-du/*.json` (nút thư mục, **Nhập project**). File này ghi sẵn địa chỉ GitHub của hai extension nên app tự cài nếu máy chưa có.

## Yêu cầu của app đối với repo

- Repo công khai. Nhánh mặc định lấy từ GitHub (app hỏi `GET /repos/{owner}/{repo}`), không cần tên `main`.
- Ở gốc repo (không để trong thư mục con): `config.json`, `toolbox.xml`, `definition.js`, `languages/vi.js`, `languages/en.js`, `poster.png`, mọi file ghi trong `libs` của `config.json` (`vb_ai.py`, `vb_ai_truc_tiep.py`).
- Thiếu một file trong `libs` thì app vẫn nạp extension nhưng lưu chữ `404: Not Found` làm nội dung thư viện, và khi bấm Tải thư viện, mã app ghi nội dung đã lưu (chữ đó) lên mạch thay cho thư viện (suy từ mã app, chưa thử vì không ghi lên mạch). Phải đủ file.
- Sau khi push, app lấy file qua `raw.githubusercontent.com` (có bộ nhớ đệm vài phút). Đóng và mở lại hộp MỞ RỘNG, hoặc bấm thẻ lần nữa để cập nhật.

## Thiết lập trong chương trình

Đặt ở đầu chương trình (khối `khi Yolo UNO khởi động`):

1. Các khối khởi tạo của VISION BOT (động cơ encoder trái, phải, cảm biến góc).
2. `AI kết nối WiFi tên [..] mật khẩu [..]`.
3. `AI cài đặt máy chủ [http://192.168.1.30:8620] token [..] camera IP [..] chế độ [máy chủ]`. Token do giáo viên phát. Camera IP là địa chỉ của Camera AI (máy chủ tự lấy ảnh `/capture`, chỉ nhận địa chỉ 192.168.x.x hoặc 10.x.x.x).

Luật an toàn (ví dụ siêu âm dưới 10 cm thì dừng) phải đặt trong chương trình, **trước** khối hỏi AI. AI chỉ chọn trong các lựa chọn cho sẵn; mọi lỗi (mất mạng, hết ngân sách, ảnh bị chặn, không chắc) đều ra `hoi_nguoi` hoặc kết quả an toàn, chương trình nên có nhánh "hỏi người".

## Danh sách khối

Xem `bao-cao/b3.md` (bảng khối và mã Python sinh ra). Khối gọi AI là khối lệnh, mã sinh `await ai.xxx(...)`. Khối đọc kết quả là khối giá trị đọc thuộc tính của `ai`:

| Thuộc tính | Khối đọc |
|---|---|
| `ai.da_chon`, `ai.tin_cay`, `ai.loi`, `ai.ms` | AI đã chọn, độ tin cậy của AI, lần hỏi AI vừa rồi lỗi?, thời gian hỏi AI |
| `ai.tra_loi` | AI trả lời của câu, kết quả AI nhìn, độ tin cậy của câu |
| `ai.dat` | AI kiểm: việc đã xong chắc chắn? |
| `ai.thay`, `ai.goc_do`, `ai.khoang_cm` | AI thấy vật?, góc tới vật, khoảng cách tới vật |
| `ai.vat`, `ai.lenh_drive` | số vật và toạ độ vật trên sa bàn, lệnh drive |
| `ai.ke_hoach`, `ai.hoi_lai`, `ai.tu_choi` | số bước của kế hoạch, câu AI hỏi lại, lí do từ chối |
| `ai.xay_ra`, `ai.chu` | sự kiện đã xảy ra?, câu trả lời chữ |

`AI lái tới vật` lặp tối đa 5 bước: tìm vật, xoay bằng `visionbot.turn_left_degree` hoặc `turn_right_degree`, tiến bằng `visionbot.forward_for(..., unit=CM)` (mỗi bước tối đa 20 cm). Dừng khi `ai.loi`, khi mất vật, hoặc khi vật cách không quá khoảng dừng. Khối này không đọc siêu âm: luật dừng khi có vật cản phải đặt riêng.

`đăng kí kĩ năng [tên]` biến phần thân thành hàm `async` và đặt vào `vbai_ki_nang['tên']`. Bộ chạy kế hoạch của `vb_ai.py` gọi hàm với đối số tên (`cm=30`), nên khối `tham số [cm] của kĩ năng` đọc được. Kĩ năng lỗi thì dùng `báo lỗi kĩ năng`.

## Ví dụ (`vi-du/`)

| File | Việc |
|---|---|
| `vi-du-1-nga-tu` | Siêu âm dưới 10 cm thì dừng; không thì tóm tắt trạng thái, hỏi AI chọn đi thẳng, rẽ trái, rẽ phải; AI không chắc thì dừng và báo cần người giúp |
| `vi-du-2-phan-loai-rac` | AI nhìn ảnh phân loại rác (hữu cơ, tái chế, khác), rẽ về thùng tương ứng; tin cậy dưới 0,8 thì hỏi người |
| `vi-du-3-kiem-vao-thung` | Chụp ảnh trước, mở và đóng càng, nhờ AI kiểm vật đã vào thùng chưa |
| `vi-du-4-lai-toi-vat` | Lái tới chai nước theo tên (tối đa 5 bước), báo khi mất vật hoặc lỗi |
| `vi-du-5-lenh-bang-loi` | Đăng kí kĩ năng đi thẳng, xoay, dừng, hỏi người; thực hiện lệnh bằng lời |

Mỗi ví dụ có file `.xml` (khối Blockly) và `.json` (project của OhStem App).

## Không đưa lên repo

Khoá API, token, mật khẩu WiFi. `.gitignore` đã chặn `*.env` và `secrets/`. Token trong ví dụ là chữ giữ chỗ.
