# hcygnus2modbus

Lire une pompe à chaleur **MTA HCygnus Tech** (régulateur **Dixell IC121C**) en
**Modbus RTU** et l'intégrer à **Home Assistant** par son intégration Modbus native.
Sans MQTT ni passerelle logicielle.

```
 PAC ── convertisseur TTL/RS485 ──RS485── clé USB (ou passerelle TCP) ── Home Assistant (Modbus natif)
```

Le dépôt contient :
- **la table de registres**, avec les adresses à utiliser : [`registers/hcygnus_tech.yaml`](registers/hcygnus_tech.yaml) ;
- **un outil en ligne de commande** pour vérifier la liaison et la table, puis générer le fichier Home Assistant ;
- **les guides** : [câblage](docs/CABLAGE.md), [vérification](docs/VERIFICATION.md),
  [Home Assistant](docs/HOME_ASSISTANT.md), [pilotage](docs/PILOTAGE.md).

> ⚠️ **Projet communautaire, non affilié à MTA.** Il ne fait que **lire**. L'écriture (consigne,
> marche / arrêt, mode) n'a jamais été testée sur une machine.

## État au 27/12/2026

Essai sur site le 26/12/2026, sur une HCygnus Tech HCY171 :

| Sujet | Résultat |
|---|---|
| Régulateur | Dixell **IC121C** (étiquette) |
| Liaison | 9600 bauds, 8N1, fonction 3 |
| Adresses | **doc MTA moins 1** : la consigne chaud ST03 (doc 771) se lit à **770**, exacte à l'afficheur |
| Températures et consignes d'eau | lues et cohérentes (`verified: true` dans la table) |
| États, relais, alarmes, compteurs | lus au même décalage ; bits d'après la doc, non contrôlés un par un |
| Home Assistant | lectures reçues par l'intégration Modbus native, mais **bus instable** |
| Convertisseur Dixell XJ485CX | **57 % de réponses, chauffe anormale** : cause non établie, voir [câblage](docs/CABLAGE.md) |
| Écritures | jamais testées |

**Reste à faire**
- [ ] Obtenir un bus fiable avec un autre convertisseur TTL/RS485
- [ ] Contrôler les bits d'états, de relais et d'alarmes
- [ ] Tester une écriture de consigne, devant la machine
- [ ] Loi d'eau dans Home Assistant

## Installation

```bash
git clone https://github.com/pduparc40/hcygnus2modbus.git
cd hcygnus2modbus
python3 -m venv .venv
. .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -e .
```

## Utilisation

Lance les commandes depuis le dossier du dépôt.

```bash
hcygnus2modbus probe --port COM3 --units 1-10    # la PAC répond-elle, et à quelle adresse ?
hcygnus2modbus dump --port COM3                  # toute la table, à comparer à l'afficheur
hcygnus2modbus read --port COM3 holding 770      # ST03 : 400 = 40,0 °C

# fichier à copier dans packages/ de Home Assistant
hcygnus2modbus ha --serial /dev/serial/by-id/usb-XXXX -o hcygnus.yaml
```

Si la table ne correspond pas à ta machine, `scan`, `find`, `watch` et `diff` aident à
retrouver les registres : voir le [plan B](docs/VERIFICATION.md#plan-b--la-table-ne-correspond-pas).

## Registres principaux

Adresses **à utiliser**, températures en dixièmes de degré :

| Grandeur | Doc MTA | À utiliser |
|---|---|---|
| Retour d'eau (sonde de régulation) | 257 | **256** |
| Départ d'eau | 259 | **258** |
| Air extérieur | 263 | **262** |
| Consigne froid ST01 / chaud ST03 | 769 / 771 | **768** / **770** |
| Consigne réelle | 1537 | **1536** |
| Unité en marche (bit 8) | 1281 | **1280** |
| Compresseur 1 (bit 8), circulateur (bit 13) | 2050 | **2049** |
| Alarmes | 3332, 3333 | **3331**, **3332** |
| Heures compresseur 1 / circulateur | 3585 / 3589 | **3584** / **3588** |

## Développement

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

## Historique

- **v0.5.0** : le projet s'appelait `hcygnus2mqtt`. La passerelle MQTT est retirée au profit de
  l'intégration Modbus native, et toute la table est décalée de −1. L'ancienne version reste
  dans la branche [`archive/mqtt`](https://github.com/pduparc40/hcygnus2modbus/tree/archive/mqtt),
  avec les adresses de la doc, non corrigées.
- Une variante LoRaWAN (Dragino RS485W-LB) a été explorée puis écartée : branche
  [`archive/lorawan`](https://github.com/pduparc40/hcygnus2modbus/tree/archive/lorawan).

## Contribuer

La contribution la plus utile : **un relevé sur un autre modèle** (020 à 301), avec la référence
du régulateur. Utilise le modèle d'issue « Table de registres ».

## Licence

Apache 2.0 — voir [LICENSE](LICENSE).
