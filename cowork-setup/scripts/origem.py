#!/usr/bin/env python3
"""Origem: traz para a pasta NOVA (limpa, onde a sessão está aberta) o conteúdo da pasta que o advogado usa hoje.
Só COPIA; nunca grava, move nem apaga nada na pasta de origem. A original intacta é o backup.
Uso:
  python3 origem.py medir "<pasta que você usa hoje>"    só conta: quantos arquivos e quanto ocupa (para confirmar antes de copiar)
  python3 origem.py copiar "<pasta que você usa hoje>"   copia tudo para a raiz desta pasta e prova a cópia; se faltou arquivo,
                                                         rodar de novo com a mesma pasta traz só o que falta
  python3 origem.py declarar "<nome da pasta original>"  o advogado copiou o conteúdo à mão; a original segue intacta em outro lugar
  python3 origem.py achatar                              a pasta antiga veio inteira para dentro desta (um nível abaixo): sobe o conteúdo
  python3 origem.py mostrar                              diz de onde veio o conteúdo desta pasta e o que não veio
Depois: censo.py de novo (o modo vira MIGRAR) e a trilha de migração roda sobre a cópia.
Em _sistema/origem.json fica só o NOME da pasta de origem, nunca o caminho da máquina.
Não vêm, em nenhum caso: .claude e .codex (configuração do programa na pasta antiga), .git, lixo do sistema e o _sistema de um censo antigo."""
from __future__ import annotations
import argparse, shutil, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cwos import *

SOBRAS = {".DS_Store", "desktop.ini", "Icon\r", "__pycache__", ".Trash"}     # lixo do sistema
CONFIG = {".claude", ".codex", ".git"}                                         # do programa ou da máquina, não do escritório
FORA = SOBRAS | CONFIG

def marca(root: Path) -> Path:
    return root / "_sistema" / "origem.json"

def conteudo(root: Path) -> list[Path]:
    """O que há na raiz além do que o programa e o plugin criam sozinhos."""
    return [f for f in sorted(root.iterdir()) if f.name not in FORA and f.name != "_sistema"]

def arquivos(base: Path, raiz_sem_sistema: bool = True) -> list[Path]:
    out = []
    for f in sorted(base.rglob("*")):
        partes = f.relative_to(base).parts
        if any(p in FORA for p in partes) or (raiz_sem_sistema and partes[0] == "_sistema"): continue
        if f.is_file() or f.is_symlink(): out.append(f)
    return out

def parar(msg: str, cod: int = 2):
    print("PARADO: " + msg); sys.exit(cod)

def tamanho(n: int) -> str:
    for u in ("bytes", "KB", "MB", "GB"):
        if n < 1024 or u == "GB": return f"{n:.0f} {u}" if u == "bytes" else f"{n:.1f} {u}"
        n /= 1024

def conferir_origem(root: Path, origem: Path) -> Path:
    try:
        origem = origem.expanduser().resolve()
    except OSError:
        parar("não consegui ler esse caminho.")
    if not origem.is_dir():
        parar(f"não achei a pasta `{origem.name}`, ou este programa não tem acesso a ela. Duas saídas: dê acesso à pasta nesta sessão e tente de novo; "
              "ou copie você o CONTEÚDO dela para dentro desta pasta nova (copiar, não mover; a original fica onde está) e rode `origem.py declarar \"<nome da pasta original>\"`.")
    if origem == root: parar("essa é a própria pasta nova. Informe a pasta que você usa hoje.")
    if root in origem.parents: parar("essa pasta está dentro da pasta nova. Rode `origem.py achatar`.")
    if origem in root.parents: parar("a pasta nova foi criada DENTRO da pasta antiga. Crie a pasta nova fora dela (ao lado) e abra a sessão lá.")
    if origem == Path.home().resolve() or origem.parent == origem:
        parar("isso é a pasta pessoal inteira (ou o disco), não uma pasta de trabalho. Informe a pasta que você abre no Claude para trabalhar.")
    if bancada_iapx(origem): parar(aviso_iapx(), 3)
    if ler(origem / "_sistema" / "versao").strip():
        parar(f"a pasta `{origem.name}` já está organizada pelo cowork-setup. Abra a sessão NELA e rode o setup: ele oferece auditar ou atualizar. Não precisa de pasta nova.")
    return origem

