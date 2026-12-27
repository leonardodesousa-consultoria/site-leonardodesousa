# site-leonardodesousa

Site institucional (`leonardodesousa.com.br`). HTML estático, sem build, sem backend.
Fonte: `marca-consultoria/site-2026/maquetes-site/` (home e /links em `home-fonte`, o resto em `paginas-fonte`, as maquetes em `3d`). Não editar os HTML à mão.

## Publicação

O deploy é automático via **Publicação via Git** da KingHost: cada `push` na
branch `master` sincroniza os arquivos para a hospedagem. Não há passo de build.

Fluxo de edição:
1. Editar a fonte em `maquetes-site` e rodar `paginas-fonte/montar_tudo.sh`.
2. `git add`, `git commit`, `git push origin master`.
3. A KingHost sincroniza sozinha. Sem "Republish" manual.

## Estrutura

| Arquivo               | URL no ar        |
|-----------------------|------------------|
| `index.html`          | `/`              |
| `metodo.html`         | `/metodo`        |
| `familia-arantes.html` | `/familia-arantes` |
| `por-dentro.html`     | `/por-dentro`    |
| `sobre.html`          | `/sobre`         |
| `cartas.html`         | `/cartas`        |
| `conversa.html`       | `/conversa`      |
| `presente.html`       | `/presente`      |
| `privacidade.html`    | `/privacidade`   |
| `termos.html`         | `/termos`        |
| `foto-leo.webp`       | asset (hero /sobre) |
| `.htaccess`           | URLs limpas + HTTPS + cache |

URLs limpas (`/metodo` em vez de `/metodo.html`) são geridas pelo `.htaccess`.
