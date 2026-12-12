import type { RecipeInput, Voices } from "@/lib/api";

const box = "w-full rounded-md border-[1.5px] border-line bg-white px-3 text-base outline-none focus:border-ink";

// Mã lựa chọn trong công thức (vd. hook_can_canh) chưa có nhãn riêng: hiện dạng dễ đọc.
const optionText = (v: string) => v.replaceAll("_", " ");

/** Một ô nhập sinh từ `inputs` của công thức (6 kiểu: text, textarea, number, checkbox, select, files). */
export function RecipeField({ input, error, voices }: { input: RecipeInput; error?: string; voices?: Voices | null }) {
  const id = `f-${input.key}`;
  const label = (
    <label htmlFor={id} className="text-sm font-medium">
      {input.label}{input.required && <span className="text-fail"> *</span>}
    </label>
  );
  const note = error && <p className="text-sm text-fail">{error}</p>;
  const common = { id, name: input.key, required: input.required, "aria-invalid": error ? true : undefined };

  if (input.type === "checkbox") {
    return (
      <div className="flex flex-col gap-1">
        <div className="flex items-center gap-3">
          <input type="checkbox" {...common} defaultChecked={input.default === true} className="size-5 accent-ink" />
          {label}
        </div>
        {note}
      </div>
    );
  }
  let control;
  if (input.key === "voice" && voices) {
    const fallback = String(input.default ?? "");
    const known = [...voices.own, ...voices.builtin].some((v) => v.value === fallback);
    control = (
      <select {...common} defaultValue={fallback} className={`${box} h-12`}>
        {voices.own.length > 0 && (
          <optgroup label="Giọng riêng của shop">
            {voices.own.map((v) => <option key={v.value} value={v.value}>{v.name}</option>)}
          </optgroup>
        )}
        <optgroup label="Giọng có sẵn">
          {!known && fallback && <option value={fallback}>{fallback.replace(/^vieneu:/, "")}</option>}
          {voices.builtin.map((v) => <option key={v.value} value={v.value}>{v.name}</option>)}
        </optgroup>
      </select>
    );
  } else if (input.type === "textarea") control = <textarea {...common} rows={3} defaultValue={String(input.default ?? "")} className={`${box} py-2`} />;
  else if (input.type === "select")
    control = (
      <select {...common} defaultValue={String(input.default ?? input.options?.[0] ?? "")} className={`${box} h-12`}>
        {input.options?.map((o) => <option key={o} value={o}>{optionText(o)}</option>)}
      </select>
    );
  else if (input.type === "files")
    control = <input type="file" multiple accept="video/*,image/*" {...common} className={`${box} py-2.5 text-sm`} />;
  else if (input.type === "number")
    control = (
      <input type="number" inputMode="numeric" {...common} defaultValue={input.default == null ? "" : String(input.default)}
        min={input.min ?? undefined} max={input.max ?? undefined} className={`${box} h-12`} />
    );
  else control = <input type="text" {...common} defaultValue={String(input.default ?? "")} className={`${box} h-12`} />;
  return <div className="flex flex-col gap-1.5">{label}{control}{note}</div>;
}

/** Đọc giá trị các ô (trừ file) thành `inputs` gửi API. Ô trống thì bỏ để máy chủ dùng mặc định. */
export function collectInputs(form: HTMLFormElement, inputs: RecipeInput[]): Record<string, unknown> {
  const data = new FormData(form);
  const out: Record<string, unknown> = {};
  for (const i of inputs) {
    if (i.type === "files") continue;
    if (i.type === "checkbox") { out[i.key] = data.get(i.key) === "on"; continue; }
    const raw = String(data.get(i.key) ?? "").normalize("NFC").trim();
    if (raw === "") continue;
    out[i.key] = i.type === "number" ? Number(raw) : raw;
  }
  return out;
}
