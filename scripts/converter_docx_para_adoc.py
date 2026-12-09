# -*- coding: utf-8 -*-
"""
Conversor automatizado de arquivos Word (.docx) preenchidos segundo o
'Modelo do texto.docx' na pasta 'Textos - áreas/' para os arquivos AsciiDoc (.adoc)
correspondentes em 'capitulos/<SUBSECRETARIA>/'.

Uso:
    python scripts/converter_docx_para_adoc.py
    python scripts/converter_docx_para_adoc.py --arquivo "Textos - áreas/SUBADES - GSUAS.docx"
"""

import argparse
import os
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Tuple

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

# Mapeamento de palavras-chave / siglas do nome do arquivo ou da tabela para o destino .adoc
# ATENÇÃO: subdivisões específicas (ex.: PARCERIAS, VIGILANCIA) devem vir ANTES dos setores principais.
MAPA_UNIDADES: List[Tuple[List[str], str, str]] = [
    # GS (Gabinete da Secretária)
    (["UGI", "GESTAO DA INTEGRIDADE", "GESTÃO DA INTEGRIDADE"], "GS", "GS-UGI.adoc"),
    (["OTJUR", "ORIENTACAO TECNICO-JURIDICA", "ORIENTAÇÃO TÉCNICO-JURÍDICA", "ORIENTACAO TECNICO JURIDICA", "ORIENTAÇÃO TÉCNICO JURÍDICA"], "GS", "GS-OTJUR.adoc"),
    # SUBAAD
    (["GGCONV", "CONVENIO", "CONVÊNIO"], "SUBAAD", "SUBAAD-GGCONV.adoc"),
    (["GADM", "SUBAAD - GA", "GERENCIA ADMINISTRATIVA", "GERÊNCIA ADMINISTRATIVA"], "SUBAAD", "SUBAAD-GADM.adoc"),
    (["GRH", "RECURSOS HUMANOS"], "SUBAAD", "SUBAAD-GRH.adoc"),
    (["GPO", "PLANEJAMENTO E ORCAMENTO", "PLANEJAMENTO E ORÇAMENTO"], "SUBAAD", "SUBAAD-GPO.adoc"),
    (["GFS", "FINANCAS", "FINANÇAS"], "SUBAAD", "SUBAAD-GFS.adoc"),
    (["ENGENHARIA"], "SUBAAD", "SUBAAD-ENGENHARIA.adoc"),
    # SUBAPI
    (["SUBAPI - GABINETE", "SUBAPI-GABINETE", "GABINETE SUBAPI"], "SUBAPI", "SUBAPI-GABINETE.adoc"),
    (["GAPSI", "PROJETOS SOCIAIS INTERSETORIAIS"], "SUBAPI", "SUBAPI-GAPSI.adoc"),
    (["GCAM", "CAPACITACAO", "CAPACITAÇÃO", "PRIMEIRA INFANCIA", "PRIMEIRA INFÂNCIA"], "SUBAPI", "SUBAPI-GCAM.adoc"),
    # SUBADES (subdivisões antes dos setores principais)
    (["SUBADES - GABINETE - PARCERIAS", "SUBADES-GABINETE-PARCERIAS", "SUBADES/PARCERIAS", "SUBADES/PACERIAS"], "SUBADES", "SUBADES-GABINETE-PARCERIAS.adoc"),
    (["SUBADES - GABINETE", "SUBADES-GABINETE", "GABINETE SUBADES"], "SUBADES", "SUBADES-GABINETE.adoc"),
    (["GPSB", "PROTECAO SOCIAL BASICA", "PROTEÇÃO SOCIAL BÁSICA"], "SUBADES", "SUBADES-GPSB.adoc"),
    (["GPSE", "PROTECAO SOCIAL ESPECIAL", "PROTEÇÃO SOCIAL ESPECIAL"], "SUBADES", "SUBADES-GPSE.adoc"),
    (["GBTR", "BENEFICIOS", "BENEFÍCIOS", "TRANSFERENCIA DE RENDA", "TRANSFERÊNCIA DE RENDA"], "SUBADES", "SUBADES-GBTR.adoc"),
    (["VIGILANCIA", "VIGILÂNCIA"], "SUBADES", "SUBADES-GSUAS-VIGILANCIA.adoc"),
    (["GSUAS", "SISTEMA UNICO", "SISTEMA ÚNICO"], "SUBADES", "SUBADES-GSUAS.adoc"),
    (["GSAN", "SEGURANCA ALIMENTAR", "SEGURANÇA ALIMENTAR"], "SUBADES", "SUBADES-GSAN.adoc"),
    # SUBTRAB
    (["SUBTRAB - GABINETE", "SUBTRAB-GABINETE", "GABINETE SUBTRAB"], "SUBTRAB", "SUBTRAB-GABINETE.adoc"),
    (["GEQP", "EMPREGO E QUALIFICACAO", "EMPREGO E QUALIFICAÇÃO"], "SUBTRAB", "SUBTRAB-GEQP.adoc"),
    (["NCA", "AGENCIAS DO TRABALHADOR", "AGÊNCIAS DO TRABALHADOR"], "SUBTRAB", "SUBTRAB-NCA.adoc"),
    # SUBGEP
    (["NAGI", "SUBGEP", "AVALIACAO E GESTAO", "AVALIAÇÃO E GESTÃO"], "SUBGEP", "SUBGEP-NAGI.adoc"),
]

