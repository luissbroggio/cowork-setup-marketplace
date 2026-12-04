#!/usr/bin/env python3
"""Conferência de citações de uma peça contra as bases embarcadas no plugin — trava contra artigo e súmula inventados.
Lê o texto do entregável, acha as citações de dispositivo legal ("art. 927 do CC" · "art. 5º, LXXIV, da CF" · "Lei 8.078/1990, art. 6º, VIII" ·
"CLT, art. 482" · "arts. 319 a 321 do CPC") e de súmula ou tema ("Súmula 479 do STJ" · "Súmula Vinculante 10" · "Tema 1113 do STJ" ·
"OJ 394 da SDI-1 do TST") e confere cada uma:
  dispositivo → a norma está na base de legislação (legislacao.py)? o artigo existe nela?
  súmula/tema → está no repertório de súmulas (sumulas.py)? está cancelada ou superada?
Resultado por citação:
  LOCALIZADA           existe na base (mostra norma e linha). Inciso, parágrafo e alínea NÃO são conferidos; o teor também não.
  NÃO LOCALIZADA       norma da base, mas o artigo não existe nela → provável erro (BLOQUEIA) · súmula ou tema fora do repertório → conferir na fonte
  CANCELADA/SUPERADA   súmula ou tema que o repertório marca como não vigente, citado sem ressalva (BLOQUEIA); se a frase já diz que está
                       cancelado ou superado, só registra
  NORMA FORA DA BASE   lei que o plugin não traz (ou ano diferente do da base: "CPC/1973") — não é erro: conferir na fonte oficial
  NÃO CLASSIFICADA     artigo sem norma reconhecível por perto, súmula sem tribunal — não é erro: conferir à mão
Honestidade do limite: "localizada" prova que o artigo ou a súmula EXISTE no retrato datado do plugin, não que diz o que a peça afirma nem que
continua vigente hoje. A conferência na fonte oficial continua obrigatória antes de protocolar.
Uso:
  python3 citacoes.py conferir <arquivo .md | .txt | .docx> [--json] [--raiz X]
Exit: 0 nada bloqueante · 1 há citação bloqueante (artigo inexistente em norma da base, ou súmula/tema cancelado citado como vigente) ·
      2 erro de uso (arquivo ausente ou ilegível, base ausente)."""
from __future__ import annotations
import argparse, json, re, sys, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cwos import *
import legislacao as LEG
import sumulas as SUM

LIMITES = ["Inciso, parágrafo e alínea não são conferidos: só a existência do artigo.",
           "O teor não é conferido: a peça pode citar um artigo que existe para dizer o que ele não diz.",
           "Retrato datado: norma ou súmula mais nova que o retrato aparece como não localizada; conferir na fonte oficial.",
           "Citação sem norma ou tribunal identificável fica como NÃO CLASSIFICADA e precisa de conferência à mão."]

def erro(msg: str, code: int = 2):
    print(msg); sys.exit(code)

def plano(s: str) -> str:
    """Tira acento sem mudar o tamanho do texto (as posições continuam valendo): 'º' vira 'o', 'ç' vira 'c'."""
    out = []
    for ch in s:
        d = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c))
        out.append(d if len(d) == 1 else ch)
    return "".join(out)

def chave_nome(s: str) -> str:
    return re.sub(r"\s+", " ", plano(s).lower()).strip()

# ---------- normas: como aparecem no texto ----------
FORA_NOMES = ("Código de Trânsito Brasileiro", "Código de Trânsito", "Lei de Execução Penal", "Código Eleitoral", "Estatuto do Idoso", "Estatuto da Pessoa Idosa",
              "Estatuto da Cidade", "Lei Maria da Penha", "Código Florestal", "Lei de Improbidade Administrativa", "Lei de Improbidade", "Lei de Responsabilidade Fiscal",
              "Estatuto da Pessoa com Deficiência", "Código de Ética e Disciplina", "Código Penal Militar", "Código de Processo Penal Militar", "Código Comercial",
              "Constituição Estadual", "Constituição do Estado", "Regimento Interno", "Regulamento Geral", "Código de Mineração", "Código de Águas",
              "Código Brasileiro de Aeronáutica", "Estatuto da Terra", "Lei de Licitações")
