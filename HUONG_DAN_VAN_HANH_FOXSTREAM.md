# CẨM NANG VẬN HÀNH, KIẾN TRÚC, TUỲ BIẾN GIAO DIỆN CÁO & XỬ LÝ SỰ CỐ TOÀN DIỆN — FOXSTREAM (BẢN ALL-IN-ONE V4)

> **Mục đích tài liệu:** Tài liệu này đóng gói trọn bộ kiến trúc **All-In-One v4**, quy trình vận hành tự động trên GitHub Web, cách đổi giao diện/linh vật Cáo, cơ chế cập nhật OTA thẳng về điện thoại và phác đồ xử lý mọi tình huống lỗi cho dự án **FoxStream** (`tuandoan2812/foxstream`).
> - **Dành cho chủ dự án (`tuandoan2812`):** Thao tác 100% bằng chuột trên trình duyệt Web (Windows hoặc Điện thoại), không cần máy Mac, không cần gõ lệnh PowerShell/Terminal.
> - **Dành cho Kỹ thuật viên hoặc bất kỳ AI nào tiếp nhận sau này:** Đọc tài liệu này là nắm trọn 100% quy tắc bất biến, cấu trúc 4 kho lưu trữ sạch và cách bảo trì lâu dài.

### ✨ Điểm mới trọng tâm trên Bản All-In-One v4:
1. **Vá lỗi văng game Switch 2 nặng ký (*ELDEN RING* & *Stellar Blade*):**
   - **ELDEN RING Tarnished Edition (`0400F5802371E000`):** Bổ sung chuẩn phân loại vùng nhớ GPU Ampere `NVN_STORAGE_CLASS_BUFFER` (`0x100`) trong `nvn_tex_storage_class`, bảng SSBO `c0` cho Domain/Tessellation shader (`vka_bind.c` & `dmsh_reflect.py`) và bộ giải mã kho shader `.shaderbnd.dcx` / `.shaderbdlebnd.dcx` (`DFLT` + `KRAK` Oodle). *(Lưu ý: Sau khi cập nhật lên bản v4, hãy bấm **Manage › Prepare again** cho ELDEN RING để ứng dụng trích xuất đủ ~21.260 shader).*
   - **Stellar Blade Complete Edition (`0400341027E14000`):** Mở rộng tự động không gian địa chỉ ảo (Alias VA Region) trên Android lên **128 GiB** cho Switch 2 (và **64 GiB** cho Switch 1 dùng `VirtualAddressMemory`, tốn **0 MB RAM vật lý** nhờ `MAP_NORESERVE`), xử lý dứt điểm lỗi thiếu vùng địa chỉ 62 GiB ở `nninitStartup` (`SVC 0x7`), đồng thời bổ sung lệnh shader `SURED.S32` và `LSLG` Ray Shader.
2. **Tự động cấu hình & chọn thông minh Resolution cho 100% hồ sơ game mới:**
   - Mọi hồ sơ game mới thu hoạch dù chưa có dòng `window_fn` hay `graphics_scale` thủ công đều được tự động gắn dải độ phân giải (`1440p / 1080p Docked / 720p Handheld / 540p`) và đổi trực tiếp ngay trong lúc chơi (SidePanel).
   - Tự động nhận diện dung lượng RAM thiết bị: máy **> 12 GiB RAM** (như **AYN Odin 3 — 14.8 GiB**) tự động chọn **1080p Docked**; máy **<= 12 GiB RAM** tự động chọn **720p Handheld** để chống tràn VRAM.
3. **Chống "chạy ảo" Frame Generation + Nút `📂 Pick Lossless.dll` trực diện:**
   - Gắn băng-rôn trạng thái + nút **`📂 Pick Lossless.dll (Chọn file)`** nổi bật ngay đầu bảng **Frame Generation** (cả ở **Settings** ngoài sảnh lẫn **Game Settings** của từng game).
   - Khi chưa có tệp `Lossless.dll`, hệ thống **chặn bật ảo** `LSFG` (hoặc `Native FG` trên các game chưa hỗ trợ `fg_mv` gốc), tự trả về **Off**, hiện thông báo rõ **`Chưa có Lossless.dll (Tắt)`** và truyền `DM_LSFG=0` xuống nhân C.
