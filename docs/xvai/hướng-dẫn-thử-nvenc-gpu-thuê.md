# Hướng dẫn: thử `h264_nvenc` trên GPU thuê

Dùng cho tiêu chí 4 của Kế hoạch 1 (mục 8): bộ dựng FFmpeg mã hóa bằng `h264_nvenc` trên GPU thật. Đăng tự thuê máy và tự chạy (Đăng chốt 07/12/2026). Viết ngày 07/12/2026.

**Kết luận trước:** thuê 1 máy GPU NVIDIA rẻ nhất có SSH, chép lên một job mẫu đã chạy xong, dựng lại `timeline_v1.json` bằng `libx264` rồi bằng `h264_nvenc`, so thời gian và kiểm file ra. Khoảng 30–60 phút, khoảng 0,3–0,5 USD. **Xong thì Terminate máy**, nếu không máy vẫn tính tiền.

## 0. Cần chuẩn bị

| Thứ | Ghi chú |
| :--- | :--- |
| Tài khoản RunPod hoặc Vast.ai, nạp sẵn khoảng 2–5 USD | Đây là bước tiêu tiền, Đăng tự làm |
| Khóa SSH công khai (`~/.ssh/id_ed25519.pub`) dán vào tài khoản | Để `ssh`/`scp` vào máy |
| Một job mẫu đã chạy xong trong `storage/xvai_jobs/<job_id>/` | Chỉ dùng job làm từ clip mẫu (`make_samples.py`), **không** dùng clip của khách |

Chọn máy: GPU bất kỳ đời RTX 20xx trở lên (RTX 3060, RTX A4000, RTX 4090…) đều có NVENC. **Không chọn A100, H100**: hai dòng này không có bộ mã hóa NVENC. Mẫu (template) nên là ảnh Ubuntu 22.04 hoặc 24.04 có sẵn driver, ví dụ "RunPod PyTorch".

## 1. Đóng gói trên máy của Đăng

```bash
cd ~/VSCODE/xuong-video-ai
JOB=storage/xvai_jobs/<job_id>          # thay bằng job mẫu
git archive --format=tar.gz -o /tmp/xvai-src.tar.gz HEAD
tar -czf /tmp/xvai-job.tar.gz -C storage/xvai_jobs "$(basename "$JOB")"
```

- `git archive … HEAD`: đóng gói đúng code đang commit, không kèm `.venv`, `config.toml` hay khóa.
- `-C storage/xvai_jobs`: vào thư mục đó trước khi nén, để trong file nén chỉ còn `<job_id>/…`.

## 2. Chép lên máy GPU

Trang quản lý của RunPod/Vast.ai ghi lệnh SSH, dạng `ssh root@<IP> -p <PORT>`.

```bash
scp -P <PORT> /tmp/xvai-src.tar.gz /tmp/xvai-job.tar.gz root@<IP>:/root/
ssh root@<IP> -p <PORT>
```

`scp -P` dùng chữ P hoa cho cổng; `ssh -p` dùng chữ p thường.

## 3. Cài trên máy GPU

```bash
nvidia-smi                                   # phải thấy tên GPU
apt-get update && apt-get install -y ffmpeg  # bản ffmpeg của Ubuntu đã bật nvenc
curl -LsSf https://astral.sh/uv/install.sh | sh && source ~/.local/bin/env
mkdir -p /root/xvai && tar -xzf /root/xvai-src.tar.gz -C /root/xvai
mkdir -p /root/xvai/storage/xvai_jobs && tar -xzf /root/xvai-job.tar.gz -C /root/xvai/storage/xvai_jobs
cd /root/xvai && uv sync --frozen
```

Kiểm nhanh NVENC trước khi dựng:

```bash
ffmpeg -hide_banner -encoders | grep nvenc
ffmpeg -hide_banner -f lavfi -i color=black:s=256x256:d=0.1 -frames:v 1 -c:v h264_nvenc -f null -
```

- Dòng đầu phải có `h264_nvenc`.
- Lệnh hai phải kết thúc không lỗi. Đây đúng là phép thử bộ dựng tự chạy trong `pick_encoder` (`app/xvai/render/runner.py`).
- Báo `Cannot load libnvidia-encode.so.1` hoặc `No NVENC capable devices found`: container chưa được cấp quyền dùng phần mã hóa video của driver (biến `NVIDIA_DRIVER_CAPABILITIES` thiếu `video`). Chọn template hoặc máy khác, hay đặt biến môi trường `NVIDIA_DRIVER_CAPABILITIES=all` khi tạo pod. *(Đã thử 08/12/2026: pod RunPod RTX 2000 Ada, Ubuntu 24.04, `apt install ffmpeg` chạy nvenc được ngay, không phải đặt biến này.)*

## 4. Dựng và đo

```bash
cd /root/xvai
J=storage/xvai_jobs/<job_id>
/usr/bin/time -v uv run python -m app.xvai.render $J/output/timeline_v1.json /root/cpu.mp4 --base $J --encoder libx264 2>&1 | grep -E "Đã dựng|Maximum resident"
/usr/bin/time -v uv run python -m app.xvai.render $J/output/timeline_v1.json /root/gpu.mp4 --base $J --encoder h264_nvenc 2>&1 | grep -E "Đã dựng|Maximum resident|lùi về"
```

- `--base $J`: thư mục job, vì đường dẫn trong Timeline tính từ đó.
- `--encoder`: bộ mã hóa muốn dùng. Nếu NVENC không chạy, bộ dựng ghi "lùi về libx264" và dòng "Đã dựng … (encoder …)" sẽ ghi `libx264`. **Dòng cuối phải ghi `encoder h264_nvenc`.**
- `/usr/bin/time -v`: in thêm RAM tối đa (`Maximum resident set size`, đơn vị KB).

Kiểm file ra:

```bash
for f in /root/cpu.mp4 /root/gpu.mp4; do ffprobe -v error -show_entries stream=codec_name,width,height:format=duration -of compact "$f"; done
```

Cả hai phải là `h264` 1080×1920 kèm `aac`, thời lượng gần bằng nhau. Muốn xem bằng mắt thì chép về: `scp -P <PORT> root@<IP>:/root/gpu.mp4 ~/Videos/`.

## 5. Tắt máy

Dừng ngay từ trong pod (không cần mở trang web): `set -a; . <(tr "\0" "\n" < /proc/1/environ | grep ^RUNPOD_); set +a; runpodctl stop pod "$RUNPOD_POD_ID"`. Biến `RUNPOD_*` chỉ có ở tiến trình 1, phiên SSH không có, nên phải đọc từ `/proc/1/environ`.


Trên trang RunPod/Vast.ai bấm **Terminate** (không chỉ Stop: Stop vẫn tính tiền ổ đĩa). Kiểm số dư không còn bị trừ.

## 6. Ghi kết quả

Dán vào `lộ-trình.md`, mục "Nhật ký", rồi báo mình đánh dấu tiêu chí 4:

| | `libx264` | `h264_nvenc` |
| :--- | :--- | :--- |
| Loại GPU, giá/giờ | | |
| Thời gian dựng (giây) | | |
| RAM tối đa | | |
| `ffprobe` đạt? | | |
| Ghi chú (lỗi gặp, cách gỡ) | | |

Lưu ý: `h264_nvenc` không có cam kết "dựng hai lần ra cùng md5" như `libx264` (tiêu chí 12 chỉ đòi trên CPU), nên không cần so md5 của `gpu.mp4`.
