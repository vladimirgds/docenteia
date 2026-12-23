"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { signIn } from "next-auth/react";
import { AlertCircle, Loader2 } from "lucide-react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MENSAJE_LOGIN_BLOQUEADO } from "@/lib/instituciones/licencia";

export function FormularioLogin() {
  const router = useRouter();
  const params = useSearchParams();
  const volverA = params.get("volverA");

  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function alEnviar(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setEnviando(true);
    setError(null);

    const datos = new FormData(e.currentTarget);
    const resultado = await signIn("credentials", {
      email: String(datos.get("email") ?? ""),
      password: String(datos.get("password") ?? ""),
      redirect: false,
    });

    // T22: la licencia del colegio venció (la contraseña SÍ era correcta).
    if (resultado?.code === "licencia_vencida") {
      setError(MENSAJE_LOGIN_BLOQUEADO);
      setEnviando(false);
      return;
    }
    if (!resultado || resultado.error) {
      // Mensaje deliberadamente genérico: no se distingue "no existe ese
      // correo" de "la contraseña no es correcta", para no confirmar qué
      // cuentas están registradas.
      setError("DNI, correo o contraseña incorrectos.");
      setEnviando(false);
      return;
    }

    // La portada redirige a la zona que corresponde al rol, así que no hace
    // falta conocerlo aquí.
    router.push(volverA || "/");
    router.refresh();
  }

  return (
    <form onSubmit={alEnviar} className="space-y-4">
      {error && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}

      <div className="space-y-2">
        <Label htmlFor="email">DNI o correo electrónico</Label>
        <Input
          id="email"
          name="email"
          type="text"
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          required
          placeholder="12345678 o tu@correo.com"
        />
      </div>

      <div className="space-y-2">
        <Label htmlFor="password">Contraseña</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
      </div>

      <Button type="submit" className="w-full" disabled={enviando}>
        {/* Cada texto va en su propio <span> con `key`: el traductor del
            navegador (Chrome «Traducir») sustituye los nodos de texto por
            <font>, y si React intenta insertar el icono junto a un texto que
            ya no está, la página entera cae con «insertBefore … is not a
            child of this node». Con el <span>, React sólo cambia elementos
            suyos y vuelve a montar el texto al cambiar de estado. */}
        {enviando && <Loader2 className="h-4 w-4 animate-spin" />}
        <span key={enviando ? "entrando" : "entrar"}>{enviando ? "Entrando…" : "Entrar"}</span>
      </Button>
    </form>
  );
}
