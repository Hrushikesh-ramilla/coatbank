const palette: Record<string, string[]> = {
  XS: ["#8a72ae", "#55406e"],
  S: ["#4586bd", "#204675"],
  M: ["#559585", "#23524b"],
  L: ["#f58948", "#ac401d"],
  XL: ["#dfaa41", "#915713"],
  XXL: ["#be6373", "#852d46"],
};
export function Jacket({ size, big = false }: { size: string; big?: boolean }) {
  const [a, b] = palette[size];
  const id = size + (big ? "big" : "");
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 130 124"
      className={big ? "bigcoat" : "coat"}
    >
      <defs>
        <linearGradient id={id + "g"} x2="0" y2="1">
          <stop stopColor={a} />
          <stop offset=".6" stopColor={a} />
          <stop offset="1" stopColor={b} />
        </linearGradient>
        <linearGradient id={id + "s"}>
          <stop stopColor={b} />
          <stop offset=".5" stopColor={a} />
          <stop offset="1" stopColor={b} />
        </linearGradient>
        <pattern id={id} width="130" height="17" patternUnits="userSpaceOnUse">
          <path fill={"url(#" + id + "g)"} d="M0 0H130V17H0z" />
          <path stroke="#fff" opacity=".25" d="M0 2h130" />
        </pattern>
      </defs>
      <ellipse cx="65" cy="115" rx="43" ry="4" fill={b} opacity=".13" />
      <g stroke={b} strokeWidth="2" strokeLinejoin="round">
        <path
          fill={"url(#" + id + "s)"}
          d="M41 34Q29 8 61 4Q96 2 90 33L65 49Z"
        />
        <path fill={b} d="M43 27Q45 10 65 12T87 27L65 44Z" />
        {[0, 1].map((i) => (
          <g key={i} transform={i ? "translate(130 0) scale(-1 1)" : ""}>
            <g transform="rotate(15 29 43)">
              <rect x="23" y="94" width="16" height="10" rx="3" fill={b} />
              <path
                fill={"url(#" + id + ")"}
                d="M44 27Q23 29 22 45Q18 51 20 60Q17 68 20 76Q17 84 20 88Q16 98 23 99H40L47 54Z"
              />
              <path
                d="M25 41L23 83"
                stroke="#fff"
                opacity=".2"
                strokeWidth="3"
              />
            </g>
            <path
              fill={"url(#" + id + ")"}
              d="M45 25L33 32Q42 47 36 65Q33 69 36 81Q33 84 35 95Q31 107 36 110Q44 114 65 112V37Z"
            />
            <path d="M41 93l11-14" strokeWidth="3" />
            <path d="M41 91l10-13" stroke="white" opacity=".35" />
            <path fill={a} d="M40 25L43 18Q58 24 65 33V46Q50 32 40 31Z" />
          </g>
        ))}
        <path d="M65 37v75" strokeWidth="4" />
        <path d="M65 39v71" stroke="#fff" opacity=".55" strokeDasharray="2 1" />
        <path d="M65 37v8" stroke="#fff" strokeWidth="3" />
        <path d="M50 31l1 15m28-15-1 15" stroke="#f8e7ca" strokeWidth="1.5" />
        <rect
          x="73"
          y="54"
          width="12"
          height="7"
          rx="2"
          fill="#fff2d7"
          strokeWidth="1"
        />
      </g>
    </svg>
  );
}
