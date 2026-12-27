"""Componente de inscrição nas Cartas de Vida e Patrimônio (formulário + CSS + JS).

Uma fonte só para /cartas (cartas.html) e para o fim de cada carta (gerar_carta.py),
para os dois nunca divergirem. O envio vai para o backend (POST /cartas/inscrever),
que manda o e-mail de confirmação. Textos aprovados pela cadeia de peça pública em
25/09/2026 (compliance_audit d00c641c): mudou o texto, passa pela cadeia de novo.
"""
import html

BACKEND = "https://luana-backend-production.up.railway.app"

MICRO = ('Você recebe um e-mail para confirmar a inscrição. Uso seu endereço só para enviar '
         'as cartas. <a href="/privacidade">Política de Privacidade</a>')
MSG_OK = ("Falta um passo. Mandei um e-mail para você confirmar a inscrição. Se não aparecer "
          "em alguns minutos, olhe a pasta de spam ou de promoções.")
MSG_ERRO = "Não consegui registrar agora. Tente de novo em alguns minutos."

CSS = ""  # o estilo mora no site (paginas-fonte/extra.css)

JS = """<script>
(function(){
  var URL_='%(backend)s/cartas/inscrever', OK=%(ok)s, ERRO=%(erro)s;
  Array.prototype.forEach.call(document.querySelectorAll('form.insc-f'), function(f){
    var ret=f.parentNode.querySelector('.insc-ret'), bt=f.querySelector('button'), em=f.querySelector('input[type=email]');
    f.addEventListener('submit', function(ev){
      ev.preventDefault();
      if(!f.reportValidity()) return;
      bt.disabled=true; ret.className='insc-ret'; ret.textContent='';
      fetch(URL_,{method:'POST',headers:{'Content-Type':'application/json'},keepalive:true,
        body:JSON.stringify({email:em.value.trim(), origem:f.getAttribute('data-origem')||'/cartas',
                             site:(f.querySelector('.insc-hp')||{}).value||''})})
      .then(function(r){ if(!r.ok) throw new Error(r.status); return r.json(); })
      .then(function(){
        f.parentNode.classList.add('ok'); ret.textContent=OK;
        try{ if(window.gtag) gtag('event','inscricao_cartas',{origem:f.getAttribute('data-origem')}); }catch(e){}
      })
      .catch(function(){ bt.disabled=false; ret.className='insc-ret err'; ret.textContent=ERRO; });
    });
  });
})();
</script>"""


def js() -> str:
    import json
    return JS % {"backend": BACKEND, "ok": json.dumps(MSG_OK, ensure_ascii=False),
                 "erro": json.dumps(MSG_ERRO, ensure_ascii=False)}


def bloco(origem: str, kicker: str, titulo: str, apoio: str = "", uid: str = "1") -> str:
    ap = f'<p class="insc-ap">{html.escape(apoio)}</p>' if apoio else ""
    kk = f'<p class="insc-k">{html.escape(kicker)}</p>' if kicker else ""
    o = html.escape(origem, quote=True)
    return f"""<div class="insc" id="receber">
  {kk}
  <h3>{html.escape(titulo)}</h3>
  {ap}
  <form class="insc-f" data-origem="{o}" method="post" novalidate>
    <label class="insc-sr" for="insc-email-{uid}">Seu e-mail</label>
    <input id="insc-email-{uid}" type="email" name="email" autocomplete="email" inputmode="email" placeholder="Seu e-mail" required>
    <input class="insc-hp" type="text" name="site" tabindex="-1" autocomplete="off" aria-hidden="true">
    <button type="submit">Quero receber</button>
  </form>
  <p class="insc-micro">{MICRO}</p>
  <p class="insc-ret" role="status" aria-live="polite"></p>
</div>"""
