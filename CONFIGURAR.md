# Configuração (passos manuais, uma vez só)

## 1. Canal público no Telegram (ofertas do dia)
1. Telegram → Novo canal → nome "Achadinhos Casa e Cozinha" → **Público** → escolha um @link.
2. Canal → Administradores → Adicionar → adicione o **mesmo bot** do pipeline (permissão de postar).
3. GitHub → Settings → Secrets and variables → Actions → New secret:
   `TELEGRAM_CANAL_ID` = `@seu_canal` (opcional: o workflow já usa `@achadinhosmamamiseller` por padrão)

## 2. Mercado Livre (minerador oficial)
1. https://developers.mercadolivre.com.br → Minhas aplicações → Criar aplicação
   (URL de redirect: `https://localhost`; escopo de leitura).
2. Secrets no GitHub: `ML_CLIENT_ID` e `ML_CLIENT_SECRET`.
3. A etiqueta de afiliado já está no código (`matt_word=mamamiseller`, `matt_tool=26976286`).
   Pode trocar pelos secrets `ML_MATT_WORD` / `ML_MATT_TOOL` (opcional).

Sem esses secrets o pipeline continua rodando só com a Shopee.

## O que roda todo dia (07h de Brasília)
1. Minera 3 achadinhos Shopee Casa e Cozinha (R$ 15–80, nota ≥ 4,6, ≥ 300 vendas).
2. Minera 3 mais vendidos de Casa e Cozinha no Mercado Livre (R$ 20–200).
3. Gera os vídeos e manda para o seu chat do Telegram (para postar no YouTube/TikTok).
4. Publica todas as ofertas no canal público com foto, preço de/por e link.
