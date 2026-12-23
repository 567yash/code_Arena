/* A browser-only Pyodide worker for practice. Its result never awards XP. */
let pyodideInstance = null;
let browserReady = false;

async function initialize() {
  try {
    importScripts('https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.js');
    pyodideInstance = await loadPyodide({ indexURL: 'https://cdn.jsdelivr.net/pyodide/v314.0.8/full/' });
    const result = await execute('a, b = map(int, input().split())\nprint(a + b)', '10 20');
    if (result.output.trim() !== '30') throw new Error('The Python self-test did not print 30.');
    // Worker execution has no DOM or authenticated application API surface.
    try { self.fetch = undefined; self.WebSocket = undefined; self.XMLHttpRequest = undefined; self.importScripts = undefined; } catch (_) {}
    browserReady = true;
    postMessage({ type: 'ready', version: pyodideInstance.version, selfTest: result.output });
  } catch (error) {
    postMessage({ type: 'unavailable', error: String(error?.message || error).slice(0, 300) });
  }
}

async function execute(code, input) {
  pyodideInstance.globals.set('__arena_code', code);
  pyodideInstance.globals.set('__arena_input', input);
  await pyodideInstance.runPythonAsync(`
import io as __arena_io, sys as __arena_sys, traceback as __arena_traceback
__arena_old_out, __arena_old_err, __arena_old_in = __arena_sys.stdout, __arena_sys.stderr, __arena_sys.stdin
__arena_out, __arena_err = __arena_io.StringIO(), __arena_io.StringIO()
__arena_sys.stdout, __arena_sys.stderr = __arena_out, __arena_err
__arena_sys.stdin = __arena_io.StringIO(__arena_input)
try:
    exec(compile(__arena_code, '<codearena>', 'exec'), {'__name__': '__main__'})
except BaseException:
    __arena_traceback.print_exc(file=__arena_err)
finally:
    __arena_sys.stdout, __arena_sys.stderr, __arena_sys.stdin = __arena_old_out, __arena_old_err, __arena_old_in
`);
  const output = pyodideInstance.globals.get('__arena_out').getvalue();
  const error = pyodideInstance.globals.get('__arena_err').getvalue();
  pyodideInstance.globals.delete('__arena_code');
  pyodideInstance.globals.delete('__arena_input');
  if ((output + error).length > 65536) throw new Error('Output exceeded 64 KB.');
  return { output, error };
}

onmessage = async ({ data }) => {
  if (data?.type !== 'run') return;
  if (!browserReady) { postMessage({ type: 'result', id: data.id, ok: false, error: 'Browser Python is not ready.' }); return; }
  try {
    const result = await execute(String(data.code || ''), String(data.input || ''));
    postMessage({ type: 'result', id: data.id, ok: !result.error, output: result.output, error: result.error });
  } catch (error) {
    postMessage({ type: 'result', id: data.id, ok: false, error: String(error?.message || error).slice(0, 4000) });
  }
};

initialize();