4. **Quy chuẩn định dạng gói Game đầu vào (Không dùng `prod.keys` / `title.keys`):**
   - FoxStream giữ nguyên kiến trúc chỉ đọc dữ liệu phẳng không mã hoá (**`.nup`**, gói **NSP không mã hoá / không chứa vé `.tik`**, hoặc thư mục giải nén sẵn **`exefs/` + `romfs/`**). Dự án không tích hợp cơ chế nạp khoá `prod.keys` / `title.keys` để giải mã trực tiếp các gói thương mại có bảo vệ DRM.

---

## PHẦN 1. BỨC TRANH TOÀN CẢNH HỆ SINH THÁI (FOXSTREAM vs TDNATIVE, PEANUTS, LICHII & HOKKAIDO)

### 1. Mô hình Gương Sạch 2 Tầng (2-Tier Clean Mirror — Quy tắc bất biến)
Kho chính `foxstream` **TUYỆT ĐỐI KHÔNG** kết nối trực tiếp tới bất kỳ kho của bên thứ ba nào trên mạng, mà chỉ lấy dữ liệu từ **3 kho gương sạch thuộc sở hữu của chính tài khoản `tuandoan2812`**:

```text
[Kho cộng đồng bên ngoài]                  [Tầng 1: Kho Gương Sạch của bạn]                [Tầng 2: Dự Án Chính All-In-One]
(Chỉ bấm "Sync fork" trên Web)
                                      ┌──► tuandoan2812/TDnative (nhánh android) ────────┐
Banana Native (Android Vulkan) ───────┘    (Lõi Vulkan C, UI Java, On-Device Packer)     │
                                                                                         ├──► tuandoan2812/foxstream (android)
igawa6/peanuts-native ───────────────────► tuandoan2812/peanuts_custom (nhánh dev) ──────┤    • >255 Game Switch 1 & Switch 2
(Kho ~200+ game Switch 1 & vá GPU QCOM)    (Thu hoạch hồ sơ game + chắt lọc vá GPU sạch) │    • Linh vật & Giao diện Cáo riêng
                                                                                         │    • Tự động OTA về thẳng điện thoại
seedds/nxnative ─────────────────────────► tuandoan2812/nxnative_custom (nhánh main) ────┘    • Ký số tự động bằng 1 mật khẩu
(Gốc R&D Switch 2, LDN & NUP mới nhất)     (Thu hoạch Switch 2 0400* + vá LDN/NUP sạch)       • Nạp thẳng Turnip A8xx trong App
```

### 2. Phân biệt rõ FoxStream với Lichii và Hokkaido (Tại sao không trộn code C++ của Lichii/Hokkaido?)
Trong cộng đồng Switch/Switch 2 trên Android hiện có **2 trường phái hoàn toàn khác nhau về mặt kỹ thuật**:

