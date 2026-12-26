/* CodeArena — default gaming avatar selection modal */
(function () {
  var csrfToken = '';
  try {
    csrfToken = (window.CodeArena && window.CodeArena.csrfToken) || (document.querySelector('meta[name="csrf-token"]') || {}).content || '';
  } catch (e) {
    csrfToken = '';
  }

  var modal = document.getElementById('codearena-avatar-modal');
  if (!modal) return;

  var panel = modal.querySelector('.avatar-panel');
  var options = modal.querySelectorAll('[data-avatar-option]');
  var saveBtn = modal.querySelector('[data-avatar-save]');
  var cancelBtn = modal.querySelector('[data-avatar-cancel]');
  var closeBtn = modal.querySelector('[data-avatar-close]');
  var currentAvatar = '';

  function setSelected(name) {
    currentAvatar = name;
    saveBtn.disabled = !name;
    options.forEach(function (option) {
      var active = option.dataset.avatar === name;
      option.classList.toggle('avatar-selected', active);
      option.setAttribute('aria-checked', active ? 'true' : 'false');
    });
  }

  function openModal(triggerAvatar) {
    setSelected(triggerAvatar || currentAvatar || options[0] && options[0].dataset.avatar || '');
    modal.classList.remove('hidden');
    modal.setAttribute('aria-hidden', 'false');
    panel.focus();
    document.body.style.overflow = 'hidden';
  }

  function closeModal() {
    modal.classList.add('hidden');
    modal.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  }

  options.forEach(function (option) {
    option.addEventListener('click', function () {
      setSelected(option.dataset.avatar);
    });
    option.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        setSelected(option.dataset.avatar);
      }
    });
  });

  saveBtn.addEventListener('click', function () {
    if (!currentAvatar) return;
    saveBtn.disabled = true;
    saveBtn.textContent = 'Saving…';
    fetch('/profile/avatar', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-CSRFToken': csrfToken
      },
      body: JSON.stringify({ avatar: currentAvatar })
    }).then(function (response) {
      return response.json().then(function (data) { return { ok: response.ok, data: data }; });
    }).then(function (result) {
      if (!result.ok || !result.data.ok) {
        throw new Error(result.data.error || 'Could not save avatar.');
      }
      document.querySelectorAll('img[data-owner="me"]').forEach(function (img) {
        img.src = result.data.url;
      });
      closeModal();
    }).catch(function (error) {
      alert(error.message || 'Avatar save failed.');
      saveBtn.disabled = false;
      saveBtn.textContent = 'Save avatar';
    });
  });

  cancelBtn.addEventListener('click', closeModal);
  closeBtn.addEventListener('click', closeModal);
  modal.addEventListener('click', function (event) {
    if (event.target === modal || event.target.classList.contains('avatar-backdrop')) closeModal();
  });
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') closeModal();
  });

  document.addEventListener('click', function (event) {
    var trigger = event.target.closest('[data-avatar-picker]');
    if (!trigger) return;
    event.preventDefault();
    var img = trigger.querySelector('img') || trigger;
    var name = img.dataset.avatar || '';
    if (!name) {
      var match = (img.getAttribute('src') || '').match(/([^\/]+)\.svg$/);
      name = match ? match[1] : '';
    }
    openModal(name);
  });
})();
