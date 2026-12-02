# 046 — Comércio por parceiro: o que um país vende para outro
Status: done local (deploy pendente) | Contrato: v1.18 (CR-020) | Web: atlas-web/specs/046-trade-by-partner.md | Plano: §2.1 ("O que o Brasil vende para a China?")

## Por quê
A pergunta do plano não tem resposta com os dados atuais: `GET /v1/countries/{iso2}/trade` traz os principais produtos e os principais
parceiros **separados** (spec 029). Sem produto por parceiro, qualquer resposta seria inventada.

## Dados
BACI (CEPII), a mesma base da spec 029 (licença Etalab 2.0, já lida e citada na 029; versão 202601, HS22). O BACI já é por exportador ×
importador × produto: o ETL atual agrega por país; aqui ele guarda também, para os 10 maiores parceiros de cada país, os 10 maiores
produtos em cada sentido. Ordem de grandeza: 197 × 10 × 2 × 10 ≈ 40 mil linhas. Nada novo é coletado.

## Contract delta (CR-020, aditivo)
```
PartnerTrade {
  iso2: string, partner: string, year: int,
  exports_usd: float|null, imports_usd: float|null,        // iso2 -> partner, partner -> iso2
  top_exports: TradeProduct[], top_imports: TradeProduct[],  // mesmo TradeProduct da spec 029 (hs, label, value_usd, share)
  sources: Source[]
}
GET /v1/countries/{iso2}/trade/{partner} -> PartnerTrade
    `partner` fora dos 10 maiores parceiros de `iso2` -> 404 (o recorte é declarado, não "zero comércio").
```

## Design
`etl baci` grava `partners` em `data_out/trade.json`; `import-trade` preenche `country_partner_trade` (migração aditiva). Web: no painel,
clicar num parceiro da legenda do comércio abre o que vai e vem com ele; exploração guiada "O que o Brasil vende para a China?" lendo os
números da API na hora (o texto não cita números).

## Tarefas
- [x] CR-020 aplicada (contrato v1.18)
- [x] ETL (segunda passada no CSV, ~6 mil fluxos, +~10 s) + migração 0027 + importador + rota + testes
- [x] web: detalhe do parceiro + exploração guiada `brasil-china` (content/explorations.yaml)
- [ ] produção: deploy + `import-trade` + `import-content` (precisa da URL do banco de produção)

## Decisões abertas
- Recorte de 10 parceiros × 10 produtos (tamanho × cobertura).
