# Auditoria de Duplicidade de Produtos

**Encontra, em uma exportação de ERP, cadastros diferentes que podem ser a mesma peça.**

`Python` · `pandas` · `rapidfuzz` · saída em Excel · 13 testes automatizados

## O problema

Quando a mesma peça é cadastrada duas vezes, o estoque se divide: um código pode ficar negativo enquanto o outro mostra saldo. Procurar esses casos manualmente em milhares de itens é lento e sujeito a erro.

## A solução

A ferramenta lê o CSV exportado do ERP, compara os cadastros e gera uma planilha com os pares suspeitos para revisão:

- **pontua cada par de 0 a 100** e explica o motivo;
- **coloca no topo** os pares com estoque positivo em um código e negativo no outro;
- reconhece referências escritas com ou sem traço, truncadas ou em outra ordem;
- **não altera o ERP**: a decisão final é sempre de uma pessoa.

## Resultado com o exemplo

O arquivo de exemplo tem 15 produtos fictícios e gera 5 pares:

| Códigos | O que foi detectado | Score | Estoque positivo e negativo |
|---|---|---|---|
| 1009 e 1010 | Referência principal igual a uma secundária | 95 | Sim |
| 1001 e 1002 | Mesma referência, com e sem traço | 90 | Sim |
| 1005 e 1006 | Mesmos caracteres em outra ordem | 85 | Sim |
| 1007 e 1008 | Mesma referência, marcas e aplicações diferentes | 80 | Não |
| 1003 e 1004 | Referência truncada | 80 | Não |

## Como testar

Desenvolvido com Python 3.12. No Linux ou macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py exemplos/produtos_exemplo.csv
```

No Windows, ative o ambiente com `.venv\Scripts\activate`.

O relatório é salvo em `saida/`. Para rodar os testes:

```bash
python -m unittest discover -s tests
```

## Como funciona

1. **Leitura** de um ou mais arquivos CSV.
2. **Normalização** de nomes, abreviações, referências e estoques.
3. **Seleção** de pares da mesma categoria, por referência, marca ou aplicação.
4. **Pontuação** de cada par; abaixo de 40 é descartado.
5. **Exportação** para Excel.

## Meu papel

Defini e documentei as regras de identificação, construí a ferramenta e refinei com o Codex, revisei os resultados e testei com dados reais, que não estão neste repositório.

## Limitações conhecidas

- Categorias diferentes nunca são comparadas, mesmo as listadas como compatíveis.
- As equivalências de categoria ainda não têm efeito no agrupamento.
- Referências truncadas ou parecidas exigem mesma categoria, mesma primeira palavra relevante e mesma marca ou aplicação.
- Se o nome começa repetindo a categoria, apenas a marca é considerada nessa comparação.
- Referência principal igual à secundária de outro produto não é detectada quando marca e aplicação diferem.
- Lado e posição (direito/esquerdo, dianteiro/traseiro) não separam peças.
- `DIR` é sempre lido como `DIRECAO`.
- `1.000` é lido como 1; use vírgula para decimais e nenhum separador de milhar.
- O relatório mostra nomes e referências já padronizados.
- Leitura de PDF e histórico de decisões ainda não foram implementados.

## Formato do CSV

Separador `;` e codificação Latin-1.

- **Principais:** `CODIGO`, `DESCRICAO`, `REFERENCIA`, `CATEGORIA`, `GENERO` (aplicação ou modelo do veículo), `MARCA`, `QUANTIDADE`
- **Opcionais:** `TAMANHO`, `COR` ou `UNIDADE`, `EAN`, `QTD_AVARIAS`

Várias referências no mesmo produto são separadas por `/`.

## Privacidade

Exportações e relatórios reais não entram no repositório. O CSV de exemplo contém apenas dados fictícios.