def listar(origem: Path) -> list[Path]:
    try:
        return arquivos(origem)
    except OSError as e:
        parar(f"não consegui listar a pasta `{origem.name}` ({type(e).__name__}). Se ela está na nuvem (iCloud, Drive, OneDrive), marque \"manter baixado\" e tente de novo.")

def config_antiga(origem: Path) -> list[str]:
    return sorted(f.name for f in origem.iterdir() if f.name in CONFIG)

def medir(root: Path, origem: Path) -> int:
    origem = conferir_origem(root, origem); fontes = listar(origem); bts = 0
    for f in fontes:
        try: bts += f.stat().st_size
        except OSError: pass
    print(f"=== ORIGEM · `{origem.name}` (só contagem; nada foi copiado) ===")
    print(f"{len(fontes)} arquivo(s), {tamanho(bts)}")
    topo = {}
    for f in fontes:
        k = f.relative_to(origem).parts[0] if len(f.relative_to(origem).parts) > 1 else "(arquivos na raiz)"
        topo[k] = topo.get(k, 0) + 1
    for k, v in sorted(topo.items(), key=lambda x: -x[1])[:12]: print(f"  - {k}: {v}")
    if config_antiga(origem): print("não vêm na cópia (configuração do programa na pasta antiga): " + ", ".join(config_antiga(origem)))
    print("Confirme com o advogado que é esta a pasta e este o volume antes de `origem.py copiar`.")
    return 0

def copiar(root: Path, origem: Path) -> int:
    if ler(root / "_sistema" / "versao").strip():
        parar("esta pasta já está organizada. Para trazer modelos de outra pasta use `modelos.py importar <pasta>`; a organização se confere com auditar.")
    origem = conferir_origem(root, origem); ant = ler_json(marca(root)) or {}
    retomada = bool(ant) and ant.get("modo") == "copia" and not ant.get("completa", True) and ant.get("pasta") == origem.name
    if conteudo(root) and not retomada:
        parar("esta pasta já tem conteúdo (" + ", ".join(f.name for f in conteudo(root)[:6]) + "). A cópia só entra em pasta nova e vazia: "
              "crie uma pasta limpa, abra a sessão nela e rode o setup de novo.")
    fontes = listar(origem)
    if not fontes: parar(f"a pasta `{origem.name}` está vazia. Então esta é uma bancada nova: siga sem cópia.")
    n = ja = bts = 0; falhas = []
    for f in fontes:
        dst = root / f.relative_to(origem)
        try:
            if f.is_symlink() and not f.exists(): falhas.append((f, "atalho quebrado")); continue
            tam = f.stat().st_size
            if dst.is_file() and dst.stat().st_size == tam and assinatura(dst) == assinatura(f): ja += 1; bts += tam; continue   # retomada
            dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(f, dst)
            if dst.stat().st_size != tam: falhas.append((f, "tamanho diferente depois da cópia")); continue
            n += 1; bts += tam
        except OSError as e:
            falhas.append((f, type(e).__name__))
    for d in sorted(p for p in origem.rglob("*") if p.is_dir()):
        partes = d.relative_to(origem).parts
        if any(x in FORA for x in partes) or partes[0] == "_sistema": continue
        (root / d.relative_to(origem)).mkdir(parents=True, exist_ok=True)   # pasta vazia também vem (casos/ de motor, entrada/)
    fora = config_antiga(origem)
    gravar_json(marca(root), {"pasta": origem.name, "data": agora(), "modo": "copia", "completa": not falhas, "arquivos": n + ja, "bytes": bts,
                              "nao_copiados": [str(f.relative_to(origem)) for f, _ in falhas], "deixados_de_fora": fora})
    print(f"=== ORIGEM · cópia de `{origem.name}` para esta pasta" + (" (retomada)" if retomada else "") + " ===")
    print(f"copiados agora: {n} · já estavam: {ja} · total aqui: {n + ja} arquivo(s), {tamanho(bts)} · na origem: {len(fontes)} arquivo(s)")
    if fora: print("não vieram (configuração do programa na pasta antiga, não é do escritório): " + ", ".join(fora))
    if falhas:
        print(f"prova de cópia: {len(falhas)} arquivo(s) NÃO copiado(s) — cópia INCOMPLETA:")
        for f, motivo in falhas[:40]: print(f"  - {f.relative_to(origem)} ({motivo})")
        print("A origem não foi alterada. Resolva a causa (pasta na nuvem: marque \"manter baixado\") e rode `origem.py copiar` de novo com a MESMA pasta: "
              "ele traz só o que falta. Não planeje nem aplique antes de a prova dar 0.")
        return 1
    print(f"prova de cópia: 0 arquivo(s) faltando ✓ · a pasta `{origem.name}` não foi alterada e fica como backup")
    print("Próximo: censo.py (o modo passa a MIGRAR) e a migração roda aqui, sobre a cópia.")
    return 0

