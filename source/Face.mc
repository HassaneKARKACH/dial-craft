import Toybox.Activity;
import Toybox.ActivityMonitor;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.Math;
import Toybox.System;
import Toybox.Time;
import Toybox.WatchUi;
import Toybox.Weather;

// Black Matter : le fond et les aiguilles sont des images rendues par tools/render_assets.py ;
// ce fichier pose par-dessus ce qui vit (arc de batterie, chiffres, date) et fait tourner les aiguilles.
// Les positions sont celles de l'écran de 416 points et doivent rester d'accord avec le script.

const CENTER = 208;

// L'arc de batterie, à la place de l'index de midi : il se remplit de gauche à droite.
const BATTERY_R = 189;
const BATTERY_PEN = 6;
const BATTERY_FROM = -27; // en degrés d'horloge
const BATTERY_SPAN = 54;
const BATTERY_Y = 42;
const BATTERY_LOW = 15;

// Les deux mesures du haut : distance à gauche, calories à droite.
const TOP_LEFT_X = 103;
const TOP_RIGHT_X = 314;
const TOP_VALUE_Y = 209;
const TOP_UNIT_Y = 231;

// Les trois mesures du bas : cardio, stress, température extérieure.
const HEART_X = 125;
const STRESS_X = 209;
const TEMPERATURE_X = 294;
const BOTTOM_VALUE_Y = 295;
const BOTTOM_UNIT_Y = 313;

const DATE_Y = 350;

const C_WHITE = 0xFFFFFF;
const C_LABEL = 0xB4B4B4;
const C_CYAN = 0x38E1F2;
const C_AMBER = 0xF7B733;
const C_SALMON = 0xF47C7C;
const C_GREEN = 0x8DF07A;
const C_BATTERY = 0x00EEFF;
const C_BATTERY_TRACK = 0x0A3238;
const C_RED = 0xFF1220;
const C_RED_TRACK = 0x3A0A0E;
const C_SLEEP = 0x9A9A9A;

const MIDDLE = Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER;
const LEFT = Graphics.TEXT_JUSTIFY_LEFT | Graphics.TEXT_JUSTIFY_VCENTER;

// Montre réveillée : onUpdate passe chaque seconde. Montre en veille : une fois par minute.
class FaceView extends WatchUi.WatchFace {

    private var _asleep as Boolean = false;
    private var _fonts as Dictionary<Number, Graphics.FontType> = {} as Dictionary<Number, Graphics.FontType>;

    private var _background as Graphics.BitmapReference?;
    private var _hour as Graphics.BitmapReference?;
    private var _minute as Graphics.BitmapReference?;
    private var _second as Graphics.BitmapReference?;
    private var _cap as Graphics.BitmapReference?;

    function initialize() {
        WatchFace.initialize();
    }

    function onLayout(dc as Graphics.Dc) as Void {
        _background = WatchUi.loadResource(Rez.Drawables.Background) as Graphics.BitmapReference;
        _hour = WatchUi.loadResource(Rez.Drawables.HandHour) as Graphics.BitmapReference;
        _minute = WatchUi.loadResource(Rez.Drawables.HandMinute) as Graphics.BitmapReference;
        _second = WatchUi.loadResource(Rez.Drawables.HandSecond) as Graphics.BitmapReference;
        _cap = WatchUi.loadResource(Rez.Drawables.HandCap) as Graphics.BitmapReference;
    }

    function onEnterSleep() as Void {
        _asleep = true;
        WatchUi.requestUpdate();
    }

    function onExitSleep() as Void {
        _asleep = false;
        WatchUi.requestUpdate();
    }

    function onUpdate(dc as Graphics.Dc) as Void {
        var clock = System.getClockTime();
        var settings = System.getDeviceSettings();
        dc.setAntiAlias(true);

        // Écran toujours allumé d'un AMOLED : presque tout doit rester noir.
        var burnIn = (settings has :requiresBurnInProtection) && settings.requiresBurnInProtection;
        if (_asleep && burnIn) {
            drawSleep(dc, clock);
            return;
        }

        var background = _background;
        if (background != null) {
            dc.drawBitmap(0, 0, background);
        } else {
            dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);
            dc.clear();
        }

        drawBattery(dc);
        drawMeasures(dc, settings);
        drawDate(dc);

