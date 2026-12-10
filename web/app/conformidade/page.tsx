"use client";

import { useCallback, useEffect, useState } from "react";
import { chamar, ErroApi, lerToken, sair, textoDoErro } from "../auth";
import Requisicoes from "./Requisicoes";

type Eu = { email: string; empresa_id: number; empresa_nome: string };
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
const CARTAO = "mt-8 rounded-xl border border-gray-800 bg-gray-900/40 p-6";
const TITULO = "border-l-4 border-blue-500 pl-3 text-xl font-semibold";

export default function Conformidade() {
  const [eu, setEu] = useState<Eu | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [bases, setBases] = useState<BaseLegal[]>([]);
  const [temas, setTemas] = useState<string[]>([]);
  const [tratamentos, setTratamentos] = useState<Tratamento[]>([]);
  const [form, setForm] = useState(FORM_VAZIO);
  const [mensagem, setMensagem] = useState<string | null>(null);

  const carregarTratamentos = useCallback(async (empresaId: number) => {
    setTratamentos(
      await chamar<Tratamento[]>(`/empresas/${empresaId}/tratamentos`),
    );
  }, []);

  useEffect(() => {
    Promise.resolve(lerToken())
      .then((token) => (token ? chamar<Eu>("/eu") : null))
      .then(setEu)
      .catch((erro) => {
        if (erro instanceof ErroApi && erro.status === 401) {
          sair();
        } else {
          setMensagem("Não consegui falar com a API. Ela está ligada?");
        }
      })
      .finally(() => setCarregando(false));
  }, []);

  useEffect(() => {
    if (!eu) return;
    chamar<BaseLegal[]>("/bases-legais")
      .then(setBases)
      .catch(() => setBases([]));
    chamar<Tema[]>("/acordaos-por-tema")
      .then((dados) =>
        setTemas(
          dados.map((d) => d.tema).filter((t) => t !== "Sem tema definido"),
        ),
      )
      .catch(() => setTemas([]));
    carregarTratamentos(eu.empresa_id).catch(() => setTratamentos([]));
  }, [eu, carregarTratamentos]);

  async function criarTratamento() {
    if (!eu) return;
    setMensagem(null);
    try {
      await chamar(`/empresas/${eu.empresa_id}/tratamentos`, {
        metodo: "POST",
        corpo: {
          nome: form.nome,
          finalidade: form.finalidade,
          base_legal_id: Number(form.base_legal_id),
          categorias_dados: form.categorias_dados || null,
          dados_sensiveis: form.dados_sensiveis,
          compartilha_com_terceiros: form.compartilha_com_terceiros,
          prazo_retencao: form.prazo_retencao || null,
          tema_juridico: form.tema_juridico || null,
        },
      });
      setForm(FORM_VAZIO);
      await carregarTratamentos(eu.empresa_id);
    } catch (erro) {
      setMensagem(textoDoErro(erro));
    }
  }

  function aoSair() {
    sair();
    setEu(null);
    setTratamentos([]);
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

      {!carregando && !eu && (
        <section className={CARTAO}>
          <h2 className={TITULO}>Entre para continuar</h2>
          <p className="mt-2 text-sm text-gray-400">
            Entre com a sua conta para ver e registrar os dados da sua empresa.
            Há uma conta de demonstração na tela de login.
          </p>
          <div className="mt-4 flex gap-3">
            <a
              href="/entrar"
              className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white"
            >
              Entrar
            </a>
            <a
              href="/cadastro"
              className="rounded border border-gray-700 px-4 py-2 text-sm"
            >
              Criar conta
            </a>
          </div>
        </section>
      )}

      {eu && (
        <>
          <section
            className={`${CARTAO} flex flex-wrap items-center justify-between gap-3`}
          >
            <div>
              <p className="text-lg font-semibold">{eu.empresa_nome}</p>
              <p className="text-sm text-gray-500">{eu.email}</p>
            </div>
            <button
              onClick={aoSair}
              className="rounded border border-gray-700 px-4 py-2 text-sm"
            >
              Sair
            </button>
          </section>

          <section className={CARTAO}>
            <h2 className={TITULO}>Novo tratamento de dados</h2>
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
                onChange={(e) =>
                  setForm({ ...form, base_legal_id: e.target.value })
                }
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
                onChange={(e) =>
                  setForm({ ...form, finalidade: e.target.value })
                }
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
                onChange={(e) =>
                  setForm({ ...form, tema_juridico: e.target.value })
                }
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

          <section className={CARTAO}>
            <h2 className={TITULO}>Tratamentos registrados</h2>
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
                    {t.prazo_retencao
                      ? ` · Retenção: ${t.prazo_retencao}`
                      : " · Sem prazo de retenção"}
                    {t.dados_sensiveis ? " · Dados sensíveis" : ""}
                    {t.compartilha_com_terceiros
                      ? " · Compartilha com terceiros"
                      : ""}
                    {t.tema_juridico ? ` · Tema: ${t.tema_juridico}` : ""}
                  </p>
                </li>
              ))}
            </ul>
          </section>

          <Requisicoes empresaId={eu.empresa_id} />
        </>
      )}
    </main>
  );
}