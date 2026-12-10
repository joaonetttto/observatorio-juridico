"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { chamar, guardarToken, textoDoErro } from "../auth";

const CAMPO =
  "w-full rounded border border-gray-700 bg-gray-900 px-3 py-2 text-sm";

export default function Entrar() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState<string | null>(null);

  async function enviar(evento: React.FormEvent) {
    evento.preventDefault();
    setErro(null);
    try {
      const dados = await chamar<{ access_token: string }>("/auth/login", {
        metodo: "POST",
        corpo: { email, senha },
      });
      guardarToken(dados.access_token);
      router.push("/conformidade");
    } catch (e) {
      setErro(textoDoErro(e));
    }
  }

  return (
    <main className="mx-auto max-w-md p-8">
      <a href="/" className="text-sm text-blue-400">
        ← Voltar ao observatório
      </a>
      <h1 className="mt-4 text-3xl font-bold tracking-tight">
        Entrar na <span className="text-blue-500">Conformidade LGPD</span>
      </h1>

      <p className="mt-4 rounded-lg border border-blue-500/30 bg-blue-500/10 px-4 py-3 text-sm text-blue-300">
        Conta de demonstração (dados fictícios):
        <br />
        e-mail: <strong>demo@observatorio.exemplo</strong>
        <br />
        senha: <strong>demo-observatorio-2026</strong>
      </p>

      <form onSubmit={enviar} className="mt-6 space-y-3">
        <input
          className={CAMPO}
          type="email"
          placeholder="E-mail"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <input
          className={CAMPO}
          type="password"
          placeholder="Senha"
          value={senha}
          onChange={(e) => setSenha(e.target.value)}
          required
        />
        {erro && <p className="text-sm text-red-500">{erro}</p>}
        <button
          type="submit"
          className="w-full rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white"
        >
          Entrar
        </button>
      </form>

      <p className="mt-6 text-sm text-gray-500">
        Não tem conta?{" "}
        <a href="/cadastro" className="text-blue-400">
          Criar conta
        </a>
      </p>
    </main>
  );
}