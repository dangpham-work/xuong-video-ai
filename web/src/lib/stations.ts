// Tên trạm người dùng thấy. Trạm lạ (công thức mới) thì hiện mã trạm.
const NAMES: Record<string, string> = {
  ingest: "Nhận clip",
  silence_cut: "Cắt khoảng lặng",
  scenes: "Tìm cảnh đẹp",
  transcribe: "Chép lời clip gốc",
  script: "Viết kịch bản",
  compliance: "Kiểm từ khóa sàn",
  review: "Duyệt kịch bản",
  tts: "Đọc giọng",
  caption: "Làm phụ đề",
  plan_sales: "Lên bố cục video",
  render: "Dựng video",
  export: "Xuất file",
  reframe: "Bám khuôn mặt",
  highlights: "Chọn đoạn hay",
  plan_talking: "Lên bố cục video",
  plan_clips: "Lên bố cục clip",
  studio: "Dựng phông studio",
  motion: "Tạo cảnh chuyển động",
  portrait: "Nhận chân dung",
  lipsync: "Nhép môi",
  plan_avatar: "Lên bố cục video",
  translate: "Dịch lời",
  dub: "Lồng tiếng Việt",
  separate_audio: "Tách nhạc nền",
  desub: "Xóa phụ đề cũ",
  plan_localize: "Lên bố cục video",
};

export const stationName = (id: string) => NAMES[id] ?? id;

export const STATUS_TEXT = { pending: "Chờ", running: "Đang chạy", done: "Xong", skipped: "Bỏ qua", failed: "Lỗi" } as const;

const JOB_TEXT: Record<string, string> = {
  queued: "Đang chờ", running: "Đang làm", review: "Chờ duyệt kịch bản", done: "Xong", failed: "Lỗi", cancelled: "Đã hủy",
};
export const jobStatusText = (s: string) => JOB_TEXT[s] ?? s;

// Nhãn lựa chọn trong công thức (Figma khung 05, 10). Mã lạ thì hiện dạng dễ đọc.
const OPTIONS: Record<string, string> = {
  hook_can_canh: "Hook cận cảnh", review_chan_that: "Review chân thật", so_sanh_truoc_sau: "Trước và sau",
  top_3_ly_do: "Top 3 lý do", flash_sale: "Flash sale", thay_the: "Tự thay từ an toàn", canh_bao: "Chỉ cảnh báo",
};
export const optionText = (v: string) => OPTIONS[v] ?? v.replaceAll("_", " ");
