# 047 — História da bandeira
Status: in progress (API pronta, PR aberto) | Contrato: v1.19 (CR-021) | Web: geo/specs/047-flag-history.md (a criar) | Plano: PLAN.md B9 (onda 4)

## Por quê
O painel mostra só a bandeira atual (`flag_url`). B9: a sequência de bandeiras que o país já teve, com período e imagem.

## Dados (fonte, licença lida e citada)
**Wikidata, propriedade P41 (flag image) com qualificadores P580 (início) e P582 (fim).** Licença lida em 2026-12-04
(https://www.wikidata.org/wiki/Wikidata:Licensing): "All structured data (i.e. the main, Property, Lexeme, and EntitySchema namespaces)
is released into the public domain under Creative Commons Zero." Fonte registrada como `wikidata-flags`, licença "CC0 1.0".
Consulta gentil: lotes de 50 países, 1 s entre consultas, cache em `etl_cache/wikidata/flags/`, retomável; User-Agent genérico `atlas-etl/1.0`
(decisão do dono: sem contato no UA; o WDQS responde 429 a requisições só com `Accept` e sem `Accept-Encoding`, então o ETL manda os dois).

**Imagens: Wikimedia Commons, licença POR ARQUIVO.** Lido em 2026-12-04 (https://commons.wikimedia.org/wiki/Commons:Licensing):
"The license that applies to an image or media file must be indicated clearly on the file description page using a copyright tag" e
"Commons also allows works that are not protected by copyright (i.e. works in the public domain)". Ou seja, a maioria das bandeiras é
domínio público (simplicidade/antiguidade/`{{PD-shape}}`), mas cada arquivo tem a sua marca. **A API NÃO afirma licença de arquivo nenhum**
(nenhuma chamada à API do Commons, nenhum metadado de licença copiado): devolve a URL do arquivo e o link da página do arquivo.
Fonte `commons-flags`, licença "varies per file: see commons_page_url".
**Como o cliente credita:** mostrar "Imagem: Wikimedia Commons" com link para `commons_page_url` (a página traz autor e licença do arquivo).

### Cobertura (amostra de 10 países, 2026-12-04, consulta real)
56 bandeiras; 10/10 países têm P41; **9/10 têm ≥2 bandeiras com data** (BR 5 datadas, RU 6, DE, ES, IR, ZA, IN, EG, FR; TR tem uma só, sem data);
51/56 bandeiras têm início e/ou fim. Sem data no Wikidata = sem data aqui (`start_year`/`end_year` null), nunca inferida:
BR 1822-1853 e 1853-1889 ficam sem período (só o título do arquivo as situa), TR e EG 1922-1958 idem.
Precisão do Wikidata (9/10/11 = ano/mês/dia -> `exact`; 8 -> `decade`; 7 -> `century`; mais grosseira que século = sem data).
Limites conhecidos: P41 também traz bandeiras não nacionais (estandarte real, "Red Ensign", bandeira mercante); o Wikidata às vezes
aponta o mesmo arquivo atual para um período antigo (RU 1896-1918 usa `Flag of Russia.svg`); itens "bandeira de X" (P1001) foram
avaliados e descartados: quase não têm data nem imagem própria. Não corrigimos o Wikidata: mostramos o que ele diz.

## Contract delta (CR-021, aditivo)
```
FlagPeriod { label: string /* legenda pt (P2096) se existir, senão o título do arquivo no Commons */,
             start_year: int|null, start_precision: Precision|null, end_year: int|null, end_precision: Precision|null,
             image_url: string /* https://commons.wikimedia.org/wiki/Special:FilePath/<arquivo>; ?width=640 dá miniatura PNG */,
             commons_page_url: string /* página do arquivo: licença e autor DAQUELE arquivo */ }
CountryFlags { items: FlagPeriod[] /* com data por start_year, depois as sem data */, sources: Source[] }
GET /v1/countries/{iso2}/flags -> CountryFlags    iso2 desconhecido -> 404; país sem dado -> { items: [], sources: [] }
```
`end_year` null com `start_year` preenchido = ainda em uso (segundo o Wikidata).

## Design
`etl flag-history [ISO2...]` grava `data_out/flag_history.json`; `import-flag-history` reconstrói só `flag_history` (migração 0028, aditiva)
e as duas linhas de fonte; sobe `data_version` "flag_history". Rota `GET /v1/countries/{iso2}/flags` somente leitura.

## Tarefas
- [x] spec, migração 0028, ETL, importador, rota, tipos, testes sem rede (fixture gravada), CR-021, openapi
- [x] ETL rodado na amostra de 10 países contra o banco local
- [ ] dono cola CR-021 no CONTRACT.md (os dois repos); web (linha do tempo de bandeiras no painel)
- [ ] produção: deploy + `etl flag-history` completo + `import-flag-history`
