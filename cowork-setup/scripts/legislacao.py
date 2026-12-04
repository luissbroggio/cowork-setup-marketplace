#!/usr/bin/env python3
"""Legislação sob demanda: consulta a base embarcada no plugin (vendor/legislacao/ — Constituição, códigos e as leis federais mais usadas
na advocacia, mais a Lei 10.705/2000-SP; texto compilado, retrato datado) SEM copiar nada para a bancada do advogado.
A bancada guarda só knowledge/legislacao/README.md (como consultar). Lê direto de <plugin>/vendor/legislacao/ (caminho resolvido a partir
deste arquivo — nunca caminho absoluto gravado). É texto de referência (`citavel: false` no cabeçalho de cada norma):
**conferir o artigo no Planalto (link `fonte` de cada resultado) antes de citar** — o retrato tem data e a lei muda.
Uso:
  python3 legislacao.py buscar <termos…> [--area civel] [--norma cdc] [--n 10] [--json]
                     todos os termos precisam aparecer no artigo (sem acento, sem maiúscula); termo "entre aspas" = expressão exata;
                     resultado por ARTIGO: norma, artigo, linha inicial e final no arquivo
  python3 legislacao.py artigo <norma> <número> [--json]   o artigo inteiro (parágrafos, incisos, alíneas) até o próximo artigo
                     <norma>: apelido (cc · cpc · cdc · clt · cf …), sigla ou nome ("CLT", "Código Civil", "ADCT") ou o número, com ou
                     sem ponto ("10.406" = "10406" = "Lei 10.406/2002" · "LC 123" · "DL 5.452"). <número>: "5" · "5º" · "art. 5º" ·
                     "artigo 5" · "1.052" · "5-A" · "5º-A".
                     Número que se repete no arquivo (CLT: o decreto-lei que aprova tem arts. 1º e 2º antes da Consolidação; CF: o ADCT
                     recomeça do 1º) → devolve TODAS as ocorrências, com o contexto de cada uma, e avisa: quem escolhe é você.
  python3 legislacao.py normas [--area trabalhista] [--json]   as normas embarcadas (apelido, norma, artigos, quando foi conferida)
  python3 legislacao.py status [--json] [--raiz X]             retrato (data), contagens e o estado do README na bancada
  python3 legislacao.py readme [--raiz X]                      grava knowledge/legislacao/README.md na bancada se faltar, ou troca o texto
                     de fábrica da versão anterior; README que o advogado editou NÃO é tocado (knowledge/ é dele)
  python3 legislacao.py embarcar [--fonte <pasta>]             MANUTENÇÃO DO PLUGIN (não é para a bancada): refaz vendor/legislacao/ a
                     partir de knowledge/legislacao/ do repositório de desenvolvimento; fora dele, recusa e não faz nada
Exit: 0 ok · 1 uso · 2 recusa/erro (base ausente, norma fora da base, referência ambígua) · 3 artigo não encontrado."""
from __future__ import annotations
import argparse, bisect, hashlib, json, re, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cwos import *

VENDOR_LEG = Path(__file__).resolve().parent.parent / "vendor" / "legislacao"   # resolvido em runtime: nunca caminho absoluto no arquivo
BANCADA_REL = "knowledge/legislacao"
AVISO = "Retrato datado, texto de referência (não citável direto): confira o artigo na fonte oficial (link acima) antes de citar."
README_FABRICA_ANTIGO = ("9f747d7ae7cb90598f9b6e44dfb673c3",)   # md5 do README que as versões 1.1.0–1.1.11 gravavam (só esse texto é trocado)
TIPOS = {"lei": "Lei", "lcp": "Lei Complementar", "del": "Decreto-Lei", "dec": "Decreto", "mpv": "Medida Provisória", "cf": "Constituição"}
ADCT = "disposicoes constitucionais transitorias"

