# Documentação do Projeto — Auditoria de Duplicidade, Equivalência e Inconsistência de Produtos

> **Versão:** Revisada e otimizada para leitura por agente de IA  
> **Stack:** Python 3.12 · pandas · openpyxl · rapidfuzz · pdfplumber  
> **Ambiente:** `~/venv-auditoria` (já configurado)  
> **Execução:** local

---

## Índice

1. [Visão geral](#1-visão-geral)
2. [Problema a ser resolvido](#2-problema-a-ser-resolvido)
3. [Objetivo do projeto](#3-objetivo-do-projeto)
4. [Objetivos específicos](#4-objetivos-específicos)
5. [Escopo](#5-escopo)
6. [Usuários e papéis](#6-usuários-e-papéis)
7. [Premissas do projeto](#7-premissas-do-projeto)
8. [Riscos principais](#8-riscos-principais)
9. [Requisitos funcionais](#9-requisitos-funcionais)
10. [Requisitos não funcionais](#10-requisitos-não-funcionais)
11. [Estrutura de dados esperada](#11-estrutura-de-dados-esperada)
12. [Pipeline de processamento](#12-pipeline-de-processamento)
13. [Regras de negócio](#13-regras-de-negócio)
14. [Estratégia de padronização textual](#14-estratégia-de-padronização-textual)
15. [Estratégia de agrupamento](#15-estratégia-de-agrupamento)
16. [Sistema de score e classificação de suspeitos](#16-sistema-de-score-e-classificação-de-suspeitos)
17. [Formato do relatório final](#17-formato-do-relatório-final)
18. [Casos de teste obrigatórios](#18-casos-de-teste-obrigatórios)
19. [Critérios de aceite](#19-critérios-de-aceite)
20. [Decisões de design já tomadas](#20-decisões-de-design-já-tomadas)
21. [Entregáveis da primeira versão](#21-entregáveis-da-primeira-versão)
22. [Fases recomendadas](#22-fases-recomendadas)
23. [Definição de sucesso](#23-definição-de-sucesso)
24. [Conclusão](#24-conclusão)
25. [Lógica de comparação — detalhamento técnico](#25-lógica-de-comparação--detalhamento-técnico)

---

## 1. Visão geral

Este projeto cria uma aplicação **externa ao ERP** para analisar listas filtradas de produtos exportadas em PDF ou CSV, identificar possíveis duplicidades, equivalências de cadastro com nomes diferentes, conflitos de referência e indícios de estoque fragmentado, gerando uma lista de suspeitos para validação manual.

O sistema **não altera o ERP** nesta primeira versão. Ele atua exclusivamente como ferramenta de auditoria e apoio à decisão.

---

## 2. Problema a ser resolvido

O ERP possui inconsistências acumuladas ao longo do tempo:

- Produtos equivalentes cadastrados com nomes diferentes
- Produtos com referências iguais ou muito parecidas
- Estoque distribuído entre cadastros diferentes
- Estoque negativo causado por movimentações em cadastros distintos da mesma peça
- Dificuldade de localizar produtos quando a pesquisa usa apenas parte do nome ou abreviações
- Necessidade de auditar lotes filtrados do ERP, e não a base inteira de uma vez

O problema central não é apenas "duplicidade", mas **reconciliação de produtos e equivalência de cadastro**: descobrir quando dois ou mais registros representam o mesmo item físico, a mesma aplicação, ou uma variação que o negócio trata como equivalente.

---

## 3. Objetivo do projeto

Criar uma aplicação que receba um ou mais arquivos PDF ou CSV contendo listagens filtradas de produtos do ERP, processe os dados, identifique grupos suspeitos de equivalência e gere um relatório detalhado com:

- Códigos dos produtos
- Nomes cadastrados
- Referências
- Categoria, marca e gênero
- Estoque de cada item
- Estoque total do grupo
- Score de suspeita
- Justificativa da suspeita
- Status para revisão manual

---

## 4. Objetivos específicos

1. Receber múltiplos arquivos PDF ou CSV exportados do ERP
2. Extrair os dados de produtos de cada arquivo
3. Estruturar os dados em formato tabular padronizado
4. Normalizar textos e campos comparáveis
5. Unificar os registros extraídos de vários arquivos em uma base única
6. Reduzir o universo de comparação para evitar comparar itens obviamente diferentes
7. Aplicar regras de score para apontar possíveis equivalências
8. Gerar uma lista priorizada de suspeitos
9. Exportar o resultado em Excel para validação do responsável
10. Manter um histórico local de equivalências confirmadas manualmente

---

## 5. Escopo

### 5.1 Dentro do escopo

- Leitura de um ou mais PDFs ou CSVs com listagem de produtos
- Extração de dados em tabela
- Limpeza e padronização de campos
- União de resultados de vários arquivos
- Agrupamento por categoria, palavras-chave e referência
- Cálculo de similaridade textual
- Cálculo de score por suspeita
- Geração de relatório em Excel
- Registro de grupos aprovados ou rejeitados manualmente
- Visualização de estatísticas básicas

### 5.2 Fora do escopo nesta primeira versão

- Integração direta com o banco de dados do ERP
- Exclusão automática de cadastros
- Alteração automática de estoque
- Sincronização em tempo real
- IA generativa como decisão final
- Cadastro mestre oficial dentro do ERP

### 5.3 Modos de entrada suportados

A aplicação suporta dois modos de entrada, **funcionalmente equivalentes após a ingestão**. A partir da Etapa 3 (Padronização), o pipeline é idêntico para ambos.

#### Modo 1 — CSV exportado diretamente do ERP *(preferencial)*

O CSV entrega os campos já em colunas separadas:

| Coluna no CSV | Campo interno |
|---|---|
| `CODIGO` | código |
| `DESCRICAO` | nome (requer split por ` / `) |
| `REFERENCIA` | referência principal + secundárias |
| `CATEGORIA` | categoria |
| `GENERO` | gênero |
| `MARCA` | marca |
| `QUANTIDADE` | estoque_atual |
| `CUSTO` | **descartado** |
| `FORNECEDOR` | **descartado** |

Não requer parsing complexo. Recomendado para validação da lógica de negócio e uso em produção.

#### Modo 2 — PDF exportado do ERP

Requer etapa de extração e reconstrução dos registros antes de alimentar o pipeline (ver Etapa 2.1). Útil quando o CSV não estiver disponível.

---

## 6. Usuários e papéis

### 6.1 Analista/Operador
Responsável por executar a aplicação, revisar os suspeitos e gerar o relatório.

### 6.2 Gestor/Conferente
Responsável por validar os pares ou grupos sugeridos e decidir quais cadastros devem ser mantidos, unificados ou tratados manualmente.

### 6.3 Desenvolvedor
Responsável por manutenção, evolução das regras e correções de lógica.

---

## 7. Premissas do projeto

1. O ERP não consegue exportar toda a base de uma vez sem travar.
2. Os dados serão exportados em lotes filtrados pelo próprio usuário no ERP.
3. Cada arquivo pode conter uma lista diferente, mas com estrutura semelhante.
4. O PDF exportado pelo ERP é **sempre textual** (camada de texto extraível). OCR não será necessário nesta versão.
5. A aplicação deve aceitar múltiplos arquivos ao mesmo tempo.
6. O código do produto é único por cadastro.
7. A referência pode repetir entre produtos — é uma pista importante, mas não absoluta.
8. O sistema deve priorizar segurança sobre automação.
9. Toda suspeita será revisada manualmente antes de qualquer ação definitiva.
10. Os campos **Custo Médio** e **Fornecedor** não serão extraídos nem utilizados na análise de score (ver seções 8.8 e 8.9).

---

## 8. Riscos principais

### 8.1 PDF mal estruturado
O maior risco é a extração incorreta de colunas, linhas quebradas ou cabeçalhos repetidos.

### 8.2 Falsos positivos
Produtos diferentes podem parecer iguais por compartilharem palavras, modelo de veículo ou referência parcial.

### 8.3 Falsos negativos
Produtos iguais podem passar despercebidos por causa de abreviações, siglas ou nomenclaturas diferentes.

### 8.4 Regras de negócio incompletas
Se o projeto não considerar casos como lado direito/esquerdo, ano/modelo, aplicação ou versão, ele pode unificar produtos errados.

### 8.5 Desempenho
Comparar todos os registros de todos os arquivos com todos os outros sem filtro não é viável em escala.

### 8.6 Referências truncadas
Devido ao limite de caracteres do ERP, referências longas podem estar cortadas (especialmente no final). Isso pode gerar **falsos negativos**, onde o sistema não reconhece a igualdade porque uma referência está incompleta.

### 8.7 Instabilidade de layout de exportação
Pequenas variações no alinhamento das colunas durante a geração do PDF pelo ERP podem deslocar dados de uma coluna para outra.  
**Mitigação:** implementar validação de tipo de dado na Etapa 2.1 (garantir que a coluna "Estoque" contenha apenas números antes de processar).

### 8.8 Custo médio em coluna flutuante
O valor de custo médio aparece fora da área principal da tabela, em uma coluna à direita da página sem vinculação direta ao registro. A associação por coordenada Y seria necessária para capturá-lo, com risco de atribuição incorreta.  
**Decisão: campo descartado da extração nesta versão.**

### 8.9 Fornecedor com quebra de linha
O nome do fornecedor se quebra em duas ou mais linhas no PDF (ex: `FORNECEDOR EXEMPLO A / PEÇAS`, `FORNECEDOR EXEMPLO B / COMPONENTES / AUTOMOTIVOS`). Isso pode fazer com que a regra "linha sem código = continuação do produto anterior" absorva parte do fornecedor como extensão do nome do produto.  
**Decisão: campo descartado da extração nesta versão.**

---

## 9. Requisitos funcionais

### RF01 — Importação de arquivos
O sistema deve permitir o carregamento de um ou mais arquivos PDF ou CSV contendo o cadastro de produtos.

### RF02 — Extração de dados
O sistema deve extrair os seguintes campos de cada produto:

- Código
- Nome
- Categoria
- Marca
- Gênero
- Referência principal
- Referências secundárias
- EAN/código de barras (quando presente)
- Unidade
- Quantidade em estoque
- Qtd avarias

### RF03 — Identificação da estrutura do PDF
O sistema deve verificar se o PDF possui camada de texto extraível antes de processar. Confirmado com base no PDF real do ERP: o arquivo é sempre textual. OCR não está no escopo desta versão.

### RF04 — Limpeza e normalização
O sistema deve padronizar nomes, referências e outros campos para facilitar comparação.

### RF05 — Unificação de arquivos
O sistema deve consolidar os registros extraídos de todos os arquivos em uma única base de análise.

### RF06 — Agrupamento inicial
O sistema deve agrupar registros por critérios preliminares: categoria, palavras-chave, referência e aplicação.

### RF07 — Comparação controlada
O sistema deve comparar apenas itens de grupos compatíveis, evitando comparação entre categorias claramente diferentes.

### RF08 — Cálculo de score
O sistema deve atribuir uma pontuação de suspeita com base em regras definidas (ver seção 16).

### RF09 — Lista de suspeitos
O sistema deve gerar uma lista de possíveis equivalências para validação humana.

### RF10 — Relatório exportável
O sistema deve exportar o resultado em Excel.

### RF11 — Histórico de decisões
O sistema deve registrar quais grupos foram confirmados como iguais ou rejeitados para melhorar futuras análises.

---

## 10. Requisitos não funcionais

| ID | Nome | Descrição |
|---|---|---|
| RNF01 | Desempenho | A análise de um conjunto de arquivos filtrados deve ser executada em tempo aceitável para uso operacional. |
| RNF02 | Confiabilidade | O sistema não deve modificar dados originais do ERP. |
| RNF03 | Rastreabilidade | Toda suspeita deve ter explicação de por que foi marcada. |
| RNF04 | Manutenibilidade | As regras de score e agrupamento devem ser fáceis de alterar sem reescrever o sistema inteiro. |
| RNF05 | Usabilidade | O relatório deve ser legível por pessoas não técnicas. |
| RNF06 | Portabilidade | O projeto deve poder rodar em ambiente local de trabalho. |
| RNF07 | Segurança | Os arquivos originais e relatórios devem ser protegidos contra alteração não autorizada. |

---

## 11. Estrutura de dados esperada

Cada produto deve ser representado pelos seguintes campos após ingestão (independentemente de ser CSV ou PDF):

| Campo interno | Tipo | Descrição |
|---|---|---|
| `codigo` | `int` | Identificador único do produto no ERP. Primeira coluna — estável e confiável. |
| `nome` | `str` | Primeiro segmento do campo Descrição, separado por ` / ` |
| `categoria` | `str` | Segundo segmento do campo Descrição |
| `marca` | `str` | Terceiro segmento do campo Descrição |
| `genero` | `str` | Quarto segmento do campo Descrição |
| `ref_principal` | `str` | Primeiro valor do campo Referência, antes do primeiro ` / ` |
| `refs_secundarias` | `list[str]` | Demais valores do campo Referência, quando existirem |
| `ean` | `str \| None` | Detectado quando presente na coluna Descrição como sequência numérica longa (>10 dígitos) |
| `unidade` | `str` | `UN`, `LT`, `MT` — campo estável |
| `estoque_atual` | `float` | Valor numérico com vírgula decimal — aceita negativos |
| `qtd_avarias` | `float` | Capturado mas não utilizado no score |
| `arquivo_origem` | `str` | Nome do arquivo fonte (PDF ou CSV) |

> **Regra:** Campos ausentes devem ficar `None` sem quebrar o processo.  
> **Campos descartados intencionalmente:** Custo Médio e Fornecedor (ver seções 8.8 e 8.9).

---

## 12. Pipeline de processamento

```
Entrada (PDF ou CSV)
        │
        ▼
[Etapa 1] Validação dos arquivos
        │
        ▼
[Etapa 2] Extração bruta  ←── [Etapa 2.1] Regras de interpretação do PDF
        │
        ▼
[Etapa 3] Padronização (igual para CSV e PDF a partir daqui)
        │
        ▼
[Etapa 4] Consolidação (unificação em uma base única)
        │
        ▼
[Etapa 5] Classificação inicial (agrupamento por critérios amplos)
        │
        ▼
[Etapa 6] Regras de comparação (apenas dentro de grupos compatíveis)
        │
        ▼
[Etapa 7] Score de suspeita
        │
        ▼
[Etapa 8] Geração da lista de suspeitos (score >= 40)
        │
        ▼
[Etapa 9] Exportação em Excel
```

### Etapa 1 — Validação dos arquivos

Antes de processar, o sistema deve verificar:

- Se os arquivos existem
- Se cada PDF abre corretamente
- Se o conteúdo parece tabular
- Se o texto é extraível diretamente (no caso de PDF)

### Etapa 2 — Extração bruta

Extrair todos os registros disponíveis sem tentar ainda identificar duplicidade.

### Etapa 2.1 — Regras de interpretação do PDF

> **Esta etapa aplica-se apenas ao Modo 2 (PDF). No Modo 1 (CSV), ir direto para a Etapa 3.**

Regras obrigatórias confirmadas com base no PDF real do ERP:

1. **Início de registro:** Linhas que iniciam com um código numérico representam o início de um novo produto.
2. **Continuação:** Linhas sem código devem ser tratadas como continuação da descrição do produto anterior.
3. **Campo Descrição:** Contém quatro subcampos separados por ` / ` na ordem `Nome / Categoria / Marca / Gênero`. Aplicar `split` por ` / ` para separar.  
   - ⚠️ **Atenção:** alguns nomes de produto contêm ` / ` internamente (ex: `FILTRO COMB ///`). O parser deve considerar que os **três últimos segmentos** são sempre Categoria, Marca e Gênero — o nome é tudo que vem antes deles.
4. **Campo Referência:** Contém uma ou mais referências separadas por ` / `. A primeira é a referência principal. As demais são referências secundárias.
5. **EAN:** Quando a coluna Descrição contiver uma sequência numérica longa (mais de 10 dígitos consecutivos), trata-se de um EAN/código de barras. Deve ser extraído separadamente antes do parse do nome.
6. **Cabeçalhos repetidos:** Linhas do tipo `"Código / Descrição / Categoria / Marca..."` devem ser detectadas e ignoradas.
7. **Campos descartados:** Os campos Custo Médio e Fornecedor não devem ser extraídos. Qualquer texto da coluna direita flutuante (custo) e linhas de continuação identificadas como nome de fornecedor devem ser descartados silenciosamente.
8. **Estoque negativo:** O estoque aceita valores negativos — não tratar como erro.

### Etapa 3 — Padronização

Aplicar limpeza textual e numérica (ver seção 14 para detalhes completos):

- Converter textos para caixa alta
- Remover espaços duplicados
- Remover caracteres irrelevantes
- Padronizar abreviações conhecidas
- Converter estoque para número (`float`)
- Preservar zeros à esquerda em códigos, se existirem

### Etapa 4 — Consolidação

Unificar todos os registros em uma única tabela (`DataFrame`), mantendo o controle de qual arquivo originou cada linha (`arquivo_origem`).

### Etapa 5 — Classificação inicial

Separar produtos por grupos amplos:

- Categoria
- Grupo funcional
- Marca
- Modelo de aplicação
- Palavras-chave centrais do nome

### Etapa 6 — Regras de comparação

Dentro de cada grupo, comparar **somente candidatos plausíveis** (ver seção 15 e tabela de compatibilidade em `config/categorias_compativeis.json`).

### Etapa 7 — Score de suspeita

Calcular uma pontuação baseada em critérios definidos (ver seção 16).

### Etapa 8 — Geração da lista de suspeitos

Listar produtos que ultrapassarem o limite mínimo de score (**40 pontos** — ver RN011).

### Etapa 9 — Exportação

Exportar para Excel com colunas claras para revisão manual (ver seção 17).

---

## 13. Regras de negócio

| ID | Nome | Descrição |
|---|---|---|
| RN001 | Código único | O código é identificador único de cada produto dentro do ERP. Não existem dois produtos diferentes com o mesmo código. |
| RN002 | Equivalentes têm códigos diferentes | Quando dois cadastros representam a mesma peça, eles terão códigos diferentes porque cada cadastro é independente. |
| RN003 | Referência pode se repetir | A referência é a principal pista para equivalência, mas pode aparecer em mais de um produto e não deve ser tratada como identificador absoluto. |
| RN004 | Nome sozinho não define igualdade | Dois nomes parecidos podem ser produtos diferentes. |
| RN005 | Referência sozinha não define igualdade | A mesma referência aumenta muito a chance de equivalência, mas ainda precisa de validação por nome, categoria, aplicação e contexto. |
| RN006 | Categoria incompatível elimina comparação | Produtos de categorias muito diferentes não devem ser comparados. |
| RN007 | Aplicações diferentes podem ser variações válidas | Ex.: mesma peça com aplicação em modelos diferentes pode ou não ser equivalente, dependendo da regra do negócio. |
| RN008 | Estoque negativo é indício de fragmentação | Se um cadastro está negativo e outro positivo para item equivalente, deve ser marcado como prioridade. |
| RN009 | Sistema não decide exclusão | O sistema apenas sugere e classifica suspeitos. |
| RN010 | Tratamento de truncamento | A comparação de referências deve considerar que uma string pode ser o início da outra (ex: `12345678` deve dar match parcial com `12345`). O peso do score deve ser ajustado para esses casos. |
| RN011 | Score mínimo | Itens com pontuação total **abaixo de 40 pontos** não entram no relatório final. |
| RN012 | Priorização por estoque | O sistema deve mover para o topo da lista qualquer grupo que apresente simultaneamente um código com estoque positivo e outro com estoque negativo, independentemente do score. |

---

## 14. Estratégia de padronização textual

Aplicar o seguinte conjunto de transformações antes da comparação:

1. Converter tudo para maiúsculas
2. Remover espaços múltiplos
3. Remover pontuações sem valor semântico
4. Normalizar abreviações (tabela abaixo)
5. Tratar variantes comuns de escrita
6. Remover termos genéricos que não alteram a peça física: `KIT`, `CJ`, `CONJ`, `JOGO`
7. Manter termos que mudam o significado da peça (ex: DIANTEIRO, TRASEIRO, DIREITO, ESQUERDO)

### Tabela de normalização de abreviações

| Abreviação | Forma expandida |
|---|---|
| `TRAS` | `TRASEIRA` |
| `DIAN` | `DIANTEIRA` |
| `HOMOC` | `HOMOCINETICA` |
| `P/` | `PARA` (quando fizer sentido) |
| `CJ EMBREAGEM` | `EMBREAGEM` |
| `KIT ROLAMENTO` | `ROLAMENTO` |
| `JOGO DE PASTILHAS` | `PASTILHAS` |

> **Observação:** Esta lista deve ser mantida manualmente no arquivo `config/abreviacoes.json` e expandida com o uso.

---

## 15. Estratégia de agrupamento

A aplicação **não deve** tentar comparar todos os produtos entre si. Ela deve primeiro reduzir o universo de busca.

### Critérios de agrupamento

1. Categoria principal
2. Palavras-chave centrais do nome
3. Marca
4. Veículo ou família de aplicação
5. Referência principal
6. Peças pertencentes ao mesmo conjunto funcional

### Exemplos de agrupamento correto

- Filtro de óleo só compara com filtro de óleo
- Junta homocinética só compara com peças do mesmo conjunto
- Fechadura de tampa traseira **não** compara com motor

> **Importante:** A tabela de compatibilidade entre categorias deve ser armazenada em `config/categorias_compativeis.json`, fora da lógica principal do código (ver seção 16.12).

---

## 16. Sistema de score e classificação de suspeitos

A lógica de score mede a probabilidade de dois ou mais registros representarem a mesma peça, a mesma aplicação ou cadastros equivalentes. O score **não tem função de exclusão, unificação automática ou alteração de estoque**. Ele serve exclusivamente para **priorização de revisão humana**.

### 16.1 Unidade de comparação

A comparação é feita inicialmente entre **pares de registros**.

Quando mais de dois registros forem compatíveis, o sistema deve formar **grupos suspeitos por conectividade**:

- Se A for compatível com B
- E B for compatível com C
- Então A, B e C pertencem ao **mesmo grupo suspeito**

### 16.2 Pré-condições para comparação

A comparação **só deve seguir** quando:

- Os registros estiverem em categorias compatíveis conforme `config/categorias_compativeis.json`
- Não existir conflito explícito em atributos bloqueantes
- Houver pelo menos um elemento comparável entre nome, referência, categoria, marca ou aplicação

Se a categoria for incompatível, o par deve ser marcado como `não comparável` e não receber score.

### 16.3 Normalização prévia ao score

Antes de calcular qualquer score, os campos comparáveis devem ser normalizados:

- Converter para caixa alta
- Remover espaços duplicados
- Remover pontuação sem valor semântico
- Remover separadores (pontos, traços, barras) da **referência**
- Manter o valor original armazenado apenas para exibição no relatório

### 16.4 Regras de referência

A referência é o sinal mais importante da análise. As regras são **mutuamente exclusivas** — apenas a **primeira regra aplicável** é usada, seguindo a ordem abaixo.

#### Ordem de prioridade

| Prioridade | Regra | Pontuação |
|---|---|---|
| 1º | Referência idêntica | **45 pontos** |
| 2º | Mesma composição, ordem diferente | **35 pontos** |
| 3º | Referência truncada (prefixo exato) | **30 pontos** |
| 4º | Referência aproximada (distância de edição) | **0–20 pontos** |

#### 16.4.1 Referência idêntica

Duas referências são idênticas quando, após normalização, forem **exatamente iguais**.

**Pontuação: 45 pontos**

#### 16.4.2 Referência com mesma composição, ordem diferente

Duas referências são equivalentes por composição quando, após normalização:

- Contiverem os mesmos caracteres
- A ordem dos caracteres for diferente
- A comparação ocorrer apenas entre referências que contenham letras **e** números

Exemplos válidos: `MD123 ↔ 123MD`, `AB45C ↔ C45AB`  
Exemplo inválido: `AB123 ↔ 123CD`

**Pontuação: 35 pontos**

#### 16.4.3 Referência truncada

Duas referências são consideradas truncadas quando, após normalização:

- A menor string for **exatamente o início** da maior string
- A diferença estiver concentrada apenas no final da referência maior

Exemplo válido: `12345 ↔ 12345ABC`  
Exemplo inválido: `12345 ↔ ABC12345`

**Pontuação: 30 pontos**

#### 16.4.4 Referência aproximada

Usado apenas quando nenhuma das regras anteriores se aplica (apoio secundário via distância de edição):

| Similaridade | Pontuação |
|---|---|
| ≥ 90% | 20 pontos |
| 80%–89% | 10 pontos |
| < 80% | 0 pontos |

### 16.5 Regras de nome

A semelhança do nome deve ser calculada após normalização textual completa (seção 14).

| Similaridade | Pontuação |
|---|---|
| ≥ 90% | 20 pontos |
| 80%–89% | 15 pontos |
| 70%–79% | 8 pontos |
| < 70% | 0 pontos |

### 16.6 Regras de contexto

| Critério | Pontuação |
|---|---|
| Mesma categoria | 10 pontos |
| Mesma marca | 5 pontos |
| Mesma aplicação ou modelo de veículo | 10 pontos |
| Palavra-chave funcional principal compatível | 5 pontos |

### 16.7 Regra de estoque fragmentado

> Estoque fragmentado = o mesmo produto (ou produto equivalente) está distribuído entre dois ou mais códigos diferentes, causando inconsistência operacional.

Se dois ou mais registros equivalentes estiverem com estoque dividido entre códigos diferentes, isso **não altera o score base**, mas adiciona uma **flag de prioridade** (`estoque_fragmentado = True`). Essa flag deve ser usada para ordenar o relatório e destacar casos com maior urgência.

### 16.8 Cálculo do score final

```
score_final = soma de todos os pontos obtidos nas regras aplicáveis
score_final máximo = 100 (limitar se ultrapassar)
```

### 16.9 Classificação dos resultados

| Faixa de score | Classificação |
|---|---|
| 85–100 | Alta suspeita |
| 70–84 | Suspeita forte |
| 50–69 | Suspeita moderada |
| 40–49 | Baixa prioridade |
| < 40 | **Não entra no relatório** |

### 16.10 Ordenação do relatório

Ordem de prioridade de ordenação:

1. Flag `estoque_fragmentado = True` (topo absoluto)
2. Maior `score_final`
3. Maior similaridade de referência
4. Maior similaridade de nome

### 16.11 Regra de desempate

Quando dois grupos tiverem o mesmo `score_final`, priorizar:

1. Grupo com referência idêntica
2. Grupo com mesma composição, ordem diferente
3. Grupo com referência truncada
4. Grupo com maior similaridade de nome

### 16.12 Tabela de compatibilidade de categorias

A tabela de compatibilidade entre categorias, grupos funcionais e exceções deve ser armazenada em **`config/categorias_compativeis.json`**, fora da lógica principal do código. O módulo de comparação deve carregar esse arquivo em tempo de execução.

---

## 17. Formato do relatório final

O relatório Excel deve conter as seguintes colunas:

| Coluna | Descrição |
|---|---|
| `grupo_suspeito` | Identificador do grupo |
| `codigo_a` | Código do produto A |
| `nome_a` | Nome do produto A |
| `ref_a` | Referência do produto A |
| `estoque_a` | Estoque do produto A |
| `codigo_b` | Código do produto B |
| `nome_b` | Nome do produto B |
| `ref_b` | Referência do produto B |
| `estoque_b` | Estoque do produto B |
| `score_final` | Score calculado |
| `classificacao` | Alta suspeita / Suspeita forte / etc. |
| `justificativa` | Texto explicativo das regras que geraram o score |
| `estoque_total_grupo` | Soma dos estoques de todos os itens do grupo |
| `estoque_fragmentado` | `True` / `False` |
| `status_revisao` | Campo editável para o gestor (ver abaixo) |

### Status possíveis para `status_revisao`

- `suspeito` *(valor padrão)*
- `confirmado igual`
- `rejeitado`
- `revisar depois`

---

## 18. Casos de teste obrigatórios

Antes de considerar o projeto pronto, ele deve ser testado com os casos abaixo. Criar scripts em `tests/` cobrindo cada caso.

| # | Caso de teste |
|---|---|
| T01 | Produtos com mesma referência e nomes diferentes |
| T02 | Produtos com nomes parecidos e referências diferentes |
| T03 | Produtos diferentes com nomes parecidos (falso positivo esperado) |
| T04 | Produtos com estoque negativo e positivo no mesmo grupo |
| T05 | Produtos de categorias distintas que não podem ser comparados |
| T06 | Produtos com abreviações diferentes da mesma peça |
| T07 | PDFs com cabeçalho repetido em várias páginas |
| T08 | PDFs com linhas quebradas entre páginas |
| T09 | Múltiplos arquivos com o mesmo produto aparecendo em lotes diferentes |
| T10 | Referências truncadas: validar que `REF12345ABC` e `REF12345` pertencem ao mesmo grupo suspeito |

---

## 19. Critérios de aceite

O projeto pode ser considerado funcional quando:

- [ ] Consegue extrair a tabela principal dos PDFs
- [ ] Consegue extrair e mapear corretamente o CSV
- [ ] Consegue limpar e organizar os dados
- [ ] Consegue unificar vários arquivos em uma base única
- [ ] Consegue reduzir comparações desnecessárias
- [ ] Gera uma lista útil de suspeitos
- [ ] O relatório é compreensível para o gestor
- [ ] A revisão manual encontra boa taxa de acerto
- [ ] Não gera excesso de falsos positivos
- [ ] Não perde casos críticos óbvios

---

## 20. Decisões de design já tomadas

> Estas questões já foram resolvidas. O agente **não deve perguntar** sobre elas — deve seguir as respostas abaixo.

| Questão | Decisão |
|---|---|
| O PDF é sempre textual? | **Sim.** OCR não é necessário. |
| Colunas obrigatórias | Código, Nome, Categoria, Marca, Referência principal, Referências secundárias, Estoque atual |
| Limite mínimo do score | **40 pontos** |
| Tolerância para Levenshtein | **1 caractere** para nomes |
| Relatório por pares ou grupos? | **Por pares** (com agrupamento por conectividade quando houver mais de 2) |
| Onde rodar? | **Localmente** |
| Quem valida o resultado? | Vendedores ou pessoas com conhecimento técnico sobre as peças |
| Custo Médio e Fornecedor | **Descartados** da extração |
| Tabela de compatibilidade | Armazenada em `config/categorias_compativeis.json` |
| Tabela de abreviações | Armazenada em `config/abreviacoes.json` |

---

## 21. Entregáveis da primeira versão

> O agente deve executar **uma entrega por vez** e aguardar confirmação antes de avançar.

| Entrega | Descrição | Arquivo(s) principal(is) |
|---|---|---|
| **1-A** | Ingestão via CSV | `ingestao/csv_reader.py` |
| **2** | Limpeza e padronização | `processamento/normalizador.py` |
| **3** | Motor de agrupamento e score | `processamento/agrupador.py`, `processamento/score.py` |
| **4** | Exportação Excel | `exportacao/excel_writer.py` |
| **1-B** | Parser de PDF *(somente após 1-A, 2, 3 e 4 validados)* | `ingestao/pdf_reader.py` |

---

## 22. Fases recomendadas

| Fase | Nome | Objetivo |
|---|---|---|
| 1 | Prova de conceito | Extrair alguns arquivos e validar se a estrutura é confiável |
| 2 | MVP funcional | Processar o lote completo e gerar a primeira lista de suspeitos |
| 3 | Refinamento | Ajustar regras, sinônimos, score e filtros |
| 4 | Evolução | Criar histórico de decisões e melhorar a precisão |

---

## 23. Definição de sucesso

O projeto terá sucesso se conseguir:

- Localizar produtos equivalentes que hoje passam despercebidos
- Mostrar onde o estoque está fragmentado
- Ajudar o responsável a corrigir cadastros
- Reduzir erros de venda e entrada
- Facilitar a tomada de decisão sem causar novos problemas

---

## 24. Conclusão

Este projeto deve ser construído de forma conservadora, priorizando:

1. Extração confiável
2. Limpeza de dados
3. Redução de busca
4. Score explicável
5. Validação humana

A lógica deve evitar decisões automáticas erradas. O objetivo inicial não é acertar tudo, mas entregar uma ferramenta útil, rastreável e segura para o processo de auditoria de produtos.

---

## 25. Lógica de comparação — detalhamento técnico

O fluxo de comparação (Etapas 6 e 7) **não deve usar apenas `==` (igualdade)**.

### Limpeza de referências

A limpeza deve ser **alfanumérica estrita**: remover pontos, traços, barras e espaços antes de qualquer comparação. Isso evita que caracteres estéticos criem falsos negativos entre cadastros feitos por operadores diferentes.

```python
import re

def limpar_referencia(ref: str) -> str:
    """Remove caracteres não alfanuméricos e converte para maiúsculas."""
    return re.sub(r'[^A-Z0-9]', '', ref.upper().strip())
```

### Fluxo de comparação de referências

```python
from rapidfuzz import fuzz

def comparar_referencias(ref_a: str, ref_b: str) -> tuple[int, str]:
    """
    Retorna (pontuacao, tipo_match) seguindo a ordem de prioridade da seção 16.4.
    """
    a = limpar_referencia(ref_a)
    b = limpar_referencia(ref_b)

    if not a or not b:
        return 0, "sem_referencia"

    # Prioridade 1: Referência idêntica
    if a == b:
        return 45, "identica"

    # Prioridade 2: Mesma composição, ordem diferente
    if sorted(a) == sorted(b) and a != b and a.isalnum() and b.isalnum():
        return 35, "mesma_composicao"

    # Prioridade 3: Referência truncada (prefixo exato)
    menor, maior = (a, b) if len(a) <= len(b) else (b, a)
    if maior.startswith(menor):
        return 30, "truncada"

    # Prioridade 4: Referência aproximada (Levenshtein)
    similaridade = fuzz.ratio(a, b)
    if similaridade >= 90:
        return 20, "aproximada_alta"
    elif similaridade >= 80:
        return 10, "aproximada_media"
    else:
        return 0, "sem_match"
```

### Estrutura de arquivos sugerida

```
auditoria-erp/
├── config/
│   ├── categorias_compativeis.json   # Tabela de compatibilidade (seção 16.12)
│   └── abreviacoes.json              # Dicionário de abreviações (seção 14)
├── ingestao/
│   ├── csv_reader.py                 # Entrega 1-A
│   └── pdf_reader.py                 # Entrega 1-B
├── processamento/
│   ├── normalizador.py               # Entrega 2
│   ├── agrupador.py                  # Entrega 3
│   └── score.py                      # Entrega 3
├── exportacao/
│   └── excel_writer.py               # Entrega 4
├── historico/
│   └── decisoes.json                 # Histórico de revisões manuais (RF11)
├── tests/
│   ├── test_entrega1a.py
│   ├── test_entrega2.py
│   ├── test_entrega3.py
│   └── test_entrega4.py
└── main.py                           # Ponto de entrada da aplicação
```