FORA_SIGLAS = ("CTB", "LEP", "CPM", "CPPM", "LIA", "LRF", "CED", "CBA")
ANO = r"(?:\s*/\s*(?P<{a}>\d{{4}}|\d{{2}})\b|\s+de\s+(?P<{b}>(?:19|20)\d{{2}})\b)?"

def _tabelas() -> tuple:
    nomes = {}; siglas = {}
    for ap, (sg, nm) in LEG.NOMES.items():
        if not LEG.por_apelido(ap): continue
        for s in sg: siglas[s] = ("base", ap)
        for x in nm: nomes[chave_nome(x)] = ("base", ap)
    if LEG.por_apelido("cf"):
        nomes["constituicao"] = ("base", "cf")
        for s in LEG.NOMES_ADCT[0]: siglas[s] = ("adct", "cf")
        for x in LEG.NOMES_ADCT[1]: nomes[chave_nome(x)] = ("adct", "cf")
    for x in FORA_NOMES: nomes[chave_nome(x)] = ("fora", "")
    for s in FORA_SIGLAS: siglas[s] = ("fora", "")
    return nomes, siglas

def _re_norma(nomes: dict, siglas: dict):
    num = (r"(?i:\b(?P<tipo>lei\s+complementar|lcp|lc|decreto[- ]lei|dec\.?-lei|del|dl|decreto|medida\s+provisoria|mpv|mp|lei)\b"
           r"(?P<est>\s+(?:estadual|municipal|distrital|paulista|federal))?\s*(?:n\s*[o°.]+\s*)?(?P<num>\d{1,3}(?:\.\d{3})+|\d+)(?P<reed>-\d+)?"
           r"(?:\s*/\s*(?P<ano>\d{4}|\d{2})\b|,?\s+de\s+(?:\d{1,2}[o°]?\s+de\s+[a-z]+\s+de\s+|\d{1,2}[./]\d{1,2}[./])?(?P<ano_b>(?:19|20)\d{2})\b)?)")
    alt = "|".join(re.escape(k).replace(r"\ ", r"\s+") + ("" if not k[-1].isalnum() else r"\b") for k in sorted(nomes, key=len, reverse=True))
    nome = r"(?i:\b(?P<nome>" + alt + r")" + ANO.format(a="ano_n", b="ano_n2") + ")"
    sig = r"\b(?P<sigla>" + "|".join(sorted(map(re.escape, siglas), key=len, reverse=True)) + r"|RI[A-Z]{2,6})\b" + ANO.format(a="ano_s", b="ano_s2")
    return re.compile(num + "|" + nome + "|" + sig)

RE_VELHA_DEPOIS = re.compile(r"(?i)\s*(?:anterior|revogad[oa]|antig[oa]|preterit[oa]|velh[oa]|ab-?rogad[oa]|de\s+1939\b|de\s+1973\b|de\s+1916\b)")
RE_VELHA_ANTES = re.compile(r"(?i)(?:anterior|revogad[oa]|antig[oa]|preterit[oa]|velh[oa]|ab-?rogad[oa])\s+$")

