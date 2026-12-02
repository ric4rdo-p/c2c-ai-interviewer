import type { CSSProperties } from "react";

type Person = {
  x: number;
  scale: number;
  shirt: string;
  skin: string;
  hair: string;
  wave?: boolean;
};

const people: Person[] = [
  { x: 3, scale: 0.9, shirt: "#ff9857", skin: "#bd805d", hair: "#15394a" },
  {
    x: 9,
    scale: 1.15,
    shirt: "#00aff0",
    skin: "#f2c6a0",
    hair: "#6b3f1d",
    wave: true,
  },
  { x: 15, scale: 0.95, shirt: "#61cda6", skin: "#8a5a3c", hair: "#15394a" },
  { x: 21, scale: 1.25, shirt: "#ffd166", skin: "#e0a67e", hair: "#3b2418" },
  {
    x: 27,
    scale: 1,
    shirt: "#9b8cff",
    skin: "#ab6a49",
    hair: "#15394a",
    wave: true,
  },
  { x: 31, scale: 1.2, shirt: "#ffffff", skin: "#f2c6a0", hair: "#3b2418" },
  { x: 69, scale: 1.2, shirt: "#ff9857", skin: "#8a5a3c", hair: "#15394a" },
  {
    x: 73,
    scale: 1,
    shirt: "#00aff0",
    skin: "#e0a67e",
    hair: "#6b3f1d",
    wave: true,
  },
  { x: 79, scale: 1.25, shirt: "#ffd166", skin: "#bd805d", hair: "#15394a" },
  { x: 85, scale: 0.95, shirt: "#61cda6", skin: "#f2c6a0", hair: "#3b2418" },
  {
    x: 91,
    scale: 1.15,
    shirt: "#ff8fa3",
    skin: "#ab6a49",
    hair: "#15394a",
    wave: true,
  },
  { x: 97, scale: 0.9, shirt: "#9b8cff", skin: "#e0a67e", hair: "#6b3f1d" },
];

const INK = "#123e56";

/** A row of cut-paper students. Each one rises into view in turn as the hero scrolls. */
export function Crowd() {
  return (
    <div className="hero-crowd" aria-hidden="true">
      {people.map((person, index) => (
        <span
          className="person"
          key={person.x}
          style={
            {
              left: `${person.x}%`,
              zIndex: Math.round(person.scale * 10),
              "--s": person.scale,
              "--i": index,
            } as CSSProperties
          }
        >
          <svg
            className="person-art"
            viewBox="0 0 64 120"
            stroke={INK}
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <g className="person-body">
              <rect x="19" y="98" width="26" height="22" fill={INK} />
              <path d="M16 100Q13 58 32 54Q51 58 48 100Z" fill={person.shirt} />
              <path d="M17 64Q8 80 13 94" fill="none" stroke={person.shirt} />
              <path
                d="M17 64Q8 80 13 94"
                fill="none"
                stroke={INK}
                strokeWidth="1"
              />
              <g className={person.wave ? "person-arm person-wave" : undefined}>
                <path
                  d={person.wave ? "M47 64Q60 56 58 34" : "M47 64Q56 80 51 94"}
                  fill="none"
                  stroke={person.shirt}
                  strokeWidth="6"
                />
                <circle
                  cx={person.wave ? 58 : 51}
                  cy={person.wave ? 31 : 96}
                  r="4"
                  fill={person.skin}
                />
              </g>
              <circle cx="32" cy="36" r="13" fill={person.skin} />
              <path
                d="M18 36Q16 18 32 19Q47 18 46 36Q38 27 18 36Z"
                fill={person.hair}
              />
              <circle cx="37" cy="38" r="1.5" fill={INK} stroke="none" />
            </g>
          </svg>
        </span>
      ))}
    </div>
  );
}
