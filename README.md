# Treinamento CTF — Verificador Paralelo de ZIP & Gerador de Wordlists

Projeto em Python para geração de wordlists temáticas (estilo CeWL) e verificação rápida de arquivos `.zip` protegidos com **ZipCrypto** em desafios de CTF e treinamento de segurança.

## Estrutura do Projeto

```text
treinamento/
├── main.py                  # CLI principal (executa a busca nos alvos de targets/)
├── build_wordlist.py        # CLI para gerar wordlists temáticas em wordlists/
├── requirements.txt         # Dependências Python do projeto
├── .gitignore               # Ignora caches (__pycache__) e arquivos extraídos (output/)
├── src/
│   ├── __init__.py          # Inicialização do pacote src
│   ├── zip_engine.py        # Motor paralelo em Numba + validação zlib/CRC32
│   └── wordlist_builder.py  # Coletor web, normalizador e gerador de lotes/mutações
├── targets/
│   └── doctorFernando.zip   # Arquivo de exemplo do desafio
├── wordlists/
│   └── medicina.txt         # Wordlist temática gerada previamente
└── output/                  # Pasta criada automaticamente com os arquivos extraídos
```

## Pré-requisitos

- **Python 3.10+** (testado no Python 3.14)
- **pip**

Instale as dependências:

```powershell
pip install -r requirements.txt
```

> Na primeira execução, o **Numba** compila o kernel paralelo para código nativo e salva em cache (`__pycache__`). As execuções seguintes iniciam quase instantaneamente.

---

## Como Executar

### 1. Rodar direto no desafio já configurado
O projeto já inclui o alvo `targets/doctorFernando.zip` e a wordlist `wordlists/medicina.txt`. Basta executar:

```powershell
python main.py
```

Quando a senha é encontrada, ela é exibida no terminal e o conteúdo do ZIP é extraído automaticamente para `output/<nome_do_zip>/`.

### 2. Gerar ou atualizar uma wordlist temática (estilo CeWL)
Para gerar `wordlists/medicina.txt` a partir da lista padrão de artigos médicos da Wikipédia (PT/EN):

```powershell
python build_wordlist.py
```

Para gerar uma wordlist de outro assunto usando URLs personalizadas:

```powershell
python build_wordlist.py -o wordlists/meu_tema.txt -u "https://pt.wikipedia.org/wiki/Seguran%C3%A7a_da_informa%C3%A7%C3%A3o" -u "https://en.wikipedia.org/wiki/Computer_security"
```

Opções disponíveis em `build_wordlist.py`:
- `-o`, `--out`: caminho do arquivo `.txt` de saída (padrão: `wordlists/medicina.txt`)
- `-u`, `--url`: URL para extrair termos (pode repetir a flag várias vezes)
- `--min-len`: tamanho mínimo das palavras capturadas (padrão: `3`)
- `--max-len`: tamanho máximo das palavras capturadas (padrão: `32`)

### 3. Executar `main.py` em novos desafios
Para testar novos arquivos no futuro:
1. Coloque o arquivo `.zip` dentro da pasta `targets/`.
2. Coloque ou gere sua wordlist `.txt` dentro da pasta `wordlists/`.
3. Execute:

```powershell
python main.py
```

Opções disponíveis em `main.py`:
- `-t`, `--target`: especifica um `.zip` específico (padrão: todos em `targets/*.zip`)
- `-w`, `--wordlist`: especifica uma `.txt` específica (padrão: todas em `wordlists/*.txt`)
- `-o`, `--output`: pasta de destino da extração (padrão: `output/`)
- `--no-extract`: apenas exibe a senha encontrada sem extrair os arquivos
- `--mutate`: gera variações de caixa (`lower`, `Capitalize`, `UPPER`, sem acento) e sufixos comuns (`1`, `123`, `1234`, `2024`, `2025`, `2026`, `!`, `@`, `01`)
- `--batch-size`: tamanho do lote enviado ao motor paralelo (padrão: `250000`)

Exemplo especificando alvo, wordlist e mutações:

```powershell
python main.py --target targets/doctorFernando.zip --wordlist wordlists/medicina.txt --mutate
```

---

## Como Funciona Internamente

1. **Coleta e normalização (`src/wordlist_builder.py`):** baixa as páginas em paralelo (`ThreadPoolExecutor`), remove tags HTML/scripts, extrai palavras dentro da faixa de tamanho configurada, gera versões com e sem acento e salva sem duplicatas.
2. **Leitura do cabeçalho ZIP (`src/zip_engine.py`):** analisa o cabeçalho local da menor entrada criptografada, extrai os 12 bytes de cabeçalho ZipCrypto, o `check_byte` (`mtime` ou `CRC`) e os dados compactados.
3. **Filtro paralelo com Numba (`_check_batch_kernel`):** envia lotes empacotados via NumPy para rodar em todos os núcleos da CPU (`@njit(parallel=True)`), descartando rapidamente senhas que não batem com o `check_byte` nem com o cabeçalho Deflate.
4. **Validação exata (`_verify_full_entry`):** apenas os candidatos aprovados no filtro rápido passam por descompressão completa (`zlib`) e checagem de tamanho + `CRC32`, eliminando falsos positivos.

> **Observação:** o motor acelerado foi projetado para arquivos ZIP com criptografia **ZipCrypto** tradicional. Arquivos com criptografia AES (`compress_type == 99`) são detectados e sinalizados com erro explícito.
