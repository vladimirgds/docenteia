/**
 * T17 — Módulos del área del docente RETIRADOS de la plataforma (pedido del
 * cliente, 14-12-2026: «Banco, Procedimientos, Métodos y Habilidades»).
 *
 * Se OCULTAN, no se borran: el menú no los ofrece, sus pantallas redirigen al
 * panel del docente (middleware) y el formulario de tareas deja de ofrecer la
 * ficha de método. Las tablas y sus registros siguen intactos, y lo que usa el
 * alumno no cambia: el currículo importado vive en esas mismas tablas
 * (métodos y procedimientos → pizarra) y el tutor usa las habilidades para
 * proponer un ejercicio equivalente.
 *
 * Volver a mostrar un módulo = quitarlo de esta lista. Borrar sus registros es
 * otra decisión (irreversible) pendiente del cliente.
 *
 * Sin importaciones: lo usa el middleware, que corre en el edge.
 */
export const MODULOS_RETIRADOS = ["/docente/bancos", "/docente/procedimientos", "/docente/metodos", "/docente/habilidades"] as const;

/** ¿La ruta es (o está dentro de) un módulo retirado? */
export function esRutaRetirada(pathname: string): boolean {
  return MODULOS_RETIRADOS.some((m) => pathname === m || pathname.startsWith(`${m}/`));
}

/** La «ficha de método» de las tareas pertenece al módulo Métodos. */
export const FICHAS_METODO_RETIRADAS = esRutaRetirada("/docente/metodos");
