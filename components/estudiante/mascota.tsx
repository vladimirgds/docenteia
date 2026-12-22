/**
 * La mascota del alumno: un robot tutor amable, dibujado en SVG para que se vea
 * nítido a cualquier tamaño y no dependa de ninguna imagen externa. Sólo
 * decora (los textos que acompaña ya dicen lo mismo), así que puede ocultarse a
 * los lectores de pantalla con `decorativa`.
 *
 * `id` distingue los degradados cuando hay más de una mascota en la página.
 */
export function Mascota({
  className = "",
  animo = "feliz",
  birrete = false,
  id = "mascota",
  decorativa = false,
  tableta = false,
}: {
  className?: string;
  animo?: "feliz" | "pensando" | "celebra";
  birrete?: boolean;
  id?: string;
  decorativa?: boolean;
  /** Sostiene una tableta con la «M» (la tarjeta del tutor del panel). */
  tableta?: boolean;
}) {
  const cuerpo = `${id}-cuerpo`;
  const pantalla = `${id}-pantalla`;
  const brillo = `${id}-brillo`;
  return (
    <svg
      viewBox="0 0 200 220"
      className={className}
      {...(decorativa ? { "aria-hidden": true } : { role: "img", "aria-label": "Tu tutor de MentorIA" })}
    >
      <defs>
        <linearGradient id={cuerpo} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#ffffff" />
          <stop offset="1" stopColor="#dcebdf" />
        </linearGradient>
        <linearGradient id={pantalla} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#173d22" />
          <stop offset="1" stopColor="#0b2913" />
        </linearGradient>
        <radialGradient id={brillo} cx="0.5" cy="0.5" r="0.5">
          <stop offset="0" stopColor="#84d494" stopOpacity="0.55" />
          <stop offset="1" stopColor="#84d494" stopOpacity="0" />
        </radialGradient>
      </defs>

      <ellipse cx="100" cy="115" rx="95" ry="95" fill={`url(#${brillo})`} />

      <path
        d="M58 150c0-14 18-24 42-24s42 10 42 24v38c0 10-8 18-18 18H76c-10 0-18-8-18-18z"
        fill={`url(#${cuerpo})`}
        stroke="#b4e7bd"
        strokeWidth="2"
      />
      <circle cx="100" cy="166" r="11" fill="#2ca447" />
      <path d="M94 170v-8l6 5 6-5v8" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />

      {animo === "celebra" ? (
        <>
          <path d="M60 152c-14-8-20-24-18-36" fill="none" stroke="#dcebdf" strokeWidth="14" strokeLinecap="round" />
          <path d="M140 152c14-8 20-24 18-36" fill="none" stroke="#dcebdf" strokeWidth="14" strokeLinecap="round" />
          <circle cx="42" cy="112" r="9" fill="#1b6e30" />
          <circle cx="158" cy="112" r="9" fill="#1b6e30" />
        </>
      ) : (
        <>
          <path d="M60 152c-10 6-14 18-12 30" fill="none" stroke="#dcebdf" strokeWidth="14" strokeLinecap="round" />
          <path d="M140 152c12 2 20-6 24-16" fill="none" stroke="#dcebdf" strokeWidth="14" strokeLinecap="round" />
          <circle cx="48" cy="184" r="9" fill="#1b6e30" />
          <circle cx="165" cy="134" r="9" fill="#1b6e30" />
        </>
      )}

      <rect x="42" y="42" width="116" height="92" rx="40" fill={`url(#${cuerpo})`} stroke="#b4e7bd" strokeWidth="2" />
      <rect x="34" y="74" width="14" height="30" rx="7" fill="#2ca447" />
      <rect x="152" y="74" width="14" height="30" rx="7" fill="#2ca447" />
      <rect x="54" y="54" width="92" height="68" rx="30" fill={`url(#${pantalla})`} />

      {animo === "pensando" ? (
        <>
          <circle cx="82" cy="84" r="6" fill="#6ee787" />
          <circle cx="118" cy="84" r="6" fill="#6ee787" />
          <path d="M88 106h24" stroke="#6ee787" strokeWidth="5" strokeLinecap="round" />
        </>
      ) : (
        <>
          <path d="M72 88c4-8 16-8 20 0" fill="none" stroke="#6ee787" strokeWidth="5.5" strokeLinecap="round" />
          <path d="M108 88c4-8 16-8 20 0" fill="none" stroke="#6ee787" strokeWidth="5.5" strokeLinecap="round" />
          <path d="M84 102c8 10 24 10 32 0" fill="none" stroke="#6ee787" strokeWidth="5.5" strokeLinecap="round" />
        </>
      )}

      {birrete ? (
        <g>
          <path d="M100 14 154 32 100 50 46 32z" fill="#164824" />
          <path d="M70 40v12c0 6 14 10 30 10s30-4 30-10V40l-30 10z" fill="#1a572a" />
          <path d="M150 33v22" stroke="#e5b93d" strokeWidth="3" />
          <circle cx="150" cy="58" r="4" fill="#e5b93d" />
        </g>
      ) : (
        <g>
          <path d="M100 42V26" stroke="#b4e7bd" strokeWidth="4" strokeLinecap="round" />
          <circle cx="100" cy="22" r="7" fill="#4fbb66" />
        </g>
      )}

      {tableta && (
        <g transform="rotate(-8 100 176)">
          <rect x="70" y="150" width="60" height="46" rx="8" fill="#1b6e30" />
          <rect x="75" y="155" width="50" height="36" rx="5" fill="#2ca447" />
          <path d="M89 182v-17l11 9 11-9v17" fill="none" stroke="#d4f5da" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
          <circle cx="70" cy="180" r="8" fill="#dcebdf" stroke="#b4e7bd" strokeWidth="1.5" />
          <circle cx="130" cy="180" r="8" fill="#dcebdf" stroke="#b4e7bd" strokeWidth="1.5" />
        </g>
      )}
    </svg>
  );
}
