/**
 * Ilustraciones del panel del alumno, en SVG (sin imágenes externas), según el
 * diseño verde que eligió el cliente: la pizarra del encabezado, el cubo de la
 * recomendación y las cuatro insignias de logros. Todas son decorativas: el
 * texto que las acompaña ya dice lo mismo.
 */

/** La escena del encabezado: pizarra con a² + b² = c², libros, lápices y figuras flotando. */
export function EscenaPizarra({ className = "" }: { className?: string }) {
  return (
    <svg viewBox="0 0 520 300" className={className} aria-hidden="true">
      <defs>
        <linearGradient id="ep-marco" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f4efe1" />
          <stop offset="1" stopColor="#d9cfb4" />
        </linearGradient>
        <linearGradient id="ep-tablero" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#2f6b45" />
          <stop offset="1" stopColor="#1d4a2e" />
        </linearGradient>
        <linearGradient id="ep-verde" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#7fd492" />
          <stop offset="1" stopColor="#1f8a39" />
        </linearGradient>
        <linearGradient id="ep-libro" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#3cae57" />
          <stop offset="1" stopColor="#1b6e30" />
        </linearGradient>
        <radialGradient id="ep-esfera" cx="0.35" cy="0.3" r="0.7">
          <stop offset="0" stopColor="#b7f0c3" />
          <stop offset="1" stopColor="#1f8a39" />
        </radialGradient>
      </defs>

      {/* pizarra */}
      <g transform="rotate(-4 380 120)">
        <rect x="250" y="34" width="250" height="176" rx="14" fill="url(#ep-marco)" />
        <rect x="262" y="46" width="226" height="152" rx="8" fill="url(#ep-tablero)" />
        <text x="290" y="92" fill="#f3f7f2" fontFamily="'Comic Sans MS','Chalkboard SE',cursive" fontSize="30" fontStyle="italic">
          a² + b² = c²
        </text>
        <path d="M300 178h170M372 108v86" stroke="#d6e6d9" strokeWidth="2" opacity="0.8" />
        <path d="M312 120c18 70 98 70 128-6" fill="none" stroke="#f3f7f2" strokeWidth="3" strokeLinecap="round" />
      </g>

      {/* libros */}
      <g>
        <rect x="150" y="226" width="190" height="34" rx="6" fill="url(#ep-libro)" />
        <rect x="156" y="232" width="178" height="8" rx="3" fill="#f7f3e6" />
        <rect x="170" y="196" width="160" height="32" rx="6" fill="#2ca447" />
        <rect x="176" y="202" width="148" height="8" rx="3" fill="#f7f3e6" />
        <rect x="186" y="170" width="128" height="28" rx="6" fill="#4fbb66" />
        <rect x="192" y="176" width="116" height="7" rx="3" fill="#f7f3e6" />
      </g>

      {/* vaso con lápices */}
      <g>
        <path d="M222 120l6 4v48l-6 0z" fill="#e5b93d" />
        <path d="M222 120l4-12 4 12z" fill="#2b2b2b" />
        <rect x="236" y="104" width="7" height="68" rx="2" fill="#2ca447" />
        <path d="M236 104l3.5-12 3.5 12z" fill="#2b2b2b" />
        <rect x="250" y="112" width="7" height="60" rx="2" fill="#e5b93d" />
        <path d="M250 112l3.5-12 3.5 12z" fill="#2b2b2b" />
        <path d="M212 150h56l-6 46h-44z" fill="#1f8a39" />
        <path d="M212 150h56" stroke="#4fbb66" strokeWidth="4" />
      </g>

      {/* figuras flotando */}
      <g opacity="0.95">
        <path d="M168 36l32 54h-64z" fill="url(#ep-verde)" opacity="0.85" />
        <path d="M168 36l-14 54h28z" fill="#b7f0c3" opacity="0.55" />
        <path d="M318 6l22 12v24l-22 12-22-12V18z" fill="#2ca447" />
        <path d="M318 6l22 12-22 12-22-12z" fill="#84d494" />
        <circle cx="508" cy="236" r="22" fill="url(#ep-esfera)" />
        <circle cx="126" cy="150" r="14" fill="url(#ep-esfera)" opacity="0.9" />
      </g>
    </svg>
  );
}