| Dự án | Bản chất kỹ thuật | Ưu điểm & Nhược điểm | Cách FoxStream tận dụng |
| :--- | :--- | :--- | :--- |
| **FoxStream** *(Nền TDnative + Peanuts + nxnative)* | **Pure Native Recompiler (Chạy mã gốc ARM64 trực tiếp, không qua giả lập)** | Tốc độ tối đa, mát máy, tiết kiệm RAM/Pin, có sẵn bộ nâng nét FSR3 / FrameGen LSFG và >255 game Native. Chỉ chạy các game có hồ sơ trong `dm/games/*`. | **Là trái tim chính của dự án bạn.** Tự động gom toàn bộ game Switch 1 từ Peanuts + Switch 2 từ nxnative. |
| **Lichii** *(PC/Linux/Mac)* & **Hokkaido** *(Lichii cho Android)* | **Trình Giả Lập C++ truyền thống** (nhánh con của `Yuzu → Eden → Eglantine`), viết bằng C++20/Kotlin. Từ bản 0.7.0, Hokkaido nhúng thêm APK Banana Native vào bên trong làm "Động cơ phụ số 2". | Chạy tạm được một số game chưa có hồ sơ Native (ở 0.5x độ phân giải, rất nặng máy/ngốn RAM 12–16 GB). Cây thư mục C++ khác 100% với FoxStream nên **không được trộn code C++ vào kho `foxstream`**. | Các tính năng tuỳ biến hay mà bạn thấy (đổi bố cục màn hình chính, hình nền cá nhân, tinh chỉnh `env.txt`, chọn GPU Driver trực tuyến, chủ đề màu sắc) **đều đã có sẵn hoặc được nâng cấp vượt trội ngay trong FoxStream v4**! |
| **Adreno-Tools-Drivers** (`tuandoan2812`) | **Kho biên dịch Driver GPU Turnip `.zip` (Mesa)** nhánh `A8xx`. | Bắt buộc giữ **tách biệt mã nguồn 100%** với `foxstream`. | Trong FoxStream v4, mục **GPU Driver › Install… › Download…** đã ghim kho **`tuandoan2812/Adreno-Tools-Drivers`** lên **vị trí số 1 trên cùng** để bạn bấm tải 1 chạm ngay trong ứng dụng! |

---

## PHẦN 2. TUỲ BIẾN GIAO DIỆN HÌNH CÁO & CÁ NHÂN HOÁ ĐẶC SẮC (KHÔNG BAO GIỜ MẤT KHI SYNC)

Ở bản gốc, ứng dụng mang hình trái chuối vàng (`ic_banana*.xml`) và tông vàng-xanh lá. Với **FoxStream v4**, kịch bản `foxstream_sync.py` tự động biến đổi toàn diện nhận diện thương hiệu ngay cuối mỗi lần Sync/Build:

### Cách 1: Đổi giữa 3 Chủ đề Cáo dựng sẵn chỉ bằng 1 cú click (Khuyên dùng)
Khi chạy **Auto Sync** hoặc **Build APK**, ở ô chọn **`ui_theme`**, bạn có sẵn **3 bộ giao diện Cáo Vector độ nét vô cực**:
1. **`fox_ember` (Mặc định — Cáo Lửa Hồ Ly & Đêm Huyền Bí):** Linh vật Cáo cam rực rỡ trên nền đêm đen xanh thẫm (`#121318`), nút bấm cam lửa nổi bật, chữ sắc nét chuẩn gaming.
2. **`cyber_kitsune` (Cáo Điện Tử Cyberpunk):** Tông Đỏ Hồng Neon (`#FF3B6B`) phối nền Tím Đêm sâu thẳm (`#0F0B1A`) cực kỳ cá tính trên màn hình AMOLED.
3. **`arctic_fox` (Cáo Tuyết Bắc Cực):** Tông Xanh Băng giá (`#38BDF8`) phối nền Xanh Đại Dương tối (`#0B131E`) dịu mắt, thanh lịch.

**Những vị trí tự động biến thành Cáo trên điện thoại của bạn:**
- **Icon Ứng dụng ngoài màn hình chính Android:** Hình Cáo Kitsune tươi cười (hỗ trợ cả chuẩn **Adaptive Icon** mọi hãng máy lẫn chuẩn **Monochrome Icon** đồng bộ màu hệ thống Android 13–16).
- **Thanh tiêu đề (Header) & Màn hình trống trong App:** Gương mặt Cáo FoxStream.
- **Hiệu ứng nền động tương tác (Easter Egg cực vui):** Dưới nền màn hình chính có đàn Cáo mờ trôi chéo nhẹ nhàng; **bạn chạm ngón tay vào chú Cáo nào, chú Cáo đó sẽ "nổ bụp" tung tia lửa cam/neon/băng rồi mọc lại sau 5 giây!**

