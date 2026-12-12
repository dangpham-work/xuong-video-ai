import Link from "next/link";

import { EnterIfSignedIn } from "@/components/EnterIfSignedIn";
import { Poster } from "@/components/Poster";
import { Pricing } from "@/components/Pricing";

// Chỉ ghi những gì chạy được hôm nay. Nhân vật dẫn chuyện và lồng tiếng video chưa mở bán
// (docs/xvai/hướng-dẫn-triển-khai.md, mục 0) nên không có ở đây.
const KINDS = [
  ["Bán hàng từ clip thật", "Từ clip và ảnh bạn quay, ra nhiều phiên bản khác nhau ở câu mở đầu."],
  ["Cắt livestream", "Tìm đoạn chốt đơn trong buổi live dài, cắt thành clip ngắn 15 đến 60 giây."],
  ["Edit video nói chuyện", "Bỏ khoảng lặng, đổi khung dọc bám theo mặt, thêm phụ đề lời nói."],
  ["Ảnh sản phẩm thành video", "Ghép ảnh tĩnh với chuyển động nhẹ, giọng đọc và phụ đề."],
];
// Kết quả thật của app/xvai/vi_text/normalize.py.
const READS = [
  ["199k", "một trăm chín mươi chín nghìn"],
  ["1.250.000đ", "một triệu hai trăm năm mươi nghìn đồng"],
  ["50%", "năm mươi phần trăm"],
  ["24/7", "hai tư trên bảy"],
];
// Lấy từ config/xvai/compliance_rules.yaml.
const SWAPS = [["tốt nhất", "rất đáng thử"], ["chữa khỏi", "hỗ trợ cải thiện"], ["inbox zalo", "nhắn tin cho shop"]];
const FAQ = [
  ["Video bị lỗi có mất credit không?", "Không. Job lỗi chạy tiếp được từ bước hỏng mà không trừ lần hai, hoặc bạn hủy và nhận lại credit."],
  ["Hết hạn gói thì sao?", "Bạn vẫn vào xem và tải video cũ còn trong hạn lưu. Credit còn lại giữ nguyên, gia hạn là dùng tiếp."],
  ["Có tự trừ tiền hằng tháng không?", "Không. Bạn chuyển khoản khi muốn gia hạn, gia hạn sớm thì cộng dồn ngày."],
  ["Video được lưu bao lâu?", "7 ngày khi dùng thử, 30 ngày với shop đã mua gói. Hãy tải về máy trước khi hết hạn."],
  ["Người khác có xem được clip của shop tôi không?", "Không. Mỗi shop có không gian riêng, shop khác không mở được file của bạn."],
];

const wrap = "mx-auto w-full max-w-6xl px-5";
const h2 = "text-2xl font-bold leading-tight md:text-3xl";
const cta = "inline-flex h-12 items-center justify-center rounded-md bg-tape px-6 font-bold text-ink active:bg-tape-deep";

function Logo() {
  return <span className="inline-block -rotate-2 bg-tape px-2 py-0.5 font-bold text-ink">Xưởng Video AI</span>;
}

