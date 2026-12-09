// Tên trạm người dùng thấy. Trạm lạ (công thức mới) thì hiện mã trạm.
const NAMES: Record<string, string> = {
  ingest: "Nhận clip",
  silence_cut: "Cắt khoảng lặng",
  scenes: "Tìm cảnh đẹp",
  transcribe: "Chép lời clip gốc",
  script: "Viết kịch bản",
  compliance: "Kiểm từ khóa sàn",
  tts: "Đọc giọng",
  caption: "Làm phụ đề",
  plan_sales: "Lên bố cục video",
  render: "Dựng video",
  export: "Xuất file",
};

export const stationName = (id: string) => NAMES[id] ?? id;

export const STATUS_TEXT = { pending: "Chờ", running: "Đang chạy", done: "Xong", skipped: "Bỏ qua", failed: "Lỗi" } as const;

const JOB_TEXT: Record<string, string> = {
  queued: "Đang chờ", running: "Đang làm", done: "Xong", failed: "Lỗi", cancelled: "Đã hủy",
};
export const jobStatusText = (s: string) => JOB_TEXT[s] ?? s;
