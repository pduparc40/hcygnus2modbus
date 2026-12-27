# Câblage RS485

```
 PAC                                                      serveur
 ┌─────────────┐      ┌───────────────┐  paire torsadée  ┌───────────────────────────────┐
 │ Dixell      │ TTL  │ convertisseur │ A ──────────── A │ clé USB-RS485                 │
 │ IC121C      ├──────┤ TTL / RS485   │ B ──────────── B │   ou passerelle RS485 ↔ réseau│
 └─────────────┘      └───────────────┘                  └───────────────────────────────┘
```

> ⚠️ **Le tableau de la PAC est en 400 V.** Coupure et travail dans l'armoire : personne habilitée
> uniquement.

## Le convertisseur TTL/RS485

Le régulateur **Dixell IC121C** n'a pas de sortie RS485 : il a une prise **TTL à 5 broches**. Il faut
un convertisseur, qui est une option chez MTA. Relève la référence du régulateur sur son étiquette.

| Convertisseur | Constat |
|---|---|
| **Kit Dixell XJRS485** + câble | celui que prévoit la doc MTA pour l'IC121C, alimentation 110/230 V séparée. Pas encore essayé ici |
| **Dixell XJ485CX**, alimenté par la prise TTL | **à éviter sur l'IC121C** tant que la cause n'est pas connue |

Avec le XJ485CX, le 26/12/2026 : 57 % de réponses de la PAC, convertisseur et clé USB très chauds, et
un autre appareil du même bus perturbé. Les erreurs de cet appareil cessaient dès que le câble TTL
était débranché, et revenaient en le rebranchant. Convertisseur inadapté, défectueux ou mal
alimenté : **ce n'est pas tranché**.

**Convertisseur ou clé très chauds : débranche-les.** Ils doivent rester tièdes au plus.

Nous n'avons trouvé aucun brochage officiel publié pour la prise TTL. Mesure avant de brancher un
convertisseur d'une autre marque.

## Le câble du bus

- **Câble** : paire torsadée blindée, A et B sur la même paire. À 9600 bauds, quelques dizaines de
  mètres ne posent pas de problème.
- **Passage** : loin des câbles de puissance et des contacteurs, y compris le petit câble TTL.
- **Blindage** : isolé aux deux bouts, pas relié à la terre électrique (consigne Dixell).
- **Borne GND** du convertisseur Dixell : laissée vide (consigne Dixell). Ne relie jamais le
  vert/jaune, qui est la terre de protection.
- **Plusieurs appareils** : en chaîne, de l'un à l'autre, pas en étoile. Chacun a sa propre adresse,
  avec la même vitesse et la même parité.
- **Terminaison** : 120 Ω au maximum à chaque extrémité, jamais au milieu. Certaines clés en ont une
  d'origine.

## Matériel côté chaufferie

| Option | Pour | Commande `ha` |
|---|---|---|
| **Clé USB-RS485** (FTDI ou CH340) | la vérification avec un portable, puis Home Assistant si le serveur est à portée du bus | `--serial …` |
| **Passerelle RS485 ↔ Ethernet** (Waveshare RS485 TO ETH, Elfin EE11…) | le serveur Home Assistant est ailleurs | `--host …` |
| **Passerelle RS485 ↔ Wi-Fi** (Elfin EW11, Waveshare RS485 TO WIFI/ETH) | idem, sans câble réseau jusqu'à la chaufferie | `--host …` |

Les passerelles s'alimentent en 5–36 V : un petit bloc secteur dans la chaufferie suffit.
Configure-les en **Modbus TCP ↔ RTU** (passerelle Modbus), pas en simple « port série
transparent ».

## Un seul maître sur le bus

Le Modbus RTU n'accepte qu'**un seul maître**. Ne branche pas en même temps la clé USB
du portable et la passerelle définitive, ni un autre superviseur (xWEB…) : débranche l'un
pendant que l'autre travaille.

## Si ça ne marche pas

**Aucune réponse**
1. Inverse A et B : la convention varie selon les fabricants.
2. Vérifie l'adresse série dans le menu du régulateur : paramètre **CF34** (1 à 247, 1 en usine)
   d'après le manuel MTA. L'extrait générique Dixell cite CF44, qui règle autre chose sur ces PAC.
3. Lance `hcygnus2modbus probe` : il essaie les vitesses et parités usuelles.

**Réponses irrégulières ou abîmées**
1. Touche le convertisseur et la clé : s'ils sont très chauds, débranche tout.
2. Débranche **un appareil à la fois** et compare : c'est ce qui isole le coupable.
3. Essaie la clé sur un PC, puis sur le serveur. Si seul le serveur pose problème, regarde du côté
   du port USB et de l'alimentation, ou essaie une clé isolée.
