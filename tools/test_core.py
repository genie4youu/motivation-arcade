"""arcade_core 시험. 실행: python -B tools/test_core.py"""

from datetime import datetime, timedelta
import math
from pathlib import Path
import random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import arcade_core as core
from toybox import Thing, ToyBox

PLAN = core.Plan(40_000_000)  # 예시 금액
WED = datetime(2026, 12, 16)


class PayTest(unittest.TestCase):
    def test_weekdays(self):
        self.assertEqual([core.weekdays_in_year(y) for y in (2024, 2026, 2027)], [262, 261, 261])

    def test_day_fills_for_exactly_nine_hours(self):
        for clock, expected in (((8, 29), 0), ((8, 30), 0), ((11, 30), 1 / 3), ((13, 0), 0.5), ((17, 29), 539 / 540),
                                ((17, 30), 1), ((18, 0), 1), ((23, 59), 1)):
            with self.subTest(clock=clock):
                self.assertAlmostEqual(PLAN.progress(WED.replace(hour=clock[0], minute=clock[1])), expected)

    def test_overtime_pays_nothing(self):
        full = PLAN.earned(WED.replace(hour=17, minute=30))
        self.assertEqual(full, 153_256)
        self.assertEqual(PLAN.earned(WED.replace(hour=23, minute=59)), full)

    def test_weekend_is_empty(self):
        for day in (19, 20):
            self.assertEqual(PLAN.progress(datetime(2026, 12, day, 14)), 0)

    def test_one_coin_every_five_seconds(self):
        begin = WED.replace(hour=8, minute=30)
        for second in range(core.WORK_SECONDS + 1):
            due = core.coins_due(PLAN.progress(begin + timedelta(seconds=second)))
            self.assertEqual(due, second // 5)
        self.assertEqual(due, 6480)

    def test_pile_rises_one_slot_at_a_time_and_ends_full(self):
        levels = [core.slots_filled(coins) for coins in range(core.COIN_TOTAL + 1)]
        self.assertTrue(all(b - a in (0, 1) for a, b in zip(levels, levels[1:])))
        self.assertEqual((levels[0], levels[40], levels[-1]), (0, 40, core.SLOT_COUNT))

    def test_inputs(self):
        for text in ("4000", "4,000만", "4000만원", "40000000", "40,000,000원"):
            self.assertEqual(core.parse_salary(text), 40_000_000, text)
        for text in ("", "0", "-100", "많이", "만"):
            self.assertRaises(ValueError, core.parse_salary, text)
        self.assertEqual([core.parse_start(t) for t in ("9", "09:00", "8:30", "15:00")], [540, 540, 510, 900])
        for text in ("", "15:01", "9:60", "아홉시", "25:00"):
            self.assertRaises(ValueError, core.parse_start, text)


class PileTest(unittest.TestCase):
    def test_slots_stay_inside_and_rise(self):
        slots = core.pile_slots(260, 336, 32, 22)
        self.assertEqual(len(slots), core.SLOT_COUNT)
        self.assertEqual(slots, core.pile_slots(260, 336, 32, 22))
        for slot in slots:
            self.assertTrue(6.3 <= slot.x <= 253.7 and 7.6 <= slot.y <= 325.1, slot)
        rows = [slot.row for slot in slots]
        self.assertEqual(rows, sorted(rows))
        self.assertGreater(max(slot.y for slot in slots), 310)


class ClawTest(unittest.TestCase):
    def test_grip_is_weaker_off_center_and_when_buried(self):
        self.assertEqual([core.grip(offset, 10) for offset in (0, -3, 5, -8, 8.1)], [0.65, 0.65, 0.28, 0.28, 0])
        self.assertEqual(core.grip(0, 10, buried=True), 0.325)
        self.assertEqual([core.grip(offset, 10, ball=True) for offset in (0, 5, 9)], [0.9, 0.6, 0])

    def test_success_is_about_half_and_better_near_the_hole(self):
        rng = random.Random(4)

        def rate(lift, distance=None, tries=20_000):
            return sum(core.fate(lift, rng.random() if distance is None else distance, rng) is None
                       for _ in range(tries)) / tries
        self.assertAlmostEqual(rate(0.65), 0.50, delta=0.02)
        self.assertAlmostEqual(rate(0.28), 0.22, delta=0.02)
        self.assertGreater(rate(0.65, 0.0), rate(0.65, 1.0) + 0.2)


class CollectionTest(unittest.TestCase):
    def test_every_group_has_seven_common_four_rare_one_legend(self):
        self.assertEqual(len(core.TOYS), 12 * len(core.GROUPS))
        self.assertEqual(len(set(core.TOYS.values())), len(core.TOYS))
        for group in core.GROUPS.values():
            self.assertEqual([core.GRADE_OF[kind] for kind in group], [0] * 7 + [1] * 4 + [2])

    def test_new_toys_are_different_and_missing_ones_come_more_often(self):
        rng, owned = random.Random(2), {kind: 1 for kind in list(core.TOYS)[:60]}
        seen = []
        for _ in range(3000):
            toys = core.pick_toys(3, ["bear", "duck"], owned, rng)
            self.assertEqual(len({*toys, "bear", "duck"}), 5)
            seen += toys
        weights = [sum(core.GRADE_WEIGHT[core.GRADE_OF[kind]] for kind in kinds) for kinds in (set(core.TOYS) - set(owned), owned)]
        expected = core.NEW_SHARE + (1 - core.NEW_SHARE) * weights[0] / sum(weights)
        self.assertAlmostEqual(sum(kind not in owned for kind in seen) / len(seen), expected, delta=0.02)
        self.assertEqual(set(seen), set(core.TOYS) - {"bear", "duck"})


PENS = ((0, 60), (99, 159))


class ToyBoxTest(unittest.TestCase):
    def pile(self, seed):
        rng, box = random.Random(seed), ToyBox(PENS, 222, 100)
        kinds = [("toy", pen) for pen in (0, 1) for _ in range(5)] + [("ball", pen) for pen in (0, 1) for _ in range(6)]
        rng.shuffle(kinds)
        for index, (kind, pen) in enumerate(kinds):
            half = (7.5, 7.5) if kind == "ball" else (rng.uniform(13, 16), rng.uniform(12, 16))
            box.add(Thing(kind, rng.uniform(PENS[pen][0] + 16, PENS[pen][1] - 16), 100 - index * 14, *half, pen=pen))
        box.settle()
        return box

    def test_pile_settles_inside_without_sinking_into_each_other(self):
        for seed in range(20):
            box = self.pile(seed)
            self.assertFalse(box.awake, seed)
            for index, one in enumerate(box.things):
                left, right = PENS[one.pen]
                self.assertTrue(left < one.x - one.radius * 0.9 and one.x + one.radius * 0.9 < right, (seed, one))
                self.assertLessEqual(one.y + one.half_height, 222.01)
                for other in box.things[index + 1:]:
                    gap = math.hypot(one.x - other.x, one.y - other.y)
                    self.assertGreater(gap, 0.8 * (one.radius + other.radius), (seed, one, other))
            for pen in (0, 1):
                top = min(thing.y - thing.radius for thing in box.things if thing.pen == pen)
                self.assertTrue(222 - 125 < top < 222 - 50, (seed, pen, 222 - top))

    def test_toy_dropped_over_the_hole_slides_back_to_its_pen(self):
        for pen, x in ((0, 78), (1, 81)):
            box, toy = ToyBox(PENS, 222, 100), Thing("bear", x, 45, 15, 15, pen=pen)
            box.add(toy)
            xs = [x]
            while box.run(1 / 60):
                xs.append(toy.x)
            self.assertLess(max(abs(a - b) for a, b in zip(xs, xs[1:])), 6)
            self.assertTrue(PENS[pen][0] < toy.x - 13 and toy.x + 13 < PENS[pen][1], toy)

    def test_shaking_brings_buried_things_up(self):
        rng, risen, buried = random.Random(5), 0, 0
        for seed in range(30):
            box = self.pile(seed)
            deep = [thing for thing in box.things if box.is_buried(thing) and thing.y > 190]
            box.shake(rng)
            box.settle(10)
            self.assertFalse(box.awake or box.paths, seed)
            for thing in box.things:
                left, right = PENS[thing.pen]
                self.assertTrue(left - 0.1 < thing.x - thing.side and thing.x + thing.side < right + 0.1, (seed, thing))
                self.assertLessEqual(thing.y + thing.half_height, 222.01)
            buried += len(deep)
            risen += sum(thing.y < 180 for thing in deep)
        self.assertGreater(risen / buried, 0.7, (risen, buried))

    def test_claw_meets_the_topmost_thing_and_the_pile_falls_in(self):
        box = ToyBox(((0, 30),), 100, 60)
        toy, ball = Thing("bear", 15, 80, 14, 14), Thing("ball", 15, 50, 7, 7)
        box.add(toy), box.add(ball)
        box.settle()
        self.assertIs(box.top_at(ball.x), ball)
        self.assertTrue(box.is_buried(toy))
        self.assertFalse(box.is_buried(ball))
        box.remove(ball)
        self.assertTrue(box.run(0.1))
        box.settle()
        self.assertIs(box.top_at(15), toy)
        self.assertFalse(box.is_buried(toy) or box.run(0.1))
        self.assertIsNone(box.top_at(90))


if __name__ == "__main__":
    unittest.main()
