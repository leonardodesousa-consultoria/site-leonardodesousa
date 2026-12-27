#!/usr/bin/env python3
"""Gera uma carta do site em /cartas/<slug> a partir de um Markdown com front matter.

Uso (na raiz do repo do site):
    python3 _molde/gerar_carta.py _molde/cartas/<slug>.md
    python3 _molde/gerar_carta.py --todas          # regenera todas as cartas de _molde/cartas/

O que faz, de uma vez:
  1. cartas/<slug>.html com o cabeçalho, o rodapé e o consentimento do site
     (a casca vem de _molde/casca.html, gerada em maquetes-site/paginas-fonte)
  2. schema BlogPosting + FAQPage + BreadcrumbList, autor e organização pelo @id
  3. sitemap.xml, llms.txt e a lista "Cartas recentes" de cartas.html atualizados

Sem dependência externa. O Markdown aceito está descrito em _molde/COMO-PUBLICAR.md.
"""
import datetime as dt
import glob
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carta_email  # noqa: E402  (versão e-mail da carta)
import inscricao  # noqa: E402  (formulário de inscrição nas cartas)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMINIO = "https://leonardodesousa.com.br"
ORG_ID = DOMINIO + "/#organizacao"
PERSON_ID = DOMINIO + "/sobre#leonardo-sousa"
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
DISCLAIMER = ("As informações compartilhadas têm caráter educativo e não constituem recomendação "
              "de investimento. Para orientação personalizada, contate um consultor de investimentos.")
OBRIGATORIOS = ["titulo", "slug", "descricao", "tema", "publicado", "atualizado", "resumo"]


class ErroCarta(Exception):
    pass


# ---------------------------------------------------------------- leitura

def ler_carta(caminho):
    txt = open(caminho, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", txt, re.S)
    if not m:
        raise ErroCarta(f"{caminho}: falta o front matter entre linhas '---'")
    meta = {}
    for linha in m.group(1).splitlines():
        if not linha.strip() or linha.strip().startswith("#"):
            continue
        k, _, v = linha.partition(":")
        meta[k.strip()] = v.strip().strip('"')
    if meta.get("tema") == "Impostos": meta["tema"] = "Tributação"  # um nome só para o tema, 27/12/2026
    faltam = [k for k in OBRIGATORIOS if not meta.get(k)]
    if faltam:
        raise ErroCarta(f"{caminho}: campos obrigatórios vazios: {', '.join(faltam)}")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", meta["slug"]):
        raise ErroCarta(f"{caminho}: slug só com minúsculas, números e hífen")
    for k in ("publicado", "atualizado"):
        dt.date.fromisoformat(meta[k])
    corpo, faq = separar_faq(m.group(2))
    if "—" in txt:
        raise ErroCarta(f"{caminho}: tem travessão (—). Regra da marca: zero travessão")
    return meta, corpo, faq


def separar_faq(md):
    partes = re.split(r"^## Perguntas frequentes\s*$", md, flags=re.M)
    if len(partes) == 1:
        return md, []
    corpo, bloco = partes[0], partes[1]
    faq = []
    for m in re.finditer(r"^### (.+?)\n(.*?)(?=^### |\Z)", bloco, re.S | re.M):
        resposta = m.group(2).strip()
        if resposta:
            faq.append((m.group(1).strip(), resposta))
    return corpo, faq


# ---------------------------------------------------------------- markdown

def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)

    def link(m):
        rot, url = m.group(1), m.group(2)
        ext = url.startswith("http") and "leonardodesousa.com.br" not in url
        extra = ' target="_blank" rel="noopener"' if ext else ""
        return f'<a href="{html.escape(url)}"{extra}>{rot}</a>'
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)


