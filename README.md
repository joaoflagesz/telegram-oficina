# Sistema da oficina com Telegram

Este projeto já vem pronto para:

- cadastrar peças manualmente pelo site
- receber foto enviada ao **Telegram** e salvar automaticamente no sistema
- pesquisar por placa, peça, fornecedor, local e observações
- funcionar com **SQLite** local

## 1) Como rodar

```bash
python -m venv .venv
```

### Windows
```bash
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

### Linux / macOS
```bash
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Depois abra:

```text
http://127.0.0.1:5000
```

## 2) Como criar o bot no Telegram

1. Abra o Telegram e procure por **@BotFather**.
2. Envie `/newbot`.
3. Escolha um nome para o bot.
4. Escolha um username terminando com `bot`.
5. O BotFather vai te entregar um **token**.
6. Copie esse token para o arquivo `.env` ou para a variável de ambiente `TELEGRAM_BOT_TOKEN`.

A criação do bot via @BotFather e o uso da Bot API são o fluxo oficial do Telegram. A FAQ oficial também explica que o bot precisa ser conectado ao seu backend via API, e a Bot API oficial define o uso de webhooks ou long polling para receber updates. citeturn407296search1turn407296search0

## 3) Como integrar ao site

Crie um arquivo `.env` baseado no `.env.example`:

```env
TELEGRAM_BOT_TOKEN=SEU_TOKEN
PUBLIC_BASE_URL=https://seu-site-publico.com
TELEGRAM_SECRET_PATH=telegram-webhook
TELEGRAM_ALLOWED_CHAT_IDS=
```

### Observação importante
O Telegram exige uma **URL pública** para webhook. A FAQ oficial informa que webhooks exigem certificado SSL válido e funcionam em portas específicas suportadas. citeturn407296search1

Ou seja:
- localmente, o site funciona normalmente para teste manual
- para o Telegram jogar a foto direto no site, o sistema precisa estar hospedado em uma URL pública HTTPS

## 4) Como descobrir o chat_id

### Opção simples
- adicione o bot em um grupo da oficina
- envie qualquer mensagem com foto para o bot ou grupo
- abra `/status` e depois teste o webhook hospedado
- ou temporariamente deixe `TELEGRAM_ALLOWED_CHAT_IDS` vazio

## 5) Como configurar o webhook

Depois de subir o sistema em uma URL pública e configurar as variáveis, acesse:

```text
https://seu-site-publico.com/configurar-webhook
```

Isso chama o método `setWebhook` da Bot API apontando para:

```text
https://seu-site-publico.com/telegram/telegram-webhook
```

A Bot API oficial documenta `setWebhook`, `getFile` e o recebimento de mídia via updates. Também documenta que arquivos podem ser baixados depois usando `getFile`. citeturn407296search0

## 6) Como mandar as fotos no Telegram

No Telegram, envie a foto com legenda neste padrão:

```text
PLACA: HAA1234 | PEÇA: Farol direito | FORNECEDOR: Auto Peças X | LOCAL: Prateleira B2 | OBS: Cliente urgente
```

O sistema tenta ler automaticamente esses campos da legenda.

## 7) Fluxo recomendado para a oficina

1. Criar grupo `Entrada de Peças - JI Auto Center`
2. Adicionar o bot ao grupo
3. Desativar privacidade do bot no BotFather, se quiser que ele enxergue melhor mensagens de grupo
4. Toda peça que chegar: mandar foto + legenda padrão
5. O site registra automaticamente no banco
6. Depois é só pesquisar no painel

A FAQ oficial do Telegram explica que bots em grupos podem não receber todas as mensagens se o privacy mode estiver ativado; bots admins ou com privacidade desativada recebem mais mensagens. citeturn407296search1

## 8) Limitações práticas

- o bot não “lê todo Telegram”; ele só recebe mensagens enviadas ao bot ou em chats/grupos onde está presente
- para automação real com webhook, você precisa hospedar o site
- sem hospedagem pública, o sistema ainda funciona manualmente

## 9) Sugestão de hospedagem

Para começar barato/grátis:
- Render
- Railway
- VPS barata

Se quiser usar em rede local da oficina e também receber Telegram, o melhor é hospedar online e acessar o painel pelo celular ou PC.
