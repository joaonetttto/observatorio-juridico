"use client";

import { useCallback, useEffect, useState } from "react";
import Requisicoes from "./Requisicoes";
const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

type Empresa = { id: number; nome: string; setor: string | null };
type BaseLegal = { id: number; nome: string };
type Tema = { tema: string; quantidade: number };
type Tratamento = {
  id: number;
  nome: string;
  finalidade: string;
  base_legal: string;
  categorias_dados: string | null;
  dados_sensiveis: boolean;
  compartilha_com_terceiros: boolean;
  prazo_retencao: string | null;
  tema_juridico: string | null;
  risco_pontos: number;
  risco_nivel: "baixo" | "medio" | "alto";
};

const COR_RISCO = {
  baixo: "border-green-500/40 bg-green-500/10 text-green-400",
  medio: "border-amber-500/40 bg-amber-500/10 text-amber-400",
  alto: "border-red-500/40 bg-red-500/10 text-red-400",
};

const FORM_VAZIO = {
  nome: "",
  finalidade: "",
  base_legal_id: "",
  categorias_dados: "",
  dados_sensiveis: false,
  compartilha_com_terceiros: false,
  prazo_retencao: "",
  tema_juridico: "",
};

const CAMPO =
  "w-full rounded border border-gray-700 bg-gray-900 px-3 py-2 text-sm";

