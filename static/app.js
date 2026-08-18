const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];
let route = "";
let role = "general";

const escapeHtml = (value) => String(value).replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));

function markdown(text) {
  let html = escapeHtml(text);
  html = html.replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^&gt; (.+)$/gm, '<blockquote>$1</blockquote>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\[(\d+)\]/g, '<sup>[$1]</sup>')
    .replace(/^\d+\. (.+)$/gm, '<li>$1</li>')
    .replace(/^- (.+)$/gm, '<li>$1</li>')
    .replace(/(?:<li>.*<\/li>\n?)+/g, match => `<ol>${match}</ol>`)
    .replace(/\n\n/g, '</p><p>');
  return `<p>${html}</p>`.replace(/<p>\s*<(h[23]|blockquote|ol)/g, '<$1').replace(/<\/(h[23]|blockquote|ol)>\s*<\/p>/g, '</$1>');
}

async function refreshHealth() {
  try {
    const data = await fetch('/api/health').then(r => r.json());
    $('#system-status').classList.add('ok');
    $('#system-status span').textContent = data.llm_mode === 'evidence-template' ? '本地证据模式' : '模型已连接';
    $('#doc-count').textContent = data.documents;
  } catch {
    $('#system-status span').textContent = '服务不可用';
  }
}

$$('.route').forEach(button => button.addEventListener('click', () => {
  $$('.route').forEach(item => item.classList.remove('active'));
  button.classList.add('active');
  route = button.dataset.route;
  role = button.dataset.role;
  $('#route-hint').textContent = route ? `${button.querySelector('b').textContent.toUpperCase()} · 指定模块` : 'AUTO · 自动调度';
}));

$$('.suggestions button').forEach(button => button.addEventListener('click', () => {
  $('#query').value = button.textContent;
  $('#query').focus();
}));

$('#query-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const submit = $('.submit');
  submit.disabled = true;
  submit.querySelector('span').textContent = '检索证据中';
  try {
    const response = await fetch('/api/query', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({query: $('#query').value, user_role: role, route: route || null})
    });
    if (!response.ok) throw new Error(await response.text());
    renderResult(await response.json());
  } catch (error) {
    alert(`请求失败：${error.message}`);
  } finally {
    submit.disabled = false;
    submit.querySelector('span').textContent = '开始分析';
  }
});

function renderResult(data) {
  $('#result').classList.remove('hidden');
  $('#result-title').textContent = data.route_label;
  $('#answer').innerHTML = markdown(data.answer);
  $('#confidence').className = `confidence ${data.confidence}`;
  $('#confidence').textContent = `${data.confidence.toUpperCase()} CONFIDENCE`;
  $('#timing').textContent = `${data.timings_ms.total.toFixed(0)} MS`;
  const notice = $('#uncertainty');
  notice.classList.toggle('hidden', !data.uncertainty_notice);
  notice.textContent = data.uncertainty_notice || '';
  $('#citations').innerHTML = data.citations.length ? data.citations.map(c => `
    <div class="citation">
      <div class="citation-label"><span>SOURCE ${String(c.index).padStart(2,'0')}</span><span>${(c.score*100).toFixed(0)}%</span></div>
      <h4>${escapeHtml(c.title)}</h4>
      <p>${escapeHtml(c.locator || c.excerpt.slice(0,100))}</p>
      ${c.source_url ? `<a href="${escapeHtml(c.source_url)}" target="_blank" rel="noreferrer">核验官方来源 ↗</a>` : ''}
      <div class="scorebar"><i style="width:${Math.min(100,c.score*100)}%"></i></div>
    </div>`).join('') : '<p>没有证据达到准入门槛。</p>';
  $('#debug').textContent = JSON.stringify({request_id:data.request_id, ...data.debug, timings_ms:data.timings_ms}, null, 2);
  $('#result').scrollIntoView({behavior:'smooth', block:'start'});
}

const dialog = $('#upload-dialog');
$('#upload-trigger').addEventListener('click', () => dialog.showModal());
$('#file').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file) return;
  const status = $('#upload-status');
  status.textContent = `正在解析并分块：${file.name}`;
  const form = new FormData(); form.append('file', file);
  try {
    const response = await fetch('/api/ingest/file', {method:'POST', body:form});
    if (!response.ok) throw new Error((await response.json()).detail || '导入失败');
    const data = await response.json();
    status.textContent = `已导入 ${data.title}，生成 ${data.chunks} 个知识块。`;
    await refreshHealth();
  } catch (error) { status.textContent = `导入失败：${error.message}`; }
  event.target.value = '';
});

refreshHealth();