# Como o advogado chama cada norma: apelido da base → (siglas, em MAIÚSCULAS; nomes por extenso). Só vale o que estiver na base embarcada.
NOMES = {
    "cf": (("CF", "CRFB"), ("Constituição Federal", "Constituição da República", "Carta Magna")),
    "cc": (("CC",), ("Código Civil",)),
    "cpc": (("CPC", "NCPC"), ("Código de Processo Civil",)),
    "cdc": (("CDC",), ("Código de Defesa do Consumidor", "Código do Consumidor")),
    "clt": (("CLT",), ("Consolidação das Leis do Trabalho",)),
    "ctn": (("CTN",), ("Código Tributário Nacional",)),
    "codigo-penal": (("CP",), ("Código Penal",)),
    "cpp": (("CPP",), ("Código de Processo Penal",)),
    "eca": (("ECA",), ("Estatuto da Criança e do Adolescente",)),
    "lgpd": (("LGPD",), ("Lei Geral de Proteção de Dados Pessoais", "Lei Geral de Proteção de Dados")),
    "lindb": (("LINDB",), ("Lei de Introdução às Normas do Direito Brasileiro",)),
    "eoab": (("EOAB", "EAOAB"), ("Estatuto da Advocacia", "Estatuto da OAB")),
    "sa": (("LSA",), ("Lei das Sociedades por Ações", "Lei das Sociedades Anônimas", "Lei das S.A.", "Lei das S/A")),
    "propriedade-industrial": (("LPI",), ("Lei de Propriedade Industrial", "Lei da Propriedade Industrial")),
    "execucao-fiscal": (("LEF",), ("Lei de Execução Fiscal", "Lei de Execuções Fiscais")),
    "marco-civil": (("MCI",), ("Marco Civil da Internet",)),
    "locacao": ((), ("Lei do Inquilinato", "Lei de Locações", "Lei de Locação")),
    "franquia": ((), ("Lei de Franquia Empresarial", "Lei de Franquias", "Lei de Franquia")),
    "arbitragem": ((), ("Lei de Arbitragem",)),
    "mediacao": ((), ("Lei de Mediação",)),
    "juizados": (("LJE",), ("Lei dos Juizados Especiais",)),
    "mandado-seguranca": (("LMS",), ("Lei do Mandado de Segurança",)),
    "recuperacao-falencia": (("LREF", "LRE"), ("Lei de Recuperação Judicial e Falências", "Lei de Recuperação e Falências", "Lei de Recuperação de Empresas", "Lei de Falências")),
    "registros-publicos": (("LRP",), ("Lei de Registros Públicos",)),
    "liberdade-economica": ((), ("Lei da Liberdade Econômica", "Lei de Liberdade Econômica")),
    "icms-kandir": ((), ("Lei Kandir",)),
    "direitos-autorais": (("LDA",), ("Lei de Direitos Autorais", "Lei dos Direitos Autorais")),
    "software": ((), ("Lei do Software", "Lei de Software")),
    "anticorrupcao": ((), ("Lei Anticorrupção",)),
    "planos-saude": ((), ("Lei dos Planos de Saúde",)),
    "migracao": ((), ("Lei de Migração",)),
    "acao-civil-publica": (("LACP",), ("Lei da Ação Civil Pública",)),
    "alimentos": ((), ("Lei de Alimentos",)),
    "alienacao-parental": ((), ("Lei da Alienação Parental", "Lei de Alienação Parental")),
    "bem-de-familia": ((), ("Lei do Bem de Família",)),
    "fgts": ((), ("Lei do FGTS",)),
}
NOMES_ADCT = (("ADCT",), ("Ato das Disposições Constitucionais Transitórias",))   # = cf, só as ocorrências do ADCT

def erro(msg: str, code: int = 2):
    print(msg); sys.exit(code)

# ---------- catálogo (vendor/legislacao/catalogo.json, gravado pelo `embarcar`) ----------
_CAT = None
def catalogo_leg() -> dict:
    global _CAT
    if _CAT is None:
        _CAT = ler_json(VENDOR_LEG / "catalogo.json", None)
        if not _CAT or not _CAT.get("normas"):
            erro(f"base de legislação ausente no plugin ({rel(PLUGIN, VENDOR_LEG)}/catalogo.json) — reinstale ou atualize o plugin", 2)
    return _CAT

def normas_emb() -> list:
    return catalogo_leg()["normas"]

def por_apelido(apelido: str):
    return next((n for n in normas_emb() if n["apelido"] == apelido), None)

def so_digitos(s: str) -> str:
    return re.sub(r"[.\s]", "", s or "")

def ano_confere(n: dict, ano: str) -> bool:
    """'90' ou '1990' contra o ano da norma. Sem ano citado, confere."""
    if not ano: return True
    a = str(n.get("ano") or "")
    return a == ano if len(ano) == 4 else a[-2:] == ano

def nome_curto(n: dict) -> str:
    return f"{n['apelido']} ({n['titulo']})"

RE_REF_NUM = re.compile(r"^(?:(lei complementar|lcp|lc|decreto[- ]lei|dec\.?-lei|del|dl|decreto|dec|medida provisoria|mpv|mp|lei)\s*)?(?:n\s*[o.]+\s*)?"
                        r"(\d[\d.]*?(?:-\d+)?)\s*(?:(?:/|,?\s*de\s+)\s*(\d{4}|\d{2}))?$")
