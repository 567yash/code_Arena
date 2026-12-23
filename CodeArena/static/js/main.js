const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content || '';
window.CodeArena = { csrfToken };

document.querySelector('[data-sidebar-toggle]')?.addEventListener('click', () => {
  document.querySelector('#app-sidebar')?.classList.toggle('open');
});
document.addEventListener('click', (event) => {
  const sidebar = document.querySelector('#app-sidebar');
  if (sidebar?.classList.contains('open') && !event.target.closest('#app-sidebar') && !event.target.closest('[data-sidebar-toggle]')) sidebar.classList.remove('open');
});
document.querySelectorAll('[data-toggle-password]').forEach((button) => button.addEventListener('click', () => {
  const input = document.getElementById(button.dataset.togglePassword);
  if (!input) return;
  input.type = input.type === 'password' ? 'text' : 'password';
  button.textContent = input.type === 'password' ? 'Show' : 'Hide';
}));
const password = document.querySelector('#password');
password?.addEventListener('input', () => {
  const bar = document.querySelector('#password-strength');
  const label = document.querySelector('#strength-label');
  if (!bar || !label) return;
  const value = password.value;
  let score = Math.min(4, (value.length >= 10) + (value.length >= 14) + /[A-Z]/.test(value) + /[0-9\W]/.test(value));
  bar.style.width = `${score * 25}%`;
  bar.style.background = ['#ef4444','#f97316','#eab308','#22c55e','#10b981'][score];
  label.textContent = ['Use more characters','Getting there','Fair strength','Good strength','Strong password'][score];
});
setTimeout(() => document.querySelectorAll('.toast-card').forEach((toast) => {
  toast.style.transition = 'opacity .3s,transform .3s';
  toast.style.opacity = '0';
  toast.style.transform = 'translateY(-5px)';
  setTimeout(() => toast.remove(), 350);
}), 4500);