def resolver(m, nomes: dict, siglas: dict, T: str = "") -> dict:
    """Uma menção de norma no texto → {'em': 'base'|'fora', 'norma', 'filtro', 'motivo'}."""
    g = m.groupdict(); r = {"em": "fora", "norma": None, "filtro": "", "motivo": "norma que a base embarcada não traz"}
    if T and (RE_VELHA_DEPOIS.match(T, m.end()) or RE_VELHA_ANTES.search(T, max(0, m.start() - 14), m.start())):
        r["motivo"] = "a peça fala da norma anterior ou revogada; a base só traz a vigente"; return r
    if g.get("num"):
        tipo = LEG.TIPO_DE.get(re.sub(r"\s+", " ", g["tipo"].lower().replace("dec.-lei", "dec-lei")), ""); ano = g.get("ano") or g.get("ano_b") or ""
        est = (g.get("est") or "").strip().lower(); ok, so_num = LEG.por_numero(tipo, g["num"] + (g.get("reed") or ""), ano)
        ok = [n for n in ok if (not n.get("uf") and est in ("", "federal")) or (n.get("uf") and (est in ("estadual", "paulista") or (ano and len(ano) == 4)))]
        if len(ok) == 1: return {"em": "base", "norma": ok[0], "filtro": "", "motivo": ""}
        if so_num: r["motivo"] = "a base tem " + ", ".join(LEG.nome_curto(x) for x in so_num) + " com esse número, mas o tipo, o ano ou a esfera citada não confere"
        return r
    if g.get("nome"): alvo = nomes.get(chave_nome(g["nome"])); ano = g.get("ano_n") or g.get("ano_n2") or ""
    else: alvo = siglas.get(g["sigla"]); ano = g.get("ano_s") or g.get("ano_s2") or ""
    if not alvo or alvo[0] == "fora": return r
    n = LEG.por_apelido(alvo[1])
    if not LEG.ano_confere(n, ano):
        r["motivo"] = f"a base traz {LEG.nome_curto(n)}; a citação aponta para a norma de {ano}"; return r
    return {"em": "base", "norma": n, "filtro": LEG.ADCT if alvo[0] == "adct" else "", "motivo": ""}

# ---------- dispositivos ----------
RE_ANCORA = re.compile(r"(?i)(?<![A-Za-z])(?:arts?\s*\.|artigos?|arts?)\s*(?=\d)")
RE_ITEM = re.compile(r"(?P<n>\d{1,3}(?:\.\d{3})+|\d+)(?:\.?[oº°](?![A-Za-z]))?(?:-(?P<l>[A-Z]{1,2})\b)?(?![\dA-Za-z%])"
                     r"(?!\s*(?:%|reais\b|dias?\b|mes(?:es)?\b|anos?\b|horas?\b|salarios?\b|vezes\b|mil\b))")
RE_SEP = re.compile(r"(?i)(?:\s*,\s*|\s+(?:e|a|ao|ate|ou)\s+|\s*/\s*)(?:(?:arts?\s*\.?|artigos?)\s*)?(?=\d)")
COMPL = (r"(?i:(?:\s*[,;]?\s*(?:(?:e|ou|c/c)\s+)?(?:caput|§§?\s*\d+[oº°]?(?:-[A-Z])?|paragrafos?(?:\s+unico|\s+\d+[oº°]?)?|p\.\s*un(?:ico|\.)?|incisos?|incs?\.|(?:alineas?|al\.)(?:\s+[\"'“‘]?[a-z][\"'”’]?\)?(?![A-Za-z]))?|itens?|"
         r"(?-i:[IVXLCDM]+)\b|[\"'“‘][a-z][\"'”’]\)?|[a-z]\)|[b-df-np-z](?![A-Za-z])|\d+[oº°]?(?![A-Za-z\d])))*)")
RE_FRENTE_PREP = re.compile(COMPL + r"(?i:\s*,?\s*(?:(?:todos|ambos|todas|ambas)\s+)?(?:d[oa]s?|n[oa]s?)\s+(?:(?:mesm[oa]|referid[oa]|citad[oa]|vigente|atual|novo|nova|antig[oa]|revogad[oa]|anterior|velh[oa])\s+)?)")
RE_FRENTE_FRACA = re.compile(r"(?:" + COMPL + r"(?:\s*,\s*|\s*\(\s*))|\s+")
RE_TRAS = re.compile(r"(?i)\s*(?:[,:(–-]\s*)?(?:(?:em|nos?|de)\s+(?:seus?|sua)\s+)?")