TIPO_DE = {"lei complementar": "lcp", "lcp": "lcp", "lc": "lcp", "decreto-lei": "del", "decreto lei": "del", "dec-lei": "del", "dec.-lei": "del", "del": "del", "dl": "del",
           "decreto": "dec", "dec": "dec", "medida provisoria": "mpv", "mpv": "mpv", "mp": "mpv", "lei": "lei"}

def por_numero(tipo: str, numero: str, ano: str = "") -> tuple:
    """Normas da base com esse número (pontos ignorados). Devolve (candidatas que conferem em tudo, candidatas só pelo número)."""
    num = so_digitos(numero)
    so_num = [n for n in normas_emb() if n.get("numero") and so_digitos(n["numero"]) == num]
    ok = [n for n in so_num if (not tipo or n["tipo_curto"] == tipo) and ano_confere(n, ano)]
    return ok, so_num

def resolver_norma(ref: str) -> tuple:
    """Referência digitada → (lista de normas da base, filtro de contexto, mensagem). Lista com 1 = achou; 0 = fora da base; >1 = ambígua."""
    r = re.sub(r"\s+", " ", norm(ref)); filtro = ""
    if not r: return [], "", "informe a norma (apelido, sigla, nome ou número)"
    if r in ("adct", norm(NOMES_ADCT[1][0])):
        n = por_apelido("cf"); return ([n] if n else []), ADCT, ""
    n = por_apelido(r) or por_apelido(r.replace(" ", "-"))
    if n: return [n], "", ""
    for ap, (siglas, nomes) in NOMES.items():
        if r in [norm(s) for s in siglas] or r in [norm(x) for x in nomes]:
            n = por_apelido(ap); return ([n] if n else []), "", ""
    m = RE_REF_NUM.match(r)
    if m:
        ok, so_num = por_numero(TIPO_DE.get((m.group(1) or "").strip(), ""), m.group(2), m.group(3) or "")
        if ok: return ok, "", ""
        if so_num: return [], "", "a base tem " + ", ".join(nome_curto(x) for x in so_num) + " com esse número, mas o tipo ou o ano informado não confere"
    return [], "", ""

# ---------- leitura de uma norma: artigos, linhas, contexto ----------
RE_ART = re.compile(r"^(\*\*)?Art(?:igo)?\s*\.?\s*(?:\*\*)?\s*\.?\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:\.?[ºo°])?(?:-([A-Z]{1,2})\b)?")
RE_NUM_ART = re.compile(r"^(?:art(?:igo)?s?\s*\.?\s*)?(\d{1,3}(?:\.\d{3})+|\d+)\s*(?:\.?(?:º|°|o(?![a-z])))?\s*(?:-\s*([A-Za-z]{1,2})|([A-Z]{1,2}))?\s*\.?$")

def chave_artigo(txt: str):
    """'art. 5º' · 'artigo 5' · '1.052' · '5-A' · '5º-A' → (5, '') · (1052, '') · (5, 'A'). None se não for número de artigo."""
    s = re.sub(r"\s+", " ", (txt or "").strip()); s = re.sub(r"^(Art(?:igo)?s?)\b", lambda m: m.group(1).lower(), s)
    m = RE_NUM_ART.match(s)
    if not m: return None
    return int(m.group(1).replace(".", "")), (m.group(2) or m.group(3) or "").upper()

def rotulo(chave) -> str:
    n, letra = chave; num = f"{n:,}".replace(",", ".")
    return f"Art. {num}{'º' if n < 10 else ''}{'-' + letra if letra else ''}"

def cabecalho(texto: str) -> dict:
    """Cabeçalho YAML simples (chave: valor) do início do arquivo."""
    d = {}
    if not texto.startswith("---"): return d
    for l in texto.splitlines()[1:]:
        if l.strip() == "---": break
        m = re.match(r"^([\w-]+):\s*(.*)$", l)
        if not m: continue
        v = m.group(2).strip()
        if len(v) >= 2 and v[0] == v[-1] == '"':
            try: v = json.loads(v)
            except Exception: v = v[1:-1]
        d[m.group(1)] = v
    return d

def _sequencia(chaves: list) -> set:
    """Índices da maior sequência não decrescente (a numeração própria da norma). O que fica fora é artigo de OUTRA lei transcrito
    no meio do texto (lei alteradora: 'passa a vigorar com a seguinte redação…'), que aparece fora de ordem."""
    caudas = []; idx_cauda = []; ant = [-1] * len(chaves)
    for i, k in enumerate(chaves):
        p = bisect.bisect_right(caudas, k)
        if p == len(caudas): caudas.append(k); idx_cauda.append(i)
        else: caudas[p] = k; idx_cauda[p] = i
        ant[i] = idx_cauda[p - 1] if p else -1
    dentro = set(); i = idx_cauda[-1] if idx_cauda else -1
    while i >= 0: dentro.add(i); i = ant[i]
    return dentro

