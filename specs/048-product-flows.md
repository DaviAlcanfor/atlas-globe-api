# 048 — Quem produz o quê: produtos e quem vende para quem
Status: approved (dono: "seguir o plano", 2026-12-04) | Contrato: CR-022 | Web: a criar | Plano: PLAN.md B1/B13/B14 (onda 4)

## Por quê
B14: grafo produto ↔ países. Hoje só se pergunta "o que o país X vende" (spec 029/041/046); falta o inverso: dado um produto
(petróleo, soja, chips), quem exporta, quem importa e quem vende para quem.

## Dados (fonte, licença lida e citada)
BACI (CEPII), a mesma base e o mesmo arquivo em cache das specs 029/041/046: versão 202601, HS22, ano 2024, licença **Etalab 2.0** (lida em
2026-11-16, https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37: reuso, redistribuição e publicação "for commercial or
non-commercial purposes" desde que haja "an acknowledgement of the authorship of the 'Information': its source (at least, the name of the
'Grantor') and the date of the most recent update"). Fonte `baci`, título com "CEPII, BACI (versão 202601, atualizada em 30/01/2026)".
Rótulos: MDIC/Secex, tabela NCM_SH, coluna NO_SH4_POR, licença **CC BY-ND 3.0** (fonte `mdic-sh`): servidos VERBATIM, nunca reescritos.
Nada novo é baixado: `etl product-flows` lê o zip e a tabela já em `etl_cache/` (rode `etl baci` antes se faltar).

## Lista curada (26 produtos, HS4 HS22; cada código conferido no BACI e no NCM_SH)
Energia: 2709 petróleo bruto, 2710 derivados de petróleo, 2711 gás, 2701 carvão. Minérios: 2601 minério de ferro, 2603 minério de cobre,
7403 cobre refinado, 7108 ouro, 7601 alumínio. Agricultura: 1201 soja, 1001 trigo, 1005 milho, 0901 café, 1701 açúcar, 0201 carne bovina
(fresca), 0207 carne de aves, 3102 e 3104 fertilizantes (nitrogenados, potássicos). Tecnologia: 8542 chips, 8517 telefones/redes,
8507 baterias, 8471 computadores, 8802 aeronaves. Indústria: 8703 automóveis, 3004 medicamentos, 7201 ferro-gusa.
Fora de propósito: 2844 (radioativos, sensível) e lítio (2825/2836 são posições químicas amplas, não é "lítio": ambíguo).
Por produto: total mundial (US$), 15 maiores exportadores, 15 maiores importadores (valor e parte do total mundial), 30 maiores fluxos.

## Contract delta (CR-022, aditivo)
Ver `contract/CHANGE_REQUESTS.md` (CR-022): `GET /v1/products` e `GET /v1/products/{hs}` (`ProductDetail`).

## Design
`etl product-flows` (`etl/baci/products.py`): uma passada no CSV de 2024 só para os 26 códigos (~20 s), grava `data_out/product_flows.json`
(~150 KB). Comando separado de `etl baci`: a lista pode mudar sem refazer as tabelas de comércio por país. `import-product-flows`
reconstrói a tabela `product_flows` (migração 0029, aditiva; uma linha por produto, listas em JSONB) e move `data_version`.
Limite conhecido: países sem ISO2 no BACI (Taiwan = "Other Asia, nes", código 490) contam no total mundial mas não aparecem nas listas
(as partes não somam 1). Para chips (8542) isso tira Taiwan do ranking; não inventamos o mapeamento.

## Tarefas
- [x] spec + CR-022
- [x] ETL + migração 0029 + importador + rotas + testes
- [ ] contrato: o dono cola CR-022 (v1.20) nos dois repos
- [ ] web: grafo/arcos (spec nova no geo)
- [ ] produção: deploy + `import-product-flows` (precisa da URL do banco de produção)