FRASES_IGNORAR = (
    "Modelo de preenchimento: Relatório de Gestão SETADES",
    "Instruções de uso:",
    "Copie este arquivo para a pasta Textos - áreas",
    "Preencha uma ficha da Parte 1 para cada ação",
    "Para consultar prazos e diretrizes gerais",
    "Identificação da unidade",
    "(Digite o título oficial da iniciativa.",
    "Orientações: Explique o que é a iniciativa",
    "Orientações: Destaque os resultados alcançados",
    "Orientações: Aponte as principais dificuldades",
)


def limpar_prefixo_resposta(texto: str) -> str:
    texto = texto.strip()
    texto = re.sub(r"^Resposta\s*:\s*", "", texto, flags=re.IGNORECASE)
    if texto in ("(Escreva o texto aqui)", ""):
        return ""
    return texto


def extrair_elementos_docx(caminho_docx: str) -> Tuple[List[List[List[str]]], List[str]]:
    """Retorna (lista_de_tabelas, lista_de_paragrafos) do arquivo .docx."""
    with zipfile.ZipFile(caminho_docx) as z:
        xml_content = z.read("word/document.xml")
    tree = ET.fromstring(xml_content)

    tabelas: List[List[List[str]]] = []
    paragrafos: List[str] = []

    body = tree.find("w:body", NS)
    if body is None:
        return tabelas, paragrafos

    for elem in body:
        tag = elem.tag.split("}")[-1]
        if tag == "p":
            textos = [t.text for t in elem.findall(".//w:t", NS) if t.text]
            linha = "".join(textos).strip()
            if linha:
                paragrafos.append(linha)
        elif tag == "tbl":
            linhas_tbl: List[List[str]] = []
            for row in elem.findall(".//w:tr", NS):
                celulas: List[str] = []
                for cell in row.findall(".//w:tc", NS):
                    ctext = "".join(t.text for t in cell.findall(".//w:t", NS) if t.text)
                    celulas.append(ctext.strip())
                if any(celulas):
                    linhas_tbl.append(celulas)
            if linhas_tbl:
                tabelas.append(linhas_tbl)

    return tabelas, paragrafos


