# knowledge/legislacao/ — normas por tema, com data da consulta

**Base embarcada no plugin (nada copiado nesta pasta):** a Constituição, os códigos e as leis federais mais usadas (CC, CPC, CDC, CLT, CTN…) são lidos sob demanda: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/legislacao.py" artigo cc 927` · `buscar <termos> [--norma cdc] [--area consumidor]` · `normas` · `status`. Retrato datado: conferir o artigo no Planalto (link que o comando mostra) antes de citar.

`legislacao/<tema>/` — o que o escritório guardar além disso: texto compilado da norma (copiado da fonte oficial: Planalto, Diário Oficial, site do órgão), mapa de artigos e anotações. Cada arquivo diz **de onde veio e em que data** foi conferido; norma revogada vai para `legislacao/<tema>/nao-vigente/`.

Nível 1 = texto oficial conferido na data indicada · nível 2 = transcrição sem fonte conferida (`[VALIDAR]`). Vale a norma **do ano do fato gerador**. Índice: `INDEX.md` (`/jurisprudencia indexar`).
