import { type Skill } from "@/lib/domain";
export function Mark({ skill, size = 54 }: { skill: Skill; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 56 56" aria-hidden className={skill}>
      <rect width="56" height="56" rx="15" fill="var(--tint)" />
      {skill === "task_coordination" ? (
        <g transform="rotate(-36 28 28)" fill="none" stroke="currentColor" strokeWidth="3.4">
          <circle cx="28" cy="28" r="13" />
          <ellipse cx="28" cy="28" rx="21" ry="6.7" strokeWidth="2.6" />
          <circle cx="48" cy="27" r="3" fill="currentColor" />
        </g>
      ) : skill === "statistics_analysis" ? (
        <g fill="currentColor">
          <path d="M12 40 26 12Q28 9 30 12L44 40H35L28 25 21 40Z" />
          <path d="M24 40 28 31 32 40Z" opacity=".7" />
        </g>
      ) : (
        <g fill="currentColor">
          <path d="M9 14H20L30 34 25 44Z" opacity=".65" />
          <path d="M25 44 37 14H48L31 44Z" />
          <path d="M24 14H33L29 25Z" opacity=".45" />
        </g>
      )}
    </svg>
  );
}
export function Illustration() {
  return (
    <svg className="art" aria-hidden viewBox="0 0 480 240" fill="none">
      <defs>
        <pattern id="dots" width="15" height="15" patternUnits="userSpaceOnUse">
          <circle cx="4" cy="4" r="1.1" fill="#aabff0" />
        </pattern>
        <linearGradient id="tile" x2="0.2" y2="1">
          <stop stopColor="white" />
          <stop offset="1" stopColor="#f2f6ff" />
        </linearGradient>
        <linearGradient id="blue" x2="0.8" y2="1">
          <stop stopColor="#6a94ff" />
          <stop offset="1" stopColor="#214bf4" />
        </linearGradient>
        <filter id="depth" x="-60%" y="-60%" width="220%" height="250%">
          <feDropShadow dx="0" dy="10" stdDeviation="9" floodColor="#3d62cf" floodOpacity=".2" />
        </filter>
      </defs>
      <rect width="480" height="240" fill="url(#dots)" opacity=".55" />
      <g stroke="#a1b9f5" strokeWidth="1.3">
        {[
          "M-10 155H64L150 68H248L337 -20",
          "M40 266L178 127H300L450 -24",
          "M120 -10L252 122H350L496 268",
          "M80 205H292L365 132H510",
          "M85 25L250 190H333L403 260",
          "M176 265L367 74H480",
          "M36 75H118L296 253",
        ].map((d) => (
          <path key={d} d={d} />
        ))}
      </g>
      <path
        d="M108 146L248 106 385 156 108 146Z"
        stroke="#648bfa"
        strokeWidth="2"
        strokeDasharray="5 5"
      />
      {[
        [78, 117],
        [149, 68],
        [181, 205],
        [367, 74],
        [416, 188],
        [299, 190],
        [112, 25],
        [318, 45],
        [64, 155],
        [360, 132],
        [238, 147],
      ].map(([x, y]) => (
        <circle key={x} cx={x} cy={y} r="4.5" stroke="white" strokeWidth="2" fill="#7297fd" />
      ))}
      {[
        [113, 145, 0.76],
        [374, 153, 0.8],
        [244, 89, 1.13],
      ].map(([x, y, k], i) => (
        <g key={x} transform={"translate(" + x + " " + y + ") scale(" + k + ")"} filter="url(#depth)">
          {[17, 9, 0].map((n) => (
            <rect
              key={n}
              transform={"translate(0 " + n + ") scale(1 .65) rotate(45)"}
              x="-48"
              y="-48"
              width="96"
              height="96"
              rx="16"
              stroke={n ? "#abc0fa" : "white"}
              strokeWidth="2"
              fill={n ? "#d9e4ff" : i === 2 ? "url(#blue)" : "url(#tile)"}
            />
          ))}
          {i === 2 ? (
            <g stroke="white" strokeWidth="4" transform="scale(1 .78) rotate(-28)">
              <circle r="21" />
              <ellipse rx="34" ry="11" />
              <circle cx="32" cy="4" r="4" fill="white" />
            </g>
          ) : i === 0 ? (
            <path d="M-29 13 -4 -21H4L29 13H14L0 -5 -14 13Z" fill="#079a85" />
          ) : (
            <path d="M-30 -14H-14L0 5 14 -14H30L4 19H-4Z" fill="#7955eb" />
          )}
        </g>
      ))}
    </svg>
  );
}