def parse_docx_modelo(caminho_docx: str) -> Dict:
    """Extrai os metadados da unidade e a lista de ações relatadas de um .docx."""
    tabelas, paragrafos = extrair_elementos_docx(caminho_docx)

    identificacao = {
        "Subsecretaria": "",
        "Vinculação": "",
        "Gerência ou setor": "",
        "Responsável": "",
        "Contato": "",
    }

    if tabelas:
        for linha in tabelas[0]:
            if len(linha) >= 2:
                chave, valor = linha[0].strip(), linha[1].strip()
                for k in identificacao:
                    if chave.lower().startswith(k.lower()[:10]):
                        identificacao[k] = valor

    acoes: List[Dict[str, object]] = []
    acao_atual: Optional[Dict[str, object]] = None
    secao_atual: Optional[str] = None
    aguardando_titulo = False

    re_desc = re.compile(
        r"^(?:1\s*[\.\-\)]\s*)?descri[çc][ãa]o(?:\s+resumida)?\s*:?\s*$",
        flags=re.IGNORECASE,
    )
    re_entr = re.compile(
        r"^(?:2\s*[\.\-\)]\s*)?entregas(?:\s+(?:realizadas(?:\s+no\s+mandato)?|e\s+desenvolvimento(?:\s+no\s+per[íi]odo)?)(?:\s*\([^)]*\))?)?\s*:?\s*$",
        flags=re.IGNORECASE,
    )
    re_desa = re.compile(
        r"^(?:3\s*[\.\-\)]\s*)?desafios(?:\s+para\s+a\s+continuidade(?:\s+da\s+a[çc][ãa]o)?)?\s*:?\s*$",
        flags=re.IGNORECASE,
    )
    re_parte1 = re.compile(r"^Parte\s+1\s*:", flags=re.IGNORECASE)
    re_parte2 = re.compile(r"^Parte\s+2\s*:", flags=re.IGNORECASE)

    paragrafos_filtrados = [
        p
        for p in paragrafos
        if not any(p.startswith(frase) for frase in FRASES_IGNORAR)
        and p.lower() != "nome da ação, projeto ou processo"
    ]

    for idx, p in enumerate(paragrafos_filtrados):
        if re_parte1.match(p):
            if acao_atual and acao_atual.get("titulo"):
                acoes.append(acao_atual)
            acao_atual = {
                "titulo": "",
                "descricao": [],
                "entregas": [],
                "desafios": [],
            }
            secao_atual = None
            aguardando_titulo = True
            continue

        if re_parte2.match(p):
            # Caso o documento tenha Parte 2 (Compêndio de atos), encerra a leitura da Parte 1
            break

        if re_desc.match(p):
            secao_atual = "descricao"
            aguardando_titulo = False
            continue

        if re_entr.match(p):
            secao_atual = "entregas"
            aguardando_titulo = False
            continue

        if re_desa.match(p):
            secao_atual = "desafios"
            aguardando_titulo = False
            continue

        # Detecta formato revisado (sem cabeçalho "Parte 1:"): título seguido diretamente por "1. Descrição..."
        proximo = paragrafos_filtrados[idx + 1] if idx + 1 < len(paragrafos_filtrados) else ""
        if proximo and re_desc.match(proximo):
            if acao_atual and acao_atual.get("titulo"):
                acoes.append(acao_atual)
            acao_atual = {
                "titulo": p,
                "descricao": [],
                "entregas": [],
                "desafios": [],
            }
            secao_atual = None
            aguardando_titulo = False
            continue

        if aguardando_titulo and acao_atual is not None:
            acao_atual["titulo"] = p
            aguardando_titulo = False
            continue

        if acao_atual is not None and secao_atual in ("descricao", "entregas", "desafios"):
            limpo = limpar_prefixo_resposta(p)
            if limpo:
                acao_atual[secao_atual].append(limpo)

    if acao_atual and acao_atual.get("titulo"):
        acoes.append(acao_atual)

    return {
        "identificacao": identificacao,
        "acoes": acoes,
    }


def identificar_destino(nome_arquivo: str, identificacao: Dict[str, str]) -> Optional[Tuple[str, str]]:
    texto_busca = " ".join(
        [
            nome_arquivo.upper(),
            identificacao.get("Subsecretaria", "").upper(),
            identificacao.get("Vinculação", "").upper(),
            identificacao.get("Gerência ou setor", "").upper(),
        ]
    )
    for chaves, sub, arq in MAPA_UNIDADES:
        for ch in chaves:
            if ch.upper() in texto_busca:
                return sub, arq
    return None


