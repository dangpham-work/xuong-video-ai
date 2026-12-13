// Clip khách thả ở trang Tổng quan (Figma khung 03), chờ form "Bán hàng từ clip thật" nhận.
// Chỉ nằm trong bộ nhớ trang (không lưu đĩa); tải lại trang thì mất, khách chọn lại.
let files: File[] = [];

export function setPendingFiles(list: File[]) {
  files = list;
}

export function takePendingFiles(): File[] {
  const out = files;
  files = [];
  return out;
}