_LIDAS = {}
def ler_norma(n: dict) -> dict:
    """{'linhas': [...], 'artigos': [{chave, rotulo, linha, fim, contexto, fora_seq, dentro_de}]} — linhas contadas a partir de 1."""
    if n["apelido"] in _LIDAS: return _LIDAS[n["apelido"]]
    linhas = ler(VENDOR_LEG / n["arquivo"]).splitlines(); arts = []; pilha = []; titulo_visto = False; ult = None; divisoes = []
    for i, l in enumerate(linhas, 1):
        if l.startswith("#"):
            nivel = len(l) - len(l.lstrip("#")); txt = l.lstrip("#").strip()
            if nivel == 1 and not titulo_visto: titulo_visto = True; continue   # o primeiro "# " é o nome da norma
            pilha = [(nv, t) for nv, t in pilha if nv < nivel] + [(nivel, txt)]; divisoes.append(i); continue
        m = RE_ART.match(l)
        if not m: continue
        chave = (int(m.group(2).replace(".", "")), m.group(3) or "")
        if not m.group(1) and not (ult is not None and chave == (ult + 1, "")): continue   # linha sem negrito só vale se for o artigo seguinte ("Art . 49.")
        arts.append({"chave": chave, "rotulo": rotulo(chave), "linha": i, "contexto": " › ".join(t for _, t in pilha)}); ult = chave[0]
    blocos = []; ini = 0   # numeração que recomeça do 1º abre bloco novo (decreto que aprova × texto aprovado; corpo × ADCT)
    for j, a in enumerate(arts):
        if a["chave"] == (1, "") and j > ini: blocos.append((ini, j)); ini = j
    blocos.append((ini, len(arts)))
    for b0, b1 in blocos:
        dentro = _sequencia([a["chave"] for a in arts[b0:b1]])
        for j in range(b0, b1): arts[j]["fora_seq"] = (j - b0) not in dentro
    proprio = None
    for j, a in enumerate(arts):
        if a["fora_seq"]:
            a["dentro_de"] = proprio["rotulo"] if proprio else ""; prox = arts[j + 1]["linha"] if j + 1 < len(arts) else len(linhas) + 1
        else:
            proprio = a; a["dentro_de"] = ""; prox = next((x["linha"] for x in arts[j + 1:] if not x["fora_seq"]), len(linhas) + 1)
        k = bisect.bisect_right(divisoes, a["linha"]); fim = min(prox, divisoes[k] if k < len(divisoes) else prox) - 1
        while fim > a["linha"] and not linhas[fim - 1].strip(): fim -= 1
        a["fim"] = fim
    _LIDAS[n["apelido"]] = {"linhas": linhas, "artigos": arts}
    return _LIDAS[n["apelido"]]

def ocorrencias(n: dict, chave, filtro: str = "") -> list:
    """Todas as ocorrências do artigo na norma (as da numeração própria primeiro). `filtro`: trecho que o contexto precisa ter (ADCT)."""
    arts = [a for a in ler_norma(n)["artigos"] if a["chave"] == chave and (not filtro or filtro in norm(a["contexto"]))]
    return sorted(arts, key=lambda a: (a["fora_seq"], a["linha"]))

def onde(a: dict) -> str:
    """Contexto legível de uma ocorrência."""
    if a["fora_seq"]: return "fora da ordem de numeração da norma" + (f", depois do {a['dentro_de']}" if a["dentro_de"] else "") + " (em regra, artigo de OUTRA lei transcrito por uma lei alteradora)"
    return a["contexto"] or "antes da primeira divisão (ato que aprova ou abre a norma)"

def texto_artigo(n: dict, a: dict) -> str:
    return "\n".join(ler_norma(n)["linhas"][a["linha"] - 1:a["fim"]]).rstrip()

def aviso_repeticao(n: dict, occ: list) -> str:
    if len(occ) < 2: return ""
    return (f"ATENÇÃO: o {occ[0]['rotulo']} aparece {len(occ)} vezes em {n['apelido']} — " + " · ".join(f"linha {a['linha']}: {onde(a)}" for a in occ)
            + ". Nenhuma foi escolhida por você: confira qual é a do seu caso.")