def md_para_html(md):
    linhas = md.strip("\n").split("\n")
    out, i = [], 0
    while i < len(linhas):
        l = linhas[i]
        if not l.strip():
            i += 1
            continue
        if l.startswith("## "):
            titulo = l[3:].strip()
            ancora = re.sub(r"[^a-z0-9]+", "-", normalizar(titulo)).strip("-")
            out.append(f'<h2 id="{ancora}">{inline(titulo)}</h2>')
            i += 1
        elif l.startswith("### "):
            out.append(f"<h3>{inline(l[4:].strip())}</h3>")
            i += 1
        elif l.startswith("> "):
            bloco = []
            while i < len(linhas) and linhas[i].startswith("> "):
                bloco.append(linhas[i][2:])
                i += 1
            out.append(f'<p class="art-resposta">{inline(" ".join(bloco))}</p>')
        elif l.startswith("|"):
            bloco = []
            while i < len(linhas) and linhas[i].startswith("|"):
                bloco.append(linhas[i])
                i += 1
            out.append(tabela(bloco))
        elif re.match(r"^- ", l):
            itens = []
            while i < len(linhas) and linhas[i].startswith("- "):
                itens.append(f"<li>{inline(linhas[i][2:].strip())}</li>")
                i += 1
            out.append("<ul>" + "".join(itens) + "</ul>")
        elif re.match(r"^\d+\. ", l):
            itens = []
            while i < len(linhas) and re.match(r"^\d+\. ", linhas[i]):
                itens.append(f"<li>{inline(re.sub(r'^\d+\. ', '', linhas[i]).strip())}</li>")
                i += 1
            out.append("<ol>" + "".join(itens) + "</ol>")
        else:
            bloco = []
            while i < len(linhas) and linhas[i].strip() and not re.match(r"^(#{2,3} |> |\||- |\d+\. )", linhas[i]):
                bloco.append(linhas[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(bloco))}</p>")
    return "\n".join(out)


def tabela(linhas):
    cel = lambda l: [c.strip() for c in l.strip().strip("|").split("|")]
    cab, corpo = cel(linhas[0]), [cel(l) for l in linhas[2:]]
    th = "".join(f'<th scope="col">{inline(c)}</th>' for c in cab)
    trs = "".join("<tr>" + "".join(
        (f'<th scope="row">{inline(c)}</th>' if j == 0 else f"<td>{inline(c)}</td>")
        for j, c in enumerate(r)) + "</tr>" for r in corpo)
    return f'<div class="art-tabela"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'


def pilha(corpo):
    """No celular, tabela de três colunas ou mais vira cartão, com o nome da coluna em cada linha."""
    def uma(m):
        cab = [re.sub(r"<[^>]+>", "", c) for c in re.findall(r"(?s)<th[^>]*>(.*?)</th>", m[0].split("</thead>")[0])]
        if len(cab) < 3:
            return m[0]
        def linha(l):
            nomes = iter(cab[1:])
            return re.sub(r"<td>", lambda _: f'<td data-l="{html.escape(html.unescape(next(nomes)), quote=True)}">', l[0])
        a, z = m[0].split("</thead>")
        return a.replace('class="art-tabela"', 'class="art-tabela pilha longa"') + "</thead>" + re.sub(r"(?s)<tr>.*?</tr>", linha, z)
    return re.sub(r'(?s)<div class="art-tabela">.*?</table>', uma, corpo)


def texto_puro(md):
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", md)
    return re.sub(r"[*#>|]", "", t)


def normalizar(t):
    import unicodedata
    return unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()


