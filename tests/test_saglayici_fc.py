"""Provider/model selection and the local gateway — no network, no GUI.

    "C:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe" tests\\test_saglayici_fc.py

What this covers:
  * the catalog (Claude, Copilot, OpenCode Go, DeepSeek, OpenRouter)
  * the stored selection ("provider|model") and its fallbacks
  * `--model` per provider (the gateway path must use the CONSTANT id)
  * the generated LiteLLM config (prefix, key by reference, no secret)
  * the Copilot token folder resolution
  * the transport environment (gateway credentials replace the Anthropic key)

Deliberately NOT here: starting LiteLLM or calling a provider. That needs
network and credentials; it is a manual smoke test (see README).
"""

import json
import os
import sys
import tempfile
import traceback

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

os.environ["KEDICAD_LOG_DIR"] = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "_gunlukler")

RAPOR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     "_son_saglayici.txt")
open(RAPOR, "w", encoding="utf-8").close()

gecti = basarisiz = atlandi = 0


def yaz(m):
    try:
        print(m)
    except Exception:
        pass
    with open(RAPOR, "a", encoding="utf-8") as f:
        f.write(str(m) + "\n")


def kontrol(ad, kosul, ek=""):
    global gecti, basarisiz
    if kosul:
        gecti += 1
        yaz("  OK   %s" % ad)
    else:
        basarisiz += 1
        yaz("  HATA %s   %s" % (ad, ek))


def bolum(ad):
    yaz("\n--- %s ---" % ad)