def publico_art(n: dict, a: dict, com_texto: bool = True) -> dict:
    d = {"norma": n["apelido"], "titulo": n["titulo"], "artigo": a["rotulo"], "arquivo": n["arquivo"], "linha_inicial": a["linha"], "linha_final": a["fim"],
         "contexto": onde(a), "fora_da_numeracao_propria": a["fora_seq"], "fonte": n.get("fonte", ""), "conferido_em": n.get("conferido", "")}
    if com_texto: d["texto"] = texto_artigo(n, a)
    return d

# ---------- artigo ----------
def exigir_norma(ref: str) -> tuple:
    cands, filtro, msg = resolver_norma(ref)
    if not cands:
        erro(f"norma fora da base embarcada: {ref}" + (f" — {msg}" if msg else "") + ". `legislacao.py normas` lista o que há; o que não está aqui se confere direto na fonte oficial.", 2)
    if len(cands) > 1:
        print(f"referência ambígua: {ref} — candidatas:"); [print(f"  - {nome_curto(x)}") for x in cands]; sys.exit(2)
    return cands[0], filtro

def cmd_artigo(a, root: Path):
    n, filtro = exigir_norma(a.norma); chave = chave_artigo(a.numero)
    if chave is None: erro(f"número de artigo não entendido: {a.numero} (ex.: 5 · 5º · \"art. 5º\" · 1.052 · 5-A)", 1)
    occ = ocorrencias(n, chave, filtro); retrato = catalogo_leg().get("retrato", "?")
    if not occ:
        erro(f"{rotulo(chave)} não encontrado em {nome_curto(n)}" + (" (ADCT)" if filtro else "") + f" — a norma tem {n['artigos']} artigos nesta base (retrato de {retrato}). "
             f"Confira o número; se o artigo for recente, confira na fonte: {n.get('fonte', '')}", 3)
    rep = aviso_repeticao(n, occ)
    if a.json:
        print(json.dumps({"norma": n["apelido"], "titulo": n["titulo"], "artigo": rotulo(chave), "retrato": retrato, "repetido": len(occ) > 1,
                          "ocorrencias": [publico_art(n, o) for o in occ], "aviso_repeticao": rep, "aviso": AVISO}, ensure_ascii=False, indent=2)); return
    if rep: print(rep + "\n")
    for i, o in enumerate(occ, 1):
        print((f"[{i}/{len(occ)}] " if len(occ) > 1 else "") + f"{n['apelido']} · {n['titulo']} · {o['rotulo']} · linhas {o['linha']}–{o['fim']} de {n['arquivo']}")
        print(f"contexto: {onde(o)}\n"); print(texto_artigo(n, o) + "\n")
    print(f"fonte oficial: {n.get('fonte', '?')} · conferido em {n.get('conferido', '?')} · retrato da base: {retrato}"); print(AVISO)

# ---------- buscar ----------
def da_area(n: dict, area: str) -> bool:
    return not area or norm(area) in [norm(x) for x in n.get("areas", [])] or "todas" in n.get("areas", [])

def resumo_txt(s: str, k: int = 240) -> str:
    s = re.sub(r"\s+", " ", (s or "").replace("**", "")).strip()
    return s if len(s) <= k else s[:k].rstrip() + "…"

