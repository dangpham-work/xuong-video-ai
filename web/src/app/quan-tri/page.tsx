import { SessionProvider } from "@/components/Session";
import { Admin } from "@/views/Admin";

export const instant = false;
export const metadata = { title: "Quản trị · Xưởng Video AI" };

export default function Page() {
  return (
    <SessionProvider>
      <Admin />
    </SessionProvider>
  );
}