def data_extenso(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


# ---------------------------------------------------------------- página
# O desenho mora em _molde/casca.html (cabeçalho, estilo, rodapé, cookies) e _molde/final.html (chamada do fim).
# Os dois saem de maquetes-site/paginas-fonte/p3_cartas.py: mudou o menu ou o estilo do site, rodar lá.

def molde(nome):
    return open(os.path.join(RAIZ, "_molde", nome), encoding="utf-8").read()


def pagina_carta(slug, titulo_html, titulo_pag, desc, tema, resumo_html, by, capa, corpo, dados, og):
    """Uma carta inteira. Serve a carta nova (montar) e a conversão das já publicadas."""
    receber = inscricao.bloco(origem=f"carta:{slug}", kicker="", titulo="Receba a próxima carta",
                              apoio="Uma carta por semana, no seu e-mail.")
    main = f"""<article id="topo">
<header class="art-t"><div class="cx">
  <a class="volta" href="/cartas">Cartas de Vida e Patrimônio</a>
  <h1>{titulo_html}</h1>
  <p class="lead">{resumo_html}</p>
  <p class="art-by"><span>{tema}</span>{by}</p>
</div></header>
{capa}
<div class="art-c">
{corpo}
<aside class="art-autor" aria-label="Sobre o autor">
  <img src="/foto-leo.webp" alt="Leonardo Sousa" width="76" height="89" loading="lazy">
  <div>
    <p class="nm">Leonardo Sousa</p>
    <p>Consultor Patrimonial. Certificações CPA, C-Pro R e C-Pro I da ANBIMA. <a href="/sobre">Conheça a formação e a forma de trabalho</a>.</p>
  </div>
</aside>
{receber}
<p class="art-aviso">{DISCLAIMER}</p>
</div>
</article>
{molde("final.html")}"""
    main = pilha(main)
    main = main.replace('<div class="art-tabela pilha longa">', '<div class="art-tabela pilha longa" tabindex="0" role="region" aria-label="Tabela da carta">')
    main = main.replace('<div class="art-tabela">', '<div class="art-tabela" tabindex="0" role="region" aria-label="Tabela da carta">')
    h = molde("casca.html")
    for k, v in {"SLUG": slug, "TITULO": html.escape(titulo_pag, quote=True), "DESC": html.escape(desc, quote=True), "OG": og,
                 "DADOS": dados, "JS": inscricao.js(), "CORPO": main}.items():
        if "{{" + k + "}}" not in h:
            raise ErroCarta(f"_molde/casca.html mudou: não achei {{{{{k}}}}}")
        h = h.replace("{{" + k + "}}", v)
    return h


def schema(meta, url, faq):
    grafo = [{
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "@id": url + "#carta",
        "mainEntityOfPage": url,
        "url": url,
        "headline": meta["titulo"],
        "description": meta["descricao"],
        "inLanguage": "pt-BR",
        "datePublished": meta["publicado"] + "T09:00:00-03:00",
        "dateModified": meta["atualizado"] + "T09:00:00-03:00",
        "articleSection": meta["tema"],
        "image": DOMINIO + "/opengraph-2027-01.jpg",
        "author": {"@type": "Person", "@id": PERSON_ID, "name": "Leonardo Sousa",
                   "jobTitle": "Consultor Patrimonial", "url": DOMINIO + "/sobre"},
        "publisher": {"@type": "Organization", "@id": ORG_ID,
                      "name": "Leonardo Sousa - Consultoria Patrimonial",
                      "logo": {"@type": "ImageObject", "url": DOMINIO + "/favicon.png"}},
        "isPartOf": {"@type": "Blog", "name": "Cartas de Vida e Patrimônio", "url": DOMINIO + "/cartas"},
    }, {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Início", "item": DOMINIO + "/"},
            {"@type": "ListItem", "position": 2, "name": "Cartas", "item": DOMINIO + "/cartas"},
            {"@type": "ListItem", "position": 3, "name": meta["titulo"], "item": url},
        ],
    }]
    if faq:
        grafo.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": texto_puro(r).strip()}}
                           for q, r in faq],
        })
    return "".join('<script type="application/ld+json">\n' + json.dumps(g, ensure_ascii=False, indent=2)
                   + "\n</script>\n" for g in grafo)


CAPA_NA_PAGINA = False   # a arte da capa repete o título: fica no compartilhamento, no schema e no e-mail (27/12/2026)


def preparar_capa(slug):
    """Gera webp e jpg a partir de _molde/capas/<slug>.png. Devolve as URLs ou None."""
    origem = os.path.join(RAIZ, "_molde", "capas", slug + ".png")
    pasta = os.path.join(RAIZ, "cartas", "img")
    webp, jpg = os.path.join(pasta, slug + ".webp"), os.path.join(pasta, slug + ".jpg")
    if os.path.exists(origem):
        from PIL import Image
        os.makedirs(pasta, exist_ok=True)
        if not os.path.exists(jpg) or os.path.getmtime(jpg) < os.path.getmtime(origem):
            im = Image.open(origem).convert("RGB")
            im.resize((1600, 840), Image.LANCZOS).save(webp, "WEBP", quality=78, method=6)
            im.resize((1200, 630), Image.LANCZOS).save(jpg, "JPEG", quality=82, optimize=True, progressive=True)
    if os.path.exists(jpg) and os.path.exists(webp):
        return {"webp": f"/cartas/img/{slug}.webp", "jpg": f"{DOMINIO}/cartas/img/{slug}.jpg"}
    return None