def cmd_buscar(a, root: Path):
    termos = [re.sub(r"\s+", " ", norm(x)) for x in a.termos if norm(x)]
    if not termos: erro("informe ao menos um termo: legislacao.py buscar <termos…>", 1)
    alvo = normas_emb()
    if a.norma: alvo = [exigir_norma(a.norma)[0]]
    if a.area:
        alvo = [n for n in alvo if da_area(n, a.area)]
        if not alvo: erro(f"nenhuma norma da área '{a.area}' na base — `legislacao.py normas` mostra as áreas de cada uma", 2)
    hits = []; lidos = 0
    for ordem, n in enumerate(alvo):
        d = ler_norma(n)
        for o in d["artigos"]:
            if o["fora_seq"]: continue   # texto de outra lei transcrito: já está dentro do artigo que o transcreve
            lidos += 1; bloco = d["linhas"][o["linha"] - 1:o["fim"]]; hay = re.sub(r"\s+", " ", norm(" ".join(bloco))); caput = norm(bloco[0]) if bloco else ""
            if any(t not in hay for t in termos): continue
            hits.append((sum(hay.count(t) + (3 if t in caput else 0) for t in termos), ordem, o["linha"], n, o))
    hits.sort(key=lambda x: (-x[0], x[1], x[2])); top = hits[:max(1, a.n)]; retrato = catalogo_leg().get("retrato", "?")
    if a.json:
        print(json.dumps({"termos": termos, "area": a.area, "norma": a.norma, "retrato": retrato, "artigos_lidos": lidos, "encontrados": len(hits),
                          "resultados": [dict(publico_art(n, o, com_texto=False), resumo=resumo_txt(d0), ver=f"legislacao.py artigo {n['apelido']} {o['rotulo'][5:]}")
                                         for _, _, _, n, o in top for d0 in [ler_norma(n)["linhas"][o["linha"] - 1]]], "aviso": AVISO}, ensure_ascii=False, indent=2)); return
    if not hits:
        print(f"nenhum artigo com {' + '.join(termos)}" + (f" em {a.norma}" if a.norma else "") + (f" na área {a.area}" if a.area else "")
              + f" (entre {lidos} artigos de {len(alvo)} norma(s), retrato de {retrato}). Tente menos termos ou outra palavra da lei; norma fora da base se busca na fonte oficial."); return
    for i, (_, _, _, n, o) in enumerate(top, 1):
        print(f"{i}. {n['apelido']} · {n['titulo']} · {o['rotulo']} · linhas {o['linha']}–{o['fim']}" + (f" · {o['contexto']}" if o["contexto"] else ""))
        print("   " + resumo_txt(ler_norma(n)["linhas"][o["linha"] - 1]))
    print(f"{len(hits)} artigo(s) entre {lidos} de {len(alvo)} norma(s) (retrato de {retrato})" + (f" · mostrando {len(top)}" if len(hits) > len(top) else "")
          + " · íntegra: legislacao.py artigo <norma> <número>")
    print(AVISO.replace("(link acima)", "(`legislacao.py artigo` mostra o link)"))

# ---------- normas · status · readme ----------
def cmd_normas(a, root: Path):
    N = [n for n in normas_emb() if da_area(n, a.area)]; retrato = catalogo_leg().get("retrato", "?")
    if a.json: print(json.dumps({"retrato": retrato, "area": a.area, "normas": N, "aviso": AVISO}, ensure_ascii=False, indent=2)); return
    if not N: print(f"nenhuma norma da área '{a.area}' na base embarcada"); return
    print(f"{len(N)} norma(s) embarcada(s)" + (f" · área {a.area}" if a.area else "") + f" · retrato de {retrato}")
    for n in N:
        print(f"- {n['apelido']} — {n['titulo']} · {n['artigos']} arts. · conferida em {n.get('conferido', '?')} · áreas: {', '.join(n.get('areas', []))}")
    print("Artigo: legislacao.py artigo <apelido> <número> · busca: legislacao.py buscar <termos> [--norma <apelido>] [--area <área>]"); print(AVISO.replace("(link acima)", "(link em cada artigo)"))

def texto_readme() -> str:
    return template("knowledge/legislacao/README.md")

def estado_readme(root: Path) -> str:
    """'falta' · 'atual' · 'fabrica-antiga' (texto que o plugin gravava até a 1.1.11) · 'do-advogado' (ele editou: não se toca)."""
    p = root / BANCADA_REL / "README.md"
    if not p.exists(): return "falta"
    b = p.read_bytes().replace(b"\r\n", b"\n")   # no Windows o arquivo é gravado com CRLF: compara sempre com LF
    if b.decode("utf-8", "ignore") == texto_readme().replace("\r\n", "\n"): return "atual"
    return "fabrica-antiga" if hashlib.md5(b).hexdigest() in README_FABRICA_ANTIGO else "do-advogado"

def atualizar_readme(root: Path) -> str:
    """Grava knowledge/legislacao/README.md se falta, ou troca o texto de fábrica antigo. README editado pelo advogado fica como está."""
    est = estado_readme(root); p = root / BANCADA_REL / "README.md"
    if est in ("falta", "fabrica-antiga"):
        p.parent.mkdir(parents=True, exist_ok=True); p.write_text(texto_readme(), encoding="utf-8")
    return est

def cmd_readme(a, root: Path):
    catalogo_leg(); est = atualizar_readme(root); p = f"{BANCADA_REL}/README.md"
    if est == "falta": print(f"gravado {p} (como consultar a legislação do plugin; nada copiado)")
    elif est == "fabrica-antiga": print(f"atualizado {p} (era o texto de fábrica da versão anterior, sem alteração sua)")
    elif est == "atual": print(f"{p} já está atualizado")
    else:
        print(f"{p} foi editado pelo escritório e NÃO foi tocado (knowledge/ é seu). Se quiser, acrescente esta linha a ele:")
        print("  Base embarcada no plugin: `python3 \"${CLAUDE_PLUGIN_ROOT}/scripts/legislacao.py\" artigo <norma> <número>` · `buscar <termos>` · `normas` — conferir no Planalto antes de citar.")

