import type { Station, StationStatus } from "@/lib/api";
import { STATUS_TEXT, stationName } from "@/lib/stations";

const MARK: Record<StationStatus, string> = {
  pending: "border-2 border-dashed border-line bg-paper text-ink-soft",
  running: "belt border-2 border-ink text-ink",
  done: "bg-done text-white",
  skipped: "bg-line text-ink-soft",
  failed: "bg-fail text-white",
};

/** Dây chuyền xưởng: mỗi trạm một ô trên băng chuyền dọc, theo đúng thứ tự công thức. */
export function Line({ steps, stations }: { steps: string[]; stations: Record<string, Station> }) {
  return (
    <ol aria-label="Tiến độ từng trạm" className="relative flex flex-col">
      <span aria-hidden className="absolute bottom-5 left-[17px] top-5 w-1 rounded bg-line" />
      {steps.map((id, i) => {
        const st = stations[id] ?? { status: "pending" as const };
        return (
          <li key={id} className="relative flex items-start gap-3 py-2">
            <span aria-hidden
              className={`z-10 flex size-[38px] shrink-0 items-center justify-center rounded-md text-sm font-bold ${MARK[st.status]}`}>
              {st.status === "done" ? "✓" : st.status === "failed" ? "!" : i + 1}
            </span>
            <span className="flex min-h-[38px] flex-1 flex-col justify-center">
              <span className={st.status === "pending" ? "text-ink-soft" : "font-medium"}>{stationName(id)}</span>
              {st.status === "failed" && st.error && <span className="text-sm text-fail">{st.error}</span>}
            </span>
            <span className={`flex min-h-[38px] items-center text-sm ${st.status === "failed" ? "font-bold text-fail" : "text-ink-soft"}`}>
              {STATUS_TEXT[st.status]}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
