"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { chamar, guardarToken, textoDoErro } from "../auth";

const CAMPO =
  "w-full rounded border border-gray-700 bg-gray-900 px-3 py-2 text-sm";

export default function Cadastro() {
  const router = useRouter();
  const [form, setForm] = useState({
    empresa_nome: "",
    setor: "",
    email: "",
    senha: "",
  });
  const [erro, setErro] = useState<string | null>(null);

  async function enviar(evento: React.FormEvent) {
    evento.preventDefault();
    setErro(null);
    try {
      const dados = await chamar<{ access_token: string }>("/auth/cadastro", {
        metodo: "POST",
        corpo: {
          empresa_nome: form.empresa_nome,
          setor: form.setor || null,
          email: form.email,
          senha: form.senha,
        },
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
        Criar <span className="text-blue-500">conta</span>
      </h1>
      <p className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2 text-sm text-amber-400">
        Demonstração: não use dados reais. No site publicado, o cadastro de
        novas contas fica desativado.
      </p>

      <form onSubmit={enviar} className="mt-6 space-y-3">
        <input
          className={CAMPO}
          placeholder="Nome da empresa"
          value={form.empresa_nome}
          onChange={(e) => setForm({ ...form, empresa_nome: e.target.value })}
          required
        />
        <input
          className={CAMPO}
          placeholder="Setor (opcional)"
          value={form.setor}
          onChange={(e) => setForm({ ...form, setor: e.target.value })}
        />
        <input
          className={CAMPO}
          type="email"
          placeholder="E-mail"
          value={form.email}
          onChange={(e) => setForm({ ...form, email: e.target.value })}
          required
        />
        <input
          className={CAMPO}
          type="password"
          placeholder="Senha (mínimo 8 caracteres)"
          minLength={8}
          value={form.senha}
          onChange={(e) => setForm({ ...form, senha: e.target.value })}
          required
        />
        {erro && <p className="text-sm text-red-500">{erro}</p>}
        <button
          type="submit"
          className="w-full rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white"
        >
          Criar conta
        </button>
      </form>

      <p className="mt-6 text-sm text-gray-500">
        Já tem conta?{" "}
        <a href="/entrar" className="text-blue-400">
          Entrar
        </a>
      </p>
    </main>
  );
}