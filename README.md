![Brændeovns- & Varmefordelings-Assistent logo](assets/logo.png)

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge)](https://hacs.xyz/)
[![CI](https://img.shields.io/github/actions/workflow/status/MRDonnii/braendeovn_assistent/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/MRDonnii/braendeovn_assistent/actions/workflows/ci.yml)
[![GitHub Release](https://img.shields.io/github/v/release/MRDonnii/braendeovn_assistent?include_prereleases&style=for-the-badge)](https://github.com/MRDonnii/braendeovn_assistent/releases)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-Integration-18BCF2.svg?style=for-the-badge&logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)

# Brændeovns- & Varmefordelings-Assistent

**Brændeovns- & Varmefordelings-Assistent** er en produktionsklar Home Assistant-integration (HACS), der registrerer brændeovnens faser, giver besked når det er tid til nyt brænde, sænker rummets termostater sikkert og styrer varmefordeling/pejsetilstand.

---

## Hvad gør den & hvad bruges den til?

Når brændeovnen kører godt, ender man ofte enten med at glemme at lægge nyt brænde på før gløderne er døde — eller med at radiatorer og gulvvarme fortsætter med at varme for fuld kraft i samme rum.

- **Læser ovnens 5 faser automatisk:** Skelner mellem `Slukket`, `Optænding`, `Brænder`, `Tid til brænde` og `Gløder` ud fra røg- eller rumtemperatur.
- **Perfekt timing til nyt brænde:** Sender besked når glødelaget er ideelt til et nyt stykke brænde — giver renere forbrænding og mindre røg.
- **Spar på den dyre varme:** Sænker automatisk termostater i brændeovnsrummet mens der fyres, gendanner dem sikkert bagefter, og kan starte varmefordeling/ventilations-pejsetilstand.
- **Hvem er den til?** Alle med brændeovn eller pejs, der vil have mere varme ud af hvert stykke træ og færre fejlfyringer.

## Tilhørende dashboard-kort

Integrationen har sit eget skræddersyede Lovelace-kort i kortpakken **[MRDonnii/ha-smart-home-cards](https://github.com/MRDonnii/ha-smart-home-cards)** (installeres nemt via HACS):

- **Dedikeret kort:** `custom:ha-braendeovn-assistent-card` — viser live-status, nøgletal og hurtige betjeningsknapper i et gennemført, mobilvenligt design.
- **Samlet hus-overblik (`custom:ha-hus-helbred-card`):** Indgår også som en del af det samlede sundheds- og driftsoverblik i `ha-smart-home-cards`, så du kan se husets tilstand på ét kort.

---

## Funktioner

- **Automatisk brændeovns-detektion i 5 faser:**
  - `off` (Slukket)
  - `lighting` (Optænding — hurtig temperaturstigning i °C/time)
  - `burning` (Brænder — aktiv forbrænding)
  - `refuel` (Tid til brænde — temperatur falder fra toppen mens ovnen stadig er varm)
  - `cooling` (Afkøler — brændeovnen brænder ud)
- **Understøtter både rumtemperatur-sensor og valgfri ovn-/røgrørssensor:**
  - Fungerer med en helt almindelig rumtemperatur-sensor via rullende temperaturstigning (°C/time).
  - Tilføjes en brændeovns- eller røgrørstemperatur-sensor, bruges den til hurtigere og endnu mere præcis fasedetektion.
- **Sikker termostat-koordination (`climate.*`):**
  - Når brændeovnen er aktiv og rumtemperaturen når den valgte grænse, gemmes de oprindelige setpunkter sikkert i Home Assistants `Store` (overlever genstart), før termostaterne sænkes.
  - Når brændeovnen slukker — eller hvis auto-styring slås fra — gendannes de oprindelige setpunkter automatisk.
- **Fleksibel varmefordeling & ventilation (`fan.*`, `switch.*`, `select.*`):**
  - Aktiverer automatisk blæser, cirkulationskontakt eller HRV-/ventilations-tilstand (f.eks. pejsetilstand via `select.*`) ved overtemperatur, og gendanner den oprindelige tilstand bagefter.
- **Indfyrings-påmindelser med respekt for nattesøvnen:**
  - `binary_sensor` + rate-limittet notifikation (`notify.*`) med konfigurerbare stille-timer og en hurtig **Påmindelser**-switch ("stop påmindelser i aften").
- **Manuel styring & services:**
  - Knapper og services til at registrere nyt brænde (`log_refuel`) eller afslutte fyringen med det samme (`stop_session`).

---

## Installation via HACS

1. Åbn **HACS → Integrationer → ⋮ → Brugerdefinerede repositories**.
2. Tilføj `https://github.com/MRDonnii/braendeovn_assistent` med kategorien **Integration**.
3. Søg efter **Brændeovns- & Varmefordelings-Assistent** og klik **Download**.
4. Genstart Home Assistant.
5. Gå til **Indstillinger → Enheder og tjenester → Tilføj integration** og søg efter **Brændeovns- & Varmefordelings-Assistent**.

---

## Konfiguration (UI Config Flow & Options Flow)

Opsætningen sker i tre overskuelige trin — og alt kan justeres senere under **Konfigurer**:

1. **Sensorer, termostater og varmefordeling:**
   - Rumtemperatur-sensor (`sensor.*` med `temperature`)
   - Valgfri brændeovns-/røgrørstemperatur-sensor (`sensor.*`)
   - Valgfrie termostater i rummet (`climate.*`)
   - Valgfri ventilations-/varmefordelings-entitet (`fan.*`, `switch.*` eller `select.*` med aktiv/gendan-option)
2. **Tærskler og regulering:**
   - Stigningsrate for optænding (°C/time, standard `1.5`)
   - Rumtemperatur for varmefordeling / termostat-sænkning (°C, standard `23.0`)
   - Temperaturfald fra top før genfyring (°C, standard `0.8`)
   - Termostat-sænkning (°C, standard `3.0`)
   - Aktiv grænse for ovntemperatur-sensor (°C, standard `45.0`)
3. **Påmindelser og stille-timer:**
   - Notifikationstjenester (kommasepareret, f.eks. `notify.mobile_app_telefon`)
   - Stille-timer start og slut (standard `22:00` – `07:00`)
   - Minimum pause mellem påmindelser (standard `20` min)

---

## Entiteter

| Entitet | Type | Beskrivelse |
| --- | --- | --- |
| `sensor.braendeovn_assistent_tilstand` | Sensor (`enum`) | Aktuel fase (`off`, `lighting`, `burning`, `refuel`, `cooling`) samt attributter med temperaturer, antal indfyringer og status |
| `sensor.braendeovn_assistent_temperaturstigning` | Sensor (°C/h) | Beregnet temperaturstigning over et rullende 15-minutters vindue |
| `sensor.braendeovn_assistent_top_temperatur` | Sensor (°C) | Højeste målte temperatur i igangværende fyringssession |
| `sensor.braendeovn_assistent_varighed` | Sensor (min) | Varighed af aktiv fyringssession i minutter |
| `binary_sensor.braendeovn_assistent_aktiv` | Binary sensor | `on` under optænding, forbrænding og genfyring |
| `binary_sensor.braendeovn_assistent_tid_til_braende` | Binary sensor | `on` når fasen er `refuel` |
| `binary_sensor.braendeovn_assistent_varmefordeling` | Binary sensor | `on` når termostat-sænkning eller varmefordeling er aktiv |
| `switch.braendeovn_assistent_auto_styring` | Switch | Slår automatisk termostat-sænkning og varmefordeling til/fra (gendanner straks ved `off`) |
| `switch.braendeovn_assistent_paamindelser` | Switch | Slår indfyrings-påmindelser til/fra (f.eks. for resten af aftenen) |
| `button.braendeovn_assistent_registrer_braende` | Button | Registrerer nyt brænde eller starter en manuel fyring |
| `button.braendeovn_assistent_afslut_fyring` | Button | Afslutter fyringen og gendanner termostater/ventilation |

---

## Services

- `braendeovn_assistent.log_refuel`: Registrerer at der er lagt nyt brænde på og nulstiller indfyrings-påmindelsen.
- `braendeovn_assistent.stop_session`: Afslutter aktiv fyring med det samme og gendanner gemte termostat-setpunkter og ventilation.

---

## Licens

MIT — se [LICENSE](LICENSE).