### Cách 2: Thay Icon App bằng BẤT KỲ bức ảnh Cáo `.png` nào bạn thích (Không cần biết code!)
Nếu bạn tải hoặc tạo được một bức ảnh logo Cáo cực ngầu (nền trong suốt `.png` hoặc hình vuông):
1. Trên web GitHub kho `foxstream`, bấm **Add file** → **Upload files** vào thư mục `foxstream_brand/` với đúng tên tệp là:
   **`foxstream_brand/custom_icon.png`**
2. Bấm **Commit changes**.
3. Lần Build tiếp theo, `foxstream_sync.py` tự động phát hiện file ảnh này, tự căn chỉnh tỷ lệ an toàn chống cắt viền (`432x432` px) và gắn thẳng làm Icon chính của ứng dụng! *(Muốn quay về Cáo Vector mặc định, bạn chỉ cần xoá file `custom_icon.png` đó đi).*

### Cách 3: Tuỳ biến Hình nền riêng & Bố cục thẻ Game ngay trên Điện thoại
Ngay trong ứng dụng **FoxStream** trên điện thoại, mở **Settings (biểu tượng bánh răng) › Appearance**:
- **Home layout (Bố cục màn hình chính):** Đổi tuỳ thích giữa **Row** (Cuộn ngang kiểu Switch 2), **Grid** (Lưới nhiều cột hiện bìa lớn) hoặc **List** (Danh sách gọn nhẹ hiện rõ phiên bản & trạng thái).
- **Background (Hình nền sảnh chờ):** Chọn **Foxes** (Đàn cáo trôi động), **Plain** (Nền tối tối giản), hoặc **My picture** (Chọn bất kỳ hình nền Anime / Cáo chín đuôi / Gaming nào từ Thư viện ảnh điện thoại — ứng dụng tự phủ lớp kính mờ để chữ luôn dễ đọc!).

---

## PHẦN 3. QUY TRÌNH VẬN HÀNH TỰ ĐỘNG "ZERO-TOUCH" HÀNG TUẦN

### Thiết lập 1 lần duy nhất cho Chữ Ký Số Vĩnh Viễn (Chỉ mất 20 giây trên Web — Không cần PC!)
Trước đây muốn phát hành bản chính thức (`dev.foxstream.android`, không có chữ `T` nhỏ ở góc icon và dùng được tự động cập nhật trong app), bạn phải gõ lệnh `keytool` phức tạp trên máy tính.
**Nay ở bản v4, bạn chỉ cần nhập ĐÚNG 1 MẬT KHẨU trên web GitHub:**
1. Mở: `https://github.com/tuandoan2812/foxstream/settings/secrets/actions`
2. Bấm nút xanh **New repository secret**:
   - **Name:** `FOXSTREAM_SIGN_SECRET`
   - **Secret:** Nhập một cụm mật khẩu bí mật riêng của bạn (ví dụ: `FoxStreamCuaTuan2812@VIP`) rồi bấm **Add secret**.
3. **Xong vĩnh viễn!** Từ mật khẩu này, thuật toán RSA-2048 tất định trong `foxstream_sync.py` sẽ luôn tái tạo ra **cùng một chứng chỉ số X.509 giống hệt nhau 100% từng bit** ở mọi lần build hôm nay hay 5 năm sau. Nhờ vậy:
   - Mọi bản APK (cả Test lẫn Chính thức) luôn **cài đè mượt mà lên bản cũ**, giữ nguyên 100% Save game, dữ liệu Prepare và Driver!