def gerar_adoc_unidade(dados: Dict, nome_padrao_unidade: str, sub_destino: str = "") -> str:
    ident = dados["identificacao"]
    titulo_unidade = ident.get("Gerência ou setor") or nome_padrao_unidade
    responsavel = ident.get("Responsável") or "_Não informado_"
    contato = ident.get("Contato") or "_Não informado_"

    if sub_destino == "GS":
        rotulo_vinculo = "Vinculação"
        valor_vinculo = (
            ident.get("Vinculação")
            or ident.get("Subsecretaria")
            or "GS - Gabinete da Secretária"
        )
    else:
        rotulo_vinculo = "Subsecretaria"
        valor_vinculo = ident.get("Subsecretaria") or ident.get("Vinculação") or "_Não informada_"

    linhas = [
        f"= {titulo_unidade}",
        "",
        ".Identificação da Unidade",
        '[cols="1,3", options="header"]',
        "|===",
        "| Campo | Preenchimento",
        f"| *{rotulo_vinculo}* | {valor_vinculo}",
        f"| *Gerência ou setor* | {titulo_unidade}",
        f"| *Responsável* | {responsavel}",
        f"| *Contato* | {contato}",
        "|===",
        "",
        "'''",
        "",
    ]

    for acao in dados["acoes"]:
        titulo_acao = acao["titulo"]
        desc = "\n\n".join(acao["descricao"]) or "_Texto pendente de envio pela área técnica._"
        entr = "\n\n".join(acao["entregas"]) or "_Texto pendente de envio pela área técnica._"
        desa = "\n\n".join(acao["desafios"]) or "_Texto pendente de envio pela área técnica._"

        linhas.extend(
            [
                f"== {titulo_acao}",
                "",
                "=== 1. Descrição",
                "// Orientações: Explique o que é a iniciativa, quem ela atende (público externo, como famílias e municípios, ou áreas internas da administração) e com qual frequência acontece (contínua, anual, por edital, etc.).",
                desc,
                "",
                "=== 2. Entregas realizadas no mandato (2023 a 2026)",
                "// Orientações: Destaque os resultados alcançados, metas cumpridas, volume de atendimentos ou benefícios, municípios contemplados e recursos executados entre 2023 e 2026.",
                entr,
                "",
                "=== 3. Desafios para a continuidade da ação",
                "// Orientações: Aponte as principais dificuldades orçamentárias, operacionais, de pessoal ou de tecnologia que os próximos gestores precisarão enfrentar para manter ou aprimorar a ação.",
                desa,
                "",
                "<<<",
                "",
            ]
        )

    return "\n".join(linhas)


def processar_pasta(
    base_dir: str,
    arquivo_especifico: Optional[str] = None,
    sobrescrever: bool = False,
) -> int:
    pasta_entrada = os.path.join(base_dir, "Textos - áreas")
    if arquivo_especifico:
        arquivos = [arquivo_especifico]
    else:
        if not os.path.isdir(pasta_entrada):
            print(f"Pasta '{pasta_entrada}' não encontrada.")
            return 0
        arquivos = [
            os.path.join(pasta_entrada, f)
            for f in sorted(os.listdir(pasta_entrada))
            if f.lower().endswith(".docx") and not f.startswith("~$")
        ]

    if not arquivos:
        print("Nenhum arquivo .docx encontrado em 'Textos - áreas/' para conversão.")
        return 0

    convertidos = 0
    for caminho in arquivos:
        nome_arq = os.path.basename(caminho)
        dados = parse_docx_modelo(caminho)
        destino = identificar_destino(nome_arq, dados["identificacao"])

        if destino:
            sub, arq_adoc = destino
            caminho_saida = os.path.join(base_dir, "capitulos", sub, arq_adoc)
        else:
            slug = re.sub(r"[^A-Za-z0-9_-]+", "-", os.path.splitext(nome_arq)[0]).strip("-")
            os.makedirs(os.path.join(base_dir, "capitulos", "EXTRAS"), exist_ok=True)
            caminho_saida = os.path.join(base_dir, "capitulos", "EXTRAS", f"{slug}.adoc")

        if not dados["acoes"]:
            print(f"[AVISO] '{nome_arq}' não possui fichas preenchidas na Parte 1; nenhuma alteração feita.")
            continue

        ja_existe = os.path.exists(caminho_saida)
        if ja_existe and not sobrescrever:
            print(
                f"[PULADO] '{nome_arq}' -> '{caminho_saida}' já existe "
                "(mantido sem alterações; use --sobrescrever para substituir)."
            )
            continue

        os.makedirs(os.path.dirname(caminho_saida), exist_ok=True)
        sub_dest = destino[0] if destino else ""
        conteudo_adoc = gerar_adoc_unidade(dados, os.path.splitext(nome_arq)[0], sub_destino=sub_dest)
        with open(caminho_saida, "w", encoding="utf-8") as f:
            f.write(conteudo_adoc)
        convertidos += 1
        acao_log = "SOBRESCRITO" if ja_existe else "CRIADO"
        print(f"[{acao_log}] '{nome_arq}' ({len(dados['acoes'])} ações) -> '{caminho_saida}'")

    return convertidos


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Converte arquivos .docx das áreas para .adoc")
    parser.add_argument("--arquivo", help="Caminho para um arquivo .docx específico", default=None)
    parser.add_argument(
        "--sobrescrever",
        action="store_true",
        help="Sobrescreve o arquivo .adoc de destino caso ele já exista",
    )
    args = parser.parse_args()

    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    processar_pasta(raiz, args.arquivo, sobrescrever=args.sobrescrever)
