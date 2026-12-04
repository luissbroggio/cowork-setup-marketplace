---
name: jurisprudencia
description: "Bases de citação da bancada, sempre com nível — jurisprudência (pesquisa no Jus IA por área e situação de uso, decisões próprias dos casos), súmulas e precedentes qualificados embarcados no plugin, doutrina (autor, obra, página), legislação embarcada no plugin (Constituição, códigos e leis federais, consulta por artigo) e por tema, e conferência das citações de uma peça. Use quando o advogado disser $jurisprudencia, \"pesquisa jurisprudência sobre X\", \"tem súmula sobre\", \"o que diz o art. X\", \"confere as citações\", \"monta meu banco\", \"guarda essa sentença\", \"doutrina sobre\", \"guarda essa lei\"."
metadata:
  short-description: "Bases de citação da bancada, sempre com nível"
---

> **Codex.** Versão para o Codex da skill `jurisprudencia` do plugin `cowork-setup` v1.1.12 — gerada do mesmo texto da versão do Claude (não editar).
> - **`<plugin>`** = a pasta do plugin: `../../..` a partir da pasta deste SKILL.md (a que tem `scripts/`, `espec/` e `templates/`). Use o caminho absoluto dela nos comandos abaixo e rode-os **a partir da raiz da pasta de trabalho** (onde a sessão foi aberta).
> - Comandos da bancada no Codex começam com `$` (`$zeus` · nome completo `$cowork-setup:zeus`); skill de outro plugin: `$<plugin>:<skill>`. Textos da bancada (CLAUDE.md = AGENTS.md, identidade/) escrevem `/x`: leia como `$x`.
> - "Agente `X`" = o subagente `X` desta bancada (`.codex/agents/X.toml`). Ao chamá-lo, passe no pedido o caminho absoluto de `<plugin>` — ele não o recebe sozinho. Sem `.codex/agents/` na pasta (ou o setup avisou que não conseguiu gravá-la — o sandbox do Codex protege `.codex/`): rode `python3 "<plugin>/scripts/aplicar.py" --agentes-codex` **pedindo execução fora do sandbox** (o Codex mostra o pedido ao advogado; explique em uma linha que é só para gravar os 5 agentes da bancada) e depois abra uma sessão nova; a pasta precisa estar marcada como confiável no Codex para ele ler os agentes.

# $jurisprudencia <carga | buscar "<tema>" [area] | sumulas "<termos>" | lei <norma> <artigo> | lei "<termos>" | conferir <peça> | propria <arquivo> <area> | doutrina "<tema>" [area] | legislacao <arquivo> <tema> | indexar>

**Níveis de citação (valem para tudo):** 1 validado na fonte oficial · 2 indicativo, `[VALIDAR]` antes de citar · 3 não localizado — declarar. Peça com citação sem nível volta (Thor C1).

## Onde vive
- `knowledge/jurisprudencia/jusia/<area>/<tema>/busca-AAAAMMDD-HHMMSS.json` + `.md` — pesquisas pelo Jus IA. Schema `jusia-bank-v1`: `schema_version, fonte, citavel:false, departamento, tema, situacao, query, tribunais, decision_date_min, executado_em, total, itens[{tribunal, numero, tipo, relator, orgao, julgamento, publicacao, ementa, url_oficial}]`. **Nível 2.**
- `knowledge/jurisprudencia/proprias/<area>/` — sentenças e acórdãos dos casos do escritório (cópia + `.md`: processo, órgão, data, o que decidiu, o que ensinou). Nível 1.
- **Súmulas e precedentes qualificados** (STF súmulas, vinculantes e repercussão geral · STJ súmulas, repetitivos e IAC · TST · TJSP · TRT-15 · CJF · FONAJE — ~8.000 verbetes, retrato datado) **vivem no plugin** e são lidos sob demanda, sem copiar nada:
  `python3 "<plugin>/scripts/sumulas.py" buscar <termos> [--tribunal STF|SV|STF-RG|STJ|STJ-TEMAS|TST|TJSP|TRT15|CJF|FONAJE] [--n 10]` · `ver "<id>"` (`"STJ 479"`, `"SV 10"`, `"STF Tema 796"`) · `status`. Nível 1 — **conferir vigência na fonte oficial antes de citar**.