def declarar(root: Path, nome: str) -> int:
    if ler(root / "_sistema" / "versao").strip(): parar("esta pasta já está organizada.")
    if not conteudo(root): parar("esta pasta está vazia: copie antes o conteúdo da pasta antiga para cá, ou use `origem.py copiar <pasta>`.")
    if pasta_aninhada(root): parar("a pasta antiga veio inteira para dentro desta, um nível abaixo. Rode antes `origem.py achatar`.")
    nome = Path(nome.strip().rstrip("/\\")).name or nome.strip()   # só o nome; caminho de máquina não entra na bancada
    gravar_json(marca(root), {"pasta": nome, "data": agora(), "modo": "manual", "completa": True, "arquivos": len(arquivos(root)), "bytes": None,
                              "nao_copiados": [], "deixados_de_fora": []})
    print(f"registrado: o conteúdo veio de `{nome}`, copiado à mão; a original fica como backup. Próximo: censo.py.")
    return 0

def achatar(root: Path) -> int:
    if ler(root / "_sistema" / "versao").strip(): parar("esta pasta já está organizada.")
    d = pasta_aninhada(root)
    if not d: parar("não há o que subir: a raiz não tem uma pasta única com o conteúdo de bancada dentro.")
    filhos = sorted(d.iterdir())
    choque = [f.name for f in filhos if f.name not in FORA and (root / f.name).exists()]
    if choque: parar("já existe na raiz: " + ", ".join(choque) + ". Nada foi movido.")
    n = 0; guardados = []
    for f in filhos:
        if f.name in SOBRAS:
            shutil.rmtree(f) if f.is_dir() else f.unlink(); continue          # lixo do sistema, numa cópia
        if f.name in CONFIG or f.name == "_sistema":                         # configuração da pasta antiga não vira a desta
            g = root / "_sistema" / "config-antiga"; g.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(g / f.name.lstrip("."))); guardados.append(f.name); continue
        shutil.move(str(f), str(root / f.name)); n += 1
    d.rmdir()
    print(f"subidos {n} item(ns) de `{d.name}/` para a raiz desta pasta (só aqui dentro; a original não foi tocada).")
    if guardados: print("guardados em _sistema/config-antiga/, sem valer aqui: " + ", ".join(guardados))
    print("Próximo: `origem.py declarar \"<nome da pasta original>\"` e censo.py.")
    return 0

def mostrar(root: Path) -> int:
    o = ler_json(marca(root))
    if not o: print("(sem registro de origem: esta pasta não nasceu de cópia)"); return 0
    print(f"conteúdo vindo de `{o['pasta']}` em {o['data']} ({'cópia pelo plugin' if o.get('modo') == 'copia' else 'cópia à mão'}) · {o.get('arquivos')} arquivo(s)"
          + ("" if o.get("completa", True) else " · INCOMPLETA"))
    if o.get("nao_copiados"): print("não copiados: " + ", ".join(o["nao_copiados"][:20]))
    if o.get("deixados_de_fora"): print("não vieram (configuração do programa na pasta antiga): " + ", ".join(o["deixados_de_fora"]))
    return 0

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("acao", choices=["medir", "copiar", "declarar", "achatar", "mostrar"]); ap.add_argument("arg", nargs="?")
    ap.add_argument("--raiz"); a = ap.parse_args(); root = raiz(a.raiz)
    if a.acao in ("medir", "copiar", "declarar") and not a.arg: print(f"uso: origem.py {a.acao} \"<pasta>\""); sys.exit(2)
    sys.exit({"medir": lambda: medir(root, Path(a.arg)), "copiar": lambda: copiar(root, Path(a.arg)), "declarar": lambda: declarar(root, a.arg),
              "achatar": lambda: achatar(root), "mostrar": lambda: mostrar(root)}[a.acao]())

if __name__ == "__main__":
    main()
