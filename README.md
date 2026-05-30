# GreenAlpTracker pro Home Assistant

Tento repozitář obsahuje neoficiální integraci **GreenAlpTracker** pro Home Assistant.
Umožňuje pravidelně získávat aktuální GPS polohu ze sledovací platformy GreenAlp a publikovat ji ve formátu JSON přes MQTT zprávu do vašeho MQTT brokeru. Zároveň v Home Assistantu automaticky vytvoří zařízení a entitu typu `device_tracker` pro zobrazení polohy na mapě.

---

> [!WARNING]
> **ZŘEKNUTÍ SE ODPOVĚDNOSTI (DISCLAIMER):**
> Tento software je neoficiální integrací třetí strany a je poskytován **"TAK JAK JE" (AS IS)**, bez jakýchkoliv záruk. Autor tohoto projektu není nijak spojen se službou GreenAlp.
> Používáním této integrace berete na vědomí, že tak činíte výhradně na vlastní nebezpečí. Autor se zříká jakékoliv odpovědnosti za případné škody, nefunkčnost služby, únik přihlašovacích údajů, zablokování účtu či jakékoliv jiné přímé či nepřímé následky způsobené používáním tohoto softwaru.

---

## Hlavní funkce
- Periodické stahování aktuální GPS polohy ze serverů GreenAlp.
- Generování a automatická obnova relace (`PHPSESSID`) na základě zadaného uživatelského jména a hesla (případně možnost zadat `PHPSESSID` ručně).
- Publikování polohy jako MQTT zprávy ve formátu:
  ```json
  {"latitude": 50.1, "longitude": 14.2, "gps_accuracy": 10}
  ```
- Automatické vytvoření zařízení **Agnes GreenAlp** a entity `device_tracker` v Home Assistantu.

---

## Jak integraci přidat do Home Assistantu

### Metoda A: Ruční instalace (doporučeno)
1. Stáhněte si tento repozitář (např. jako ZIP archiv) nebo jej naklonujte.
2. Zkopírujte složku `custom_components/greenalp_tracker` do adresáře s konfigurací vašeho Home Assistantu, konkrétně do složky `custom_components/`.
   Výsledná struktura souborů musí vypadat takto:
   ```text
   /config/custom_components/greenalp_tracker/manifest.json
   /config/custom_components/greenalp_tracker/config_flow.py
   /config/custom_components/greenalp_tracker/__init__.py
   ...
   ```
3. Restartujte Home Assistant.

### Metoda B: Instalace přes HACS (jako vlastní repozitář)
Jelikož má repozitář standardní strukturu `custom_components/`, můžete jej přidat do HACS:
1. Otevřete **HACS** v Home Assistantu.
2. V pravém horním rohu klikněte na tři tečky a zvolte **Vlastní repozitáře** (Custom repositories).
3. Vložte URL adresu vašeho GitHub repozitáře, zvolte typ **Integrace** (Integration) a klikněte na **Přidat**.
4. Následně integraci vyhledejte a stáhněte přes HACS.
5. Restartujte Home Assistant.

---

## Přidání zařízení v Home Assistantu

Po restartu můžete zařízení přidat přímo přes uživatelské rozhraní:

1. Přejděte do **Nastavení -> Zařízení a služby**.
2. V pravém dolním rohu klikněte na **Přidat integraci**.
3. Vyhledejte **GreenAlpTracker** a klikněte na něj.
4. Vyplňte konfigurační formulář:
   - **PHPSESSID**: Vaše ručně zkopírované PHPSESSID (volitelné).
   - **GreenAlp jméno** & **GreenAlp heslo**: Pokud je zadáte, integrace se při ukládání pokusí automaticky vygenerovat a spravovat platné `PHPSESSID`.
   - **Obnovit PHPSESSID po sekundách**: Interval pro automatické přihlášení (např. 21600 sekund = 6 hodin).
   - **GreenAlp changedafter hodnota**: Časový filtr pro stahování bodů (výchozí: `0`).
   - **GPS přesnost**: Přesnost GPS v metrech (výchozí: `10`).
   - **MQTT broker host** & **port**: Adresa vašeho MQTT brokeru (výchozí: `core-mosquitto` / `1883`).
   - **MQTT topic**: Téma, kam se bude posílat poloha (výchozí: `greenalp/agnes/location`).
   - **MQTT uživatel** & **heslo**: Přihlašovací údaje pro váš MQTT broker.
   - **Interval aktualizace v sekundách**: Jak často se má stahovat poloha z GreenAlp (výchozí: `60`).

---

## Použití v Home Assistant kartách
Po úspěšném nastavení vznikne v Home Assistantu zařízení **Agnes GreenAlp** s entitou `device_tracker.agnes_greenalp_location`. Tuto entitu můžete snadno vložit do karty typu **Mapa** (Map card):

```yaml
type: map
title: Agnes
auto_fit: true
hours_to_show: 12
entities:
  - device_tracker.agnes_greenalp_location
```
