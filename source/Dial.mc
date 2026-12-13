import Toybox.Lang;
import Toybox.Math;

// Les calculs du cadran, sans aucun dessin : c'est ce que couvrent les tests.
module Dial {

    const DAYS = ["DIM", "LUN", "MAR", "MER", "JEU", "VEN", "SAM"] as Array<String>;

    // Écart maximal, en points, du décalage de l'écran toujours allumé.
    const SHIFT = 6;

    // --- Les aiguilles : angles en radians depuis midi, dans le sens horaire ---

    function hourAngle(hour as Number, minute as Number) as Float {
        return ((hour % 12) * 60 + minute) * Math.PI / 360.0;
    }

    // L'aiguille des minutes avance aussi avec les secondes, comme sur un mouvement mécanique.
    function minuteAngle(minute as Number, second as Number) as Float {
        return (minute * 60 + second) * Math.PI / 1800.0;
    }

    function secondAngle(second as Number) as Float {
        return second * Math.PI / 30.0;
    }

    // Le point à `distance` de (cx, cy) dans la direction `angle`.
    function polar(cx as Number, cy as Number, distance as Numeric, angle as Float) as [Number, Number] {
        return [cx + Math.round(distance * Math.sin(angle)).toNumber(), cy - Math.round(distance * Math.cos(angle)).toNumber()];
    }

    // Pour drawArc, qui compte en degrés depuis 3 h dans le sens inverse : l'équivalent d'un angle d'horloge en degrés.
    function arcDegrees(clockDegrees as Number) as Number {
        return ((90 - clockDegrees) % 360 + 360) % 360;
    }

    // --- La jauge ---

    // La part d'un total déjà atteinte, entre 0 et 1.
    function progress(value as Numeric?, goal as Numeric?) as Float {
        if (value == null || goal == null || goal <= 0 || value <= 0) {
            return 0.0;
        }
        if (value >= goal) {
            return 1.0;
        }
        return value.toFloat() / goal.toFloat();
    }

    // L'ouverture en degrés de la partie remplie d'un arc de `span` degrés.
    function sweep(ratio as Float, span as Number) as Number {
        return Math.round(ratio * span).toNumber();
    }

    // --- Les libellés ---

    // "DIM" pour un jour de la semaine de 1 (dimanche) à 7.
    function dayLabel(dayOfWeek as Number) as String {
        return DAYS[(dayOfWeek + 6) % 7];
    }

    // La distance du jour, donnée en centimètres : "8.320" au mètre près, "104.2" à partir de 100.
    // En kilomètres, ou en miles si `miles` est vrai.
    function distanceLabel(centimeters as Number?, miles as Boolean) as String {
        if (centimeters == null) {
            return "--";
        }
        var thousandths = Math.round(centimeters / (miles ? 160.9344 : 100.0)).toNumber();
        if (thousandths >= 100000) {
            return (thousandths / 1000).toString() + "." + (thousandths % 1000 / 100).toString();
        }
        return (thousandths / 1000).toString() + "." + (thousandths % 1000).format("%03d");
    }

    // "2.480" : un nombre avec un point entre les milliers.
    function thousandsLabel(value as Number?) as String {
        if (value == null) {
            return "--";
        }
        if (value < 1000) {
            return value.toString();
        }
        return (value / 1000).toString() + "." + (value % 1000).format("%03d");
    }

    // "14°C" à partir d'une température en Celsius, ou "57°F" si demandé.
    function temperatureLabel(celsius as Numeric?, fahrenheit as Boolean) as String {
        if (celsius == null) {
            return "--";
        }
        var value = fahrenheit ? celsius * 9.0 / 5.0 + 32 : celsius;
        return Math.round(value).toNumber().toString() + (fahrenheit ? "°F" : "°C");
    }

    function numberLabel(value as Number?) as String {
        return value == null ? "--" : value.toString();
    }

    // --- La veille ---

    // Le décalage de l'écran toujours allumé : il change à chaque minute et repasse
    // au même endroit toutes les neuf minutes, pour ne pas marquer l'AMOLED.
    function burnInShift(minute as Number) as [Number, Number] {
        return [(minute % 3 - 1) * SHIFT, (minute / 3 % 3 - 1) * SHIFT];
    }
}
