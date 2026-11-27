"""KG NFS-e Desktop. Roda só em 127.0.0.1; o certificado A1 e a senha nunca saem deste computador."""
import base64, json, os, re, sys, threading, urllib.request, urllib.error, webbrowser
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from cryptography.hazmat.primitives.serialization import pkcs12
from pynfsenacional import Emissor
from pynfsenacional.config import ClienteConfig

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
DATA = Path(os.environ.get("APPDATA", Path.home())) / "KG-NFSe"
OUT = DATA / "notas"; OUT.mkdir(parents=True, exist_ok=True)
STATE, CERT = DATA / "dados.json", DATA / "certificado.pfx"
SENHA = {}  # senha do certificado: só em memória
PORT = 8765
dig = lambda s: re.sub(r"\D", "", str(s or ""))
tag = lambda xml, t: (re.search(rf"<{t}>([^<]*)</{t}>", xml or "") or [None, ""])[1]

def info_cert(raw, senha):
    k, c, _ = pkcs12.load_key_and_certificates(raw, senha.encode())
    if c is None: raise ValueError("Arquivo sem certificado.")
    fim = getattr(c, "not_valid_after_utc", None) or c.not_valid_after.replace(tzinfo=timezone.utc)
    return {"titular": c.subject.rfc4514_string().split(",")[0].replace("CN=", ""), "validade": fim.strftime("%d/%m/%Y"), "vencido": fim < datetime.now(timezone.utc)}

def emissor(c, amb):
    if not CERT.exists(): raise ValueError("Envie o certificado A1 em Configuração.")
    if "senha" not in SENHA: raise PermissionError("senha")
    if not (c.get("cnpj") and c.get("ibge") and c.get("cTribNac")): raise ValueError("Preencha CNPJ, município e código de tributação em Configuração.")
    serv = {"codigo_municipio_prestacao": dig(c["ibge"]), "cTribNac": dig(c["cTribNac"])}
    if c.get("cTribMun"): serv["cTribMun"] = c["cTribMun"]
    if c.get("pTotTribSN"): serv["tributos"] = {"pTotTribSN": c["pTotTribSN"]}
    cfg = {"id": "kg", "nome_cliente": "KG", "ambiente": amb, "certificado": {"path": str(CERT), "senha": SENHA["senha"]},
           "prestador": {"cnpj": dig(c["cnpj"]), "codigo_municipio": dig(c["ibge"]), "inscricao_municipal": c.get("im") or None,
                         "regime": {"opSimpNac": int(c.get("regime") or 3), "regApTribSN": int(c.get("regApTribSN") or 1), "regEspTrib": int(c.get("regEspTrib") or 0)}},
           "servico": serv}
    return Emissor(ClienteConfig.from_dict(cfg), ambiente=amb, out_dir=OUT)

def focus(metodo, ref, amb, token, corpo=None):
    if not token: raise ValueError("Informe o token da Focus NFe em Configuração > Avançado.")
    base = ("https://api" if amb == "producao" else "https://homologacao") + ".focusnfe.com.br/v2/nfsen"
    rq = urllib.request.Request(f"{base}?ref={ref}" if metodo == "POST" else f"{base}/{ref}", method=metodo,
        data=None if corpo is None else json.dumps(corpo).encode(),
        headers={"Authorization": "Basic " + base64.b64encode((token + ":").encode()).decode(), "Content-Type": "application/json"})
    try: r = urllib.request.urlopen(rq, timeout=60); code, txt = r.status, r.read()
    except urllib.error.HTTPError as x: code, txt = x.code, x.read()
    try: j = json.loads(txt)
    except Exception: j = {"raw": txt.decode("utf-8", "ignore")}
    return code, j

def focus_payload(c, t, valor, desc):
    agora = datetime.now().astimezone(); d = dig(t["doc"])
    return {"data_emissao": agora.isoformat(timespec="seconds"), "data_competencia": agora.strftime("%Y-%m-%d"),
        "codigo_municipio_emissora": int(dig(c["ibge"])), "cnpj_prestador": dig(c["cnpj"]), "inscricao_municipal_prestador": c.get("im") or "",
        "codigo_opcao_simples_nacional": int(c.get("regime") or 3), "regime_especial_tributacao": int(c.get("regEspTrib") or 0),
        ("cnpj_tomador" if len(d) == 14 else "cpf_tomador"): d, "razao_social_tomador": t["nome"], "email_tomador": t.get("email", ""),
        "codigo_municipio_prestacao": int(dig(c["ibge"])), "codigo_tributacao_nacional_iss": dig(c["cTribNac"]),
        "descricao_servico": desc, "valor_servico": float(valor), "tributacao_iss": 1, "tipo_retencao_iss": 1}

