import { Decor, type DecorItem } from "./Decor";

const decor: DecorItem[][] = [
  [
    { kind: "cloud", left: 20, top: -2, delay: -3, size: 150 },
    { kind: "notes", left: 43, top: 26, delay: 0, size: 84 },
    { kind: "bulb", left: 3, top: 50, delay: -1.2, size: 48 },
    { kind: "sparkle", left: 8, top: 12, delay: -1, size: 30 },
    { kind: "sparkle", left: 38, top: 4, delay: -2, size: 24 },
    { kind: "sparkle", left: 40, top: 76, delay: -0.4, size: 20 },
    { kind: "cloud", left: 27, top: 64, delay: -8, size: 100 },
  ],
  [
    { kind: "plane", left: 50, top: 2, delay: 0, size: 170 },
    { kind: "bulb", left: 46, top: 40, delay: -1, size: 50 },
    { kind: "cloud", left: 70, top: -4, delay: -9, size: 140 },
    { kind: "notes", left: 90, top: 48, delay: -1.6, size: 72 },
    { kind: "sparkle", left: 56, top: 16, delay: -1.5, size: 30 },
    { kind: "sparkle", left: 93, top: 8, delay: -0.7, size: 22 },
    { kind: "sparkle", left: 86, top: 78, delay: -2.4, size: 20 },
  ],
  [
    { kind: "ball", left: 38, top: 58, delay: 0, size: 52 },
    { kind: "cloud", left: 22, top: -2, delay: -6, size: 150 },
    { kind: "plane", left: 52, top: 8, delay: -4, size: 130, flip: true },
    { kind: "sparkle", left: 6, top: 18, delay: -0.5, size: 26 },
    { kind: "sparkle", left: 46, top: 38, delay: -2.2, size: 20 },
    { kind: "sparkle", left: 14, top: 72, delay: -1.1, size: 22 },
    { kind: "bulb", left: 50, top: 22, delay: -0.8, size: 42 },
  ],
];

/** Decorative cut-paper scenes. Each moving group uses the local scroll progress of its stage,
 * and the surrounding props loop on their own. */
export function StoryScene({ chapter }: { chapter: number }) {
  return (
    <div className={`story-scene scene-${chapter}`} aria-hidden="true">
      {decor[chapter]?.map((item) => (
        <Decor key={`${item.kind}-${item.left}`} {...item} />
      ))}
      <svg
        viewBox="0 0 560 240"
        fill="none"
        stroke="#123e56"
        strokeWidth="4"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <ellipse
          cx="276"
          cy="213"
          rx="210"
          ry="10"
          fill="#d4eaf1"
          stroke="none"
        />
        {chapter === 0 ? (
          <>
            <path
              d="M72 190Q52 115 120 80T244 115Q265 202 170 202Z"
              fill="#c7edf4"
              stroke="none"
            />
            <g className="scene-student">
              <path
                d="M103 202Q98 145 136 130L171 127Q207 134 218 190L201 201Z"
                fill="#ff9857"
              />
              <path
                d="M142 134L141 111L163 104L171 132Q161 150 142 134Z"
                fill="#ab6a49"
              />
              <path
                d="M131 80Q140 57 165 66Q179 70 179 85L185 95L178 98Q178 118 161 120Q137 120 129 99Z"
                fill="#bd805d"
              />
              <path
                d="M125 100Q103 93 112 75Q106 58 124 53Q136 34 153 45Q178 40 181 64Q186 79 167 81L157 77Q153 95 138 90L134 103Z"
                fill="#15394a"
              />
              <circle cx="171" cy="88" r="2" fill="#123e56" stroke="none" />
              <g className="scene-hand">
                <path
                  d="M177 156L203 173L245 153L254 164L208 192Q200 196 193 190L163 174"
                  fill="#ff9857"
                />
                <path
                  d="M243 154L251 147L267 142Q273 141 269 147L262 152L273 150Q280 153 271 159L254 165Z"
                  fill="#bd805d"
                />
              </g>
            </g>
            <path d="M83 197H310V207H83Z" fill="#fff" />
            <path d="M105 207V218M289 207V218" />
            <g className="scene-note">
              <path
                d="M277 62Q277 50 289 50H356Q370 50 370 64V101Q370 113 355 113H310L290 127L292 113Q277 112 277 100Z"
                fill="white"
              />
              <path d="M297 75H349M297 89H331" stroke="#1683ab" />
            </g>
          </>
        ) : chapter === 1 ? (
          <>
            <path
              d="M110 201Q83 135 158 86Q259 27 334 121Q386 187 331 200Z"
              fill="#ffdfbc"
              stroke="none"
            />
            <path
              d="M110 187H420V199H110ZM132 199V216M397 199V216"
              fill="#fff"
            />
            <g transform="translate(195 92)">
              <path d="M0 12L29 0H120L142 14L116 28H0Z" fill="#f9fdff" />
              <rect y="18" width="139" height="72" rx="8" fill="#95e0e9" />
              <circle cx="38" cy="53" r="18" fill="#fff" />
              <circle cx="38" cy="53" r="7" fill="#ff9857" />
              <path d="M75 38H117M75 49H109" />
              <circle cx="109" cy="72" r="6" fill="#123e56" />
            </g>
            <g className="scene-plug">
              <path
                d="M432 126C419 181 380 124 364 158Q355 174 339 164"
                stroke="#dd7338"
                strokeWidth="8"
              />
              <rect
                x="315"
                y="154"
                width="27"
                height="17"
                rx="4"
                fill="#ff9857"
              />
              <path d="M315 158H307M315 167H307" />
            </g>
            <g className="scene-note">
              <path
                d="M177 88L166 75M187 82L184 62M165 98L147 94"
                stroke="#00a7d8"
                strokeWidth="6"
              />
            </g>
          </>
        ) : (
          <>
            <path
              d="M108 199Q94 124 177 91Q247 65 313 116Q368 183 322 198Z"
              fill="#cdeee2"
              stroke="none"
            />
            <path d="M83 201H460" strokeWidth="6" />
            <g className="scene-rover">
              <path d="M136 153L157 118H215L241 153Z" fill="#fff" />
              <path
                d="M161 128H183V147H149ZM191 128H211L227 147H191Z"
                fill="#98dfe9"
              />
              <rect
                x="115"
                y="151"
                width="140"
                height="33"
                rx="11"
                fill="#ff9857"
              />
              {[146, 224].map((x) => (
                <g key={x}>
                  <circle cx={x} cy="182" r="17" fill="#123e56" />
                  <circle cx={x} cy="182" r="8" fill="#fff" />
                  <path className="scene-wheel" d={`M${x - 7} 182h14`} />
                </g>
              ))}
            </g>
            <path d="M406 196V65" strokeWidth="6" />
            <g className="scene-flag">
              <path
                d="M408 67Q428 56 446 65T486 63L478 101Q458 111 440 101T408 104Z"
                fill="#61cda6"
              />
              <path d="M428 84L436 92L454 76" />
            </g>
          </>
        )}
      </svg>
    </div>
  );
}
