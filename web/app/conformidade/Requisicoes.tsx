"use client";

import { useCallback, useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

type Direito = { id: number; nome: string };
type Requisicao = {
  id: number;
  direito: string;
  titular_ref: string;
  descricao: string | null;
  data_requisicao: string;
  prazo_dias: number;
  data_limite: string;
  status: "aberta" | "em_andamento" | "concluida";
  atrasada: boolean;
  dias_restantes: number;
};

const FORM_VAZIO = {
  direito_id: "",
  titular_ref: "",
  descricao: "",
  prazo_dias: "15",
};

const CAMPO =
  "w-full rounded border border-gray-700 bg-gray-900 px-3 py-2 text-sm";

async function chamar(
  caminho: string,
  metodo: "POST" | "PATCH",
  corpo: object,
) {
  const resposta = await fetch(`${API}${caminho}`, {
    method: metodo,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(corpo),
  });
  if (resposta.status === 403) {
    throw new Error(
      "O cadastro está desativado neste ambiente (versão de demonstração).",
    );
  }
  if (!resposta.ok) {
    throw new Error("Não foi possível salvar. Confira os campos.");
  }
  return resposta.json();
}

function Situacao({ r }: { r: Requisicao }) {
  if (r.status === "concluida") {
    return (
      <span className="rounded-full border border-green-500/40 bg-green-500/10 px-3 py-1 text-xs font-medium text-green-400">
        concluída
      </span>
    );
  }
  if (r.atrasada) {
    return (
      <span className="rounded-full border border-red-500/40 bg-red-500/10 px-3 py-1 text-xs font-medium text-red-400">
        atrasada há {Math.abs(r.dias_restantes)} dia(s)
      </span>
    );
  }
  return (
    <span className="rounded-full border border-amber-500/40 bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-400">
      {r.dias_restantes} dia(s) restantes
    </span>
  );
}

export default function Requisicoes({ empresaId }: { empresaId: number }) {
  const [direitos, setDireitos] = useState<Direito[]>([]);
  const [requisicoes, setRequisicoes] = useState<Requisicao[]>([]);
  const [form, setForm] = useState(FORM_VAZIO);
  const [mensagem, setMensagem] = useState<string | null>(null);

  const carregar = useCallback(async () => {
    const dados: Requisicao[] = await fetch(
      `${API}/empresas/${empresaId}/requisicoes`,
    ).then((r) => r.json());
    setRequisicoes(dados);
  }, [empresaId]);

  useEffect(() => {
    fetch(`${API}/direitos-titular`)
      .then((r) => r.json())
      .then(setDireitos)
      .catch(() => setDireitos([]));
  }, []);

  useEffect(() => {
    carregar().catch(() => setRequisicoes([]));
  }, [carregar]);

  async function criar() {
    setMensagem(null);
    try {
      await chamar(`/empresas/${empresaId}/requisicoes`, "POST", {
        direito_id: Number(form.direito_id),
        titular_ref: form.titular_ref,
        descricao: form.descricao || null,
        prazo_dias: Number(form.prazo_dias),
      });
      setForm(FORM_VAZIO);
      await carregar();
    } catch (erro) {
      setMensagem((erro as Error).message);
    }
  }

  async function mudarStatus(id: number, status: string) {
    setMensagem(null);
    try {
      await chamar(`/requisicoes/${id}`, "PATCH", { status });
      await carregar();
    } catch (erro) {
      setMensagem((erro as Error).message);
    }
  }

  return (
    <section className="mt-8 rounded-xl border border-gray-800 bg-gray-900/40 p-6">
      <h2 className="border-l-4 border-blue-500 pl-3 text-xl font-semibold">
        Requisições de titulares
      </h2>
      <p className="mt-2 text-sm text-gray-500">
        Pedidos feitos pelos titulares dos dados (acesso, correção, eliminação
        etc.). O prazo de referência é de 15 dias, que é o da declaração
        completa de confirmação e acesso (art. 19, II, da LGPD). Para os demais
        direitos, o prazo segue regulamento da ANPD. Identifique o titular por
        um código fictício.
      </p>

      {mensagem && <p className="mt-4 text-sm text-red-500">{mensagem}</p>}

      <div className="mt-4 grid gap-3 md:grid-cols-2">
        <select
          className={CAMPO}
          value={form.direito_id}
          onChange={(e) => setForm({ ...form, direito_id: e.target.value })}
        >
          <option value="">Direito do titular...</option>
          {direitos.map((d) => (
            <option key={d.id} value={d.id}>
              {d.nome}
            </option>
          ))}
        </select>
        <input
          className={CAMPO}
          placeholder="Código do titular (ex.: Titular 004)"
          value={form.titular_ref}
          onChange={(e) => setForm({ ...form, titular_ref: e.target.value })}
        />
        <input
          className={`${CAMPO} md:col-span-2`}
          placeholder="Descrição do pedido (opcional)"
          value={form.descricao}
          onChange={(e) => setForm({ ...form, descricao: e.target.value })}
        />
        <input
          className={CAMPO}
          type="number"
          min={1}
          max={365}
          placeholder="Prazo em dias"
          value={form.prazo_dias}
          onChange={(e) => setForm({ ...form, prazo_dias: e.target.value })}
        />
        <button
          onClick={criar}
          className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white"
        >
          Registrar requisição
        </button>
      </div>

      {requisicoes.length === 0 && (
        <p className="mt-6 text-sm text-gray-500">
          Nenhuma requisição registrada para esta empresa.
        </p>
      )}
      <ul className="mt-6 space-y-4">
        {requisicoes.map((r) => (
          <li key={r.id} className="rounded border border-gray-800 p-4 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-medium">{r.direito}</p>
              <Situacao r={r} />
            </div>
            <p className="mt-2 text-gray-400">
              {r.titular_ref}
              {r.descricao ? ` · ${r.descricao}` : ""}
            </p>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-gray-500">
                Recebida em {r.data_requisicao} · prazo de {r.prazo_dias} dias ·
                limite {r.data_limite}
              </p>
              <select
                className="rounded border border-gray-700 bg-gray-900 px-2 py-1 text-xs"
                value={r.status}
                onChange={(e) => mudarStatus(r.id, e.target.value)}
              >
                <option value="aberta">Aberta</option>
                <option value="em_andamento">Em andamento</option>
                <option value="concluida">Concluída</option>
              </select>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}