def cmd_status(a, root: Path):
    c = catalogo_leg(); N = c["normas"]; tam = sum(f.stat().st_size for f in VENDOR_LEG.rglob("*") if f.is_file() and not f.name.startswith("."))
    est = estado_readme(root); arts = sum(n["artigos"] for n in N)
    r = {"retrato": c.get("retrato", "?"), "base": rel(PLUGIN, VENDOR_LEG), "tamanho_mb": round(tam / 1048576, 1), "normas": len(N), "artigos": arts,
         "federais": sum(1 for n in N if not n.get("uf")), "estaduais": sum(1 for n in N if n.get("uf")), "bancada": {"readme": f"{BANCADA_REL}/README.md", "estado": est}}
    if a.json: print(json.dumps(r, ensure_ascii=False, indent=2)); return
    print(f"legislação: retrato de {r['retrato']} · {r['federais']} norma(s) federal(is) + {r['estaduais']} estadual(is) · {arts} artigos em {r['base']}/ ({r['tamanho_mb']} MB, lidos do plugin sob demanda)")
    print({"atual": f"  bancada: {BANCADA_REL}/README.md em dia (consulta pelo plugin, nada copiado) ✓",
           "falta": f"  bancada: sem {BANCADA_REL}/README.md — rode `legislacao.py readme`",
           "fabrica-antiga": f"  bancada: {BANCADA_REL}/README.md é o da versão anterior — `legislacao.py readme` atualiza",
           "do-advogado": f"  bancada: {BANCADA_REL}/README.md foi editado pelo escritório (não é tocado)"}[est])
    print("  " + AVISO.replace("(link acima)", "(link em cada artigo)"))

# ---------- embarcar (manutenção do plugin; inerte na máquina do advogado) ----------
RE_CAMINHO_MAQUINA = re.compile(r"/Users/[\w.-]+/|/home/[\w.-]+/|[A-Za-z]:\\Users\\")