def linha_de(texto: str, pos: int) -> int:
    return texto.count("\n", 0, pos) + 1

def trecho(texto: str, a: int, b: int) -> str:
    return re.sub(r"\s+", " ", texto[a:b]).strip()

def dispositivos(orig: str, T: str, nomes: dict, siglas: dict) -> tuple:
    """(citações de artigo já ligadas a uma norma, âncoras sem norma reconhecida)."""
    spans = [(m.start(), m.end(), m) for m in _re_norma(nomes, siglas).finditer(T)]; por_inicio = {s: (e, m) for s, e, m in spans}
    ligadas = []; soltas = []
    for am in RE_ANCORA.finditer(T):
        itens = []; pos = am.end(); m = RE_ITEM.match(T, pos)
        while m:
            itens.append((int(m.group("n").replace(".", "")), m.group("l") or "")); pos = m.end(); s = RE_SEP.match(T, pos)
            m = RE_ITEM.match(T, s.end()) if s else None
        if not itens: continue
        alvo = None; fim = pos
        def frente(rx):
            for s, e, nm in spans:
                if s < pos: continue
                if s > pos + 160: break
                if rx.fullmatch(T, pos, s): return (s, e, nm)
            return None
        alvo = frente(RE_FRENTE_PREP)
        if alvo: fim = alvo[1]
        else:
            antes = [(s, e, nm) for s, e, nm in spans if e <= am.start() and am.start() - e <= 12 and RE_TRAS.fullmatch(T, e, am.start())]
            if antes: alvo = antes[-1]
            else:
                alvo = frente(RE_FRENTE_FRACA)
                if alvo: fim = alvo[1]
        ini = min(am.start(), alvo[0]) if alvo else am.start(); cit = trecho(orig, ini, max(fim, pos)); ln = linha_de(orig, am.start())
        if not alvo: soltas.append({"citacao": cit, "linha": ln, "motivo": "artigo sem norma reconhecível por perto"}); continue
        ligadas.append({"itens": itens, "norma": resolver(alvo[2], nomes, siglas, T), "norma_txt": trecho(orig, alvo[0], alvo[1]), "citacao": cit, "linha": ln})
    return ligadas, soltas

def conferir_dispositivos(ligadas: list) -> list:
    out = {}
    for c in ligadas:
        r = c["norma"]
        for chave in c["itens"]:
            rot = LEG.rotulo(chave); ident = (rot, r["norma"]["apelido"] if r["norma"] else chave_nome(c["norma_txt"]), r["filtro"])
            if ident in out: out[ident]["linhas"].append(c["linha"]); continue
            d = {"tipo": "dispositivo", "citacao": f"{rot.replace('Art.', 'art.')} · {c['norma_txt']}", "trecho": c["citacao"], "linhas": [c["linha"]], "avisos": [], "bloqueia": False}
            if r["em"] != "base":
                d.update(status="NORMA FORA DA BASE", detalhe=r["motivo"] + " — não é erro: conferir na fonte oficial")
            else:
                n = r["norma"]; occ = LEG.ocorrencias(n, chave, r["filtro"]); d["norma"] = n["apelido"]; d["fonte"] = n.get("fonte", "")
                if not occ:
                    d.update(status="NÃO LOCALIZADA", bloqueia=True, detalhe=f"{LEG.nome_curto(n)} está na base ({n['artigos']} artigos, conferida em {n.get('conferido', '?')}) e não tem o {rot}"
                             + (" no ADCT" if r["filtro"] else "") + f" — conferir o número na fonte: {n.get('fonte', '')}")
                else:
                    d.update(status="LOCALIZADA", detalhe=f"{LEG.nome_curto(n)} · {n['arquivo']} · " + " · ".join(f"linha {o['linha']}" for o in occ), ocorrencias=[LEG.publico_art(n, o, com_texto=False) for o in occ])
                    proprias = [o for o in occ if not o["fora_seq"]]
                    if len(occ) > 1: d["avisos"].append("numeração repetida nesta norma — " + " · ".join(f"linha {o['linha']}: {LEG.onde(o)}" for o in occ) + ". Diga na peça qual é (ex.: ADCT; CLT × decreto-lei que a aprova).")
                    elif not proprias: d["avisos"].append("só aparece " + LEG.onde(occ[0]) + " — confira se a norma citada é esta mesma.")
            out[ident] = d
    return list(out.values())

