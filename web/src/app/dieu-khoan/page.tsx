import { LegalPage } from "@/views/LegalPage";

export const metadata = { title: "Điều khoản sử dụng · Xưởng Video AI" };

export default function Page() {
  return (
    <LegalPage
      title="Điều khoản sử dụng"
      intro="Khi tạo tài khoản và dùng Xưởng Video AI, bạn đồng ý với các điều khoản dưới đây."
      sections={[
        { title: "Dịch vụ", items: [
          "Xưởng Video AI tạo video 9:16 tiếng Việt từ clip, ảnh và thông tin sản phẩm bạn cung cấp.",
          "Kịch bản, giọng đọc và phụ đề do máy tạo ra; bạn tự xem lại trước khi đăng.",
        ] },
        { title: "Gói và dùng thử", items: [
          "Mỗi gói dùng cho một shop trong 30 ngày, tính từ lúc hệ thống nhận được tiền. Gói không tự gia hạn và không tự trừ tiền.",
          "Gia hạn khi gói còn hạn thì số ngày được cộng dồn. Gói hết hạn thì không tạo được video mới; credit còn lại giữ nguyên và dùng tiếp khi gia hạn.",
          "Mỗi hộp thư được dùng thử một lần sau khi xác nhận email.",
        ] },
        { title: "Credit và thanh toán", items: [
          "Credit nạp qua chuyển khoản VietQR, được cộng tự động khi hệ thống nhận đúng nội dung chuyển khoản.",
          "Mỗi job tạm giữ credit theo bảng giá hiện trên form. Job lỗi do hệ thống được hoàn credit; job bị hủy hoặc quá hạn không chạy tiếp cũng được hoàn.",
          "Credit đã dùng không quy đổi lại thành tiền. Chuyển khoản sai nội dung: liên hệ hỗ trợ kèm biên lai.",
        ] },
        { title: "Nội dung bạn tải lên", items: [
          "Bạn chỉ tải lên clip, ảnh, giọng nói và chân dung mà bạn sở hữu hoặc có quyền dùng.",
          "Không dùng dịch vụ để đăng lại video của người khác, xóa watermark hay logo của người khác, hoặc né cơ chế phát hiện nội dung trùng của các sàn.",
          "Nhân bản giọng và avatar chỉ dùng cho người đã đồng ý; bạn chịu trách nhiệm có bản đồng ý đó.",
          "Không tạo nội dung lừa đảo, quảng cáo sai sự thật, hàng cấm hoặc vi phạm pháp luật Việt Nam.",
        ] },
        { title: "Trách nhiệm", items: [
          "Bạn chịu trách nhiệm về video mình đăng và việc tuân thủ luật của từng sàn (TikTok Shop, Shopee, Facebook, YouTube).",
          "Chúng tôi có thể khóa tài khoản vi phạm các điều trên; credit còn lại của tài khoản vi phạm có thể không được hoàn.",
        ] },
      ]}
    />
  );
}
