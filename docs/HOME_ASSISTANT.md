# Intégration Home Assistant

**Prérequis** : la table est vérifiée sur ta machine ([VERIFICATION.md](VERIFICATION.md)) et le
bus répond de façon fiable ([CABLAGE.md](CABLAGE.md)).

Home Assistant lit la PAC directement avec son
[intégration Modbus](https://www.home-assistant.io/integrations/modbus/). Il n'y a ni broker
MQTT, ni service à faire tourner à côté.

## 1. Générer le fichier

Clé USB branchée sur le serveur Home Assistant :

```bash
hcygnus2modbus ha --serial /dev/serial/by-id/usb-XXXX -o hcygnus.yaml
```

Passerelle RS485 ↔ Ethernet/Wi-Fi en mode Modbus TCP :

```bash
hcygnus2modbus ha --host 192.168.1.50 -o hcygnus.yaml
```

| Option | Rôle |
|---|---|
| `--unit` | adresse esclave trouvée par `probe` (1 en usine) |
| `--prefix` | début du nom des entités (`hcygnus` par défaut) |
| `--verified-only` | seulement les registres contrôlés sur une machine : pas d'états, de relais ni d'alarmes |

Le nom stable de la clé se lit dans Home Assistant : *Paramètres → Système → Matériel → Tout le
matériel*. Évite `/dev/ttyUSB0`, qui peut changer au redémarrage.

## 2. L'installer

1. Active les packages dans `configuration.yaml`, si ce n'est pas déjà fait :

   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```

2. Copie `hcygnus.yaml` dans le dossier `packages/`.
3. Vérifie la configuration (*Outils de développement → YAML*), puis **redémarre** Home Assistant.

## 3. Ce que contient le fichier

- des capteurs `sensor.hcygnus_…` : températures, consignes et compteurs toutes les 30 s, mots
  d'état, de relais et d'alarme toutes les 10 s ;
- des `binary_sensor.hcygnus_…` : un par bit utile, indisponible si le mot ne se lit plus.

**Aucune écriture** : les consignes sont des capteurs, pas des réglages. Pour piloter la PAC,
voir [PILOTAGE.md](PILOTAGE.md).

## 4. Si les valeurs disparaissent par moments

Regarde le journal de Home Assistant : des erreurs sur la connexion Modbus veulent dire que le
**bus** est en cause, pas la table. Débranche un appareil à la fois et compare, puis reprends
[CABLAGE.md](CABLAGE.md). Un bus correct sur un PC portable peut échouer sur le serveur :
teste les deux.