try:
    from kedicad import config as _ayar
    from kedicad import gecidevi as _gecidevi
    from kedicad import saglayicilar as _s

    # ---------------------------------------------------------------- catalog
    bolum("katalog")
    kimlikler = [s.kimlik for s in _s.SAGLAYICILAR]
    for gerekli in ("anthropic", "copilot", "opencode", "deepseek",
                    "openrouter"):
        kontrol(f"{gerekli} katalogda", gerekli in kimlikler, kimlikler)
    kontrol("her saglayicinin modeli var",
            all(s.modeller for s in _s.SAGLAYICILAR))
    kontrol("bilinmeyen kimlik varsayilana duser",
            _s.bul("yok").kimlik == "anthropic")

    # ------------------------------------------------------------- selection
    bolum("secim kodu")
    kod = _s.secim_kodu("copilot", "gpt-5.5")
    kontrol("kod provider|model", kod == "copilot|gpt-5.5", kod)
    kontrol("cozum roundtrip", _s.secim_coz(kod) == ("copilot", "gpt-5.5"))
    kontrol("bos kod varsayilan",
            _s.secim_coz("") == ("anthropic", ""))
    kontrol("bilinmeyen provider adi varsayilana duser",
            _s.secim_coz("zzz|x")[0] == "anthropic")

    bolum("--model argumani")
    kontrol("anthropic opus aynen gecer",
            _s.cli_modeli("anthropic", "opus") == "opus")
    kontrol("anthropic sonnet aynen gecer",
            _s.cli_modeli("anthropic", "sonnet") == "sonnet")
    kontrol("gecidevi SABIT ada gider",
            _s.cli_modeli("copilot", "gpt-5.5") == _s.GATEWAY_MODEL)
    kontrol("opencode da sabit ada gider",
            _s.cli_modeli("opencode", "glm-5.3-flash") == _s.GATEWAY_MODEL)
    kontrol("sabit ad claude- ile baslar (CLI kurali)",
            _s.GATEWAY_MODEL.startswith("claude-"))

    bolum("gecerli model")
    _op = _s.bul("opencode")
    kontrol("bos model ilk modeli secer",
            _s.gecerli_model(_op, "") == _op.modeller[0][0])
    kontrol("bilinmeyen model ilk modele duser",
            _s.gecerli_model(_op, "yok-boyle") == _op.modeller[0][0])
    kontrol("bilinen model korunur",
            _s.gecerli_model(_op, "glm-5.4") == "glm-5.4")

    # ------------------------------------------------------------ persistence
    bolum("secim kaliciligi")
    _eski = _ayar.metin("ProviderModel")
    try:
        _ayar.yaz("ProviderModel", "")
        kontrol("bos kayit = anthropic + Model",
                _ayar.saglayici_secimi()[0] == "anthropic")
        _ayar.saglayici_ayarla("copilot", "gpt-5.5")
        kontrol("copilot secimi kaydedildi",
                _ayar.saglayici_secimi() == ("copilot", "gpt-5.5"),
                _ayar.saglayici_secimi())
        _ayar.saglayici_ayarla("opencode", "kimi-k3")
        kontrol("opencode secimi kaydedildi",
                _ayar.saglayici_secimi() == ("opencode", "kimi-k3"),
                _ayar.saglayici_secimi())
        _ayar.saglayici_ayarla("anthropic", "sonnet")
        kontrol("anthropic'e donunce Model gecerli",
                _ayar.saglayici_secimi() == ("anthropic", "sonnet"),
                _ayar.saglayici_secimi())
        kontrol("anthropic secimi ProviderModel'i temizler",
                _ayar.metin("ProviderModel") == "")
        _ayar.yaz("ProviderModel", "copilot|yok-boyle-model")
        kontrol("bozuk model ilk modele duşer",
                _ayar.saglayici_secimi() ==
                ("copilot", _s.bul("copilot").modeller[0][0]),
                _ayar.saglayici_secimi())
    finally:
        _ayar.yaz("ProviderModel", _eski)

    # -------------------------------------------------------------- consent
    bolum("veri paylasim izni saglayiciya bagli")
    from kedicad import izin as _izin

    _eski_onay = _ayar.metin("ProviderModel")
    try:
        _ayar.saglayici_ayarla("anthropic", "opus")
        _i1 = _izin.imza()
        _s1 = _izin.soru_metni()
        kontrol("Claude metni Anthropic diyor", "Anthropic" in _s1, _s1[:80])
        _ayar.saglayici_ayarla("opencode", "glm-5.3-flash")
        _i2 = _izin.imza()
        _s2 = _izin.soru_metni()
        kontrol("saglayici degisince imza degisir (yeniden izin)",
                _i1 != _i2, (_i1, _i2))
        kontrol("metin yeni saglayiciyi adlandiriyor",
                "OpenCode Go" in _s2, _s2[:120])
        kontrol("metin modeli de soyluyor", "glm-5.3-flash" in _s2, _s2[:120])
    finally:
        _ayar.yaz("ProviderModel", _eski_onay)

    # ------------------------------------------------------------ credentials
    bolum("API anahtarlari")
    with tempfile.TemporaryDirectory() as td:
        _gercek = _ayar.veri_dizini
        _ayar.veri_dizini = lambda: __import__("pathlib").Path(td)
        try:
            _ayar.anahtar_yaz("openrouter", "sk-or-test")
            kontrol("anahtar dosyaya yazildi",
                    _ayar.anahtar("openrouter") == "sk-or-test",
                    _ayar.anahtar("openrouter"))
            _p = os.path.join(td, "credentials.json")
            kontrol("kimlik dosyasi olustu", os.path.isfile(_p), _p)
            kontrol("dosya 0600",
                    (os.stat(_p).st_mode & 0o777) == 0o600,
                    oct(os.stat(_p).st_mode & 0o777))
            _icerik = json.loads(open(_p, encoding="utf-8").read())
            kontrol("dosyada yalnizca yazilan anahtar var",
                    list(_icerik) == ["openrouter"], _icerik)
            _ayar.anahtar_yaz("openrouter", "")
            kontrol("bos deger anahtari siler",
                    _ayar.anahtar("openrouter") == "")
        finally:
            _ayar.veri_dizini = _gercek

    if os.environ.get("DEEPSEEK_API_KEY"):
        kontrol("ortam degiskeni dosyadan once gelir",
                _ayar.anahtar("deepseek") ==
                os.environ["DEEPSEEK_API_KEY"].strip())
    else:
        atlandi += 1
        yaz("  ATLA ortam degiskeni testi (DEEPSEEK_API_KEY yok)")

    # --------------------------------------------------------------- gateway
    bolum("gecidevi yapilandirmasi")
    _oc = _s.bul("opencode")
    _y = _gecidevi._yaml(_oc, "glm-5.3-flash", "MASTER123")
    kontrol("public ad sabit", _s.GATEWAY_MODEL in _y, _y)
    kontrol("litellm oneki dogru",
            f"model: opencode_go/glm-5.3-flash" in _y, _y)
    kontrol("anahtar ORTAM referansi (dosyada sir yok)",
            "os.environ/OPENCODE_API_KEY" in _y, _y)
    kontrol("master key yazildi", "master_key: MASTER123" in _y, _y)

    _yo = _gecidevi._yaml(_oc, "glm-5.3-flash", "MASTER123", "sid123")
    kontrol("opencode oturum basligi yazildi (400 MissingSessionID)",
            "x-opencode-session: sid123" in _yo, _yo)

    _cp = _s.bul("copilot")
    _yc = _gecidevi._yaml(_cp, "gpt-5.5", "MASTER123")
    kontrol("copilot oneki dogru", "model: github_copilot/gpt-5.5" in _yc, _yc)
    kontrol("copilot'ta api_key satiri YOK", "api_key" not in _yc, _yc)
    kontrol("copilot'ta oturum basligi YOK",
            "x-opencode-session" not in _yc, _yc)

    bolum("copilot token klasoru")
    with tempfile.TemporaryDirectory() as td:
        open(os.path.join(td, "access-token"), "w").write("x")
        _onceki = os.environ.get("GITHUB_COPILOT_TOKEN_DIR")
        os.environ["GITHUB_COPILOT_TOKEN_DIR"] = td
        try:
            kontrol("ortam degiskeni oncelikli",
                    _gecidevi._copilot_token_dir() == td,
                    _gecidevi._copilot_token_dir())
        finally:
            if _onceki is None:
                os.environ.pop("GITHUB_COPILOT_TOKEN_DIR", None)
            else:
                os.environ["GITHUB_COPILOT_TOKEN_DIR"] = _onceki

    # ------------------------------------------------------- transport wiring
    bolum("transport")
    from PySide import QtCore as _QC
    _app = _QC.QCoreApplication.instance() or _QC.QCoreApplication([])
    from kedicad.transport import transport as _T

    _eski_secim = _ayar.metin("ProviderModel")
    _gercek_hazirla = _gecidevi.hazirla
    try:
        _ayar.saglayici_ayarla("copilot", "gpt-5.5")
        _gecidevi.hazirla = lambda: ("http://127.0.0.1:65535", "tok123")
        _t = _T.KaliciTransport()
        _argv = _t._argv()
        kontrol("argv gateway sabit modeli kullaniyor",
                _argv[_argv.index("--model") + 1] == _s.GATEWAY_MODEL,
                _argv[_argv.index("--model") + 1])
        _e = _t._proc._ortam()
        kontrol("ANTHROPIC_BASE_URL gateway'e isaret ediyor",
                _e.value("ANTHROPIC_BASE_URL") == "http://127.0.0.1:65535",
                _e.value("ANTHROPIC_BASE_URL"))
        kontrol("ANTHROPIC_AUTH_TOKEN gateway anahtari",
                _e.value("ANTHROPIC_AUTH_TOKEN") == "tok123")
        kontrol("ANTHROPIC_API_KEY kaldirildi (yanlis faturalama olmasin)",
                not _e.contains("ANTHROPIC_API_KEY"))

        _ayar.saglayici_ayarla("anthropic", "opus")
        _argv = _t._argv()
        kontrol("anthropic'te --model opus",
                _argv[_argv.index("--model") + 1] == "opus",
                _argv[_argv.index("--model") + 1])
    finally:
        _gecidevi.hazirla = _gercek_hazirla
        _ayar.yaz("ProviderModel", _eski_secim)

except Exception:
    basarisiz += 1
    yaz("  HATA test dosyasi patladi")
    yaz(traceback.format_exc())

yaz("\n%d gecti, %d basarisiz, %d atlandi" % (gecti, basarisiz, atlandi))
sys.exit(1 if basarisiz else 0)