# ---------- súmulas e temas ----------
TRIB = (r"(?P<trib>STF|STJ|TST|TJ\s*/?\s*SP|TRT\s*(?:-|da\s+)?\s*15a?(?:\s+Regiao)?|Supremo\s+Tribunal\s+Federal|Superior\s+Tribunal\s+de\s+Justica|"
        r"Tribunal\s+Superior\s+do\s+Trabalho|Tribunal\s+de\s+Justica\s+(?:do\s+Estado\s+)?de\s+Sao\s+Paulo)")
NUMS = r"(?P<nums>\d{1,2}\.\d{3}|\d{1,4})(?P<mais>(?:\s*(?:,|e)\s*\d{1,4}(?![\d.]*\d))*)"
N_O = r"(?:n\s*[o°.]+\s*)?"
ITENS_SUM = r"(?:\s*,\s*(?:(?:itens?|incisos?)\s+)?(?-i:[IVX]+)(?:\s*(?:,|e)\s*(?-i:[IVX]+))*\s*,?)?"
RE_SV = re.compile(r"(?i)\bsumulas?\s+vinculantes?\s*" + N_O + NUMS + r"|(?-i:\bSV)\s*" + N_O + r"(?P<nums2>\d{1,3})\b")
RE_SUM_A = re.compile(r"(?i)\b(?:sumulas?|verbetes?|enunciados?)\s*" + N_O + NUMS + ITENS_SUM + r"(?:\s*[,/-]\s*|\s+)(?:da\s+sumula\s+)?(?:(?:d[oa]|deste|desse)\s+)?(?:(?:c\.|col\.|colendo|eg\.|egregio|e\.)\s+)?" + TRIB)
RE_SUM_B = re.compile(r"(?i)\bsumulas?\s*(?:/|\s+d[oa]\s+|\s+)" + TRIB + r"\s*,?\s*" + N_O + NUMS)
RE_SUM_SOLTA = re.compile(r"(?i)\bsumulas?\s*" + N_O + r"(?P<n>\d{1,4})\b")
RE_TEMA = re.compile(r"(?i)\btemas?(?:\s+(?:de\s+|da\s+)?(?P<q1>repetitivos?|repercussao\s+geral|rg))?\s*" + N_O + r"(?P<n>\d{1,2}\.\d{3}|\d{1,4})\b(?P<resto>[^.;\n]{0,70})")
RE_OJ_A = re.compile(r"(?i)\b(?:OJ|orientacao\s+jurisprudencial)\s*" + N_O + r"(?P<n>\d{1,3})\s*,?\s*(?:d[ao]\s+)?(?P<org>SB?DI\s*-?\s*(?:1|2|II|I)(?:\s*-?\s*transitoria)?|SDC|tribunal\s+pleno|pleno)")
RE_OJ_B = re.compile(r"(?i)\b(?:OJ|orientacao\s+jurisprudencial)\s+(?P<tr>transitoria\s+)?(?:d[ao]\s+)?(?P<org>SB?DI\s*-?\s*(?:1|2|II|I)|SDC)\s*" + N_O + r"(?P<n>\d{1,3})\b")
RE_RECONHECE = re.compile(r"cancelad|superad|revogad|prejudicad|substituid|nao\s+(?:mais\s+)?(?:esta\s+)?(?:vigente|vigora|subsiste|se\s+aplica)|sem\s+vigencia|deixou\s+de\s+(?:valer|vigorar)")

