import { LegalPage } from "@/views/LegalPage";

export const metadata = { title: "Chính sách bảo mật · Xưởng Video AI" };

export default function Page() {
  return (
    <LegalPage
      title="Chính sách bảo mật"
      intro="Chúng tôi chỉ thu thập dữ liệu cần để làm video cho bạn, và không bán dữ liệu của bạn cho ai."
      sections={[
        { title: "Dữ liệu chúng tôi lưu", items: [
          "Email và mật khẩu (mật khẩu chỉ lưu dạng băm argon2id, không ai đọc được).",
          "Bản băm của địa chỉ email đã dùng thử, để mỗi hộp thư chỉ dùng thử một lần; giữ lại cả khi tài khoản bị xóa.",
          "Tên shop, clip, ảnh và thông tin sản phẩm bạn nhập; video thành phẩm.",
          "Đoạn ghi âm giọng mẫu và lời đồng ý, nếu bạn tạo giọng riêng.",
          "Lịch sử nạp credit và dùng credit.",
        ] },
        { title: "Lưu trong bao lâu", items: [
          "File trung gian khi dựng video: xóa sau 7 ngày.",
          "Video thành phẩm: 7 ngày khi dùng thử, 30 ngày với shop đã mua gói, sau đó tự xóa.",
          "Giọng riêng: giữ đến khi bạn bấm xóa; đoạn ghi âm bị xóa ngay lúc đó. Video đã tạo bằng giọng này không bị xóa theo.",
          "Tài khoản và lịch sử giao dịch: giữ đến khi bạn yêu cầu xóa, trừ phần pháp luật bắt buộc lưu (chứng từ thanh toán).",
        ] },
        { title: "Ai xem được dữ liệu", items: [
          "Chỉ thành viên trong workspace của bạn xem được clip và video của workspace đó.",
          "Quản trị viên chỉ xem thông tin job khi cần xử lý lỗi hoặc hỗ trợ.",
          "Thông tin sản phẩm (tên, giá, điểm nổi bật) có thể được gửi tới nhà cung cấp mô hình ngôn ngữ để viết kịch bản. Clip và ảnh của bạn không gửi cho bên quảng cáo nào.",
          "Địa chỉ email của bạn đi qua dịch vụ gửi thư khi chúng tôi gửi link xác nhận hoặc đặt lại mật khẩu.",
          "Giao dịch chuyển khoản đi qua ngân hàng và dịch vụ đối soát Sepay.",
        ] },
        { title: "Cookie", items: [
          "Chỉ dùng một cookie phiên đăng nhập. Không dùng cookie quảng cáo hay theo dõi.",
        ] },
        { title: "Quyền của bạn", items: [
          "Xem, sửa hoặc yêu cầu xóa dữ liệu cá nhân, rút lại sự đồng ý: gửi email cho bộ phận hỗ trợ ở cuối trang.",
          "Chúng tôi xử lý dữ liệu cá nhân theo Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân.",
        ] },
      ]}
    />
  );
}