### Vận hành hàng ngày / hàng tuần (Gần như tự động hoàn toàn!)
1. **Cập nhật 3 kho gương (khi bạn rảnh):** Vào `TDnative` (`android`), `peanuts_custom` (`dev`), `nxnative_custom` (`main`) bấm **Sync fork** → **Update branch**.
2. **Tự động Đồng bộ & Tự động Build OTA:**
   - Đúng **06:30 sáng mỗi ngày** (hoặc bất cứ lúc nào bạn bấm **Run workflow** ở dòng 1 **FoxStream - Auto Sync All Clean Mirrors**):
     1. Kịch bản gộp lõi mới nhất từ `TDnative`.
     2. Tự thử áp các bản vá nâng cao mới nhất từ `peanuts_custom` & `nxnative_custom` (`--harvest-advanced`: chống crash trình biên dịch Qualcomm, bảo vệ ảnh GPU khi thiếu RAM, sửa khựng hàng đợi GPU, hỗ trợ mạng nội bộ LDN & chuẩn `.nup` Switch 2 mới). Bản vá nào đã có rồi hoặc xung đột sẽ **tự động được bỏ qua an toàn**.
     3. Tự thu hoạch toàn bộ game Switch 1 & Switch 2 mới và kiểm tra bằng `--self-test`.
     4. Phủ lại giao diện Cáo **FoxStream** + gắn kho `Adreno-Tools-Drivers` lên đầu mục tải Driver.
     5. **Đặc biệt (`auto_build_ota = true`):** Nếu phát hiện hôm đó **thực sự có game mới hoặc bản vá mới**, nó **tự động gọi luôn `Build APK & Release`** và đăng bản cập nhật mới lên **Releases**!
3. **Trên điện thoại Android của bạn:** Chỉ cần mở **FoxStream › Settings › Updates** bấm kiểm tra cập nhật là tải bản mới về cài đè ngay trong ứng dụng!

---

## PHẦN 4. BA CHẾ ĐỘ BUILD APK LINH HOẠT & THƯ MỤC CẤU HÌNH MỞ RỘNG

Khi bấm tay **FoxStream - Build APK & Release**, bạn có các lựa chọn phạm vi game (`game_scope`) cực tiện:
- **`all` *(Mặc định)*:** Đóng gói **toàn bộ >255 tựa game Switch 1 & Switch 2**. Lần đầu tiên chạy mất ~60–75 phút; từ lần thứ 2 trở đi đã có bộ nhớ đệm `ccache` nên chỉ mất **~12–18 phút**.
- **`personal_fast` *(Siêu nhẹ & Siêu tốc 2–3 phút)*:** Chỉ đóng gói danh sách game tủ bạn liệt kê trong tệp **`my_games.txt`** ở ngay ngoài kho `foxstream`. Dung lượng APK cực gọn, build siêu lẹ! Bạn có thể bấm nút cây bút (Edit) sửa tệp `my_games.txt` trên web GitHub bất cứ lúc nào.
- **`switch2_fast` *(~8 phút)*:** Đóng gói trọn bộ nhóm ~20+ game Switch 2 (`0400*`).
- **`custom` *(~3 phút)*:** Đóng gói các mã Title ID bạn điền trực tiếp vào ô `extra_games`.

### Mẹo bốc thêm bản vá nâng cao trong tương lai mà không cần sửa code (`foxstream_brand/extra_commits.txt`)
Nếu sau này bạn thấy bên `peanuts_custom` hoặc `nxnative_custom` có một commit cải tiến hay muốn thử nghiệm, bạn chỉ cần tạo tệp `foxstream_brand/extra_commits.txt` trên web GitHub và dán mỗi dòng theo mẫu:
```text
peanuts 9ca398ca  # Hạ cấp địa chỉ shader 64-bit
nxcustom ff03bd88 # Thêm danh sách prewarm mới
```
Mỗi lần **Auto Sync** chạy, kịch bản sẽ tự động thử áp chúng; nếu hợp lệ thì nhận luôn, nếu sau này kho gốc đã gộp hoặc đổi cấu trúc gây xung đột thì kịch bản **tự động bỏ qua êm ái**, không bao giờ làm hỏng hệ thống!

---