- `knowledge/doutrina/jusia/<area>/<tema>/busca-*.json` + `.md` (schema `jusia-doutrina-v1`: mesmos campos, com `itens[{autor, obra, edicao, ano, pagina, trecho, url}]`) — nível 2 até conferir na obra · `knowledge/doutrina/proprias/<area>/` — trecho de livro/artigo do escritório com autor · obra · edição · ano · página (nível 1).
- **Legislação embarcada** (Constituição, CC, CPC, CDC, CLT, CTN, CP, CPP e as leis federais mais usadas, mais a Lei 10.705/2000-SP — texto compilado, retrato datado) **vive no plugin** e é lida sob demanda, sem copiar nada:
  `python3 "<plugin>/scripts/legislacao.py" artigo <norma> <número>` (norma por apelido, sigla, nome ou número com ou sem ponto: `cc` · `CLT` · `"10.406"` · `"LC 123"`; artigo `927` · `"5º"` · `"1.052"` · `"5-A"`) · `buscar <termos> [--norma cdc] [--area consumidor] [--n 10]` · `normas [--area X]` · `status`. O artigo vem inteiro, com o link do Planalto: **conferir lá antes de citar** (nível 1 só depois de conferido). Número que se repete na norma (CF × ADCT; CLT × decreto-lei que a aprova) volta com **todas** as ocorrências e o contexto de cada uma: escolha a do caso e diga qual é. Norma fora da base → fonte oficial ou `legislacao_search` do Jus IA.
- `knowledge/legislacao/<tema>/` — o que o escritório guardar além disso: texto da norma copiado da fonte oficial, com **de onde veio e em que data** no topo; revogada em `nao-vigente/`. Vale a norma do ano do fato gerador.

## Jus IA (conector)
As ferramentas aparecem como `mcp__<id>__juris_search`, `doutrina_search`, `legislacao_search`. **Ache-as por busca de ferramenta ("juris_search"), nunca por nome fixo.** Sem o conector: "conecte o Jus IA em Configurações → Conectores" e ofereça registrar a pesquisa manual em `pesquisas/` do caso. Sem Jus IA a bancada funciona: súmulas, decisões próprias, doutrina e legislação que o escritório guardar continuam valendo.

## Rotinas
- **carga** — pergunte as áreas (as de `_sistema/areas.json`) e, para cada uma, 3 a 6 *situações de uso* ("prescrição em cobrança", "dano moral por negativação"). Para cada situação: `juris_search` (4 por chamada; varie os termos até ~10 itens úteis), grave `busca-*.json` + `.md` (ementa completa + link oficial + `[VALIDAR]`). Ao fim, `indexar`.
- **buscar "<tema>" [area]** — primeiro `sumulas.py buscar` (verbete encontrado entra primeiro, com `ver "<id>"` para o enunciado exato); depois o Jus IA; grave e indexe. Se for para um caso, também `<projeto>/pesquisas/AAAA-MM-DD-tema.md` com o nível de cada citação.
- **lei <norma> <artigo>** · **lei "<termos>"** — `legislacao.py artigo` ou `legislacao.py buscar`; mostre o artigo com o link do Planalto e o aviso de retrato datado. Nunca transcreva de memória um artigo que a base tem.
- **conferir <peça .md>** — `python3 "<plugin>/scripts/citacoes.py" conferir <arquivo>`: lista cada artigo, súmula e tema citado como LOCALIZADA · NÃO LOCALIZADA · CANCELADA/SUPERADA · NORMA FORA DA BASE · NÃO CLASSIFICADA (exit 1 = há artigo inexistente em norma da base ou súmula cancelada citada como vigente). Confere a existência, não o teor nem inciso e parágrafo; "fora da base" não é erro, é conferir na fonte.
- **propria <arquivo> <area>** — copie a decisão para `proprias/<area>/` com nome em minúsculas, crie o `.md` (processo, órgão, data, decidiu, ensinou; sem dado de terceiro além do necessário) e indexe.
- **doutrina "<tema>" [area]** — `doutrina_search` no Jus IA → grave em `doutrina/jusia/…` (nível 2) — ou registre trecho de obra do escritório em `doutrina/proprias/<area>/` com a página.
- **legislacao <arquivo ou link oficial> <tema>** — guarde o texto em `legislacao/<tema>/` com a fonte e a data no topo; norma revogada → `nao-vigente/`.
- **indexar** — `python3 "<plugin>/scripts/jusia_index.py"` (índices de jurisprudência, doutrina e legislação).

## Regras
Nunca citar item de banco como certo sem nível; o chefe usa nível 2 como `[VALIDAR]`. Validação na fonte oficial → skill de validação do `juris-adv-os`, se instalado; senão, conferência manual registrada em `pesquisas/`. Nomes de arquivo e pasta sempre em minúsculas, hífen, sem acento.

Python: `python3` no macOS/Linux; no Windows, `python` ou `py -3`.
