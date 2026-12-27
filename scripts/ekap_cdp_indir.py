import os
import time
from pathlib import Path

from seleniumbase import sb_cdp
from stealth_verify import (
    Budget,
    ChallengeHint,
    FileAuditSink,
    Settings,
    Status,
    StealthVerifier,
)

DEFAULT_EKAP_URL = "https://ekapv2.kik.gov.tr/ekap/search"
EKAP_URL = os.getenv("EKAP_URL", DEFAULT_EKAP_URL)
DOWNLOAD_DIR = Path("./downloaded_files")
AUDIT_LOG_PATH = Path("logs/ekap_verify_audit.jsonl")

SEL_FILTRELE = "#search-ihale"
SEL_ALIM_MAL = "#filter-button-1"
SEL_ALIM_DIGERLERI = ("#filter-button-2", "#filter-button-3", "#filter-button-4")
SEL_IHALE_DURUMU_BTN = (
    "#ihale-bilgi-filtreler ihale-multiselect-filtre:nth-of-type(1) .dx-dropdowneditor-button"
)
SEL_TEKLIF_ACIK = 'div.dx-list-item[aria-label="Teklif Vermeye Açık"]'
SEL_ILK_DOKUMAN_BTN = '#ihale-list dx-button[data-testid="A392191"]'


def verifier_olustur() -> StealthVerifier:
    settings = Settings(
        budget=Budget(
            max_attempts=3,
            max_total_seconds=60.0,
            max_vision_calls=4,
        ),
        backoff_base_seconds=0.5,
        backoff_max_seconds=8.0,
    )
    return StealthVerifier(
        settings=settings,
        audit_sinks=[FileAuditSink(str(AUDIT_LOG_PATH), mkdir_parents=True)],
    )


def dogrulama_gec(
    verifier: StealthVerifier,
    sb,
    asama: str,
    hint: ChallengeHint | None = None,
) -> None:
    if sb.is_element_visible('button:contains("Tekrar dene")'):
        print(f"[{asama}] 'Tekrar dene' ekranı görüldü, yeniden deneniyor...")
        sb.click('button:contains("Tekrar dene")')
        sb.sleep(2)

    result = verifier.verify(sb, hint=hint)
    print(
        f"[{asama}] status={result.status.value} "
        f"type={result.challenge_type.value} "
        f"plugin={result.plugin} "
        f"attempts={result.attempts} "
        f"audit_id={result.audit_id}"
    )

    if result.status not in (Status.SOLVED, Status.NOT_DETECTED):
        raise RuntimeError(
            f"[{asama}] Doğrulama başarısız: "
            f"status={result.status.value}, "
            f"code={result.error_code}, "
            f"message={result.error_message}"
        )


def sadece_mal_sec(sb) -> None:
    sb.wait_for_element_visible(SEL_ALIM_MAL, timeout=15)
    sb.scroll_into_view(SEL_ALIM_MAL)

    mal_class = sb.get_attribute(SEL_ALIM_MAL, "class") or ""
    if "active" not in mal_class.split():
        sb.click(SEL_ALIM_MAL)
        sb.sleep(0.3)

    for selector in SEL_ALIM_DIGERLERI:
        btn_class = sb.get_attribute(selector, "class") or ""
        if "active" in btn_class.split():
            sb.click(selector)
            sb.sleep(0.25)

    mal_class = sb.get_attribute(SEL_ALIM_MAL, "class") or ""
    if "active" not in mal_class.split():
        sb.click(SEL_ALIM_MAL)
        sb.sleep(0.25)


def indirme_bekle(onceki_dosyalar: set[Path], timeout: int = 60) -> Path | None:
    baslangic = time.time()
    while time.time() - baslangic < timeout:
        mevcut_dosyalar = set(DOWNLOAD_DIR.iterdir())
        yeni_dosyalar = mevcut_dosyalar - onceki_dosyalar
        tamamlananlar = [
            f for f in yeni_dosyalar
            if f.is_file() and not f.name.endswith((".crdownload", ".tmp", ".part"))
        ]
        if tamamlananlar:
            return tamamlananlar[0]
        time.sleep(1)
    return None


def ekap_en_ust_ihale_indir(
    url: str = EKAP_URL,
    indirme_hint: ChallengeHint | None = None,
) -> Path | None:
    DOWNLOAD_DIR.mkdir(exist_ok=True)
    verifier = verifier_olustur()
    sb = sb_cdp.Chrome()

    try:
        # Pencereyi tam ekran yap (<=900px genişlikte indirme butonu CSS ile gizleniyor)
        sb.maximize()

        # 1. EKAP'a git ve girişteki doğrulamayı geç
        sb.goto(url)
        sb.sleep(2)
        dogrulama_gec(verifier, sb, asama="giris")

        sb.wait_for_element_visible(SEL_FILTRELE, timeout=20)

        # 2. Alım Türü -> sadece "Mal"
        sadece_mal_sec(sb)

        # 3. İhale Durumu -> "Teklif Vermeye Açık"
        sb.scroll_into_view(SEL_IHALE_DURUMU_BTN)
        sb.click(SEL_IHALE_DURUMU_BTN)
        sb.wait_for_element_visible(SEL_TEKLIF_ACIK, timeout=10)
        sb.click(SEL_TEKLIF_ACIK)
        sb.sleep(0.3)

        # Dropdown'ı kapat
        sb.click(SEL_IHALE_DURUMU_BTN)
        sb.sleep(0.3)

        # 4. Filtrele butonuna bas ve listenin yenilenmesini bekle
        sb.click(SEL_FILTRELE)
        sb.sleep(3)
        sb.scroll_to_top()

        # 5. En üstteki ihalenin "Dokümanı Gör" (aşağı ok) butonuna tıkla
        onceki_dosyalar = set(DOWNLOAD_DIR.iterdir())
        onceki_sekmeler = len(sb.get_tabs())

        sb.wait_for_element_visible(SEL_ILK_DOKUMAN_BTN, timeout=15)
        sb.click(SEL_ILK_DOKUMAN_BTN)
        sb.sleep(2)

        # Yeni sekme açıldıysa o sekmeye geç
        if len(sb.get_tabs()) > onceki_sekmeler:
            sb.switch_to_newest_tab()
            sb.sleep(1.5)

        # 6. İndirme / yönlendirme sonrası açılan Visual QA CAPTCHA'yı StealthVerifier ile geç
        dogrulama_gec(verifier, sb, asama="indirme_captcha", hint=indirme_hint)

        # 7. Dosyanın inmesini bekle
        inen_dosya = indirme_bekle(onceki_dosyalar, timeout=60)
        if inen_dosya:
            print(f"Doküman indirildi: {inen_dosya.resolve()}")
        else:
            print("Zaman aşımı: Dosya indirilemedi.")
        return inen_dosya

    finally:
        sb.quit()


if __name__ == "__main__":
    ekap_en_ust_ihale_indir()