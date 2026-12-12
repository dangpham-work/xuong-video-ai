import type { Metadata } from "next";

import { ApiDocs } from "@/views/ApiDocs";

export const metadata: Metadata = { title: "Tài liệu API và MCP · Xưởng Video AI" };

export default function Page() {
  return <ApiDocs />;
}