## PHẦN 5. PHÁC ĐỒ XỬ LÝ SỰ CỐ KHI KHO GỐC ĐỔI CODE TRONG TƯƠNG LAI

1. **Nếu `Auto Sync All Clean Mirrors` báo đỏ ❌:**
   - **Bước cấp cứu 10 giây bằng chuột:** Bấm **Run workflow**, bỏ tích ở `harvest_advanced_patches`, `harvest_peanuts` và `harvest_nxnative_sw2` rồi chạy lại để xác định ngay lỗi nằm ở đâu.
   - **Nếu báo xung đột file lạ (`REMAINING`):** Mở `.github/workflows/sync_from_tdnative.yml`, thêm tên thư mục/file đó vào dòng `git checkout --theirs` (dòng ~145) để ưu tiên nhận nền mới từ `TDnative`.
   - **Nếu `TDnative` đổi câu chữ trong `build.gradle` / `Updater.java` / `DriverFetch.java`:** Mở `scripts/foxstream_sync.py`, tìm hàm `rebrand_foxstream()` và cập nhật lại chuỗi tìm kiếm tương ứng.
2. **Nếu `Build APK & Release` báo lỗi thiếu thư viện ở bước `On-Device Packer Stage`:**
   - Mở `.github/workflows/build_apk.yml`, tìm dòng `key: foxstage-v1-...` và đổi thành `foxstage-v2-...` để ép tạo mới gói đóng gói trên điện thoại.
3. **Trên điện thoại cài đè báo "Xung đột gói":**
   - Nhớ phân biệt: Bản **Test** (để trống `release_version` → tên gói `dev.foxstream.android.test`, có chấm chữ `T` trên icon) và bản **Chính thức OTA** (có điền `release_version` → tên gói `dev.foxstream.android`, icon Cáo sạch không có chữ `T`) là **2 ứng dụng độc lập** có thể cài song song trên máy. Hãy dùng cố định bản Chính thức kèm `FOXSTREAM_SIGN_SECRET` để luôn cập nhật đè mượt mà!

---

## PHẦN 6. MẪU LỆNH BÀN GIAO CHO BẤT KỲ AI / KỸ THUẬT VIÊN NÀO SAU NÀY

Nếu sau khi hết gói dùng thử hiện tại bạn cần nhờ bất kỳ AI miễn phí nào hỗ trợ, chỉ cần đính kèm tệp **`HUONG_DAN_VAN_HANH_FOXSTREAM.md`** này và dán đoạn sau:

```text
Tôi đang vận hành dự án Android "FoxStream" (bản All-In-One v4) tại https://github.com/tuandoan2812/foxstream (nhánh android) hoàn toàn trên giao diện Web GitHub.
Toàn bộ kiến trúc Gương Sạch 2 Tầng (TDnative, peanuts_custom nhánh dev, nxnative_custom nhánh main), cơ chế tự chữa lành + giao diện Cáo + ký số tất định của scripts/foxstream_sync.py và các workflow đã được ghi đầy đủ trong tệp HUONG_DAN_VAN_HANH_FOXSTREAM.md đính kèm.

Quy tắc bắt buộc:
1. Chỉ kết nối tới các kho thuộc tuandoan2812/*, tuyệt đối không trỏ tới URL bên thứ ba, giữ kho Adreno-Tools-Drivers độc lập về mã nguồn.
2. Mọi thao tác của tôi đều thực hiện qua Upload file / Run workflow trên GitHub Web UI (không dùng máy Mac hay dòng lệnh cục bộ).

Hiện tại workflow [TÊN WORKFLOW] báo lỗi đỏ như sau ở cuối log:
[DÁN 30 DÒNG LOG LỖI VÀO ĐÂY]

Hãy đối chiếu với HUONG_DAN_VAN_HANH_FOXSTREAM.md, sửa chính xác nguyên nhân và xuất lại nguyên vẹn file hoàn chỉnh để tôi upload đè lên GitHub.
```
