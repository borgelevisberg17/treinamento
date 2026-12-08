# 🏴‍☠️ ZipCrypto Engine & Wordlist Builder ⚡

```text
  ______ ____  ______   _____  ____   ____  __    _____
 /_  __// __ \/ ____/  /_  _/ / __ \ / __ \/ /   / ___/
  / /  / /_/ / __/      / /  / / / // / / / /    \__ \ 
 / /  / _, _/ /___     / /  / /_/ // /_/ / /___ ___/ / 
/_/  /_/ |_/_____/    /_/   \____/ \____/_____//____/  
   [ ZipCrypto Parallel Engine • Numba JIT • CeWL ]
```

> [!TIP]
> **Bora pra cima!** Esse projeto é o nosso kit de treinamento pra desafios de **CTF / Hacker** envolvendo arquivos `.zip` trancados com senha. A ideia aqui é zero enrolação: joga o alvo numa pasta, a wordlist noutra, e deixa o motor paralelo em Python + Numba fazer o trabalho pesado na CPU. 🚀

---

## 📂 Mapa do Arsenal (Estrutura do Repo)

```text
treinamento/
├── 🎯 targets/
│   └── doctorFernando.zip   # Alvo de treino (Desafio Cyber Wardens)
├── 🧠 wordlists/
│   └── medicina.txt         # Wordlist temática gerada estilo CeWL
├── 📦 output/               # Loot extraído automaticamente quando acha a senha
├── ⚙️ src/
│   ├── __init__.py          # Inicialização do pacote
│   ├── zip_engine.py        # Motor paralelo em Numba + validação zlib/CRC32
│   └── wordlist_builder.py  # Coletor web (CeWL), normalizador e mutações
├── 🚀 main.py               # Script principal: lê targets/ + wordlists/ e ataca
├── 🕷️ build_wordlist.py     # Spider simples pra montar wordlists por tema
├── 📋 requirements.txt      # Dependências do ambiente
└── 🙈 .gitignore            # Deixa cache e loot fora do Git
```

---

## 🛠️ Setup Rápido 

Você só precisa de **Python 3.10+** e `pip` instalado. Clone o repo, entre na pasta e instale as dependências:

```powershell
git clone https://github.com/borgelevisberg17/treinamento.git
cd treinamento
pip install -r requirements.txt
```

> [!NOTE]
> Na **primeira** vez que você rodar, o **Numba** vai compilar a função crítica pra código nativo de CPU e guardar em cache (`__pycache__`). Da segunda vez em diante, já arranca bem rapido! ⚡

---

## 🚀 Hora do Show - Como Executar

### 1️⃣ Modo automático (já testando o desafio do Dr. Fernando)
O repo já vem pronto com `targets/doctorFernando.zip` e `wordlists/medicina.txt`. Só mandar ver:

```powershell
python main.py
```

Saída esperada no terminal:

```text
[TARGET] targets\doctorFernando.zip | Wordlists: ['medicina.txt']
[FOUND] doctorFernando.zip -> 'respiratorio' (23,213 testadas em 8.38s)
[EXTRACTED] 1 arquivo(s) salvo(s) em output\doctorFernando
```

O conteúdo já cai direto dentro de `output/doctorFernando/` pra você ler o loot! 💎

---

### 2️⃣ Montando sua própria Wordlist estilo CeWL (`build_wordlist.py`)
Sabe quando o desafio dá aquela dica do tema da senha (tipo *"o alvo é médico"* ou *"trabalha com redes"*)? Em vez de queimar tempo com wordlist genérica gigante, você gera uma lista bem pensada puxando termos da web:

**Gerar/atualizar a lista padrão de medicina:**

```powershell
python build_wordlist.py
```

**Gerar uma wordlist pra qualquer outro tema usando URLs customizadas:**

```powershell
python build_wordlist.py -o wordlists/redes.txt -u "https://pt.wikipedia.org/wiki/Redes_de_computadores" -u "https://en.wikipedia.org/wiki/Computer_network"
```