def cmd_embarcar(a, root: Path):
    fonte = Path(a.fonte).expanduser().resolve() if a.fonte else PLUGIN.parent.parent / "knowledge" / "legislacao"
    if not (fonte / "federal").is_dir() or "legislacao_recorte.py" not in ler(fonte / "INDEX.md"):
        erro("embarcar é manutenção do plugin e só roda no repositório de desenvolvimento (não achei a base de origem gerada pelo "
             "legislacao_recorte.py). Na bancada não há o que fazer: a legislação já vem no plugin.", 2)
    origem = sorted((fonte / "federal").glob("*.md")) + sorted((fonte / "estadual").glob("*/*.md")); normas = []; manter = set(); copiados = iguais = 0
    def copiar(src: Path, relp: str):
        nonlocal copiados, iguais
        if RE_CAMINHO_MAQUINA.search(ler(src)): erro(f"{relp}: tem caminho de máquina no texto — corrija na origem antes de embarcar", 2)
        dst = VENDOR_LEG / relp; manter.add(relp)
        if dst.exists() and assinatura(dst) == assinatura(src): iguais += 1; return
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, dst); copiados += 1
    for f in origem:
        t = ler(f); c = cabecalho(t); ap = c.get("apelido")
        if not ap: print(f"  ! {f.name}: sem `apelido` no cabeçalho — ficou fora"); continue
        relp = f.relative_to(fonte).as_posix(); copiar(f, relp); pref = f.stem.split("-")[0]
        mapa = f"mapas/{ap}.md" if (fonte / "mapas" / f"{ap}.md").exists() else ""
        if mapa: copiar(fonte / mapa, mapa)
        n = {"apelido": ap, "titulo": c.get("titulo", f.stem), "tipo": c.get("tipo", ""), "tipo_curto": "cf" if pref == "constituicao" else pref,
             "numero": str(c.get("numero", "")), "ano": str(c.get("data", ""))[:4] or ("1988" if pref == "constituicao" else ""), "uf": c.get("uf", ""),
             "ementa": c.get("ementa", ""), "areas": [re.sub(r"\s*\(.*?\)", "", x).strip() for x in str(c.get("areas", "")).split("·") if x.strip()],
             "arquivo": relp, "mapa": mapa, "fonte": c.get("fonte_planalto") or c.get("fonte_alesp") or c.get("fonte_oficial") or c.get("fonte", ""),
             "conferido": str(c.get("conferido_planalto") or c.get("conferido_alesp") or c.get("conferido") or ""), "origem_texto": re.sub(r"\s*\(.*?\)", "", str(c.get("origem_texto", ""))),
             "kb": round(len(t.encode("utf-8")) / 1024)}
        normas.append(n)
    apelidos = [n["apelido"] for n in normas]
    if len(set(apelidos)) != len(apelidos): erro("apelido repetido na origem: " + ", ".join(sorted({x for x in apelidos if apelidos.count(x) > 1})), 2)
    removidos = 0
    for sub in ("federal", "estadual", "mapas"):
        for f in sorted((VENDOR_LEG / sub).rglob("*.md")) if (VENDOR_LEG / sub).is_dir() else []:
            if f.relative_to(VENDOR_LEG).as_posix() not in manter: f.unlink(); removidos += 1
    normas.sort(key=lambda n: n["apelido"]); retrato = max((n["conferido"] for n in normas if n["conferido"]), default="?")
    global _CAT; _CAT = {"retrato": retrato, "normas": normas}; _LIDAS.clear()
    for n in normas: n["artigos"] = len(ler_norma(n)["artigos"])
    gravar_json(VENDOR_LEG / "catalogo.json", {"_nota": "Gerado por scripts/legislacao.py embarcar — não editar à mão.", "retrato": retrato, "normas": normas})
    L = ["# Legislação embarcada no plugin — índice", "", f"Gerado em {retrato} (data da última conferência na fonte oficial) por `scripts/legislacao.py embarcar`. Não editar à mão.", "",
         "> Texto compilado de referência: cada arquivo traz no cabeçalho de onde veio, quando foi conferido e o link da fonte oficial, e é `citavel: false`. "
         "**Antes de citar, conferir o artigo na fonte oficial.** A lei muda; o retrato tem data.", "",
         "Consulta (não abra os arquivos inteiros: os códigos passam de 600 KB): `legislacao.py artigo <apelido> <número>` · `legislacao.py buscar <termos> [--norma <apelido>] [--area <área>]` · "
         "`legislacao.py normas`. Os mapas (`mapas/<apelido>.md`) dão título/capítulo → faixa de artigos → linha.", "",
         "| Apelido | Norma | Áreas | Arts. | Conferida em | Mapa | KB |", "|---|---|---|---:|---|---|---:|"]
    L += [f"| {n['apelido']} | [{n['titulo']}]({n['arquivo']}) | {' · '.join(n['areas'])} | {n['artigos']} | {n['conferido'] or '?'} | " + (f"[mapa]({n['mapa']})" if n["mapa"] else "—") + f" | {n['kb']} |" for n in normas]
    (VENDOR_LEG / "INDEX.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    tam = sum(f.stat().st_size for f in VENDOR_LEG.rglob("*") if f.is_file() and not f.name.startswith("."))
    print(f"vendor/legislacao: {len(normas)} norma(s) · {sum(n['artigos'] for n in normas)} artigos · {sum(1 for n in normas if n['mapa'])} mapa(s) · {round(tam / 1048576, 1)} MB · "
          f"{copiados} copiado(s) · {iguais} igual(is) · {removidos} removido(s) · retrato {retrato}")

def main():
    comum = argparse.ArgumentParser(add_help=False); comum.add_argument("--raiz", default=argparse.SUPPRESS)
    ap = argparse.ArgumentParser(description=__doc__.split("Uso:")[0], epilog=AVISO, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raiz"); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("buscar", parents=[comum], help="termos (todos) nos artigos; --area, --norma, --n, --json"); s.add_argument("termos", nargs="+")
    s.add_argument("--area"); s.add_argument("--norma"); s.add_argument("--n", type=int, default=10); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_buscar)
    s = sub.add_parser("artigo", parents=[comum], help="o artigo inteiro de uma norma"); s.add_argument("norma"); s.add_argument("numero", nargs="+"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_artigo)
    s = sub.add_parser("normas", parents=[comum]); s.add_argument("--area"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_normas)
    s = sub.add_parser("status", parents=[comum]); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_status)
    s = sub.add_parser("readme", parents=[comum], help=f"grava {BANCADA_REL}/README.md na bancada (não toca README editado)"); s.set_defaults(fn=cmd_readme)
    s = sub.add_parser("embarcar", parents=[comum], help="manutenção do plugin: refaz vendor/legislacao/ (só no repositório de desenvolvimento)"); s.add_argument("--fonte"); s.set_defaults(fn=cmd_embarcar)
    a = ap.parse_args()
    if a.cmd == "artigo": a.numero = " ".join(a.numero)
    if a.cmd == "embarcar": a.fn(a, PLUGIN); return   # não depende da bancada
    a.fn(a, raiz(getattr(a, "raiz", None)))

if __name__ == "__main__":
    main()
