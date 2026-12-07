"use client";

import { SessionProvider } from "@/components/Session";
import { Shell } from "@/components/Shell";

export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionProvider>
      <Shell>{children}</Shell>
    </SessionProvider>
  );
}
