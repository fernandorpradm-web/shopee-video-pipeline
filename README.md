# Achadinhos Casa e Cozinha

Ferramenta interna de um afiliado (Mercado Livre e Shopee) que seleciona, uma vez por dia, produtos de **Casa e Cozinha** bem avaliados e mais vendidos, e publica as ofertas no canal público do Telegram [@achadinhosmamamiseller](https://t.me/achadinhosmamamiseller).

## Como funciona
1. Consulta, só para leitura, os rankings públicos de mais vendidos das categorias de Casa e Cozinha (API oficial do Mercado Livre: `domain_discovery` e `highlights`; API de afiliados da Shopee).
2. Filtra por preço, avaliação e popularidade.
3. Gera o link de afiliado do produto e publica a oferta no canal, com foto, preço e link para a página oficial do produto, onde a compra acontece.

## O que o aplicativo NÃO faz
- Não faz login de usuários nem acessa dados pessoais de compradores ou vendedores.
- Não cria, edita nem responde anúncios, pedidos ou mensagens.
- Não armazena dados além do id dos produtos já divulgados, para evitar repetição.

## Demonstração
- Canal com as ofertas publicadas: https://t.me/achadinhosmamamiseller
- Execução diária automática: GitHub Actions (`.github/workflows/gerar-videos.yml`)

Todas as publicações informam que os links são de afiliado.
