"""Strong Until regression tests with a direct, ordered first-witness oracle."""

import csv
import itertools
import sys
import unittest
from dataclasses import replace
from pathlib import Path

import z3

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rq1_exact_smt import ExactEncoding, Task, Trace, TINY_CUSTOM_TEXT, evaluate_witness, parse_task

DATA = Path(__file__).resolve().parents[2] / 'datasets'


def witness_at(trace, start, left, right):
    for i in trace.future(start):
        if right[i]:
            return True
        if not left[i]:
            return False
    return False


def first_solution(task, kept=0):
    for size in range(1, task.B + 1):
        encoding = ExactEncoding(task, size, kept)
        status = encoding.solver.check()
        if status == z3.unknown:
            raise AssertionError(encoding.solver.reason_unknown())
        if status == z3.sat:
            witness = encoding.witness(encoding.solver.model())
            if not evaluate_witness(task, witness):
                raise AssertionError(witness)
            return witness
    return None


class StrongUntil(unittest.TestCase):
    def test_one_loop_cut_is_exact_at_every_position(self):
        valuations = list(itertools.product([False, True], repeat=2))
        pos, neg, expected = [], [], {}
        for length in range(1, 4):
            for states in itertools.product(valuations, repeat=length):
                for loop in range(length):
                    trace = Trace(states, loop)
                    left, right = zip(*states)
                    expected[trace] = [witness_at(trace, i, left, right) for i in range(length)]
                    (pos if expected[trace][0] else neg).append(trace)
        self.assertEqual(228, len(expected))
        task = Task(tuple(pos), tuple(neg), ('U',), 2, 3, 1, 'plain', '', '')
        enc = ExactEncoding(task, 3)
        enc.solver.add(enc.kind_is(0, 'x0'), enc.kind_is(1, 'x1'), enc.kind_is(2, 'U'),
                       enc.left[2] == 0, enc.right[2] == 1)
        self.assertEqual(z3.sat, enc.solver.check())
        witness = enc.witness(enc.solver.model())
        self.assertTrue(evaluate_witness(task, witness))
        self.assertEqual(1, witness['binaryNodes'])
        # Even a single wrong noninitial bit must be impossible.
        enc.solver.add(z3.Or([enc.values[t][2][p] != bit
                              for t, trace in enumerate(task.traces)
                              for p, bit in enumerate(expected[trace])]))
        self.assertEqual(z3.unsat, enc.solver.check())
        self.assertFalse(evaluate_witness(replace(task, b=0), witness))
        witness['nodes'][2].update(left=1, right=0)
        self.assertFalse(evaluate_witness(task, witness))

    def test_nested_shared_until_and_wraparound(self):
        # X((x0 U x1) U (x0 U x1)) observes the successor of position 0.
        a = ((False, True), (True, False))
        task = Task((Trace(a, 0),), (Trace(a, 1),), ('X', 'U'), 2, 5, 2, 'plain', '', '')
        enc = ExactEncoding(task, 5)
        for i, label in enumerate(['x0', 'x1', 'U', 'U', 'X']):
            enc.solver.add(enc.kind_is(i, label))
        enc.solver.add(enc.left[2] == 0, enc.right[2] == 1, enc.left[3] == 2,
                       enc.right[3] == 2, enc.left[4] == 3)
        self.assertEqual(z3.sat, enc.solver.check())
        witness = enc.witness(enc.solver.model())
        self.assertTrue(evaluate_witness(task, witness))
        self.assertEqual(2, witness['binaryNodes'])
        self.assertFalse(evaluate_witness(replace(task, b=1), witness))
        self.assertFalse(evaluate_witness(replace(task, positive=(Trace(a, 1),)), witness))

    def test_exact_minimum_both_budgets_and_template_restrictions(self):
        p, q, empty = (True, False), (False, True), (False, False)
        task = Task((Trace((q,), 0), Trace((p, q), 1)),
                    (Trace((p,), 0), Trace((empty, q), 1)), ('U',), 2, 3, 1, 'named',
                    'one sig Until0 extends Until {} fact { root = Until0 } fact { Until0.l = x0 } fact { Until0.r = x1 }', '')
        self.assertIsNone(first_solution(replace(task, B=2)))
        self.assertIsNone(first_solution(replace(task, b=0)))
        self.assertEqual(3, first_solution(task)['size'])
        for family in ('tiny_nnf', 'tiny_cnf', 'tiny_dnf', 'tiny_global_prop'):
            custom = replace(task, category=family, custom=TINY_CUSTOM_TEXT[family], operators=('U','!','&','|','G'))
            self.assertEqual(family == 'tiny_nnf', first_solution(custom) is not None)

    def test_repair_must_descend_when_all_kept_is_infeasible(self):
        task = Task((Trace(((False, True),), 0),), (Trace(((True, False),), 0),),
                    ('U', 'F'), 2, 4, 1, 'tiny_repair', TINY_CUSTOM_TEXT['tiny_repair'], '')
        self.assertIsNone(first_solution(task, 1))
        witness = first_solution(task, 0)
        self.assertEqual((0, 4), (witness['keptEdges'], witness['size']))
        self.assertIn('U', [n['label'] for n in witness['nodes']])

    def test_optional_robot_names_are_outside_the_reachable_cost(self):
        # Reuse the original constraint block with a smaller, synthetic sample.
        raw = (DATA/'original/robot/RRtrace/order2.trace').read_text().split('---')[5].strip()
        example = lambda bits: Trace((tuple(map(bool, bits)),), 0)
        task = Task((example([0, 1, 1]),), (example([0, 0, 1]), example([0, 1, 0])),
                    ('!', 'G', 'F', '&', 'U'), 3, 3, 1, 'repair', raw, '')
        self.assertIsNone(first_solution(task, 1))
        witness = first_solution(task)
        self.assertEqual((0, 3), (witness['keptEdges'], witness['size']))
        self.assertIn('x1', witness['namedNodes'])
        self.assertNotIn('F0', witness['namedNodes'])

    def test_named_until_facts_fail_closed(self):
        raw = ('one sig Until0 extends Until {} fact { root = Until0 } '
               'fact { Until0.l = x0 } fact { Until0.r = x1 }')
        task = Task((Trace(((False, True),), 0),), (), ('U',), 2, 3, 1, 'named', raw, '')
        witness = first_solution(task)
        self.assertEqual(2, witness['namedNodes']['Until0'])
        for invalid in (raw + ' fact { some Until }', raw.replace('Until0', 'And0'),
                        raw.replace('Until0.l', 'Until0.r.r'), raw.replace('root', 'ro ot')):
            with self.assertRaises(ValueError):
                ExactEncoding(replace(task, custom=invalid), 3)
        with self.assertRaises(ValueError):
            ExactEncoding(replace(task, operators=('&',)), 3)
        witness['nodes'][2].pop('right')
        self.assertFalse(evaluate_witness(task, witness))

    def test_original_alphabets_read_only(self):
        with (DATA/'benchmark/manifest.csv').open() as handle:
            rows = list(csv.DictReader(handle))
        enabled = 0
        for row in rows:
            path = DATA/'original'/row['task']
            original = parse_task(path, int(row['B']), int(row['b']), row['category'])
            self.assertEqual(row['original_sha256'], original.source_sha256)
            enabled += 'U' in original.operators
            if row['task'] == '5to10Traces/0154.trace':
                adapted = parse_task(DATA/'benchmark'/row['task'], original.B, original.b, original.category)
                self.assertIn('U',original.operators)
                self.assertNotIn('U',adapted.operators)
        self.assertEqual((623, 525), (len(rows), enabled))


if __name__ == '__main__':
    unittest.main()
