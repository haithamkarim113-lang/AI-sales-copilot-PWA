// Original DOM bindings and addMessage are included by build.py.
const el = id => document.getElementById(id);
let epoch = 0, timer, active = false;
function reset() {
  epoch++;
  chatBox.replaceChildren();
  userInput.value = '';
  sendBtn.disabled = false;
}
function clearSession() {
  active = false;
  clearTimeout(timer);
  reset();
  loginForm.reset();
  userDisplay.textContent = '';
  loginScreen.style.display = 'flex';
  appContainer.style.display = 'none';
}
async function api(action, body = {}) {
  const r = await fetch('/api/' + action, {
    method: 'POST', credentials: 'same-origin', cache: 'no-store', redirect: 'error',
    headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)
  });
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
}
loginForm.onsubmit = async event => {
  event.preventDefault();
  if (loginSubmit.disabled) return;
  const email = el('login-email').value.trim();
  const password = el('login-password').value;
  clearSession();
  const session = epoch;
  loginError.style.display = 'none';
  loginSubmit.disabled = true;
  try {
    const data = await api('login', {email, password});
    if (session !== epoch) return;
    if (data.authorized !== true) throw new Error();
    active = true;
    timer = setTimeout(clearSession, 900000);
    userDisplay.textContent = email;
    loginScreen.style.display = 'none';
    appContainer.style.display = 'flex';
    addMessage('أهلاً بك يا فندم في لمعي | LAM3I.\nاسألني عن حالة البايبلاين، الصفقات المتأخرة، أداء فريق المبيعات، أو اطلب مني صياغة متابعة لأي عميل.', 'bot');
  } catch {
    loginError.textContent = 'تعذر تسجيل الدخول. تحقق من بياناتك وحاول مرة أخرى.';
    loginError.style.display = 'block';
  } finally { loginSubmit.disabled = false; }
};
el('logout').onclick = async () => {
  clearSession();
  loginSubmit.disabled = true;
  try { await api('logout'); }
  catch {
    loginError.textContent = 'تعذر تأكيد إنهاء الجلسة على الخادم.';
    loginError.style.display = 'block';
  } finally { loginSubmit.disabled = false; }
};
el('resetChat').onclick = () => {
  reset();
  addMessage('تم بدء جلسة جديدة يا فندم. كيف أساعدك في متابعة المبيعات الآن؟', 'bot');
};
async function send() {
  const message = userInput.value.trim();
  if (!active || !message || sendBtn.disabled) return;
  const session = epoch;
  addMessage(message, 'user');
  userInput.value = '';
  sendBtn.disabled = true;
  const pending = addMessage('لمعي يراجع البيانات...', 'bot');
  try {
    const {output} = await api('chat', {message});
    if (session === epoch) addMessage(output, 'bot');
  } catch (e) {
    if (session !== epoch) return;
    if (e.message === '401') clearSession();
    else addMessage('حدث خطأ أثناء الاتصال بالسيرفر. حاول مرة أخرى.', 'bot');
  } finally {
    pending.remove();
    if (session === epoch) { sendBtn.disabled = false; userInput.focus(); }
  }
}
userInput.maxLength = 500;
sendBtn.onclick = send;
userInput.onkeydown = e => { if (e.key === 'Enter' && !e.isComposing) send(); };
document.querySelectorAll('[data-question]').forEach(button => {
  button.onclick = () => { if (!sendBtn.disabled) { userInput.value = button.dataset.question; send(); } };
});
window.addEventListener('pagehide', clearSession);
clearSession();
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');
