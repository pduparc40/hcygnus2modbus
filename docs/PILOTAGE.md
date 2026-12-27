# Piloter la PAC depuis Home Assistant

> ⚠️ **Rien de ce guide n'a été testé sur une machine.** Il réunit ce que dit la doc MTA et ce que
> permet Home Assistant. Le fichier généré par `hcygnus-modbus ha` ne fait que lire.
>
> Les premières écritures se font **devant la PAC**, avec quelqu'un qui sait la remettre en route au
> clavier, à un moment où une coupure ne gêne personne, et sur un **bus fiable**
> ([CABLAGE.md](CABLAGE.md)).

## Ce qu'il faut savoir sur le régulateur (Dixell IC121C)

D'après la documentation MTA :

- **Sonde de régulation** : en usine, la PAC régule sur **BEWIT**, l'entrée d'eau de
  l'évaporateur, c'est-à-dire le **retour** (paramètre CF03 = 0). La consigne porte donc
  sur la température de retour, pas sur celle de départ.
- **Bornes des consignes** : de ST05 à ST06 en froid (4 à 25 °C en usine) et de ST07 à
  ST08 en chaud (25 à 45 °C en usine). Une écriture hors bornes n'aboutit pas. Pour élargir
  la plage, il faut modifier ces paramètres côté installateur.
- **Pas de loi d'eau intégrée utilisable** : le manuel signale les fonctions de point de
  consigne dynamique (Sd..) et d'Energy Saving (ES..) comme non actives sur ces machines.
  La loi d'eau se calcule donc dans Home Assistant.
- **Condition d'écriture** : une écriture n'est prise en compte que si l'afficheur est
  sur sa page principale. Home Assistant ne le signale pas : relis toujours la consigne après
  l'écriture.
- **Changement de mode** : le régulateur coupe toutes les sorties et attend une
  temporisation (protection du compresseur) avant de repartir dans le nouveau mode.
- **Fonction 16** : la doc demande une écriture « multiple », même pour un seul registre. Dans
  Home Assistant, il faut donc donner la valeur **entre crochets** : `value: [400]`. Sans crochets,
  il utilise la fonction 6.

## 1. Consigne d'eau

Consigne chaud (ST03) : registre **770**. Consigne froid (ST01) : registre **768**. En dixièmes de
degré. Premier essai, avec une valeur proche de l'actuelle :

```yaml
action: modbus.write_register
data:
  hub: hcygnus        # le --prefix choisi
  slave: 1
  address: 770
  value: [395]        # 39,5 °C
```

Vérifie ensuite `sensor.hcygnus_setpoint_heating` (relu toutes les 30 s) et l'afficheur.

La doc ne dit pas si ces consignes sont enregistrées en EEPROM. Garde des écritures **rares** : une
par heure au plus, par pas d'au moins 0,5 °C.

### Exemple de loi d'eau

Droite sur la température extérieure lue par la PAC, écrite au plus une fois par heure et seulement
si la consigne bouge d'au moins 0,5 °C. **Les points de la droite sont à adapter au bâtiment.**

```yaml
automation:
  - alias: PAC – loi d'eau chauffage
    mode: single
    triggers:
      - trigger: time_pattern
        minutes: "0"
    conditions:
      - condition: state
        entity_id: binary_sensor.hcygnus_unit_running
        state: "on"
      - condition: template
        value_template: >
          {{ has_value('sensor.hcygnus_outdoor_temp') and has_value('sensor.hcygnus_setpoint_heating') }}
    actions:
      - variables:
          t_ext: "{{ states('sensor.hcygnus_outdoor_temp') | float }}"
          # 45 °C de retour à -5 °C dehors, 30 °C à +15 °C
          brut: "{{ 45 + (t_ext + 5) * (30 - 45) / 20 }}"
          cible: "{{ [30, [45, (brut * 2) | round / 2] | min] | max }}"
          actuelle: "{{ states('sensor.hcygnus_setpoint_heating') | float }}"
      - if: "{{ (cible - actuelle) | abs >= 0.5 }}"
        then:
          - action: modbus.write_register
            data:
              hub: hcygnus
              slave: 1
              address: 770
              value: ["{{ (cible * 10) | int }}"]
```

Conseils :
- commence en **mode virtuel** : calcule `cible` dans un capteur et compare-la quelques semaines à
  la consigne fixe avant d'activer l'écriture ;
- la PAC garde la dernière consigne écrite si Home Assistant s'arrête : choisis des bornes sans
  risque et prévois un retour à la consigne d'origine ;
- la température de départ, l'état du compresseur et ses heures de marche permettent de vérifier que
  la PAC suit sans multiplier les cycles courts.

## 2. Mode chaud / froid

Démarrer en chaud : écrire `[32896]` (`0x8080`) dans le registre **1282**. Démarrer en froid :
`[16448]` (`0x4040`) dans le même registre. Ces adresses sont déduites du décalage. Ce sont les seules valeurs que la doc autorise : n'écris
jamais d'autres bits dans ce registre.

Avec le réglage d'usine (CF28 = 0, sélection au clavier prioritaire), le clavier de la PAC
reste utilisable. Autre solution prévue par le constructeur : imposer le mode par un
contact sec sur l'entrée numérique configurée en « Cool/heat » (ID2 en usine) avec
CF28 = 1. Dans ce cas, le choix du mode au clavier est désactivé.

Un changement de mode est une opération rare (changement de saison) : ne l'automatise pas
sur une condition qui peut osciller.

## 3. Marche / arrêt

- **Arrêter** : écrire `[1]` dans le registre **1280**.
- **Remettre en marche** : écrire la commande de démarrage en chaud ou en froid ci-dessus.
- **État** : capteur binaire « Unité en marche » (registre 1280, bit 8).

Pour une mise en veille commandée par une automatisation, un **contact sec** sur l'entrée
« On/off à distance » (ID5 en usine) est souvent plus robuste que le Modbus. Avec la
polarité d'usine (CF16 = 1), l'entrée est active contact **ouvert**. Un relais câblé en
contact normalement fermé laisse donc la PAC en marche si le relais ou Home Assistant
tombe en panne.

À vérifier avant d'arrêter la PAC en hiver : le comportement de la protection hors-gel
(résistances, circulateur) quand l'unité est à l'arrêt ou en off à distance.

## Paramètres de la machine utiles

| Paramètre | Rôle | Usine |
|---|---|---|
| CF03 | sonde de régulation : 0 = BEWIT (retour), 1 = BEWOT (départ) | 0 |
| CF07 | configuration de BAT1 (3 = air extérieur) | 3 |
| CF08 / CF09 / CF10 | fonction des entrées ID1 / ID2 / ID5 (3 = on/off à distance, 4 = cool/heat) | 2 / 4 / 3 |
| CF12 à CF16 | polarité des entrées (0 = active fermée, 1 = active ouverte) | 1 |
| CF28 | sélection du mode : 0 clavier, 1 entrée numérique, 2 entrée analogique | 0 |
| CF34 | adresse série Modbus (1 à 247) | 1 |
| ST01 / ST03 | consigne froid / chaud | 13 / 40 °C |
| ST05–ST06 / ST07–ST08 | bornes des consignes froid / chaud | 4–25 / 25–45 °C |

Les valeurs d'usine peuvent varier selon le modèle : relève-les sur la machine avant de
modifier quoi que ce soit.
