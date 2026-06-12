# AddressIQ

Normalizador inteligente de endereços postais portugueses com aprendizagem contínua.

## Como funciona

1. Faz upload de uma planilha Excel (.xlsx)
2. A IA normaliza cada endereço para o formato **CEP Rua Número**
3. Linhas com baixa confiança são destacadas para revisão manual
4. Correções manuais são guardadas e usadas para melhorar resultados futuros

## Deploy no Render (passo a passo)

### 1. Criar repositório GitHub
1. Vai a [github.com](https://github.com) e faz login
2. Clica em **New repository**
3. Nome: `addressiq`
4. Clica **Create repository**
5. Faz upload de todos os ficheiros desta pasta

### 2. Deploy no Render
1. Vai a [render.com](https://render.com) e cria conta (grátis)
2. Clica **New → Web Service**
3. Conecta o teu repositório GitHub `addressiq`
4. Render deteta automaticamente o `render.yaml`
5. Clica **Deploy**
6. Aguarda ~2 minutos
7. O teu link aparece no topo: `https://addressiq.onrender.com`

### 3. Usar
- Abre o link no browser
- Cola a tua chave OpenRouter
- Faz upload da planilha
- Processa, revê, corrige e exporta

## Estrutura

```
addressiq/
├── app.py              # Backend Flask + API
├── db.py               # Base de dados SQLite
├── requirements.txt    # Dependências Python
├── render.yaml         # Config deploy automático
└── static/
    ├── index.html      # Frontend PWA
    ├── manifest.json   # Config PWA
    └── sw.js           # Service Worker
```

## Aprendizagem

O sistema aprende de duas formas:
- **Automática**: resultados de alta confiança são guardados como padrões
- **Manual**: correções do utilizador são guardadas como exemplos prioritários

Ambos os tipos são injetados automaticamente no prompt da IA nas próximas execuções.
