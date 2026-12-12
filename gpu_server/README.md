# Máy chủ GPU của Xưởng Video AI

Một cổng HTTP cho 5 dịch vụ: `cutout` (tách nền), `motion` (ảnh thành cảnh 5 giây), `lipsync` (nhép môi), `separate` (tách nhạc nền), `desub` (xóa phụ đề cứng ở đáy khung).

**Tình trạng 10/12/2026:** phần HTTP, hàng đợi, khóa và client đã có test tự động. `setup.sh` và 5 model **chưa chạy thử trên GPU thật**. Lần đầu nên cài từng dịch vụ, thử xong mới cài tiếp.

## Cần GPU cỡ nào

| Dịch vụ | VRAM | Ghi chú |
| :--- | :--- | :--- |
| `cutout`, `separate` | Nhẹ, thử trước trên GPU 16 GB | Nên bật đầu tiên |
| `desub`, `lipsync` | Cần đo trên pod | Mỗi cái một môi trường Python riêng |
| `motion` | 24 GB (theo tài liệu Wan2.2 TI2V 5B) | Tài liệu ghi dưới 9 phút cho 5 giây video trên một GPU phổ thông; cần đo giá thật trước khi chốt 15 credit |

## Cài trên pod RunPod

1. Tạo pod có ổ `/workspace` (Volume), mở cổng HTTP `8000`, đặt biến môi trường `XVAI_AI_TOKEN` (tạo bằng `openssl rand -hex 32`).
2. Trên pod:
   ```bash
   git clone https://github.com/dangpham-work/xuong-video-ai.git /workspace/repo
   cd /workspace/repo/gpu_server
   ./setup.sh cutout separate      # cài hai dịch vụ nhẹ trước
   ./start.sh                      # chạy máy chủ ở cổng 8000
   ```
3. Đặt Start Command của pod là `/workspace/repo/gpu_server/start.sh`, để pod tự chạy lại sau mỗi lần bật.
4. Trong `.env` của máy chủ web, chỉ khai các dịch vụ đã cài:
   ```bash
   XVAI_AI_TOKEN=<cùng giá trị với pod>
   XVAI_SVC_CUTOUT_URL=https://<POD_ID>-8000.proxy.runpod.net/cutout
   XVAI_SVC_SEPARATE_URL=https://<POD_ID>-8000.proxy.runpod.net/separate
   ```
5. Khởi động lại `api` và `worker-cpu`, tạo một video `anh_thanh_video`, rồi xem `bao_cao.md`: trạm `studio` không còn ghi "giữ nền gốc".

## Cách hoạt động

`POST /<dịch vụ>` trả `202 {"job": id}`; client hỏi `GET /<dịch vụ>?job=<id>` mỗi 5 giây tới khi có file. Làm vậy vì cổng proxy của RunPod cắt kết nối quá 100 giây. Việc chạy lần lượt từng cái. File khách bị xóa sau một giờ.

## Giới hạn

- `desub` chỉ xử lý 30% đáy khung, không dùng để xóa watermark hay logo.
- Job nằm trong RAM: khởi động lại máy chủ thì mất job đang chạy, bên gọi dùng phương án dự phòng.
