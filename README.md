# Dial Craft

Mon cadran Garmin, fait maison pour la Forerunner 265.

<img src="store/dial-craft-capture.png" alt="Black Matter : cadran analogique noir, arc de batterie, cinq mesures colorées et date" width="320">

**Black Matter** : un cadran analogique noir, où chaque mesure a sa couleur.

## Ce qu'il affiche

- L'heure, avec une trotteuse rouge
- La batterie en haut (rouge à 15 % et moins)
- La distance à gauche, les calories à droite
- Le cardio, le stress et la température en bas
- La date tout en bas

En veille, il ne reste que les repères et deux aiguilles grises, qui se décalent un peu chaque minute pour ménager l'écran AMOLED.

## Comment c'est fait

Le fond et les aiguilles sont des images générées par `tools/render_assets.py` (il lui faut `numpy` et `Pillow`) :

```
python tools/render_assets.py --preview
```

Le code de la montre (`source/Face.mc`) dessine par-dessus l'arc de batterie, les chiffres et la date.
Les positions et les couleurs en tête de `Face.mc` doivent rester d'accord avec celles du script.

## Lancer dans le simulateur

Il faut VS Code, l'extension **Monkey C** et le [SDK Connect IQ](https://developer.garmin.com/connect-iq/sdk/) avec l'appareil Forerunner 265.

Ctrl+F5, puis `fr265`. Les tests sont dans `source/DialTests.mc`.

Pour compiler à la main :

```
<SDK>/bin/monkeyc -o bin/DialCraft-fr265.prg -f monkey.jungle -y developer_key -d fr265 -r
<SDK>/bin/monkeyc -e -o bin/DialCraft.iq -f monkey.jungle -y developer_key -r
```

## Mettre le cadran sur la montre

- **Par câble** : copier `bin/DialCraft-fr265.prg` dans `GARMIN/APPS`.
- **Sans câble** : envoyer `bin/DialCraft.iq` en bêta sur le [Connect IQ Store](https://apps.garmin.com/en-US/developer/upload) (ou avec `tools/store_upload.py`), puis l'installer depuis l'app Connect IQ du téléphone.

Ensuite, sur la montre : appui long sur Up, `Cadran`, puis DialCraft Black Matter.
