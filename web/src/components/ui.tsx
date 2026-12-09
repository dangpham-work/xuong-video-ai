import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from "react";

export function Field({ label, hint, ...props }: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  const id = props.id ?? props.name;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">{label}</label>
      <input id={id} {...props}
        className="h-12 rounded-md border-[1.5px] border-line bg-white px-3 text-base outline-none focus:border-ink" />
      {hint && <p className="text-sm text-ink-soft">{hint}</p>}
    </div>
  );
}

export function PrimaryButton({ children, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button {...props}
      className="h-12 rounded-md bg-tape px-5 font-bold text-ink active:bg-tape-deep disabled:opacity-50">
      {children}
    </button>
  );
}

export function QuietButton({ children, ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button {...props} className="h-10 rounded-md px-3 text-sm font-medium underline-offset-4 hover:underline">
      {children}
    </button>
  );
}

export function ErrorNote({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <p role="alert" className="rounded-md border-l-4 border-fail bg-white px-3 py-2 text-sm text-fail">{children}</p>
  );
}
