# 045 — Conteúdo editorial: explorações guiadas servidas pela API
Status: in progress | Contrato: v1.17 (CR-019) | Web: atlas-web/specs/045-editorial-explorations.md | Plano: `../../docs/plano-evolucao.md` §2.3, Fase 3

## Por quê
As explorações guiadas (web specs 044) vivem em `web/src/lib/explorations.ts`. O plano pede conteúdo editorial próprio, com fonte por
seção, servido pela API para alimentar explorações, painéis, glossário e, depois, a IA contextual (§2.2): a IA precisa do mesmo texto e
das mesmas fontes que o visitante vê.

## Dados
- Curadoria em `content/explorations/<id>.yaml`, importada por `import-content` (único escritor, uma transação). Mesmo processo do
  glossário: texto escrito por humano ou agente, revisão humana antes de publicar.
- Cada seção de texto tem `source_ids` (tabela `sources`); uma seção sem fonte é recusada pelo importador (nada é publicado sem fonte).
- Fontes já usadas e lidas (2026-12-02): Wikipédia (CC BY-SA 4.0, citação por link), Avalon Project (texto em domínio público),
  Office of the Historian (domínio público, governo dos EUA), Banco Mundial (CC BY 4.0). OpenStax e FRUS (plano §2.3): ler termos antes.

## Contract delta (CR-019, aditivo)
```
ExplorationSummary { id: string, question: string }
ExplorationSection { text: string, source_ids: string[] }          // plano §2.3: fonte por seção
ExplorationStep {
  title: string,
  year: int|null,                     // null = presente
  entity: string|null,                // passado: `name_en` da entidade no retrato (Cliopatria)
  layer: "content"|"regime"|"flags"|"geoguessr"|"ranking"|null,     // presente
  rank: string|null,                  // id de GET /v1/indicators, quando layer = "ranking"
  country: string|null,               // presente: iso2 aberto no painel
  view: { lat: float, lng: float, altitude: float },
  sections: ExplorationSection[],
  look: string                        // o que observar no mapa
}
Exploration { id: string, question: string, steps: ExplorationStep[], sources: Source[], updated_at: string }
GET /v1/explorations          -> { items: ExplorationSummary[] }
GET /v1/explorations/{id}     -> Exploration        // id desconhecido -> 404
```

## Design
Migração aditiva (`explorations`, `exploration_steps` com JSONB das seções); `importer/content.py` valida: anos de passado existem em
`snapshots`, `rank` existe em `indicator_defs`, `country` existe em `polities`, toda seção tem fonte. ETag pelo `data_version` (parte
"content", já existente).

## Tarefas
- [ ] CR-019 aplicada pelo dono no `CONTRACT.md` dos dois repos
- [ ] migração + modelos + importador com as validações acima + testes
- [ ] rotas + testes (404, ETag)
- [ ] `content/explorations/europa-1914.yaml` e `economia-petroleo.yaml` (texto atual do web, revisão humana)

## Decisões abertas
- Quem revisa o texto antes de publicar (hoje: rascunho do agente, conferido nas fontes).
- Se o glossário (`glossary.yaml`) passa a usar o mesmo formato de seções com fonte.