def acao(p):
    c, a = p["cfg"], p["acao"]; amb = "producao" if c.get("ambiente") == "producao" else "homologacao"
    if p.get("senha"): SENHA["senha"] = p["senha"]
    if c.get("provedor") == "focus":
        tk = c.get("focusToken")
        if a == "emitir":
            ref = "kg" + datetime.now().strftime("%Y%m%d%H%M%S%f")
            code, j = focus("POST", ref, amb, tk, focus_payload(c, p["tomador"], p["valor"], p["descricao"]))
            return {"emitida": False, "pendente": code < 300, "ref": ref, "erro_msg": None if code < 300 else json.dumps(j, ensure_ascii=False), "raw": j}
        if a == "consultar":
            code, j = focus("GET", p["ref"], amb, tk); s = str(j.get("status", ""))
            return {"status": {"autorizado": "Autorizada", "processando_autorizacao": "Processando", "erro_autorizacao": "Rejeitada", "cancelado": "Cancelada"}.get(s, "Processando"), "raw": j, "erro_msg": None if code < 300 else json.dumps(j, ensure_ascii=False)}
        if a == "cancelar":
            code, j = focus("DELETE", p["ref"], amb, tk, {"justificativa": p["justificativa"]})
            return {"ok": code < 300, "cancelada": code < 300, "erro_msg": None if code < 300 else json.dumps(j, ensure_ascii=False)}
        raise ValueError("ação inválida")
    e = emissor(c, amb)
    if a == "emitir":
        t = p["tomador"]; n = e.emitir(valor=p["valor"], descricao=p["descricao"], tomador={"cpf_cnpj": dig(t["doc"]), "nome": t["nome"]})
        r = {k: getattr(n, k) for k in ("status", "emitida", "numero_nfse", "chave_acesso", "erro_msg", "erros", "alertas")}
        if n.emitida and n.chave_acesso and n.nfse_xml:
            (OUT / f"{n.chave_acesso}.xml").write_text(n.nfse_xml, encoding="utf-8")
            try: n.danfse(OUT / f"{n.chave_acesso}.pdf")
            except Exception as x: r["alertas"] = (r["alertas"] or []) + [f"PDF não gerado ({x}). O XML foi salvo."]
        return r
    if a == "cancelar":
        r = e.cancelar(p["chave"], justificativa=p["justificativa"], motivo=int(p.get("motivo") or 1), modo=p.get("modo") or "direto")
        return {"ok": r.ok, "cancelada": r.cancelada, "erro_msg": r.erro_msg, "erros": r.erros}
    if a == "buscar":  # distribuição DF-e do Ambiente Nacional (gratuito)
        r = e.sincronizar_dfe(int(p.get("nsu") or 0), max_paginas=20); docs = []
        for d in r.documentos:
            if d.xml and d.chave_acesso: (OUT / f"{d.chave_acesso}.xml").write_text(d.xml, encoding="utf-8")
            toma = d.xml.split("<toma>")[-1] if d.xml and "<toma>" in d.xml else ""
            docs.append({"nsu": d.nsu, "chave": d.chave_acesso, "classe": d.classificar(c["cnpj"]), "evento": d.tipo_evento, "data": d.data_hora,
                         "num": tag(d.xml, "nNFSe"), "valor": tag(d.xml, "vServ") or tag(d.xml, "vLiq"), "tomador": tag(toma, "xNome")})
        return {"docs": docs, "ultimo_nsu": r.ultimo_nsu, "tem_mais": r.tem_mais, "erro": r.erro, "erros": r.erros}
    raise ValueError("ação inválida")

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ct="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, default=str).encode()
        self.send_response(code); self.send_header("content-type", ct + "; charset=utf-8"); self.send_header("content-length", len(b)); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/": return self.send(200, (BASE / "web/index.html").read_bytes(), "text/html")
        if u.path == "/api/state": return self.send(200, json.loads(STATE.read_text("utf-8")) if STATE.exists() else {})
        if u.path == "/api/arquivo":
            n = parse_qs(u.query).get("n", [""])[0]
            if not re.fullmatch(r"\d{40,60}\.(xml|pdf)", n) or not (OUT / n).exists(): return self.send(404, {"erro": "arquivo não encontrado"})
            return self.send(200, (OUT / n).read_bytes(), "application/pdf" if n.endswith("pdf") else "application/xml")
        self.send(404, {"erro": "não encontrado"})
    def do_POST(self):
        if self.headers.get("host", "").split(":")[0] not in ("127.0.0.1", "localhost"): return self.send(403, {"erro": "acesso negado"})
        p = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        try:
            if self.path == "/api/state": STATE.write_text(json.dumps(p, ensure_ascii=False), "utf-8"); return self.send(200, {"ok": True})
            if self.path == "/api/cert":
                raw = base64.b64decode(p["b64"]); i = info_cert(raw, p["senha"]); CERT.write_bytes(raw); SENHA["senha"] = p["senha"]; return self.send(200, i)
            if self.path == "/api/acao": return self.send(200, acao(p))
        except PermissionError: return self.send(401, {"erro": "senha"})
        except Exception as x:
            m = str(x) or x.__class__.__name__
            if self.path == "/api/cert": SENHA.clear(); m = "Senha incorreta ou o arquivo não é um certificado A1 válido (.pfx/.p12). Detalhe técnico: " + m
            return self.send(400, {"erro": m})
        self.send(404, {"erro": "não encontrado"})

if __name__ == "__main__":
    s = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    threading.Timer(1, lambda: webbrowser.open(f"http://127.0.0.1:{PORT}/")).start()
    print(f"KG NFS-e rodando em http://127.0.0.1:{PORT}  (feche esta janela para encerrar)"); s.serve_forever()
