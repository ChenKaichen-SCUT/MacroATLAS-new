#!/usr/bin/env python3
"""Four-way exact checks using the same temporary .trace file for each solver."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from run_experiments import ROOT, execute
from rq1_exact_smt import ExactEncoding, evaluate_witness, maximum_retention, parse_task
import z3


PINNED = """one sig Until0 extends Until {}
fact { root = Until0 }
fact { Until0.l = x0 }
fact { Until0.r = x1 }"""
REPAIR = """one sig Until0 extends Until {}
fact { root = Until0 }
fact { x0 in childrenAndSelfOf[root] }
fact { x1 in childrenAndSelfOf[root] }
fact { maxsome[2] subDAG[root] & (Until0->x0) }"""
SHARED = PINNED.replace('root = Until0', 'root = Until9') + """
one sig Until9 extends Until {}
fact { Until9.l = Until0 }
fact { Until9.r = Until0 }"""

# Expected SAT values are (number of retained pairs, minimum reachable size).
# A None entry requires a proof of bounded infeasibility.
CASES = [
    ('now', '0,1::0', '1,0::0', 'U', 3, 1, PINNED, (0, 3)),
    ('never', '1,0::0', '', 'U', 3, 1, PINNED, None),
    ('gap', '1,0;0,0;0,1::1', '', 'U', 3, 1, PINNED, None),
    ('future', '1,0;1,0;0,1::1\n0,1::0', '0,0;0,1::1\n1,0::0', 'U', 3, 1, PINNED, (0, 3)),
    ('small-size', '1,0;0,1::1\n0,1::0', '1,0::0', 'U', 2, 1, PINNED, None),
    ('small-binary', '1,0;0,1::1\n0,1::0', '1,0::0', 'U', 3, 0, PINNED, None),
    ('wrap', '0,1;1,0::0\n0,0;1,0;0,1::1', '0,1;1,0::1\n1,0::0', 'U,X', 4, 1,
     PINNED.replace('root = Until0', 'root = X0') + '\none sig X0 extends X {}\nfact { X0.l = Until0 }', (0, 4)),
    ('shared', '1,0;0,1::1', '1,0::0', 'U', 4, 2, SHARED, (0, 4)),
    ('shared-bound', '1,0;0,1::1', '1,0::0', 'U', 4, 1, SHARED, None),
    ('partial', '0,0;1,1::1\n0,1::0', '1,0;0,1::1\n1,0::0', 'X,U', 4, 1,
     REPAIR.replace('Until0->x0', 'Until0->x0 + Until0->x1'), (1, 4)),
    # At B=5 the larger formula U(x0,X(!(x1))) retains the scored edge.
    ('zero', '0,0::0\n0,1;0,0::0', '1,1::0', '!,X,U', 4, 1, REPAIR, (0, 4)),
    ('priority', '0,0::0\n0,1;0,0::0', '1,1::0', '!,X,U', 5, 1, REPAIR, (1, 5)),
]


def smt(task, evidence=None):
    for kept in range(maximum_retention(task), -1, -1):
        for size in range(1, task.B + 1):
            enc = ExactEncoding(task, size, kept)
            enc.solver.set(timeout=30000)
            if evidence is not None:
                name=f"keep-{kept}-size-{size}.smt2"
                (evidence/name).write_text(enc.solver.to_smt2())
            status = enc.solver.check()
            if evidence is not None:
                with (evidence/"smt.jsonl").open("a") as log:
                    print(json.dumps(dict(model=name,status=str(status))),file=log)
            if status == z3.unknown:
                raise RuntimeError(enc.solver.reason_unknown())
            if status == z3.sat:
                witness = enc.witness(enc.solver.model())
                if not evaluate_witness(task, witness) or witness['size'] != size or witness.get('keptEdges', 0) != kept:
                    raise AssertionError(witness)
                return kept, size
    return None


def jvm(mode, path, size, binaries):
    folder = path.parent / mode
    cp = os.pathsep.join([str(ROOT/'target/test-classes'), str(ROOT/'target/classes'),
                          str(ROOT/'lib/AlloyMax-1.0.3.jar'), (ROOT/'target/runtime-classpath.txt').read_text().strip()])
    command = ['java', '-Djava.library.path=' + str(ROOT/'lib'), '-cp', cp,
               'cmu.s3d.ltl.macro.search.Rq1TinyMain', '--file', str(path), '--mode', mode,
               '--B', str(size), '--b', str(binaries), '--output', str(folder)]
    state, _ = execute(command, folder, 90)
    if state != 'OK':
        raise RuntimeError((mode, state, (folder/'stderr.txt').read_text()[-2000:]))
    data = json.loads((folder/'result.json').read_text())
    if mode != 'oracle' and data['solverMode'] != {'macro': 'MACRO', 'atlas-b': 'ATLAS_B'}[mode]:
        raise AssertionError(data)
    if data['status'] == 'UNSAT':
        return None
    if data['status'] != 'SAT' or data['verification'] != ('REFERENCE_EXHAUSTIVE' if mode == 'oracle' else 'PASSED'):
        raise AssertionError(data)
    return data['objectivePrimary'], data['objectiveSecondary']


def main():
    if os.name != 'posix' or z3.get_version_string() != '4.14.1':
        raise SystemExit('Use Linux with the pinned Z3 4.14.1 and run sh scripts/build.sh first.')
    for name, pos, neg, ops, size, binaries, facts, expected in CASES:
        from contextlib import nullcontext
        root = os.environ.get("ROUND2_UNTIL")
        if root:
            (Path(root)/name).mkdir(parents=True)
        with (nullcontext(Path(root)/name) if root else TemporaryDirectory(prefix='macro-until-')) as temp:
            path = Path(temp)/'input.trace'
            path.write_text(f'{pos}\n---\n{neg}\n---\n{ops}\n---\n[{size-2}]\n---\n\n---\n{facts}\n')
            assert facts.strip()
            task = parse_task(path, size, binaries, 'named')
            values = {'z3': smt(task,path.parent if root else None)}
            for mode in ('oracle', 'atlas-b', 'macro'):
                values[mode] = jvm(mode, path, size, binaries)
            if any(value != expected for value in values.values()):
                raise AssertionError((name, expected, values))
            print(name, 'B=', size, 'b=', binaries, expected or 'UNSAT', flush=True)
    print(f'PASS {len(CASES)} cases with Z3, ordered DAG enumeration, ATLAS-B and MacroATLAS')


if __name__ == '__main__':
    main()
