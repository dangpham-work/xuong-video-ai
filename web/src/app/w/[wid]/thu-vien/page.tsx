import { Suspense } from "react";

import { Library } from "@/views/Library";

export const instant = false;

export default function Page() {
  return <Suspense><Library /></Suspense>;
}
