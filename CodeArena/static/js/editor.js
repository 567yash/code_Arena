import { createArenaRunner } from './arenaInterpreter.js';

const root = document.querySelector('#coding-workspace');
if (root) initialize();

async function initialize() {
  const problemId = root.dataset.problemId;
  const textarea = document.querySelector('#code-editor');
  const host = document.querySelector('#codemirror-host');
  const wrap = document.querySelector('#code-editor-wrap');
  const saveState = document.querySelector('#save-state');
  let view = null;
  let saveTimer = null;
  let seconds = Number(root.dataset.seconds || 0);
  const timerNode = document.querySelector('#challenge-timer');
  const outputTabButtons = [...document.querySelectorAll('[data-output-tab]')];
  const outputViews = [...document.querySelectorAll('[data-output-view]')];
  const serverBadge = document.querySelector('#interpreter-status');
  const workerStatus = document.querySelector('#worker-status');
  const runButton = document.querySelector('[data-run-code]');
  const submitButton = document.querySelector('[data-submit-code]');
  const csrf = window.CodeArena?.csrfToken || '';
  const runner = createArenaRunner(({ ready, message }) => {
    workerStatus.textContent = ready ? message : message.slice(0, 95);
    workerStatus.style.color = ready ? '#59d6a2' : '#d2a655';
  });
  let brainGameId = null;

  const getCode = () => view ? view.state.doc.toString() : textarea.value;
  const setCode = (value) => {
    if (view) view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: value } });
    else textarea.value = value;
  };
  const switchOutput = (name) => {
    outputTabButtons.forEach((button) => button.classList.toggle('selected', button.dataset.outputTab === name));
    outputViews.forEach((item) => item.classList.toggle('selected', item.dataset.outputView === name));
  };
  outputTabButtons.forEach((button) => button.addEventListener('click', () => switchOutput(button.dataset.outputTab)));

  try {
    const [{ EditorState, indentUnit }, { EditorView, keymap, lineNumbers, highlightActiveLine, highlightActiveLineGutter, drawSelection, rectangularSelection, crosshairCursor, highlightSpecialChars }, { defaultKeymap, history, historyKeymap, indentWithTab }, { bracketMatching, indentOnInput }, { python }, { oneDark }] = await Promise.all([
      import('https://esm.sh/@codemirror/state@6.5.2'),
      import('https://esm.sh/@codemirror/view@6.36.5'),
      import('https://esm.sh/@codemirror/commands@6.8.1'),
      import('https://esm.sh/@codemirror/language@6.11.0'),
      import('https://esm.sh/@codemirror/lang-python@6.2.1'),
      import('https://esm.sh/@codemirror/theme-one-dark@6.1.2'),
    ]);
    const updateDraft = EditorView.updateListener.of((update) => { if (update.docChanged) scheduleSave(); });
    const state = EditorState.create({ doc: textarea.value, extensions: [
      lineNumbers(), highlightActiveLine(), highlightActiveLineGutter(), highlightSpecialChars(), drawSelection(), rectangularSelection(), crosshairCursor(),
      history(), indentOnInput(), bracketMatching(), python(), oneDark, EditorView.lineWrapping, indentUnit.of('    '),
      keymap.of([indentWithTab, ...defaultKeymap, ...historyKeymap]), updateDraft,
      EditorView.theme({ '&': { height: '100%', fontSize: '13px', backgroundColor: '#0c111a' }, '.cm-content': { fontFamily: "'JetBrains Mono', monospace", caretColor: '#c5aaff' }, '.cm-gutters': { backgroundColor: '#0c111a', border: 'none', color: '#526078' }, '.cm-activeLine': { backgroundColor: '#141c29' }, '.cm-activeLineGutter': { backgroundColor: '#141c29' } }),
    ] });
    view = new EditorView({ state, parent: host });
    textarea.style.display = 'none';
  } catch (error) {
    host.style.display = 'none';
    textarea.style.display = 'block';
    document.querySelector('#editor-fallback-note').style.display = 'block';
    textarea.addEventListener('input', scheduleSave);
  }

  function scheduleSave() {
    saveState.textContent = 'Saving draft…';
    clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      try {
        const response = await fetch(`/api/draft/${problemId}`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf }, body: JSON.stringify({ code: getCode() }) });
        saveState.textContent = response.ok ? 'Draft saved' : 'Draft not saved';
      } catch (_) { saveState.textContent = 'Draft not saved'; }
    }, 650);
  }

  const updateTimer = () => {
    const mins = Math.floor(seconds / 60).toString().padStart(2, '0');
    const secs = Math.max(0, seconds % 60).toString().padStart(2, '0');
    timerNode.querySelector('b').textContent = `${mins}:${secs}`;
    if (seconds <= 0) timerNode.classList.add('expired'); else timerNode.classList.remove('expired');
  };
  updateTimer();
  const clock = setInterval(() => { if (seconds > 0) seconds -= 1; updateTimer(); }, 1000);
  const pauseOnLeave = () => {
    const body = JSON.stringify({});
    fetch(`/api/timer/${problemId}/pause`, { method: 'POST', keepalive: true, headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf }, body }).catch(() => {});
    clearInterval(clock);
    runner.close();
  };
  window.addEventListener('pagehide', pauseOnLeave, { once: true });

  const showOutput = (text, error = false) => {
    const output = document.querySelector('[data-output-view="output"]');
    output.replaceChildren();
    const pre = document.createElement('pre'); pre.className = `output-block${error ? ' output-error' : ''}`; pre.textContent = text || (error ? 'Program ended without output.' : '(no output)'); output.append(pre);
  };
  const renderTests = (data) => {
    const target = document.querySelector('[data-output-view="tests"]');
    target.replaceChildren();
    const hiddenPassed = data.passed - (data.results || []).filter((r) => r.visible && r.passed).length;
    const hiddenTotal = data.total - (data.results || []).filter((r) => r.visible).length;
    const banner = document.createElement('div');
    banner.className = data.accepted ? 'test-result' : 'test-result';
    banner.innerHTML = `<b class="${data.accepted ? '' : 'fail'}">${data.accepted ? '✓ ACCEPTED' : '↻ NOT YET'}</b><span>${data.passed}/${data.total} test cases passed${hiddenTotal ? ` · ${hiddenPassed}/${hiddenTotal} hidden passed` : ''}</span>`;
    target.append(banner);
    (data.results || []).filter((r) => r.visible).forEach((r) => {
      const row = document.createElement('div'); row.className = 'test-result';
      const status = document.createElement('b'); status.className = r.passed ? '' : 'fail'; status.textContent = r.passed ? '✓ PUBLIC CASE' : '× PUBLIC CASE';
      const detail = document.createElement('div');
      [['INPUT', r.input], ['EXPECTED', r.expected], ['ACTUAL', r.actual]].forEach(([label, value]) => {
        const title = document.createElement('div'); title.style.cssText = 'color:#708199;margin-top:4px'; title.textContent = label;
        const pre = document.createElement('pre'); pre.textContent = value ?? '(not available)'; detail.append(title, pre);
      });
      row.append(status, detail); target.append(row);
    });
    document.querySelector('#test-count').textContent = `${data.passed}/${data.total}`;
  };
  const backendRun = async (code, input) => {
    const response = await fetch(`/api/run/${problemId}`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf }, body: JSON.stringify({ code, stdin: input }) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Official evaluator unavailable.');
    return data;
  };

  runButton.addEventListener('click', async () => {
    const code = getCode();
    const input = document.querySelector('#custom-input').value;
    runButton.disabled = true; runButton.innerHTML = '<span>◌</span> Running…';
    switchOutput('custom');
    const customPanel = document.querySelector('[data-output-view="custom"]'); customPanel.replaceChildren();
    const custom = document.createElement('pre'); custom.className = 'output-block'; custom.textContent = input || '(no custom input)'; customPanel.append(custom);
    let localError = null;
    try {
      const local = await runner.run(code, input);
      showOutput(local.output, !local.ok);
      if (local.error) localError = local.error;
    } catch (error) { localError = error.message; showOutput(error.message, true); }
    try {
      const judged = await backendRun(code, input);
      renderTests(judged);
      if (judged.output !== undefined) showOutput(judged.output);
      switchOutput('tests');
    } catch (error) {
      const target = document.querySelector('[data-output-view="tests"]'); target.replaceChildren();
      const line = document.createElement('div'); line.className = 'output-error output-block'; line.textContent = `Official test evaluation unavailable: ${error.message}${localError ? `\nBrowser run: ${localError}` : ''}`; target.append(line);
      switchOutput(localError ? 'output' : 'tests');
    } finally { runButton.disabled = false; runButton.innerHTML = '<span>▷</span> Run code'; }
  });

  submitButton.addEventListener('click', async () => {
    const code = getCode();
    submitButton.disabled = true; submitButton.innerHTML = '<span>◌</span> Evaluating…';
    switchOutput('tests');
    try {
      const response = await fetch(`/api/submit/${problemId}`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf }, body: JSON.stringify({ code }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'The submission could not be evaluated.');
      renderTests(data);
      const target = document.querySelector('[data-output-view="tests"]');
      const result = document.createElement('div'); result.className = `submission-banner ${data.accepted ? 'accepted' : 'wrong_answer'}`;
      result.textContent = data.accepted ? `Challenge successfully completed · ${data.passed}/${data.total} passed · +${data.xp_awarded} XP` : `Wrong answer. Try again · ${data.passed}/${data.total} passed · Attempt ${data.attempt}`;
      target.prepend(result);
      if (data.accepted && Number(problemId) < 30) {
        const next = document.createElement('a'); next.className = 'next-level-link'; next.href = `/learn/${Number(problemId) + 1}`; next.textContent = 'Next level →'; target.append(next);
      }
      if (data.brain_game_id) { brainGameId = data.brain_game_id; openBrainGame(brainGameId); }
    } catch (error) {
      const target = document.querySelector('[data-output-view="tests"]'); target.replaceChildren();
      const message = document.createElement('div'); message.className = 'output-error output-block'; message.textContent = error.message; target.append(message);
    } finally { submitButton.disabled = false; submitButton.innerHTML = '<span>↗</span> Submit solution'; }
  });

  document.querySelector('[data-reset-editor]')?.addEventListener('click', () => {
    if (window.confirm('Replace this draft with the starter code?')) { setCode(root.dataset.starter || ''); scheduleSave(); }
  });
  document.querySelector('[data-fullscreen]')?.addEventListener('click', () => {
    if (!document.fullscreenElement) wrap.requestFullscreen?.(); else document.exitFullscreen?.();
  });
  document.querySelector('[data-retry-interpreter]')?.addEventListener('click', async () => {
    runner.retry(); serverBadge.classList.remove('ready'); serverBadge.classList.add('unavailable'); serverBadge.querySelector('span').textContent = 'Checking WASI…';
    try {
      const response = await fetch('/api/interpreter/self-test'); const data = await response.json();
      if (!response.ok) throw new Error(data.error || 'Self-test failed.');
      serverBadge.classList.remove('unavailable'); serverBadge.classList.add('ready'); serverBadge.querySelector('span').textContent = 'Python Ready';
    } catch (error) { serverBadge.querySelector('span').textContent = error.message.slice(0, 70); }
  });
  document.addEventListener('keydown', (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') { event.preventDefault(); runButton.click(); }
  });

  async function openBrainGame(id) {
    try {
      const response = await fetch(`/api/brain-game/${id}`); const data = await response.json();
      if (!response.ok) return;
      document.querySelector('#brain-question').textContent = data.question;
      const form = document.querySelector('#brain-options'); form.replaceChildren();
      data.options.forEach((option) => {
        const label = document.createElement('label'); label.className = 'brain-option';
        const radio = document.createElement('input'); radio.type = 'radio'; radio.name = 'brain-option'; radio.value = option.id; radio.required = true;
        const text = document.createElement('span'); text.textContent = option.option_text;
        label.append(radio, text); form.append(label);
      });
      const button = document.createElement('button'); button.className = 'btn btn-primary'; button.textContent = 'Submit answer'; form.append(button);
      form.onsubmit = async (event) => {
        event.preventDefault();
        const optionId = form.querySelector('input:checked')?.value;
        if (!optionId) return;
        const answer = await fetch(`/api/brain-game/${id}/answer`, { method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify({option_id:Number(optionId)}) });
        const result = await answer.json();
        if (!answer.ok) { document.querySelector('#brain-answer-result').textContent = result.error; return; }
        document.querySelector('#brain-answer-result').textContent = result.correct ? `${result.explanation} +${result.bonus_xp} XP · +${result.bonus_seconds} seconds.` : result.explanation;
        if (result.correct) { seconds += result.bonus_seconds; updateTimer(); }
        [...form.elements].forEach((el) => { el.disabled = true; });
      };
      document.querySelector('#brain-answer-result').textContent = '';
      document.querySelector('#brain-modal').showModal();
    } catch (_) {}
  }
  document.querySelector('[data-close-brain]')?.addEventListener('click', () => document.querySelector('#brain-modal').close());
}