🔧 **Flags do `build_wordlist.py`:**
| Flag | O que faz | Padrão |
| :--- | :--- | :--- |
| `-o`, `--out` | Onde salvar o `.txt` gerado | `wordlists/medicina.txt` |
| `-u`, `--url` | URL para raspar palavras (pode repetir várias vezes) | Lista médica PT/EN |
| `--min-len` | Tamanho mínimo das palavras | `3` |
| `--max-len` | Tamanho máximo das palavras | `32` |

---

### 3️⃣ Atacando novos desafios com o `main.py`
1. Joga o `.zip` novo dentro de `targets/` 🎯
2. Joga ou gera a wordlist `.txt` dentro de `wordlists/` 🧠
3. Roda `python main.py` ⚡

Se a palavra pura não bater, usa a **mutação** (`--mutate`) pra testar variações de maiúsculas/minúsculas, sem acento e sufixos clássicos, tu pode adicionar outros no wordlist_builder.py (`1`, `123`, `1234`, `2024`, `2025`, `2026`, `!`, `@`, `01`):

```powershell
python main.py --target targets/doctorFernando.zip --wordlist wordlists/medicina.txt --mutate
```

🔧 **Flags do `main.py`:**
| Flag | O que faz | Padrão |
| :--- | :--- | :--- |
| `-t`, `--target` | Escolhe um `.zip` específico | Todos em `targets/*.zip` |
| `-w`, `--wordlist` | Escolhe uma `.txt` específica | Todas em `wordlists/*.txt` |
| `-o`, `--output` | Pasta onde extrair os arquivos | `output/` |
| `--no-extract` | Só mostra a senha no terminal, sem extrair | Desativado |
| `--mutate` | Ativa variações de caixa + sufixos comuns | Desativado |
| `--batch-size` | Quantas senhas mandar por lote pro motor | `250000` |

---

## 🧠 Por Baixo dopano

Como esse motor consegue ser rápido mesmo escrito em Python? O segredo está no pipeline em 4 etapas:

1. **🕷️ OSINT / Wordlist estilo CeWL (`src/wordlist_builder.py`):**
   Baixa as páginas em paralelo (`ThreadPoolExecutor`), limpa o HTML/JS/CSS, extrai tokens com regex e gera versões com e sem acento (`strip_accents`) sem duplicadas.
2. **🔍 Reconhecimento do ZIP (`parse_zip_target` em `src/zip_engine.py`):**
   Lê os metadados binários da menor entrada criptografada do `.zip`, pegando os **12 bytes** de cabeçalho do **ZipCrypto**, o `check_byte` (`mtime` ou `CRC`) e os bytes comprimidos.
3. **⚡ Filtro Paralelo na CPU (`_check_batch_kernel` com NumPy + Numba):**
   - O **NumPy** empacota todas as senhas do lote num bloco contínuo de bytes na memória.
   - O **Numba** (`@njit(parallel=True)`) compila o algoritmo ZipCrypto pra código de máquina nativo e distribui em todos os núcleos da CPU (`prange`).
   - Ele checa o `check_byte` (que já derruba **255 de cada 256** senhas erradas) e ainda verifica se o 1º byte de **Deflate** não tem `BTYPE == 3` (inválido), eliminando >99,7% do lixo antes de descomprimir qualquer coisa!
4. **🔐 Confirmação Zero Falsos Positivos (`_verify_full_entry`):**
   Só os poucos candidatos que passam pelo filtro rápido vão pra descompressão real (`zlib`) e validação de tamanho + **CRC32**. Bateu o CRC32 e o tamanho original? Senha 100% confirmada e loot extraído! 🎯

> [!IMPORTANT]
> Esse motor foi feito sob medida para arquivos ZIP com criptografia **ZipCrypto** tradicional. Se o arquivo vier com **AES** (`compress_type == 99`), o próprio script já detecta e avisa na hora.
> Caso queira contribuir, faça um fork, pull resquest que se for bom, aprovo

---

## 📜 Licença & Termos de Uso

Este projeto está licenciado sob a **MIT License** — confira os detalhes em [LICENSE](LICENSE).

> [!CAUTION]
> Ferramenta criada **exclusivamente para fins educacionais, treinos de CTF e testes em arquivos próprios ou autorizados**. Use com responsabilidade! 🛡️
