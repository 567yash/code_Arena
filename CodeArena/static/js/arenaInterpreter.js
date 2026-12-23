/* Small worker bridge shared by learning and battle workspaces. */
export function createArenaRunner(onStatus = () => {}) {
  let worker = null;
  let ready = false;
  let sequence = 0;
  const pending = new Map();
  const start = () => {
    worker?.terminate();
    ready = false;
    worker = new Worker('/static/js/python-worker.js');
    worker.onmessage = ({ data }) => {
      if (data.type === 'ready') { ready = true; onStatus({ ready: true, message: `Pyodide ${data.version} ready · self-test passed` }); }
      if (data.type === 'unavailable') { ready = false; onStatus({ ready: false, message: data.error }); }
      if (data.type === 'result') {
        const item = pending.get(data.id);
        if (!item) return;
        clearTimeout(item.timer); pending.delete(data.id); item.resolve(data);
      }
    };
    worker.onerror = (error) => onStatus({ ready: false, message: error.message || 'Worker initialization failed.' });
    onStatus({ ready: false, message: 'Loading Pyodide in an isolated worker…' });
  };
  start();
  return {
    run(code, input = '', timeout = 6000) {
      if (!ready) return Promise.reject(new Error('Browser Python is still initializing or unavailable.'));
      const id = ++sequence;
      return new Promise((resolve, reject) => {
        const timer = setTimeout(() => {
          pending.delete(id);
          start();
          reject(new Error('Browser run timed out. The worker was restarted.'));
        }, timeout);
        pending.set(id, { resolve, reject, timer });
        worker.postMessage({ type: 'run', id, code, input });
      });
    },
    retry: start,
    isReady: () => ready,
    close: () => worker?.terminate(),
  };
}
