import { WorkspaceHome } from "@/views/WorkspaceHome";

// Trang sau đăng nhập lấy dữ liệu ở trình duyệt, nên không hứa điều hướng tức thì.
export const instant = false;

export default function Page() {
  return <WorkspaceHome />;
}