def _trib(t: str) -> str:
    u = re.sub(r"\s+", " ", t.upper())
    if "SUPREMO" in u or u == "STF": return "STF"
    if "SUPERIOR TRIBUNAL DE JUSTICA" in u or u == "STJ": return "STJ"
    if "TRABALHO" in u or u == "TST": return "TST"
    if u.startswith("TRT"): return "TRT15"
    return "TJSP"

def _lista(nums: str, mais: str) -> list:
    return [nums.replace(".", "")] + re.findall(r"\d+", mais or "")

def _org_oj(org: str, transitoria: bool) -> str:
    u = re.sub(r"[\s-]", "", org.upper()); trans = transitoria or u.endswith("TRANSITORIA"); u = u.replace("TRANSITORIA", "")
    if u.startswith(("SDI", "SBDI")): return ("OJ Transitória SDI-" if trans else "OJ SDI-") + ("2" if u.endswith(("2", "II")) else "1")
    return "OJ SDC" if u == "SDC" else "OJ Tribunal Pleno"

def frase_de(T: str, a: int, b: int) -> str:
    ini = max(T.rfind("\n", 0, a), T.rfind(". ", 0, a), T.rfind("; ", 0, a)) + 1
    fins = [x for x in (T.find("\n", b), T.find(". ", b), T.find("; ", b)) if x >= 0]
    return T[ini:min(fins) if fins else len(T)].lower()

def sumulas_citadas(orig: str, T: str) -> tuple:
    """([(id para o sumulas.py, texto da citação, linha, frase)], [soltas])."""
    achadas = []; usados = []; soltas = []
    def livre(m, fim=None): return not any(m.start() < e and s < (fim or m.end()) for s, e in usados)
    def add(m, ids):
        usados.append((m.start(), m.end())); cit = trecho(orig, m.start(), m.end()); fr = frase_de(T, m.start(), m.end())
        for i in ids: achadas.append((i, cit, linha_de(orig, m.start()), fr))
    for m in RE_SV.finditer(T):
        add(m, [f"SV {x}" for x in (_lista(m.group("nums"), m.group("mais")) if m.group("nums") else [m.group("nums2")])])
    for rx in (RE_SUM_A, RE_SUM_B):
        for m in rx.finditer(T):
            if livre(m): add(m, [f"{_trib(m.group('trib'))} {x}" for x in _lista(m.group("nums"), m.group("mais"))])
    for rx in (RE_OJ_A, RE_OJ_B):
        for m in rx.finditer(T):
            if livre(m): add(m, [f"TST {_org_oj(m.group('org'), bool(m.groupdict().get('tr')))} {m.group('n')}"])
    for m in RE_TEMA.finditer(T):
        if not livre(m, m.start("resto")): continue
        n = m.group("n").replace(".", ""); fim = m.start("resto"); ln = linha_de(orig, m.start()); fr = frase_de(T, m.start(), fim)
        antes = T[max(0, m.start() - 30):m.start()]; antes = re.split(r"[.;\n]", antes)[-1]; qual = ""
        for c in ((m.group("q1") or "").lower(), m.group("resto")[:45].lower(), antes.lower()):   # o que está colado no tema decide primeiro
            if re.search(r"\bstf\b|supremo|repercussao\s+geral|\brg\b", c): qual = "STF"
            elif re.search(r"\bstj\b|superior\s+tribunal\s+de\s+justica|repetitiv", c): qual = "STJ"
            elif re.search(r"\btst\b|\btrt\b|\btj[a-z]{2}\b|\btnu\b|\birdr\b", c): qual = "outro"
            if qual: break
        cit = trecho(orig, m.start(), fim) + (f" ({qual})" if qual in ("STF", "STJ") else "")
        if qual in ("STF", "STJ"): achadas.append((f"{qual} Tema {n}", cit, ln, fr))
        else: soltas.append({"citacao": cit, "linha": ln, "motivo": "tema sem tribunal reconhecível (STF ou STJ) — o repertório não traz temas de outros tribunais"})
        usados.append((m.start(), fim))
    for m in RE_SUM_SOLTA.finditer(T):
        if livre(m): soltas.append({"citacao": trecho(orig, m.start(), m.end()), "linha": linha_de(orig, m.start()), "motivo": "súmula sem tribunal reconhecível por perto"})
    return achadas, soltas