async function enviar(caminho: string, corpo: object) {
  const resposta = await fetch(`${API}${caminho}`, {
    method: "POST",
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

export default function Conformidade() {
  const [empresas, setEmpresas] = useState<Empresa[]>([]);
  const [empresaId, setEmpresaId] = useState<number | null>(null);
  const [bases, setBases] = useState<BaseLegal[]>([]);
  const [temas, setTemas] = useState<string[]>([]);
  const [tratamentos, setTratamentos] = useState<Tratamento[]>([]);
  const [novaEmpresa, setNovaEmpresa] = useState({ nome: "", setor: "" });
  const [form, setForm] = useState(FORM_VAZIO);
  const [mensagem, setMensagem] = useState<string | null>(null);

  const carregarEmpresas = useCallback(async () => {
    const dados: Empresa[] = await fetch(`${API}/empresas`).then((r) => r.json());
    setEmpresas(dados);
    return dados;
  }, []);

  const carregarTratamentos = useCallback(async (id: number) => {
    const dados: Tratamento[] = await fetch(
      `${API}/empresas/${id}/tratamentos`,
    ).then((r) => r.json());
    setTratamentos(dados);
  }, []);

  useEffect(() => {
    carregarEmpresas()
      .then((dados) => {
        if (dados.length > 0) setEmpresaId(dados[0].id);
      })
      .catch(() =>
        setMensagem("Não consegui carregar as empresas. A API está ligada?"),
      );
    fetch(`${API}/bases-legais`)
      .then((r) => r.json())
      .then(setBases)
      .catch(() => setBases([]));
    fetch(`${API}/acordaos-por-tema`)
      .then((r) => r.json())
      .then((dados: Tema[]) =>
        setTemas(dados.map((d) => d.tema).filter((t) => t !== "Sem tema definido")),
      )
      .catch(() => setTemas([]));
  }, [carregarEmpresas]);

  useEffect(() => {
    if (empresaId !== null) {
      carregarTratamentos(empresaId).catch(() => setTratamentos([]));
    }
  }, [empresaId, carregarTratamentos]);

  async function criarEmpresa() {
    setMensagem(null);
    try {
      const criada: Empresa = await enviar("/empresas", {
        nome: novaEmpresa.nome,
        setor: novaEmpresa.setor || null,
      });
      await carregarEmpresas();
      setEmpresaId(criada.id);
      setNovaEmpresa({ nome: "", setor: "" });
    } catch (erro) {
      setMensagem((erro as Error).message);
    }
  }

  async function criarTratamento() {
    if (empresaId === null) return;
    setMensagem(null);
    try {
      await enviar(`/empresas/${empresaId}/tratamentos`, {
        nome: form.nome,
        finalidade: form.finalidade,
        base_legal_id: Number(form.base_legal_id),
        categorias_dados: form.categorias_dados || null,
        dados_sensiveis: form.dados_sensiveis,
        compartilha_com_terceiros: form.compartilha_com_terceiros,
        prazo_retencao: form.prazo_retencao || null,
        tema_juridico: form.tema_juridico || null,
      });
      setForm(FORM_VAZIO);
      await carregarTratamentos(empresaId);
    } catch (erro) {
      setMensagem((erro as Error).message);
    }
  }

  return (
    <main className="mx-auto max-w-4xl p-8">
      <a href="/" className="text-sm text-blue-400">
        ← Voltar ao observatório
      </a>
      <h1 className="mt-4 text-4xl font-bold tracking-tight">
        Conformidade <span className="text-blue-500">LGPD</span>
      </h1>
      <p className="mt-3 text-gray-400">
        Registre como uma empresa trata dados pessoais e veja um score de risco
        didático.
      </p>
      <p className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2 text-sm text-amber-400">
        Demonstração com dados fictícios. Não cadastre dados reais. O score é
        didático e não substitui avaliação jurídica.
      </p>

      {mensagem && <p className="mt-4 text-sm text-red-500">{mensagem}</p>}

      <section className="mt-8 rounded-xl border border-gray-800 bg-gray-900/40 p-6">
        <h2 className="border-l-4 border-blue-500 pl-3 text-xl font-semibold">
          Empresa
        </h2>
        <div className="mt-4 flex flex-wrap gap-3">
          <select
            className={`${CAMPO} max-w-xs`}
            value={empresaId ?? ""}
            onChange={(e) => setEmpresaId(Number(e.target.value))}
          >
            {empresas.length === 0 && <option value="">Nenhuma empresa</option>}
            {empresas.map((empresa) => (
              <option key={empresa.id} value={empresa.id}>
                {empresa.nome}
              </option>
            ))}
          </select>
        </div>
        <div className="mt-4 flex flex-wrap gap-3">
          <input
            className={`${CAMPO} max-w-xs`}
            placeholder="Nome da nova empresa"
            value={novaEmpresa.nome}
            onChange={(e) =>
              setNovaEmpresa({ ...novaEmpresa, nome: e.target.value })
            }
          />
          <input
            className={`${CAMPO} max-w-xs`}
            placeholder="Setor (opcional)"
            value={novaEmpresa.setor}
            onChange={(e) =>
              setNovaEmpresa({ ...novaEmpresa, setor: e.target.value })
            }
          />
          <button
            onClick={criarEmpresa}
            className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white"
          >
            Criar empresa
          </button>
        </div>
      </section>

      {empresaId !== null && (
        <section className="mt-8 rounded-xl border border-gray-800 bg-gray-900/40 p-6">
          <h2 className="border-l-4 border-blue-500 pl-3 text-xl font-semibold">
            Novo tratamento de dados
          </h2>
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <input
              className={CAMPO}
              placeholder="Nome (ex.: Cadastro de clientes)"
              value={form.nome}
              onChange={(e) => setForm({ ...form, nome: e.target.value })}
            />
            <select
              className={CAMPO}
              value={form.base_legal_id}
              onChange={(e) => setForm({ ...form, base_legal_id: e.target.value })}
            >
              <option value="">Base legal...</option>
              {bases.map((base) => (
                <option key={base.id} value={base.id}>
                  {base.nome}
                </option>
              ))}
            </select>
            <input
              className={`${CAMPO} md:col-span-2`}
              placeholder="Finalidade (para que os dados são usados)"
              value={form.finalidade}
              onChange={(e) => setForm({ ...form, finalidade: e.target.value })}
            />
            <input
              className={CAMPO}
              placeholder="Categorias de dados (ex.: nome, CPF)"
              value={form.categorias_dados}
              onChange={(e) =>
                setForm({ ...form, categorias_dados: e.target.value })
              }
            />
            <input
              className={CAMPO}
              placeholder="Prazo de retenção (ex.: 5 anos)"
              value={form.prazo_retencao}
              onChange={(e) =>
                setForm({ ...form, prazo_retencao: e.target.value })
              }
            />
            <select
              className={CAMPO}
              value={form.tema_juridico}
              onChange={(e) => setForm({ ...form, tema_juridico: e.target.value })}
            >
              <option value="">Tema jurídico (opcional)...</option>
              {temas.map((tema) => (
                <option key={tema} value={tema}>
                  {tema}
                </option>
              ))}
            </select>
            <div className="flex flex-col gap-2 text-sm">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.dados_sensiveis}
                  onChange={(e) =>
                    setForm({ ...form, dados_sensiveis: e.target.checked })
                  }
                />
                Trata dados sensíveis
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.compartilha_com_terceiros}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      compartilha_com_terceiros: e.target.checked,
                    })
                  }
                />
                Compartilha com terceiros
              </label>
            </div>
          </div>
          <button
            onClick={criarTratamento}
            className="mt-4 rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white"
          >
            Salvar tratamento
          </button>
        </section>
      )}

      {empresaId !== null && (
        <section className="mt-8 rounded-xl border border-gray-800 bg-gray-900/40 p-6">
          <h2 className="border-l-4 border-blue-500 pl-3 text-xl font-semibold">
            Tratamentos registrados
          </h2>
          {tratamentos.length === 0 && (
            <p className="mt-4 text-sm text-gray-500">
              Nenhum tratamento cadastrado para esta empresa.
            </p>
          )}
          <ul className="mt-4 space-y-4">
            {tratamentos.map((t) => (
              <li
                key={t.id}
                className="rounded border border-gray-800 p-4 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-medium">{t.nome}</p>
                  <span
                    className={`rounded-full border px-3 py-1 text-xs font-medium ${COR_RISCO[t.risco_nivel]}`}
                  >
                    risco {t.risco_nivel} · {t.risco_pontos} pts
                  </span>
                </div>
                <p className="mt-2 text-gray-400">{t.finalidade}</p>
                <p className="mt-2 text-xs text-gray-500">
                  Base legal: {t.base_legal}
                  {t.categorias_dados ? ` · Dados: ${t.categorias_dados}` : ""}
                  {t.prazo_retencao ? ` · Retenção: ${t.prazo_retencao}` : " · Sem prazo de retenção"}
                  {t.dados_sensiveis ? " · Dados sensíveis" : ""}
                  {t.compartilha_com_terceiros ? " · Compartilha com terceiros" : ""}
                  {t.tema_juridico ? ` · Tema: ${t.tema_juridico}` : ""}
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}
            {empresaId !== null && <Requisicoes empresaId={empresaId} />}
    </main>
  );
}