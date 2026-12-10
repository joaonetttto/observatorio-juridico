export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
const CHAVE = "observatorio_token";

export function lerToken(): string | null {
  return typeof window === "undefined"
    ? null
    : window.localStorage.getItem(CHAVE);
}

export function guardarToken(token: string) {
  window.localStorage.setItem(CHAVE, token);
}

export function sair() {
  window.localStorage.removeItem(CHAVE);
}

export class ErroApi extends Error {
  status: number;
  constructor(status: number, mensagem: string) {
    super(mensagem);
    this.status = status;
  }
}

export function textoDoErro(erro: unknown): string {
  if (erro instanceof ErroApi) {
    if (erro.status === 403) {
      return "Esta ação está desativada neste ambiente (versão de demonstração).";
    }
    if (erro.status === 401) {
      return erro.message || "Sua sessão expirou. Entre de novo.";
    }
    if (erro.message) return erro.message;
  }
  return "Não foi possível concluir. Confira os campos e tente de novo.";
}

type Opcoes = { metodo?: string; corpo?: object };

export async function chamar<T = unknown>(
  caminho: string,
  opcoes: Opcoes = {},
): Promise<T> {
  const token = lerToken();
  const resposta = await fetch(`${API}${caminho}`, {
    method: opcoes.metodo ?? "GET",
    headers: {
      ...(opcoes.corpo ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: opcoes.corpo ? JSON.stringify(opcoes.corpo) : undefined,
  });
  if (!resposta.ok) {
    let detalhe = "";
    try {
      const dados = await resposta.json();
      detalhe = typeof dados.detail === "string" ? dados.detail : "";
    } catch {
      detalhe = "";
    }
    throw new ErroApi(resposta.status, detalhe);
  }
  return resposta.json() as Promise<T>;
}