def montar(meta, corpo, faq):
    url = f'{DOMINIO}/cartas/{meta["slug"]}'
    palavras = len(texto_puro(corpo + " ".join(q + " " + r for q, r in faq)).split())
    minutos = max(1, round(palavras / 200))
    capa = preparar_capa(meta["slug"])
    og = capa["jpg"] if capa else DOMINIO + "/opengraph-2027-01.jpg"
    esquema = schema(meta, url, faq).replace(f'"{DOMINIO}/opengraph-2027-01.jpg"', f'"{og}"')
    faq_html = ""
    if faq:
        itens = "".join(f"<details><summary>{inline(q)}</summary><div class=\"fb\">{md_para_html(r)}</div></details>"
                        for q, r in faq)
        faq_html = f'\n<section class="art-faq" aria-labelledby="faq"><h2 id="faq">Perguntas frequentes</h2><div class="faq">{itens}</div></section>'
    atualizado = ""
    if meta["atualizado"] != meta["publicado"]:
        atualizado = f'<span>Atualizada em <time datetime="{meta["atualizado"]}">{data_extenso(meta["atualizado"])}</time></span>'
    by = f"""
      <span>Por <a href="/sobre">Leonardo Sousa</a>, Consultor Patrimonial</span>
      <span>Publicada em <time datetime="{meta["publicado"]}">{data_extenso(meta["publicado"])}</time></span>
      {atualizado}
      <span>{minutos} min de leitura</span>
    """
    figura = ""
    if capa and CAPA_NA_PAGINA:
        figura = (f'<figure class="art-capa"><img src="{capa["webp"]}" width="1600" height="840" '
                  f'alt="Capa da carta: {html.escape(meta["titulo"], quote=True)}" decoding="async" fetchpriority="high"></figure>')
    return pagina_carta(slug=meta["slug"], titulo_html=inline(meta["titulo"]), titulo_pag=f'{meta["titulo"]} · Leonardo Sousa',
                        desc=meta["descricao"], tema=html.escape(meta["tema"]), resumo_html=inline(meta["resumo"]), by=by, capa=figura,
                        corpo=md_para_html(corpo) + faq_html, dados=esquema, og=og)


# ---------------------------------------------------------------- índices

def todas_as_cartas():
    cartas = []
    for f in sorted(glob.glob(os.path.join(RAIZ, "_molde", "cartas", "*.md"))):
        meta, _, _ = ler_carta(f)
        if meta.get("rascunho", "").lower() in ("sim", "true", "1"):
            continue
        cartas.append(meta)
    return sorted(cartas, key=lambda m: m["publicado"], reverse=True)


def atualizar_sitemap(cartas):
    p = os.path.join(RAIZ, "sitemap.xml")
    s = open(p, encoding="utf-8").read()
    s = re.sub(r"\s*<url><loc>https://leonardodesousa\.com\.br/cartas/[^<]+</loc>.*?</url>", "", s, flags=re.S)
    novas = "".join(f'\n  <url><loc>{DOMINIO}/cartas/{c["slug"]}</loc><lastmod>{c["atualizado"]}</lastmod>'
                    f'<changefreq>yearly</changefreq><priority>0.7</priority></url>' for c in cartas)
    s = s.replace("\n</urlset>", novas + "\n</urlset>")
    open(p, "w", encoding="utf-8").write(s)


def atualizar_llms(cartas):
    p = os.path.join(RAIZ, "llms.txt")
    s = open(p, encoding="utf-8").read()
    s = re.sub(r"\n## Cartas no site\n.*?(?=\n## |\Z)", "", s, flags=re.S)
    if cartas:
        linhas = "\n".join(f'- [{c["titulo"]}]({DOMINIO}/cartas/{c["slug"]}): {c["descricao"]}' for c in cartas)
        bloco = f"\n## Cartas no site\n\n{linhas}\n"
        s = s.replace("\n## Onde mais publica", bloco + "\n## Onde mais publica", 1)
    open(p, "w", encoding="utf-8").write(s)


def atualizar_indice(cartas):
    """/cartas: a mais recente em destaque e as outras em lista."""
    p = os.path.join(RAIZ, "cartas.html")
    s = open(p, encoding="utf-8").read()
    ini, fim = "<!-- CARTAS-SITE:INICIO -->", "<!-- CARTAS-SITE:FIM -->"
    if ini not in s or not cartas:
        raise ErroCarta("cartas.html mudou: não achei o marcador CARTAS-SITE")
    e, n = html.escape, cartas[0]
    itens = f"""
<a class="nova-c" href="/cartas/{n["slug"]}"><div><p class="toc-meta">{e(n["tema"])}, {data_extenso(n["publicado"])}</p><h3>{e(n["titulo"])}</h3><p class="toc-sub">{e(n["descricao"])}</p><span class="ir">Ler a carta</span></div></a>
<h2 style="margin:clamp(56px,7vw,104px) 0 clamp(24px,3vw,40px)">As <em>anteriores</em></h2>""" + "".join(f"""
<a class="toc-item" href="/cartas/{c["slug"]}"><span class="toc-meta">{e(c["tema"])}<br>{data_extenso(c["publicado"])}</span><h3>{e(c["titulo"])}</h3><span class="toc-sub">{e(c["descricao"])}</span></a>""" for c in cartas[1:])
    s = re.sub(re.escape(ini) + r".*?" + re.escape(fim), lambda _m: ini + itens + "\n" + fim, s, count=1, flags=re.S)
    open(p, "w", encoding="utf-8").write(s)


