# SoundPro - Gerenciador & Baixador de Músicas e Playlists

O **SoundPro** é uma aplicação completa em Python focada na busca, extração e download de músicas, vídeos e playlists do YouTube em alta fidelidade. O sistema combina uma interface moderna inspirada no Spotify rodando diretamente no navegador com um motor local de processamento multimídia, realizando conversão automática para MP3 (192 kbps), injeção de metadados ID3 (título, artista, álbum) e inserção de capas em alta definição diretamente nos arquivos baixados no computador.

---

## 📌 Principais Recursos

- **Busca Integrada:** Pesquise diretamente pelo nome da música ou artista, sem precisar abrir o YouTube para copiar links.
- **Suporte a Playlists e Mídias Individuais:** Baixe vídeos avulsos ou playlists inteiras com dezenas de faixas de uma só vez.
- **Conversão de Alta Fidelidade (MP3 192 kbps):** Extrai o áudio e converte em MP3 cristalino usando o motor do FFmpeg.
- **Download em Vídeo (MP4):** Alterne facilmente para baixar o vídeo completo em alta resolução.
- **Tags ID3 e Capas Automáticas:** Incorpora automaticamente título, artista, álbum e a capa oficial em JPEG no arquivo MP3.
- **Acesso Rápido aos Arquivos:** Botão **"Abrir Pasta"** na barra superior e no player para abrir o Windows Explorer diretamente no diretório onde as músicas foram salvas.
- **Seleção de Pastas:** Atalhos instantâneos para pastas do Windows (*Músicas*, *Downloads*, *Área de Trabalho*) e seletor nativo para qualquer pasta do PC.
- **Acompanhamento em Tempo Real:** Barra de progresso dinâmica com percentual, contador de faixas e controle de cancelamento.

---

## 🚀 Como Usar

### 1. Instalar as Dependências
Certifique-se de ter o Python instalado e execute:
```bash
pip install -r requirements.txt
```

### 2. Iniciar o Servidor
Execute a aplicação com:
```bash
python app.py
```
O navegador padrão do computador abrirá automaticamente em `http://127.0.0.1:5000`.

### 3. Pesquisar ou Colar Link
- Digite o nome de uma música/artista (ex: `Coldplay Yellow`) ou cole o link de um vídeo ou playlist do YouTube.
- Clique em **Analisar** (ou pressione **Enter**).

### 4. Escolher o Formato e Baixar
- Escolha o formato desejado: **MP3 (Áudio)** ou **MP4 (Vídeo)**.
- Clique no botão de download da faixa individual ou em **Baixar Tudo** para baixar a playlist completa.
- Ao concluir, clique em **Abrir Pasta** para visualizar seus arquivos prontos para ouvir!

---

## 📁 Estrutura do Projeto

```text
├── app.py                     # Servidor local Flask e rotas de controle
├── logic.py                   # Motor de download (yt-dlp, FFmpeg, ID3 e capas)
├── templates/
│   ├── index.html             # Interface web estilo Spotify Desktop
│   └── icone.ico              # Ícone da aplicação
├── ffmpeg/                    # Binários do FFmpeg para conversão
└── requirements.txt           # Dependências Python do projeto
```