/** El cubo de la tarjeta «Recomendado para ti». */
export function CuboRecomendado({ className = "" }: { className?: string }) {
  const cara = (d: string, f: string) => <path d={d} fill={f} stroke="#b7f0c3" strokeWidth="1.5" strokeLinejoin="round" />;
  return (
    <svg viewBox="0 0 120 120" className={className} aria-hidden="true">
      {cara("M60 10l44 24-44 24-44-24z", "#84d494")}
      {cara("M16 34l44 24v52L16 86z", "#2ca447")}
      {cara("M104 34L60 58v52l44-24z", "#1f8a39")}
      <path d="M38 22l44 24M82 22L38 46M16 60l44 24M38 46v52M104 60L60 84M82 46v52" stroke="#d4f5da" strokeWidth="1.2" opacity="0.7" fill="none" />
    </svg>
  );
}

type Insignia = "primeros-pasos" | "resolvedor" | "explorador" | "racha";

/** Las insignias de «Tus logros». Bloqueada = en gris (el texto lo dice también). */
export function InsigniaLogro({ tipo, lograda, className = "" }: { tipo: Insignia; lograda: boolean; className?: string }) {
  return (
    <svg viewBox="0 0 80 80" className={className} aria-hidden="true" style={lograda ? undefined : { filter: "grayscale(1)", opacity: 0.4 }}>
      {tipo === "primeros-pasos" && (
        <>
          <path d="M40 6l28 10v22c0 18-12 30-28 36C24 68 12 56 12 38V16z" fill="#f2b632" />
          <path d="M40 12l22 8v18c0 14-9 24-22 29-13-5-22-15-22-29V20z" fill="#ffd45c" />
          <path d="M40 24l5 10 11 1.5-8 7.5 2 11-10-5.5-10 5.5 2-11-8-7.5 11-1.5z" fill="#fff6d6" />
        </>
      )}
      {tipo === "resolvedor" && (
        <>
          <path d="M40 6l30 17v34L40 74 10 57V23z" fill="#7c4dcc" />
          <path d="M40 13l24 13.5v27L40 67 16 53.5v-27z" fill="#9b6ee6" />
          <text x="40" y="51" textAnchor="middle" fill="#ffffff" fontFamily="Georgia,'Times New Roman',serif" fontSize="30" fontWeight="700">
            π
          </text>
        </>
      )}
      {tipo === "explorador" && (
        <>
          <path d="M20 58c-10-10-12-26-4-38M60 58c10-10 12-26 4-38" fill="none" stroke="#c9a227" strokeWidth="4" strokeLinecap="round" />
          <path d="M14 30c4 0 6-4 6-4M12 42c5 0 7-4 7-4M16 52c4-1 6-5 6-5M66 30c-4 0-6-4-6-4M68 42c-5 0-7-4-7-4M64 52c-4-1-6-5-6-5" stroke="#d9b43a" strokeWidth="4" strokeLinecap="round" />
          <circle cx="40" cy="38" r="20" fill="#f2b632" />
          <circle cx="40" cy="38" r="15" fill="#ffd45c" />
          <path d="M40 27l3.5 7 7.5 1-5.5 5.3 1.3 7.7-6.8-3.6-6.8 3.6 1.3-7.7-5.5-5.3 7.5-1z" fill="#fff6d6" />
          <path d="M30 66l10-8 10 8" fill="none" stroke="#c9a227" strokeWidth="4" strokeLinecap="round" />
        </>
      )}
      {tipo === "racha" && (
        <>
          <rect x="10" y="14" width="60" height="56" rx="10" fill="#2ca447" />
          <rect x="10" y="14" width="60" height="16" rx="8" fill="#1b6e30" />
          <rect x="22" y="8" width="6" height="14" rx="3" fill="#145a27" />
          <rect x="52" y="8" width="6" height="14" rx="3" fill="#145a27" />
          {[0, 1, 2].map((f) =>
            [0, 1, 2, 3].map((c) => (
              <rect key={`${f}-${c}`} x={18 + c * 12} y={36 + f * 10} width="8" height="7" rx="2" fill={f * 4 + c < 7 ? "#ffffff" : "#84d494"} />
            )),
          )}
        </>
      )}
    </svg>
  );
}
