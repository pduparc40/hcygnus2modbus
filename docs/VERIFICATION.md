# Vérifier la liaison et la table

**Objectif** : confirmer sur ta machine la table [`registers/hcygnus_tech.yaml`](../registers/hcygnus_tech.yaml),
avec une clé USB-RS485 et un ordinateur portable. Quelques minutes suffisent une fois la liaison câblée.

Elle a été relevée sur une HCY171 à régulateur Dixell IC121C. Sur un autre modèle, refais ce contrôle.

> **On ne fait que LIRE.** Écrire au hasard dans un régulateur peut modifier un paramètre de
> sécurité (pressostats, antigel, temporisations du compresseur). L'outil ne sait pas écrire.

## Le piège : l'adresse de la doc est trop haute de 1

La doc MTA compte à partir de 1. **La valeur se lit donc à l'adresse de la doc moins 1.** La table
de ce dépôt est déjà corrigée.

Attention, l'adresse de la doc répond aussi, mais avec une autre valeur. Exemple relevé le 26/12/2026,
ST03 affichée à 40,0 °C :

| Adresse lue | Brut | Lecture |
|---|---|---|
| 770 | 400 | 40,0 °C : juste |
| 771 (doc) | 30 | 3,0 °C : faux |

## 1. Matériel

- **Une clé USB-RS485** et un ordinateur avec Python 3.10 ou plus récent.
- **Deux fils** vers A et B du convertisseur de la PAC. Voir [CABLAGE.md](CABLAGE.md).

**Le tableau de la PAC est en 400 V** : la coupure et le travail dans l'armoire sont réservés à une
personne habilitée.

**Trouver le port de la clé :**

| Système | Commande | Nom typique |
|---|---|---|
| Windows | Gestionnaire de périphériques → *Ports (COM et LPT)* | `COM3` |
| macOS | `ls /dev/tty.usbserial*` | `/dev/tty.usbserial-A10K…` |
| Linux | `ls /dev/serial/by-id/` | `/dev/ttyUSB0` |

Sous Linux, si l'accès est refusé : `sudo usermod -aG dialout $USER`, puis reconnecte-toi.

## 2. La PAC répond-elle ? `probe`

```bash
hcygnus2modbus probe --port COM3 --units 1-10
```

La liaison attendue est 9600 bauds, 8N1. L'adresse esclave est le paramètre **CF34** (1 en usine).
Une réponse « exception 2 » est une bonne nouvelle : la PAC répond, elle refuse seulement l'adresse
testée. Rien ne répond ? Voir la fin de [CABLAGE.md](CABLAGE.md).

## 3. Comparer à l'afficheur : `dump`

Sur le clavier du Dixell, ne fais que des **appuis courts** : un appui de 5 s sur ▲ ou ▼ allume ou
éteint la PAC.

- **▲** fait défiler les sondes : **Pb1** = retour d'eau, **Pb2** = départ d'eau ;
- **SET** affiche la consigne : **SetH** = ST03, consigne chaud.

```bash
hcygnus2modbus dump --port COM3
```

