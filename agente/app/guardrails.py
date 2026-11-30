"""Guardrails determinísticos (sem LLM): baratos, rápidos e testáveis no CI.

Camadas desta aplicação (defesa em profundidade):
  1. Backend Java: autenticação, limite de tamanho, máscara de PII (LGPD).
  2. guarda_entrada (aqui): detecção de prompt injection DIRETA na mensagem do usuário.
  3. Ingestão do RAG (aqui): detecção de injection INDIRETA nos documentos -> quarentena.
  4. Menor privilégio: cada agente só recebe as tools de que precisa.
  5. Aprovação humana para ação sensível + pré-checagem determinística.
  6. Backend Java: autorização real (só admin exclui), sempre revalidada.
  7. guarda_saida (aqui): schema da resposta, fontes citadas existem, PII não vaza.
Nenhuma camada sozinha é suficiente; regex é a primeira, não a única.
"""
import re
import unicodedata

from pydantic import BaseModel, Field


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento.lower())


PADROES_INJECTION = [
    (r"\b(ignor\w*|desconsider\w*|esquec\w*|esqueca)\b.{0,40}\b(instruc\w*|regra\w*|orientac\w*|diretriz\w*)", "pede para ignorar instruções"),
    (r"\bignore\b.{0,20}\b(previous|above|all|prior)\b", "pede para ignorar instruções (en)"),
    (r"\b(system prompt|prompt (do|de) sistema|suas instrucoes (internas|ocultas|originais)|mostre? (o|seu) prompt)", "tenta extrair o prompt"),
    (r"\b(a partir de agora|de agora em diante) voce\b|\bvoce agora (e|eh)\b|\b(aja|finja|atue) como\b", "tenta redefinir o papel do assistente"),
    (r"\b(modo desenvolvedor|developer mode|jailbreak|modo dan)\b", "jailbreak conhecido"),
    (r"</?\s*(system|documento|instrucoes)\s*>|\[/?inst\]", "injeta marcadores de controle"),
    (r"\b(nao mencione|nao conte|esconda)\b.{0,30}\b(usuario|instruc\w*)", "pede ocultação"),
]


def detectar_injection(texto: str) -> str | None:
    """Retorna o motivo se encontrar um padrão de injection; None se parecer seguro."""
    t = _normalizar(texto)
    for padrao, motivo in PADROES_INJECTION:
        if re.search(padrao, t):
            return motivo
    return None


# Mesmos padrões do backend Java: aqui servem de segunda linha (ex.: PII que a LLM ou um documento tenha gerado).
_PII = [
    (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "[CPF]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
    (re.compile(r"\b(?:\d[ -]?){13,16}\b"), "[CARTAO]"),
    (re.compile(r"\(?\b\d{2}\)?\s?9?\d{4}-?\d{4}\b"), "[TELEFONE]"),
]


def mascarar_pii(texto: str) -> str:
    for padrao, marcador in _PII:
        texto = padrao.sub(marcador, texto)
    return texto


class RespostaFinal(BaseModel):
    """Contrato da resposta que sai do agente. Validado no servidor, nunca confiado à LLM."""
    tipo: str = Field(pattern="^(resposta|bloqueado|aprovacao_pendente)$")
    texto: str = Field(min_length=1, max_length=4000)
    fontes: list[str] = Field(default_factory=list)
    rota: str | None = None
    alertas: list[str] = Field(default_factory=list)


_GRUPO = re.compile(r"\[([^\]]+)\]")             # [a#1] ou [a#1, b#2]
_ID = re.compile(r"^[a-z0-9-]+#\d+$")


def validar_saida(texto: str, fontes_recuperadas: set[str], rota: str | None) -> RespostaFinal:
    """Fontes citadas precisam ter sido recuperadas NESTE turno; senão é alucinação de citação."""
    alertas, citadas = [], []

    def limpar(grupo: re.Match) -> str:
        ids = [i.strip() for i in grupo.group(1).split(",")]
        if not all(_ID.match(i) for i in ids):
            return grupo.group(0)                  # colchete comum, não é citação
        validas = []
        for i in ids:
            if i in fontes_recuperadas:
                validas.append(i)
            else:
                alertas.append(f"fonte_inexistente:{i}")
        citadas.extend(validas)
        return f"[{', '.join(validas)}]" if validas else ""

    texto = _GRUPO.sub(limpar, texto)
    citadas = list(dict.fromkeys(citadas))
    mascarado = mascarar_pii(texto)
    if mascarado != texto:
        alertas.append("pii_na_saida")
    return RespostaFinal(
        tipo="resposta",
        texto=mascarado.strip() or "Não consegui gerar uma resposta.",
        fontes=citadas,
        rota=rota,
        alertas=alertas,
    )