        drawHand(dc, _hour, Dial.hourAngle(clock.hour, clock.min));
        // En veille sans protection, l'écran ne bouge qu'une fois par minute : pas de trotteuse.
        drawHand(dc, _minute, Dial.minuteAngle(clock.min, _asleep ? 0 : clock.sec));
        if (!_asleep) {
            drawHand(dc, _second, Dial.secondAngle(clock.sec));
        }
        drawHand(dc, _cap, 0.0);
    }

    // --- Les éléments du cadran ---

    // L'arc du haut se remplit avec la batterie, et son pourcentage s'écrit dessous. Rouge quand elle est basse.
    private function drawBattery(dc as Graphics.Dc) as Void {
        var level = System.getSystemStats().battery;
        var low = level <= BATTERY_LOW;
        var color = low ? C_RED : C_BATTERY;

        drawArc(dc, BATTERY_SPAN, low ? C_RED_TRACK : C_BATTERY_TRACK);
        drawArc(dc, Dial.sweep(Dial.progress(level, 100), BATTERY_SPAN), color);

        // Une petite pile au trait, puis le pourcentage ; les deux centrés ensemble.
        var label = level.format("%d") + "%";
        var f = font(19, false);
        var x = CENTER - (17 + 3 + 6 + dc.getTextWidthInPixels(label, f)) / 2;
        dc.setColor(color, Graphics.COLOR_TRANSPARENT);
        dc.setPenWidth(2);
        dc.drawRoundedRectangle(x, BATTERY_Y - 5, 17, 11, 3);
        dc.setPenWidth(1);
        dc.fillRectangle(x + 18, BATTERY_Y - 2, 2, 5);
        dc.drawText(x + 26, BATTERY_Y, f, label, LEFT);
    }

    // Les `open` premiers degrés de l'arc de batterie, bouts arrondis.
    private function drawArc(dc as Graphics.Dc, open as Number, color as Number) as Void {
        if (open <= 0) {
            return;
        }
        var from = Dial.polar(CENTER, CENTER, BATTERY_R, BATTERY_FROM * Math.PI / 180.0);
        var to = Dial.polar(CENTER, CENTER, BATTERY_R, (BATTERY_FROM + open) * Math.PI / 180.0);
        dc.setColor(color, Graphics.COLOR_TRANSPARENT);
        dc.setPenWidth(BATTERY_PEN);
        dc.drawArc(CENTER, CENTER, BATTERY_R, Graphics.ARC_CLOCKWISE, Dial.arcDegrees(BATTERY_FROM), Dial.arcDegrees(BATTERY_FROM + open));
        dc.setPenWidth(1);
        dc.fillCircle(from[0], from[1], BATTERY_PEN / 2);
        dc.fillCircle(to[0], to[1], BATTERY_PEN / 2);
    }

    // Les cinq mesures. Leurs pictogrammes et les filets qui les séparent sont dans le fond.
    private function drawMeasures(dc as Graphics.Dc, settings as System.DeviceSettings) as Void {
        var info = ActivityMonitor.getInfo();
        var miles = settings.distanceUnits == System.UNIT_STATUTE;

        text(dc, TOP_LEFT_X, TOP_VALUE_Y, 26, Dial.distanceLabel(info.distance, miles), C_CYAN);
        text(dc, TOP_LEFT_X, TOP_UNIT_Y, 16, miles ? "mi" : "km", C_LABEL);
        text(dc, TOP_RIGHT_X, TOP_VALUE_Y, 26, Dial.thousandsLabel(info.calories), C_AMBER);
        text(dc, TOP_RIGHT_X, TOP_UNIT_Y, 16, "kcal", C_LABEL);

        text(dc, HEART_X, BOTTOM_VALUE_Y, 24, Dial.numberLabel(heartRate()), C_SALMON);
        text(dc, HEART_X, BOTTOM_UNIT_Y, 15, "bpm", C_LABEL);
        text(dc, STRESS_X, BOTTOM_VALUE_Y, 24, Dial.numberLabel((info has :stressScore) ? info.stressScore : null), C_CYAN);
        text(dc, STRESS_X, BOTTOM_UNIT_Y, 15, "stress", C_LABEL);
        text(dc, TEMPERATURE_X, BOTTOM_VALUE_Y, 24, Dial.temperatureLabel(temperature(), settings.temperatureUnits == System.UNIT_STATUTE), C_GREEN);
    }

    // La date en bas : le jour en maigre, le quantième en gras.
    private function drawDate(dc as Graphics.Dc) as Void {
        var today = Time.Gregorian.info(Time.now(), Time.FORMAT_SHORT);
        var day = Dial.dayLabel(today.day_of_week as Number) + " ";
        var number = today.day.toString();
        var dayWidth = dc.getTextWidthInPixels(day, font(19, false));
        var x = CENTER - (dayWidth + dc.getTextWidthInPixels(number, font(21, true))) / 2;
        dc.setColor(C_WHITE, Graphics.COLOR_TRANSPARENT);
        dc.drawText(x, DATE_Y, font(19, false), day, LEFT);
        dc.drawText(x + dayWidth, DATE_Y, font(21, true), number, LEFT);
    }

    // Une aiguille : son image pointe vers midi et son axe est au centre de l'image.
    private function drawHand(dc as Graphics.Dc, bitmap as Graphics.BitmapReference?, angle as Float) as Void {
        if (bitmap == null) {
            return;
        }
        var turn = new Graphics.AffineTransform();
        turn.rotate(angle);
        turn.translate(-bitmap.getWidth() / 2.0, -bitmap.getHeight() / 2.0);
        dc.drawBitmap2(CENTER, CENTER, bitmap, { :transform => turn, :filterMode => Graphics.FILTER_MODE_BILINEAR });
    }

    // La veille : douze repères et deux aiguilles au trait, en gris, décalés à chaque minute.
    private function drawSleep(dc as Graphics.Dc, clock as System.ClockTime) as Void {
        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);
        dc.clear();
        var shift = Dial.burnInShift(clock.min);
        var cx = CENTER + shift[0];
        var cy = CENTER + shift[1];
        dc.setColor(C_SLEEP, Graphics.COLOR_TRANSPARENT);
        dc.setPenWidth(2);
        for (var i = 0; i < 12; i++) {
            var angle = i * Math.PI / 6.0;
            var from = Dial.polar(cx, cy, 170, angle);
            var to = Dial.polar(cx, cy, 192, angle);
            dc.drawLine(from[0], from[1], to[0], to[1]);
        }
        drawSleepHand(dc, cx, cy, Dial.hourAngle(clock.hour, clock.min), 53, 98);
        drawSleepHand(dc, cx, cy, Dial.minuteAngle(clock.min, 0), 63, 152);
        dc.drawCircle(cx, cy, 8);
        dc.setPenWidth(1);
    }

    // Une aiguille au trait, comme son image : une tige jusqu'à `bar`, puis une gélule jusqu'à `length`.
    private function drawSleepHand(dc as Graphics.Dc, cx as Number, cy as Number, angle as Float, bar as Number, length as Number) as Void {
        var half = 5;
        var from = Dial.polar(cx, cy, 9, angle);
        var to = Dial.polar(cx, cy, bar, angle);
        dc.drawLine(from[0], from[1], to[0], to[1]);

        // La gélule : un demi-tour autour de chacun de ses deux centres, par pas d'un huitième de tour.
        var tip = Dial.polar(cx, cy, length - half, angle);
        var base = Dial.polar(cx, cy, bar + half, angle);
        var points = [] as Array<[Number, Number]>;
        for (var i = 0; i <= 4; i++) {
            points.add(Dial.polar(tip[0], tip[1], half, angle + (i - 2) * Math.PI / 4));
        }
        for (var i = 0; i <= 4; i++) {
            points.add(Dial.polar(base[0], base[1], half, angle + (i + 2) * Math.PI / 4));
        }
        for (var i = 0; i < points.size(); i++) {
            var a = points[i];
            var b = points[(i + 1) % points.size()];
            dc.drawLine(a[0], a[1], b[0], b[1]);
        }
    }

    // --- Les données ---

    // La fréquence en direct si la montre la donne, sinon la dernière mesure enregistrée.
    private function heartRate() as Number? {
        var info = Activity.getActivityInfo();
        var bpm = info != null ? info.currentHeartRate : null;
        if (bpm == null && (ActivityMonitor has :getHeartRateHistory)) {
            var sample = ActivityMonitor.getHeartRateHistory(1, true).next();
            if (sample != null && sample.heartRate != ActivityMonitor.INVALID_HR_SAMPLE) {
                bpm = sample.heartRate;
            }
        }
        return bpm;
    }

    // La température extérieure vient de la météo que le téléphone envoie à la montre, en Celsius.
    private function temperature() as Numeric? {
        var conditions = Weather.getCurrentConditions();
        return conditions != null ? conditions.temperature : null;
    }

    // --- Les outils de dessin ---

    private function font(size as Number, bold as Boolean) as Graphics.FontType {
        var key = size * 2 + (bold ? 1 : 0);
        var f = _fonts[key];
        if (f == null) {
            var faces = (bold ? ["RobotoCondensedBold", "RobotoRegular"] : ["RobotoRegular", "RobotoCondensedRegular"]) as Array<String>;
            f = Graphics.getVectorFont({ :face => faces, :size => size });
            if (f == null) {
                f = size >= 22 ? Graphics.FONT_TINY : Graphics.FONT_XTINY;
            }
            _fonts[key] = f;
        }
        return f;
    }

    private function text(dc as Graphics.Dc, x as Number, y as Number, size as Number, s as String, color as Number) as Void {
        dc.setColor(color, Graphics.COLOR_TRANSPARENT);
        dc.drawText(x, y, font(size, false), s, MIDDLE);
    }
}
