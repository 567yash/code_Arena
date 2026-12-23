import os
import unittest
from services.python_runner import run_python, RunnerUnavailable, StudentRuntimeError, StudentTimeout

def require_runtime(test):
    try:
        return run_python('print("CodeArena")')
    except RunnerUnavailable as exc:
        test.skipTest(str(exc))

class ExecutionTests(unittest.TestCase):
    def test_standard_outputs_and_stdin(self):
        require_runtime(self)
        self.assertEqual(run_python('print("Hello CodeArena")').strip(),'Hello CodeArena')
        self.assertEqual(run_python('print(10 + 20)').strip(),'30')
        self.assertEqual(run_python('a, b = map(int, input().split())\nprint(a + b)','10 20').strip(),'30')
    def test_reference_solution_passes_all_five_cases(self):
        require_runtime(self)
        source='a, b = map(int, input().split())\nprint(a + b)'
        inputs=[('2 3','5'),('10 20','30'),('-4 9','5'),('0 0','0'),('100000 234567','334567')]
        self.assertTrue(all(run_python(source,stdin).strip()==expected for stdin,expected in inputs))
    def test_wrong_solution_is_not_accepted_by_reference_cases(self):
        require_runtime(self)
        source='a, b = map(int, input().split())\nprint(a - b)'
        self.assertFalse(all(run_python(source,stdin).strip()==expected for stdin,expected in [('2 3','5'),('10 20','30'),('-4 9','5'),('0 0','0'),('100000 234567','334567')]))
    def test_syntax_and_runtime_errors_are_reported(self):
        require_runtime(self)
        with self.assertRaises(StudentRuntimeError):run_python('print(')
        with self.assertRaises(StudentRuntimeError):run_python('raise ValueError("example")')
    def test_infinite_loop_and_excess_output_are_limited(self):
        require_runtime(self)
        with self.assertRaises(StudentTimeout):run_python('while True: pass',timeout_seconds=1)
        with self.assertRaises(StudentTimeout):run_python('print("x" * 100000)')
    def test_browser_worker_uses_pyodide_and_actual_self_test(self):
        path=os.path.join(os.path.dirname(__file__),'..','static','js','python-worker.js')
        with open(path,encoding='utf-8') as source:worker=source.read()
        self.assertIn('loadPyodide',worker)
        self.assertIn("print(a + b)",worker)
        self.assertIn("result.output.trim() !== '30'",worker)