def conferir_sumulas(achadas: list) -> list:
    if not achadas: return []
    tem = (SUM.VENDOR_SUMULAS / "INDEX.md").exists(); R = SUM.carregar(SUM.VENDOR_SUMULAS) if tem else []; retrato = SUM.data_retrato() if tem else "?"; out = {}
    for id_, cit, ln, fr in achadas:
        if id_ in out: out[id_]["linhas"].append(ln); continue
        d = {"tipo": "sumula", "citacao": id_, "trecho": cit, "linhas": [ln], "avisos": [], "bloqueia": False}
        if not tem: d.update(status="NÃO CLASSIFICADA", detalhe="repertório de súmulas ausente no plugin — conferir na fonte oficial"); out[id_] = d; continue
        cands, _ = SUM.localizar(R, id_)
        if not cands:
            d.update(status="NÃO LOCALIZADA", detalhe=f"não consta do repertório embarcado (retrato de {retrato}) — pode ser posterior ao retrato ou não existir: conferir na fonte oficial")
        elif len(cands) > 1:
            d.update(status="NÃO CLASSIFICADA", detalhe="mais de um verbete com esse número: " + ", ".join(r["id"] for r in cands[:5]))
        else:
            r = cands[0]; d["id"] = r["id"]; sit = r["status"] or r["situacao"] or "—"
            if r["vigente"]:
                d.update(status="LOCALIZADA", detalhe=f"{r['id']} · {r['tipo']} · vigente no retrato de {retrato}" + (f" ({sit})" if sit not in ("—", "") else ""))
                if re.search(r"alterad|revisad|pendente|afetad|sobrestad|em julgamento", SUM.norm(sit)): d["avisos"].append(f"situação no repertório: {sit} — ler o enunciado atual (`sumulas.py ver \"{r['id']}\"`).")
            elif RE_RECONHECE.search(fr):
                d.update(status="CANCELADA/SUPERADA", detalhe=f"{r['id']} está como {sit} no repertório (retrato de {retrato}); a frase já reconhece isso — só registro")
            else:
                d.update(status="CANCELADA/SUPERADA", bloqueia=True, detalhe=f"{r['id']} está como {sit} no repertório (retrato de {retrato}) e a peça a cita sem ressalva — conferir na fonte e retirar ou ressalvar")
        out[id_] = d
    return list(out.values())

# ---------- conferir ----------
def ler_peca(p: Path) -> str:
    if not p.is_file(): erro(f"arquivo não encontrado: {p.name} — informe o entregável em .md (ou .txt/.docx)", 2)
    if p.suffix.lower() in (".md", ".txt", ".markdown", ""): t = ler(p)
    else:
        import modelos
        t = modelos.texto_de(p, None)
    if not t.strip(): erro(f"não consegui ler texto de {p.name} — passe o .md equivalente do entregável", 2)
    return t

