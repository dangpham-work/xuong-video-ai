type Product = "ao" | "tui" | "binh";

const SCENE: Record<Product, { wall: string; floor: string }> = {
  ao: { wall: "#2f7f86", floor: "#286f75" },
  tui: { wall: "#7a4b6d", floor: "#69405e" },
  binh: { wall: "#5c8d5e", floor: "#4f7a51" },
};

function Art({ product }: { product: Product }) {
  if (product === "ao") return (
    <g>
      <path d="M78 150 58 168l-24 34 22 18 14-12v92h76v-92l14 12 22-18-24-34-20-18c-8 14-52 14-60 0Z" fill="#fbf6ea" />
      <path d="M78 150c8 14 52 14 60 0l-9-3c-9 8-33 8-42 0Z" fill="#e4d9c0" />
      <rect x="116" y="196" width="18" height="20" rx="2" fill="#f2b705" />
    </g>
  );
  if (product === "tui") return (
    <g>
      <path d="M80 196c0-66 56-66 56 0" fill="none" stroke="#e9c46a" strokeWidth="9" />
      <path d="M58 190h100l10 108H48Z" fill="#fbf6ea" />
      <path d="M58 190h100l1 12H57Z" fill="#e4d9c0" />
      <path d="M108 264c-26-18-18-36-6-33 4 1 6 5 6 5s2-4 6-5c12-3 20 15-6 33Z" fill="#da6749" />
    </g>
  );
  return (
    <g>
      <rect x="88" y="140" width="40" height="22" rx="5" fill="#1d2733" />
      <rect x="94" y="162" width="28" height="10" fill="#b9c2cb" />
      <rect x="74" y="172" width="68" height="128" rx="16" fill="#f2b705" />
      <rect x="74" y="216" width="68" height="36" fill="#fff" />
      <rect x="90" y="231" width="36" height="6" rx="3" fill="#1d2733" />
    </g>
  );
}

/** Khung video mẫu (hình minh họa, thay bằng ảnh chụp video thật khi có). */
export function Poster({ product, hook, price, className = "" }: { product: Product; hook: string; price: string; className?: string }) {
  const { wall, floor } = SCENE[product];
  return (
    <div className={`relative aspect-[9/16] shrink-0 overflow-hidden rounded-t-xl ${className}`} style={{ background: wall }}>
      <svg aria-hidden viewBox="0 0 216 384" className="absolute inset-0 size-full">
        <circle cx="108" cy="232" r="104" fill="#fff" opacity=".15" />
        <rect y="290" width="216" height="94" fill={floor} />
        <ellipse cx="108" cy="302" rx="62" ry="7" fill="#000" opacity=".2" />
        <Art product={product} />
      </svg>
      <p className="absolute inset-x-[8%] top-[8%] -rotate-2 bg-tape px-2 py-1.5 text-center text-sm font-bold leading-snug text-ink">{hook}</p>
      <p className="absolute bottom-[6%] left-1/2 -translate-x-1/2 rounded bg-ink px-2.5 py-1 text-sm font-bold text-tape">{price}</p>
    </div>
  );
}
