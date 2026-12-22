# Auditoria de Duplicidade de Produtos

Ferramenta em Python que lê produtos exportados de um ERP em CSV e aponta cadastros que podem representar a mesma peça. O resultado é uma planilha Excel para revisão manual.

O programa **não altera o ERP** e não decide nada sozinho: ele só sugere pares suspeitos e explica o motivo de cada um.

## Como funciona

1. Lê um ou mais arquivos CSV.
2. Padroniza nomes, abreviações, referências e estoques.
3. Seleciona pares candidatos da mesma categoria, por referência, marca ou aplicação.
4. Calcula um score de 0 a 100 e descarta os pares abaixo de 40.
5. Gera o Excel, com os pares que têm estoque positivo e negativo no topo.

## Estado do projeto

| Parte | Situação |
|---|---|
| Leitura de CSV | Pronta |
| Normalização | Pronta |
| Agrupamento e score | Pronta, com as limitações abaixo |
| Exportação para Excel | Pronta |
| Leitor de PDF | **Não implementado** |
| Histórico de decisões | **Não implementado** (`historico/decisoes.json` está vazio e não é usado) |
| Testes | Parciais |

Dos casos de teste previstos na documentação, não há testes específicos para T02 e T03 (nomes parecidos) nem para T07 e T08 (PDF).

A documentação em `docs/` descreve o projeto completo, incluindo partes que ainda não existem.

### Problemas conhecidos

Identificados por leitura do código e ainda não corrigidos:

- **Pares que podem ser perdidos:** referências truncadas ou parecidas só são comparadas quando a categoria e a primeira palavra relevante do nome coincidem, junto com a marca ou a aplicação. Marcas e aplicações genéricas não contam.
- **Categorias compatíveis:** categorias diferentes nunca são comparadas, mesmo as listadas em `config/categorias_compativeis.json`.
- **Lado e posição da peça:** direito e esquerdo, ou dianteiro e traseiro, não impedem que duas peças sejam apontadas como suspeitas.
- **Abreviação `DIR`:** é sempre trocada por `DIRECAO`, mesmo quando significa "direito".
- **Números com ponto:** `1.000` é lido como 1, não como mil. Use vírgula para decimais e não use separador de milhar.
- **Nomes no relatório:** nomes e referências aparecem padronizados, não como estão no ERP.

## Instalação

O projeto foi desenvolvido com Python 3.12. Na pasta do projeto, no Linux ou macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

No Windows, ative o ambiente com `.venv\Scripts\activate`.

## Como rodar com o exemplo

Execute na pasta raiz do projeto, com o ambiente ativado:

```bash
python main.py exemplos/produtos_exemplo.csv
```

O relatório é salvo em `saida/relatorio_AAAAMMDD_HHMMSS.xlsx`. Para usar outra pasta, acrescente `--saida caminho/da/pasta`. Também é possível informar vários CSVs no mesmo comando.

### O que esperar

O exemplo tem 15 produtos fictícios. Com o arquivo de exemplo, aparecem 5 pares:

| Códigos | Caso | Score | Estoque positivo e negativo |
|---|---|---|---|
| 1009 e 1010 | Referência idêntica entre a principal e uma secundária | 95 | Sim |
| 1001 e 1002 | Referência idêntica, escrita com e sem traço | 90 | Sim |
| 1005 e 1006 | Mesmos caracteres na referência, em outra ordem | 85 | Sim |
| 1007 e 1008 | Referência idêntica, marcas e aplicações diferentes | 80 | Não |
| 1003 e 1004 | Referência truncada | 80 | Não |

Os códigos 1011 e 1012 têm a mesma referência, mas não devem formar par porque são de categorias diferentes. Os códigos 1013 a 1015 não têm equivalente.

## Formato do CSV

- Separador: ponto e vírgula (`;`)
- Codificação: Latin-1
- Colunas principais: `CODIGO`, `DESCRICAO`, `REFERENCIA`, `CATEGORIA`, `GENERO`, `MARCA` e `QUANTIDADE`
- Colunas opcionais: `TAMANHO`, `COR` ou `UNIDADE` (unidade do produto), `EAN` e `QTD_AVARIAS`

Na base de origem, `GENERO` indica a aplicação ou o modelo do veículo. Várias referências no mesmo produto são separadas por `/`.

## Testes

```bash
python -m unittest discover -s tests
```

## Dados reais

Não envie exportações do ERP nem relatórios ao repositório. O `.gitignore` bloqueia `dados/`, `saida/` e arquivos `.csv`, `.xlsx` e `.pdf`. A única exceção é `exemplos/produtos_exemplo.csv`, que contém apenas dados fictícios.

## Estrutura

```
config/         abreviações e compatibilidade de categorias
docs/           documentação completa
exemplos/       CSV fictício para teste
exportacao/     geração do Excel
historico/      reservado para o histórico de decisões
ingestao/       leitura de CSV
processamento/  normalização, agrupamento e score
tests/          testes automatizados
main.py         ponto de entrada
```