def atualizar_home(cartas):
    """Seção #cartas da index.html: as três mais recentes, com link para a página no site."""
    p = os.path.join(RAIZ, "index.html")
    s = open(p, encoding="utf-8").read()
    ini, fim = "<!-- CARTAS-HOME:INICIO -->", "<!-- CARTAS-HOME:FIM -->"
    if ini not in s:
        m = re.search(r'(<div class="letters">)(.*?)(\s*<article class="lcard sub)', s, flags=re.S)
        if not m:
            raise ErroCarta("index.html mudou: não achei a grade de cartas da home")
        s = s[:m.start(2)] + f"\n      {ini}\n      {fim}" + s[m.end(2):]
    itens = "".join(f"""
      <article class="lcard rev d{i}">
        <div class="lc-meta">Carta · {html.escape(c["tema"])}</div>
        <h3>{html.escape(c["titulo"])}</h3>
        <p>{html.escape(c["descricao"])}</p>
        <a class="tlink" href="/cartas/{c["slug"]}" aria-label="Ler a carta: {html.escape(c["titulo"], quote=True)}">Ler a carta</a>
      </article>""" for i, c in enumerate(cartas[:3], start=1))
    s = re.sub(re.escape(ini) + r".*?" + re.escape(fim), lambda _m: ini + itens + "\n      " + fim, s, count=1, flags=re.S)
    open(p, "w", encoding="utf-8").write(s)


def atualizar_links(cartas):
    """A carta mais recente na links.html, entre os marcadores CARTA-LINKS. Sem marcador (página antiga), não mexe."""
    p = os.path.join(RAIZ, "links.html")
    s = open(p, encoding="utf-8").read()
    ini, fim = "<!-- CARTA-LINKS:INICIO -->", "<!-- CARTA-LINKS:FIM -->"
    if ini not in s or not cartas:
        return
    c = cartas[0]
    item = f'<li><a href="/cartas/{c["slug"]}"><b>{html.escape(c["titulo"])}</b><span>Carta mais recente</span></a></li>'
    s = re.sub(re.escape(ini) + r".*?" + re.escape(fim), lambda _m: ini + item + fim, s, count=1, flags=re.S)
    open(p, "w", encoding="utf-8").write(s)


# ---------------------------------------------------------------- main

def gerar(caminho):
    meta, corpo, faq = ler_carta(caminho)
    os.makedirs(os.path.join(RAIZ, "cartas"), exist_ok=True)
    destino = os.path.join(RAIZ, "cartas", meta["slug"] + ".html")
    open(destino, "w", encoding="utf-8").write(montar(meta, corpo, faq))
    saida = os.path.join(RAIZ, "_molde", "saida")
    os.makedirs(saida, exist_ok=True)
    capa = preparar_capa(meta["slug"])
    doc, texto = carta_email.montar_email(meta, corpo, faq, md_para_html, DOMINIO, DISCLAIMER,
                                          capa_url=capa["jpg"] if capa else None)
    if "\u2014" in texto:
        raise ErroCarta("a versão e-mail tem travessão")
    open(os.path.join(saida, meta["slug"] + ".email.html"), "w", encoding="utf-8").write(doc)
    open(os.path.join(saida, meta["slug"] + ".email.txt"), "w", encoding="utf-8").write(texto)
    print(f"ok  /cartas/{meta['slug']}  ({len(faq)} perguntas no FAQ)")


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    arquivos = sorted(glob.glob(os.path.join(RAIZ, "_molde", "cartas", "*.md"))) if args == ["--todas"] else args
    try:
        for a in arquivos:
            meta, _, _ = ler_carta(a)
            if meta.get("rascunho", "").lower() in ("sim", "true", "1"):
                print(f"pula (rascunho)  {a}")
                continue
            gerar(a)
        cartas = todas_as_cartas()
        atualizar_sitemap(cartas)
        atualizar_llms(cartas)
        atualizar_indice(cartas)
        atualizar_home(cartas)
        atualizar_links(cartas)
        print(f"sitemap, llms.txt, /cartas e home atualizados ({len(cartas)} cartas no site)")
    except ErroCarta as e:
        sys.exit(f"ERRO: {e}")


if __name__ == "__main__":
    main()