def conferir(texto: str) -> dict:
    orig = texto.replace("*", "").replace("\u00a0", " ").replace("\\.", "."); T = plano(orig); nomes, siglas = _tabelas()
    ligadas, soltas = dispositivos(orig, T, nomes, siglas); achadas, soltas_s = sumulas_citadas(orig, T)
    cits = conferir_dispositivos(ligadas) + conferir_sumulas(achadas); por = {}
    for c in cits: c["linhas"] = sorted(set(c["linhas"])); por[c["status"]] = por.get(c["status"], 0) + 1
    cits.sort(key=lambda c: (c["linhas"][0], c["citacao"]))
    return {"total": len(cits), "por_status": por, "bloqueantes": sum(1 for c in cits if c["bloqueia"]), "citacoes": cits, "nao_classificadas": soltas + soltas_s,
            "retrato_legislacao": LEG.catalogo_leg().get("retrato", "?"), "retrato_sumulas": SUM.data_retrato() if (SUM.VENDOR_SUMULAS / "INDEX.md").exists() else None,
            "limites": LIMITES}

def cmd_conferir(a, root: Path):
    LEG.catalogo_leg(); p = Path(a.arquivo).expanduser(); r = conferir(ler_peca(p)); r = dict(arquivo=p.name, base_legislacao=LEG.VENDOR_LEG.as_posix(), **r)
    r["resultado"] = "AJUSTAR" if r["bloqueantes"] else "SEM BLOQUEIO"
    if a.json: print(json.dumps(r, ensure_ascii=False, indent=2)); sys.exit(1 if r["bloqueantes"] else 0)
    print(f"CONFERÊNCIA DE CITAÇÕES — {p.name} · legislação: retrato de {r['retrato_legislacao']} · súmulas: retrato de {r['retrato_sumulas'] or 'ausente'}")
    print(f"BASE: os arquivos e linhas abaixo ficam em {r['base_legislacao']}/")
    if not r["citacoes"] and not r["nao_classificadas"]: print("nenhuma citação de artigo, súmula ou tema reconhecida no texto.")
    for c in r["citacoes"]:
        ls = ", ".join(map(str, c["linhas"][:6])) + ("…" if len(c["linhas"]) > 6 else "")
        print(f"{'✗' if c['bloqueia'] else '·'} linha {ls} · {c['citacao']} → {c['status']}" + (" [BLOQUEIA]" if c["bloqueia"] else "")); print(f"    {c['detalhe']}")
        for av in c["avisos"]: print(f"    aviso: {av}")
    if r["nao_classificadas"]:
        print(f"NÃO CLASSIFICADAS ({len(r['nao_classificadas'])}) — não é erro; conferir à mão:")
        for s in r["nao_classificadas"][:40]: print(f"  · linha {s['linha']} · {s['citacao'][:90]} — {s['motivo']}")
    print("RESUMO: " + (" · ".join(f"{k} {v}" for k, v in sorted(r["por_status"].items())) or "0 citação conferida") + f" · não classificadas {len(r['nao_classificadas'])}")
    print("LIMITES: " + " ".join(LIMITES))
    if r["bloqueantes"]: print(f"RESULTADO: AJUSTAR — {r['bloqueantes']} citação(ões) bloqueante(s) (✗ acima)."); sys.exit(1)
    print("RESULTADO: SEM BLOQUEIO — nenhuma citação inexistente em norma da base nem súmula cancelada citada como vigente. A conferência na fonte oficial continua obrigatória.")

def main():
    comum = argparse.ArgumentParser(add_help=False); comum.add_argument("--raiz", default=argparse.SUPPRESS)
    ap = argparse.ArgumentParser(description=__doc__.split("Uso:")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raiz"); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("conferir", parents=[comum], help="confere as citações de um entregável (.md, .txt, .docx)"); s.add_argument("arquivo"); s.add_argument("--json", action="store_true"); s.set_defaults(fn=cmd_conferir)
    try: a = ap.parse_args()
    except SystemExit as e: sys.exit(2 if e.code not in (0, None) else 0)
    a.fn(a, raiz(getattr(a, "raiz", None)))

if __name__ == "__main__":
    main()
