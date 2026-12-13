import Toybox.Lang;
import Toybox.Math;
import Toybox.Test;

// Tests des calculs du cadran.
// À lancer depuis VS Code avec « Monkey C: Run Tests ».
(:test)
module DialTests {

    function near(actual as Float, expected as Float) as Boolean {
        var gap = actual - expected;
        return gap < 0.0001 && gap > -0.0001;
    }

    (:test)
    function hourHandFollowsMinutes(logger as Logger) as Boolean {
        Test.assert(near(Dial.hourAngle(0, 0), 0.0));
        Test.assert(near(Dial.hourAngle(3, 0), Math.PI / 2));
        Test.assert(near(Dial.hourAngle(15, 0), Math.PI / 2));
        Test.assert(near(Dial.hourAngle(6, 30), Math.PI * 13 / 12));
        Test.assert(near(Dial.hourAngle(12, 0), 0.0));
        return true;
    }

    (:test)
    function minuteHandFollowsSeconds(logger as Logger) as Boolean {
        Test.assert(near(Dial.minuteAngle(0, 0), 0.0));
        Test.assert(near(Dial.minuteAngle(15, 0), Math.PI / 2));
        Test.assert(near(Dial.minuteAngle(30, 30), Math.PI * 61 / 60));
        Test.assert(near(Dial.secondAngle(45), Math.PI * 3 / 2));
        return true;
    }

    (:test)
    function polarStartsAtNoonAndTurnsClockwise(logger as Logger) as Boolean {
        var top = Dial.polar(208, 208, 100, 0.0);
        Test.assertEqual(top[0], 208);
        Test.assertEqual(top[1], 108);
        var right = Dial.polar(208, 208, 100, Dial.secondAngle(15));
        Test.assertEqual(right[0], 308);
        Test.assertEqual(right[1], 208);
        var bottom = Dial.polar(208, 208, 100, Dial.secondAngle(30));
        Test.assertEqual(bottom[0], 208);
        Test.assertEqual(bottom[1], 308);
        return true;
    }

    (:test)
    function arcDegreesTurnTheOtherWay(logger as Logger) as Boolean {
        Test.assertEqual(Dial.arcDegrees(0), 90);
        Test.assertEqual(Dial.arcDegrees(90), 0);
        Test.assertEqual(Dial.arcDegrees(180), 270);
        Test.assertEqual(Dial.arcDegrees(-27), 117);
        Test.assertEqual(Dial.arcDegrees(27), 63);
        Test.assertEqual(Dial.arcDegrees(359), 91);
        Test.assertEqual(Dial.arcDegrees(495), 315);
        return true;
    }

    (:test)
    function progressStaysBetweenZeroAndOne(logger as Logger) as Boolean {
        Test.assertEqual(Dial.progress(null, 10000), 0.0);
        Test.assertEqual(Dial.progress(500, null), 0.0);
        Test.assertEqual(Dial.progress(500, 0), 0.0);
        Test.assertEqual(Dial.progress(0, 10000), 0.0);
        Test.assertEqual(Dial.progress(2500, 10000), 0.25);
        Test.assertEqual(Dial.progress(10000, 10000), 1.0);
        Test.assertEqual(Dial.progress(14000, 10000), 1.0);
        Test.assertEqual(Dial.progress(50.0, 100), 0.5);
        return true;
    }

    (:test)
    function sweepFollowsProgress(logger as Logger) as Boolean {
        Test.assertEqual(Dial.sweep(0.0, 54), 0);
        Test.assertEqual(Dial.sweep(0.5, 54), 27);
        Test.assertEqual(Dial.sweep(1.0, 54), 54);
        return true;
    }

    (:test)
    function dayInFrench(logger as Logger) as Boolean {
        Test.assertEqual(Dial.dayLabel(1), "DIM");
        Test.assertEqual(Dial.dayLabel(4), "MER");
        Test.assertEqual(Dial.dayLabel(7), "SAM");
        return true;
    }

    (:test)
    function distanceInKilometersOrMiles(logger as Logger) as Boolean {
        Test.assertEqual(Dial.distanceLabel(null, false), "--");
        Test.assertEqual(Dial.distanceLabel(0, false), "0.000");
        Test.assertEqual(Dial.distanceLabel(832000, false), "8.320");
        Test.assertEqual(Dial.distanceLabel(1200540, false), "12.005");
        Test.assertEqual(Dial.distanceLabel(10425000, false), "104.2");
        Test.assertEqual(Dial.distanceLabel(1609344, true), "10.000");
        return true;
    }

    (:test)
    function temperatureInCelsiusOrFahrenheit(logger as Logger) as Boolean {
        Test.assertEqual(Dial.temperatureLabel(null, false), "--");
        Test.assertEqual(Dial.temperatureLabel(14, false), "14°C");
        Test.assertEqual(Dial.temperatureLabel(-3.6, false), "-4°C");
        Test.assertEqual(Dial.temperatureLabel(20, true), "68°F");
        Test.assertEqual(Dial.temperatureLabel(0, true), "32°F");
        return true;
    }

    (:test)
    function thousandsTakeADot(logger as Logger) as Boolean {
        Test.assertEqual(Dial.thousandsLabel(null), "--");
        Test.assertEqual(Dial.thousandsLabel(0), "0");
        Test.assertEqual(Dial.thousandsLabel(999), "999");
        Test.assertEqual(Dial.thousandsLabel(2480), "2.480");
        Test.assertEqual(Dial.thousandsLabel(12005), "12.005");
        return true;
    }

    (:test)
    function missingNumbersShowDashes(logger as Logger) as Boolean {
        Test.assertEqual(Dial.numberLabel(null), "--");
        Test.assertEqual(Dial.numberLabel(62), "62");
        return true;
    }

    (:test)
    function burnInShiftMovesEveryMinute(logger as Logger) as Boolean {
        var seen = {} as Dictionary<String, Boolean>;
        var previous = "";
        for (var minute = 0; minute < 60; minute++) {
            var shift = Dial.burnInShift(minute);
            Test.assert(shift[0] >= -Dial.SHIFT && shift[0] <= Dial.SHIFT);
            Test.assert(shift[1] >= -Dial.SHIFT && shift[1] <= Dial.SHIFT);
            var key = shift[0].toString() + "," + shift[1].toString();
            Test.assert(!key.equals(previous));
            previous = key;
            seen[key] = true;
        }
        Test.assertEqual(seen.size(), 9);
        return true;
    }
}
