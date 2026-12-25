import json, os, re, time
import requests

WEBHOOK = os.environ["WEBHOOK"]
ESTADO = "enviados.json"
API = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"
PARAMS = {"appid": 2138720, "count": 10, "maxlength": 0,
          "feeds": "steam_community_announcements"}  # só anúncios oficiais


def traduzir(texto):
    if not texto:
        return texto
    for tentativa in range(3):
        try:
            r = requests.post("https://translate.googleapis.com/translate_a/single",
                              params={"client": "gtx", "sl": "auto", "tl": "pt", "dt": "t"},
                              data={"q": texto}, timeout=30)
            r.raise_for_status()
            return "".join(parte[0] for parte in r.json()[0] if parte[0])
        except (requests.RequestException, ValueError) as erro:
            print("Falha na tradução:", erro.__class__.__name__,
                  getattr(erro.response if hasattr(erro, "response") else None, "status_code", ""))
            time.sleep(10 * (tentativa + 1))
    return texto  # envia o original se todas as tentativas falharem


def imagem(conteudo):
    achou = re.search(r'\[img(?: src="|\])([^"\[\]]+)', conteudo)
    if not achou:
        return None
    url = achou.group(1).strip().replace(
        "{STEAM_CLAN_IMAGE}", "https://clan.akamai.steamstatic.com/images")
    return url if url.startswith("http") else None


def limpar(conteudo):
    texto = re.sub(r"\[img[^\]]*\].*?\[/img\]", "", conteudo, flags=re.S)
    texto = re.sub(r"\[\*\]", "\n• ", texto)
    texto = re.sub(r"\[/(p|h\d)\]", "\n", texto)
    texto = re.sub(r"\[/?[a-z0-9*]+[^\]]*\]", "", texto, flags=re.I)  # tags BBCode
    texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
    return texto if len(texto) <= 1500 else texto[:1500].rsplit(" ", 1)[0] + "…"


try:
    with open(ESTADO) as f:
        enviados = json.load(f)
except FileNotFoundError:
    enviados = None

r = requests.get(API, params=PARAMS, timeout=30)
r.raise_for_status()
noticias = r.json()["appnews"]["newsitems"]

if enviados is None:  # primeira vez: envia só as 3 mais recentes
    enviados = [n["gid"] for n in noticias[3:]]

for n in reversed(noticias):
    if n["gid"] in enviados:
        continue
    embed = {"title": traduzir(n["title"])[:256], "url": n["url"],
             "description": traduzir(limpar(n["contents"]))[:4000]}
    foto = imagem(n["contents"])
    if foto:
        embed["image"] = {"url": foto}

    resposta = requests.post(WEBHOOK, json={"embeds": [embed]}, timeout=30)
    if not resposta.ok:
        raise SystemExit(f"Discord recusou o envio: {resposta.status_code} {resposta.text[:200]}")

    enviados.append(n["gid"])
    with open(ESTADO, "w") as f:
        json.dump(enviados[-100:], f)
    time.sleep(2)

print("Verificação concluída")
