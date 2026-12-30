# Actual 86-Record Catalogue Migration Diff (Cohort P0)

- **Pre-migration backup:** `data/enrichments/v3/cohort-p0-first-100/backups/incidents.pre_migration.20261230T131737Z.js` (SHA-256: `a079589c6a285ec460bb38b7b6104ada9cb6dc9cda1d35d800b26fc15a8719eb`)
- **Current catalogue:** `data/incidents.js` (SHA-256: `7e771d68acb1c10734a0628d1248b5286c4e61a2e5b0850df14ad340b357184b`)
- **Total records verified:** `20930` before / `20930` after (`0` added, `0` removed)

- **Total modified records:** `86` (`0` outside indices `0..99`)

## Record-by-Record Diff Table (All 86 Modified Records)

| # | Idx | Vessel Name | Fields Changed | Exact Before → After Summary |
|---:|---:|---|---|---|
| 1 | 0 | RMS Titanic | `src` | **src:** +5 URL(s) (`Q25173`, `Wreck_of_the_Titanic`, `Q3018259`, `Sinking_of_the_Titanic` +1 more) |
| 2 | 1 | RMS Empress of Ireland | `src` | **src:** +3 URL(s) (`Sinking_of_RMS_Empress_of_Ireland`, `Q131696461`, `Q1339472`) |
| 3 | 2 | MV Wilhelm Gustloff | `src` | **src:** +1 URL(s) (`Q155014`) |
| 4 | 3 | SS General von Steuben | `src` | **src:** +1 URL(s) (`Q703586`) |
| 5 | 4 | INS Khukri | `src` | **src:** +2 URL(s) (`INS_Khukri_(F149)`, `INS_Khukri_(P49)`) |
| 6 | 5 | SS Edmund Fitzgerald | `src` | **src:** +3 URL(s) (`The_Wreck_of_the_Edmund_Fitzgerald`, `Q1286267`, `Q4051372`) |
| 7 | 6 | SS Cyclops | `deaths, desc, src` | **deaths:** `Unknown` → `87`<br>**desc:** `SS Cyclops was a cargo ship. Incident: Torpedoed, off Cape Cod, USA.` → `SS Cyclops was a British cargo steamship of Alfred Holt and Company. She was built in Glasgow in 1906, served in both th`<br>**src:** +2 URL(s) (`SS_Cyclops`, `Q18169378`) |
| 8 | 7 | HMS Dorsetshire | `src` | **src:** +1 URL(s) (`HMS_Dorsetshire`) |
| 9 | 8 | USS Lexington | `src` | **src:** +2 URL(s) (`USS_Lexington_(CV-2)`, `USS_Lexington_(CV-16)`) |
| 10 | 9 | Akagi | `desc, src` | **desc:** `An aircraft carrier that was scuttled during the Battle of Midway.` → `Akagi (Japanese: 赤城; "Red castle", named after Mount Akagi) was an aircraft carrier built for the Imperial Japanese Navy`<br>**src:** +3 URL(s) (`Japanese_aircraft_carrier_Akagi`, `Akagi_Maru`, `Q3607292`) |
| 11 | 10 | USS Yorktown | `src` | **src:** +1 URL(s) (`USS_Yorktown`) |
| 12 | 11 | HMS Eagle | `src` | **src:** +2 URL(s) (`HMS_Eagle_(R05)`, `HMS_Eagle_(1918)`) |
| 13 | 12 | RMS Laconia | `deaths, desc, src` | **deaths:** `Unknown` → `1658`<br>**desc:** `RMS Laconia was a armed passenger liner. Incident: Torpedoed, off West Africa.` → `RMS Laconia was a Cunard ocean liner, built by Swan, Hunter & Wigham Richardson as a successor of the 1911–1917 RMS Laco`<br>**src:** +2 URL(s) (`RMS_Laconia_(1921)`, `RMS_Laconia`) |
| 14 | 13 | USS Wasp | `src` | **src:** +2 URL(s) (`USS_Wasp_(CV-7)`, `USS_Wasp`) |
| 15 | 14 | SS Caribou | `desc, src` | **desc:** `SS Caribou was a passenger ferry. Incident: Torpedoed, Cabot Strait, Canada.` → `SS Caribou was a Newfoundland Railway passenger ferry that ran between Port aux Basques, in the Dominion of Newfoundland`<br>**src:** +3 URL(s) (`SS_Caribou`, `Q1036113`, `Q7393597`) |
| 16 | 15 | USS Juneau | `desc, src` | **desc:** `USS Juneau was a light cruiser. Incident: Torpedoed, near Guadalcanal.` → `Three ships of the United States Navy have been named USS Juneau, after the city of Juneau, Alaska:USS Juneau (CL-52) wa`<br>**src:** +2 URL(s) (`USS_Juneau_(CL-52)`, `USS_Juneau`) |
| 17 | 16 | SS Dorchester | `desc, src` | **desc:** `SS Dorchester was a troopship. Incident: Torpedoed, North Atlantic.` → `Dorchester was a coastal passenger steamship requisitioned and operated by the War Shipping Administration (WSA) in Janu`<br>**src:** +2 URL(s) (`SS_Dorchester`, `Q7865768`) |
| 18 | 17 | Italian battleship Roma | `src` | **src:** +1 URL(s) (`Italian_battleship_Roma_(1940)`) |
| 19 | 18 | Toyama Maru | `src` | **src:** +2 URL(s) (`Toyama_Maru`, `Q2712113`) |
| 20 | 19 | Shinano | `src` | **src:** +2 URL(s) (`Japanese_aircraft_carrier_Shinano`, `Q241858`) |
| 21 | 20 | SS Léopoldville | `desc, src` | **desc:** `SS Léopoldville was a troopship. Incident: Torpedoed, English Channel.` → `SS Léopoldville was a 11,509 GRT passenger liner of the Compagnie Belge Maritime du Congo. She was converted for use as `<br>**src:** +1 URL(s) (`SS_L%C3%A9opoldville_(1928)`) |
| 22 | 21 | TSMS Lakonia | `deaths, src` | **deaths:** `Unknown` → `128`<br>**src:** +2 URL(s) (`TSMS_Lakonia`, `Q1801182`) |
| 23 | 22 | SS Yarmouth Castle | `src` | **src:** +2 URL(s) (`SS_Yarmouth_Castle`, `Q935187`) |
| 24 | 23 | SS Heraklion | `desc, src` | **desc:** `SS Heraklion was a car/passenger ferry. Incident: Foundered, Aegean Sea.` → `SS Heraklion (sometimes spelled out in books as the Iraklion) was a roll on/roll off car ferry operating the lines Pirae`<br>**src:** +2 URL(s) (`SS_Heraklion`, `Q1267154`) |
| 25 | 24 | Marchioness | `deaths, desc, src` | **deaths:** `Unknown` → `51`<br>**desc:** `Marchioness was a pleasure boat. Incident: Collision/sinking, River Thames, UK.` → `The Marchioness disaster was a collision between two vessels on the River Thames in London in the early hours of 20 Augu`<br>**src:** +2 URL(s) (`Marchioness_disaster`, `Q6757026`) |
| 26 | 25 | MV Princess of the Orient | `src` | **src:** +1 URL(s) (`Princess_of_the_Orient`) |
| 27 | 26 | MS Express Samina | `deaths, src` | **deaths:** `Unknown` → `80`<br>**src:** +4 URL(s) (`MS_Express_Samina`, `MS_Express_Samina_sinking`, `Q137584032`, `Q751584`) |
| 28 | 27 | Al Salam Boccaccio 98 | `desc, src` | **desc:** `Al Salam Boccaccio 98 was a passenger ferry. Incident: Fire/sinking, Red Sea.` → `MS al-Salam Boccaccio 98 was an Egyptian ro/ro passenger ferry, operated by El Salam Maritime Transport, that sank on 3 `<br>**src:** +2 URL(s) (`MS_al-Salam_Boccaccio_98`, `Q556044`) |
| 29 | 28 | MS Sea Diamond | `src` | **src:** +2 URL(s) (`Sea_Diamond`, `Q578581`) |
| 30 | 29 | MV Explorer | `src` | **src:** +2 URL(s) (`MV_Explorer_(1969)`, `MV_Explorer`) |
| 31 | 30 | MV Princess Ashika | `desc, src` | **desc:** `MV Princess Ashika was a passenger ferry. Incident: Sank near Tonga.` → `MV Princess Ashika was an inter-island ferry which operated in the South Pacific kingdom of Tonga. This motorised vessel`<br>**src:** +2 URL(s) (`MV_Princess_Ashika`, `Q1531041`) |
| 32 | 32 | Dongfang zhi xing | `src` | **src:** +2 URL(s) (`Sinking_of_Dongfang_zhi_Xing`, `Q20024465`) |
| 33 | 33 | MV Sinar Bangun | `date, deaths, src` | **date:** `2016-06-18` → `2018-06-18`<br>**deaths:** `Unknown` → `3`<br>**src:** +2 URL(s) (`Sinking_of_MV_Sinar_Bangun`, `Q55109076`) |
| 34 | 34 | KM Zahro Express | `src` | **src:** +2 URL(s) (`Zahro_Express_disaster`, `Q105973510`) |
| 35 | 35 | MV Stellar Daisy | `desc, src` | **desc:** `MV Stellar Daisy was a ore carrier. Incident: Foundered, South Atlantic.` → `MV Stellar Daisy was a South Korean-owned very large ore carrier (VLOC) that sank on March 31, 2017 in the South Atlanti`<br>**src:** +2 URL(s) (`Stellar_Daisy`, `Q29076262`) |
| 36 | 36 | Gulf Livestock 1 | `src` | **src:** +1 URL(s) (`Gulf_Livestock_1`) |
| 37 | 37 | HTMS Sukhothai | `desc, src` | **desc:** `HTMS Sukhothai was a corvette. Incident: Capsized/sank, Gulf of Thailand.` → `HTMS Sukhothai (FS-442) (Thai: เรือหลวงสุโขทัย, RTGS: Ruea Luang Sukhothai) was a corvette of the Ratanakosin class oper`<br>**src:** +2 URL(s) (`HTMS_Sukhothai`, `Q11713643`) |
| 38 | 38 | Lu Peng Yuan Yu 028 | `deaths, src` | **deaths:** `Unknown` → `16`<br>**src:** +1 URL(s) (`Lu_Peng_Yuan_Yu_sinking`) |
| 39 | 39 | MT Terra Nova | `desc, src` | **desc:** `MT Terra Nova was a oil tanker. Incident: Sank off Limay, Philippines.` → `Terra Nova Bay (74°50′0″S 164°30′0″E) is a bay of the Ross Sea which is often ice free, about 40 nautical miles (74 km; `<br>**src:** +2 URL(s) (`Terra_Nova_Bay`, `Q966226`) |
| 40 | 40 | K-141 Kursk | `src` | **src:** +2 URL(s) (`Q1136114`, `Russian_submarine_Kursk`) |
| 41 | 42 | USS S-4 | `src` | **src:** +1 URL(s) (`USS_S-4`) |
| 42 | 43 | SS Morro Castle | `src` | **src:** +1 URL(s) (`Q917221`) |
| 43 | 45 | USS Squalus | `src` | **src:** +2 URL(s) (`USS_Sailfish_(SS-192)`, `Q2470952`) |
| 44 | 46 | SS Athenia | `src` | **src:** +3 URL(s) (`SS_Athenia_(1922)`, `SS_Athenia_(1903)`, `Q42887883`) |
| 45 | 47 | HMS Royal Oak | `src` | **src:** +1 URL(s) (`HMS_Royal_Oak`) |
| 46 | 49 | HMS Hood | `src` | **src:** +2 URL(s) (`HMS_Hood`, `HMS_Hood_(1891)`) |
| 47 | 50 | Bismarck | `src` | **src:** +3 URL(s) (`Q150857`, `Last_battle_of_Bismarck`, `Q6497833`) |
| 48 | 52 | HMS Barham | `src` | **src:** +2 URL(s) (`HMS_Barham_(04)`, `HMS_Barham`) |
| 49 | 53 | HMS Prince of Wales | `src` | **src:** +2 URL(s) (`Q724919`, `HMS_Prince_of_Wales_(R09)`) |
| 50 | 54 | HMS Repulse | `src` | **src:** +1 URL(s) (`HMS_Repulse`) |
| 51 | 55 | USS Arizona | `src` | **src:** +2 URL(s) (`USS_Arizona_salvaged_artifacts`, `USS_Arizona_Memorial`) |
| 52 | 56 | USS Oklahoma | `src` | **src:** +2 URL(s) (`USS_Oklahoma_City_(CL-91)`, `Q6146984`) |
| 53 | 57 | Struma | `deaths, src` | **deaths:** `Unknown` → `792`<br>**src:** +4 URL(s) (`MV_Struma`, `Struma_disaster`, `Q15647805`, `Q690414`) |
| 54 | 58 | HMAS Sydney | `src` | **src:** +3 URL(s) (`Sinking_of_HMAS_Sydney`, `Q58459`, `HMAS_Sydney`) |
| 55 | 59 | Yamato | `src` | **src:** +3 URL(s) (`Japanese_battleship_Yamato`, `Yamato-class_battleship`, `Q215010`) |
| 56 | 60 | Scharnhorst | `src` | **src:** +2 URL(s) (`Scharnhorst-class_battleship`, `Q7394354`) |
| 57 | 61 | Junyo Maru | `src` | **src:** +1 URL(s) (`Jun'y%C5%8D_Maru`) |
| 58 | 62 | Musashi | `src` | **src:** +1 URL(s) (`Japanese_battleship_Musashi`) |
| 59 | 63 | Wilhelm Gustloff | `src` | **src:** +1 URL(s) (`Q155014`) |
| 60 | 64 | Goya | `src` | **src:** +2 URL(s) (`MV_Goya`, `Q700168`) |
| 61 | 65 | Cap Arcona | `src` | **src:** +2 URL(s) (`SS_Cap_Arcona`, `Q165142`) |
| 62 | 67 | SS Kiangya | `src` | **src:** +1 URL(s) (`Q842289`) |
| 63 | 68 | Toya Maru | `src` | **src:** +1 URL(s) (`T%C5%8Dya_Maru`) |
| 64 | 69 | SS Andrea Doria | `src` | **src:** +1 URL(s) (`Q493798`) |
| 65 | 70 | USS Thresher | `src` | **src:** +1 URL(s) (`Q2164015`) |
| 66 | 72 | Torrey Canyon | `src` | **src:** +2 URL(s) (`SS_Torrey_Canyon`, `Q1755956`) |
| 67 | 73 | USS Scorpion | `src` | **src:** +1 URL(s) (`Q1757204`) |
| 68 | 74 | Amoco Cadiz | `src` | **src:** +1 URL(s) (`Amoco_Cadiz_oil_spill`) |
| 69 | 75 | MV Tampomas II | `src` | **src:** +2 URL(s) (`Tampomas_II`, `Q12499683`) |
| 70 | 76 | Ocean Ranger | `src` | **src:** +1 URL(s) (`Q1772356`) |
| 71 | 77 | ARA General Belgrano | `src` | **src:** +1 URL(s) (`Q540580`) |
| 72 | 80 | Admiral Nakhimov | `src` | **src:** +2 URL(s) (`Russian_battlecruiser_Admiral_Nakhimov`, `Q504292`) |
| 73 | 81 | Herald of Free Enterprise | `src` | **src:** +2 URL(s) (`Herald_of_Free_Enterprise`, `Q1607814`) |
| 74 | 82 | MV Doña Paz | `src` | **src:** +1 URL(s) (`Do%C3%B1a_Paz`) |
| 75 | 83 | Exxon Valdez | `src` | **src:** +2 URL(s) (`Exxon_Valdez`, `Q335541`) |
| 76 | 84 | K-278 Komsomolets | `deaths, src` | **deaths:** `Unknown` → `42`<br>**src:** +2 URL(s) (`Soviet_submarine_K-278_Komsomolets`, `Q499298`) |
| 77 | 85 | MV Salem Express | `src` | **src:** +1 URL(s) (`Q1417751`) |
| 78 | 87 | MS Estonia | `src` | **src:** +3 URL(s) (`Q828458`, `Sinking_of_MS_Estonia`, `Q3360074`) |
| 79 | 90 | Kursk (K-141) | `src` | **src:** +2 URL(s) (`Q1136114`, `Russian_submarine_Kursk`) |
| 80 | 91 | MV Le Joola | `src` | **src:** +1 URL(s) (`Q1809940`) |
| 81 | 92 | Prestige | `src` | **src:** +2 URL(s) (`MV_Prestige`, `Q1977186`) |
| 82 | 94 | Ehime Maru | `src` | **src:** +1 URL(s) (`Q1588295`) |
| 83 | 95 | SuperFerry 14 | `src` | **src:** +2 URL(s) (`MV_SuperFerry_14`, `Q1442715`) |
| 84 | 96 | al-Salam Boccaccio 98 | `desc, src` | **desc:** `Sank en route from Saudi Arabia to Egypt; 388 of 1408 survived` → `MS al-Salam Boccaccio 98 was an Egyptian ro/ro passenger ferry, operated by El Salam Maritime Transport, that sank on 3 `<br>**src:** +2 URL(s) (`MS_al-Salam_Boccaccio_98`, `Q556044`) |
| 85 | 97 | MSC Napoli | `src` | **src:** +1 URL(s) (`Q257257`) |
| 86 | 98 | Cheonan | `src` | **src:** +3 URL(s) (`Sinking_of_ROKS_Cheonan`, `Q494058`, `ROKS_Cheonan_(PCC-772)`) |