| Résultat | Conclusion |
|---|---|
| ST03 exacte, températures d'eau proches | table confirmée |
| ST03 fausse, mais juste avec `read holding 771` | pas de décalage sur ta machine : ajouter 1 à **toute** la table |
| Fausse dans les deux cas | vérifier la référence du régulateur, puis [plan B](#plan-b--la-table-ne-correspond-pas) |
| Aucune réponse, ou une sur deux | ce n'est pas la table : reprendre la liaison ([CABLAGE.md](CABLAGE.md)) |

Fie-toi d'abord à **ST03**, qui ne bouge pas. L'eau change entre la lecture et l'affichage quand la
PAC chauffe. `dump` réessaie les lectures sans réponse : il ne mesure donc pas la qualité du bus.

## 4. Marquer ce qui est contrôlé

Dans la table, passe `verified: true` sur ce que tu as comparé, avec une `note` qui dit comment.
Les bits d'états, de relais et d'alarmes restent à contrôler un par un, en regardant ce que fait la PAC.

Partage ensuite ton relevé dans une *issue* « Table de registres », avec le modèle et la référence
du régulateur.

## Plan B — La table ne correspond pas

> **À n'utiliser que si** la PAC répond à `probe` mais que l'étape 3 échoue avec et sans
> décalage. Si la PAC ne répond pas, ces outils n'apportent rien : le problème est dans la
> liaison. Ici aussi, on ne fait que **lire**.

### B1. Relever tout ce qui est lisible : `scan`

```bash
hcygnus2modbus scan --port COM3 holding:0-8 holding:255-265 holding:514-518 holding:767-772 \
  holding:1280-1284 holding:1536-1540 holding:2048-2051 holding:3331-3335 holding:3584-3590 \
  -o scan_ref.csv
```

Si ces plages ne répondent pas, élargis (`holding:0-4095 input:0-1023`) : la PAC n'a
peut-être pas le même firmware que la doc.

Le scan recoupe les plages refusées jusqu'à trouver chaque adresse lisible. Garde
`scan_ref.csv` : c'est l'état de référence, pris en même temps que tes notes papier.

### B2. Retrouver les valeurs de l'afficheur : `find`

Donne à `find` les valeurs que tu as notées :

```bash
hcygnus2modbus find scan_ref.csv 44.8 39.6 12.5 45
```

Pour chaque valeur, il liste les adresses qui la contiennent, en essayant les facteurs
×1, ×0,1 et ×0,01 (les régulateurs Dixell stockent les températures ×10 : 448 = 44,8 °C).
Il signale aussi les **adresses voisines** qui correspondent à plusieurs valeurs : les
sondes sont souvent rangées côte à côte, c'est généralement la bonne piste.

Repères utiles pour le reste :

| Grandeur | Ce qu'on attend |
|---|---|
| Températures d'eau | proches de l'afficheur, ×0,1 |
| Température extérieure | proche de la météo, peut être négative |
| Haute pression (R410A) | ~25–30 bar en chauffage, ~20–27 bar en froid |
| Consignes | valeurs rondes (450 = 45,0 °C) qui ne bougent jamais seules |
| Consigne chaud | 770 (40,0 °C en usine → brut 400) |

### B3. Confirmer par le mouvement : `watch`

Une hypothèse issue de `find` se confirme en faisant bouger la valeur.

```bash
hcygnus2modbus watch --port COM3 holding:255-265 holding:765-775 holding:1280-1284 \
  holding:1536-1540 holding:2048-2051 --noise 2 --log changements.csv
```

Puis, **au clavier de la PAC**, fais une action à la fois et note l'heure :

1. change la consigne chaud de 0,5 °C → un registre doit bouger d'exactement 5 ;
2. remets-la → il revient ;
3. passe en mode froid / chaud / arrêt → un registre prend 2 ou 3 valeurs distinctes ;
4. démarrage du compresseur (après sa temporisation) → un bit s'allume ;
5. dégivrage (en hiver) → un autre bit s'allume, le ventilateur s'arrête.

`--noise 2` masque les sondes qui bougent de 0,1–0,2 °C en permanence. Pour confirmer une
température, relance `watch` sans `--noise` sur quelques adresses et compare à l'afficheur
pendant plusieurs minutes.

### B4. Les changements lents : `diff`

Pour un dégivrage ou une alarme, qu'on ne peut pas provoquer à volonté :

```bash
hcygnus2modbus scan --port COM3 holding:0-2047 -o avant.csv
# … attendre l'événement …
hcygnus2modbus scan --port COM3 holding:0-2047 -o apres.csv
hcygnus2modbus diff avant.csv apres.csv
```

Reporte ensuite les registres retrouvés dans la table (étape 4).