export function Landing() {
  return (
    <>
      <EnterIfSignedIn />
      <header className="bg-ink text-paper">
        <div className={`${wrap} flex items-center justify-between gap-4 py-4`}>
          <Logo />
          <nav aria-label="Chính" className="flex items-center gap-5 text-sm font-medium">
            <a href="#gia" className="hidden underline-offset-4 hover:underline sm:inline">Bảng giá</a>
            <a href="#hoi-dap" className="hidden underline-offset-4 hover:underline sm:inline">Hỏi đáp</a>
            <Link href="/api-docs" className="hidden underline-offset-4 hover:underline sm:inline">Tài liệu API</Link>
            <Link href="/dang-nhap" className="underline-offset-4 hover:underline">Đăng nhập</Link>
          </nav>
        </div>
      </header>

      <main>
        <section className="overflow-hidden bg-ink text-paper">
          <div className={`${wrap} grid grid-cols-1 gap-10 pt-8 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-end lg:pt-14`}>
            <div className="flex flex-col items-start gap-5 lg:self-center lg:pb-14">
              <h1 className="text-[2rem] font-bold leading-[1.15] tracking-tight sm:text-4xl lg:text-[2.75rem]">Quay bằng điện thoại.<br />Ra video chốt đơn.</h1>
              <p className="max-w-md text-lg text-ink-mute">
                Tải clip sản phẩm lên, nhận về nhiều phiên bản video 9:16 có giọng Việt, phụ đề chạy chữ và khung giá.
              </p>
              <Link href="/dang-ky" className={cta}>Dùng thử miễn phí</Link>
            </div>
            <div aria-hidden className="flex min-w-0 items-end gap-4">
              <Poster product="tui" hook="Túi đựng vừa cả laptop" price="99.000đ" className="w-36 md:w-40" />
              <Poster product="ao" hook="Đừng mua áo khi chưa xem video này" price="199.000đ" className="w-48 md:w-56" />
              <Poster product="binh" hook="Đá còn nguyên sau 1 ngày" price="189.000đ" className="w-36 md:w-40 lg:hidden xl:block" />
            </div>
          </div>
          <div aria-hidden className="belt-still h-3.5" />
          <div className="h-8" />
        </section>

        <section className={`${wrap} grid gap-8 py-14 md:grid-cols-[1fr_1.8fr] md:py-20`}>
          <div>
            <h2 className={h2}>Một xưởng, bốn loại video</h2>
            <p className="mt-3 text-ink-soft">Chọn loại video, điền vài ô về sản phẩm. Phần cắt ghép, viết lời, đọc giọng và phụ đề để xưởng làm.</p>
          </div>
          <ul className="border-t border-line">
            {KINDS.map(([name, text]) => (
              <li key={name} className="grid gap-1 border-b border-line py-4 sm:grid-cols-[14rem_1fr] sm:gap-6">
                <span className="font-bold">{name}</span><span className="text-ink-soft">{text}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="bg-white">
          <div className={`${wrap} grid gap-8 py-14 md:grid-cols-2 md:py-20`}>
            <div>
              <h2 className={h2}>Đọc đúng giá, đúng số</h2>
              <p className="mt-3 max-w-md text-ink-soft">Giá tiền, phần trăm và giờ giấc được đọc thành lời như người bán hàng nói, không đánh vần từng ký tự.</p>
            </div>
            <table className="w-full text-left">
              <thead className="border-b-[1.5px] border-ink text-sm text-ink-soft">
                <tr><th className="py-2 pr-4 font-medium">Bạn gõ</th><th className="py-2 font-medium">Xưởng đọc</th></tr>
              </thead>
              <tbody>
                {READS.map(([a, b]) => (
                  <tr key={a} className="border-b border-line"><td className="py-3 pr-4 font-bold">{a}</td><td className="py-3">{b}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className={`${wrap} py-14 md:py-20`}>
          <div className="grid gap-8 rounded-xl bg-tape-wash p-6 md:grid-cols-2 md:p-10">
            <div>
              <h2 className={h2}>Soát từ khóa trước khi đăng</h2>
              <p className="mt-3 max-w-md text-ink-soft">Xưởng tìm các cụm từ dễ bị sàn quét và thay bằng cách nói an toàn hơn. Bạn có thể chọn chỉ cảnh báo.</p>
            </div>
            <ul className="flex flex-col gap-2">
              {SWAPS.map(([a, b]) => (
                <li key={a} className="grid grid-cols-2 gap-4 rounded-md bg-white px-4 py-3">
                  <s className="text-fail">{a}</s><span className="font-medium">{b}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section id="gia" className="scroll-mt-4 bg-white">
          <div className={`${wrap} flex flex-col gap-8 py-14 md:py-20`}>
            <div>
              <h2 className={h2}>Bảng giá</h2>
              <p className="mt-3 text-ink-soft">Mỗi phiên bản video bán hàng 30 giây tốn 5 credit. Trả bằng chuyển khoản VietQR, gói tự mở khi tiền về.</p>
            </div>
            <Pricing />
          </div>
        </section>

        <section id="hoi-dap" className={`${wrap} grid scroll-mt-4 gap-8 py-14 md:grid-cols-[1fr_1.8fr] md:py-20`}>
          <h2 className={h2}>Câu hỏi thường gặp</h2>
          <dl className="flex flex-col gap-6">
            {FAQ.map(([q, a]) => (
              <div key={q}><dt className="font-bold">{q}</dt><dd className="mt-1 text-ink-soft">{a}</dd></div>
            ))}
          </dl>
        </section>
      </main>

      <footer className="bg-ink text-paper">
        <div aria-hidden className="belt-still h-3.5" />
        <div className={`${wrap} flex flex-col items-start gap-6 py-10 sm:flex-row sm:items-center sm:justify-between`}>
          <Logo />
          <p className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-ink-mute">
            <Link href="/dieu-khoan" className="underline-offset-4 hover:underline">Điều khoản sử dụng</Link>
            <Link href="/chinh-sach-bao-mat" className="underline-offset-4 hover:underline">Chính sách bảo mật</Link>
          </p>
        </div>
      </footer>
    </>
  );
}
