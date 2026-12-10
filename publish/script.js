// 每个点数对应亮起的网格位置（1-9，5 为中心）
const faces = {
  1: [5],
  2: [1, 9],
  3: [1, 5, 9],
  4: [1, 3, 7, 9],
  5: [1, 3, 5, 7, 9],
  6: [1, 3, 4, 6, 7, 9]
};

const dice = document.getElementById('dice');
const result = document.getElementById('result');
const button = document.getElementById('rollBtn');
const historyList = document.getElementById('historyList');
const statsList = document.getElementById('statsList');
const pips = dice.querySelectorAll('.pip');

let rolling = false;

// 线上分享链接需要在子请求里带上 sharecode，否则会被网关拦截
const shareCode = new URLSearchParams(window.location.search).get('sharecode');
function apiUrl(path) {
  return shareCode ? path + '?sharecode=' + encodeURIComponent(shareCode) : path;
}

function showFace(value) {
  const active = faces[value];
  pips.forEach((pip) => {
    pip.classList.toggle('on', active.includes(Number(pip.dataset.pos)));
  });
}

// 把服务端返回的 UTC 时间转成本地时间显示
function formatTime(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  const pad = (n) => String(n).padStart(2, '0');
  return date.getFullYear() + '-' + pad(date.getMonth() + 1) + '-' + pad(date.getDate()) +
    ' ' + pad(date.getHours()) + ':' + pad(date.getMinutes()) + ':' + pad(date.getSeconds());
}

// 从服务端掷骰：结果由服务端生成并入库，前端只负责显示
async function rollFromServer() {
  const response = await fetch(apiUrl('/api/roll'), { cache: 'no-store' });
  if (!response.ok) {
    throw new Error('服务端返回 ' + response.status);
  }
  const data = await response.json();
  const value = data.value;
  if (!Number.isInteger(value) || value < 1 || value > 6) {
    throw new Error('服务端返回了无效点数');
  }
  return value;
}

// 读取最近 10 条历史记录
async function loadHistory() {
  try {
    const response = await fetch(apiUrl('/api/history'), { cache: 'no-store' });
    if (!response.ok) return;
    const data = await response.json();
    const items = Array.isArray(data.items) ? data.items : [];

    historyList.replaceChildren();

    if (items.length === 0) {
      const li = document.createElement('li');
      li.className = 'empty';
      li.textContent = '暂无记录';
      historyList.appendChild(li);
      return;
    }

    items.forEach((item) => {
      const li = document.createElement('li');

      const value = document.createElement('span');
      value.className = 'roll-value';
      value.textContent = item.value + ' 点';

      const time = document.createElement('span');
      time.className = 'roll-time';
      time.textContent = formatTime(item.created_at);

      li.append(value, time);
      historyList.appendChild(li);
    });
  } catch (error) {
    // 历史加载失败不影响掷骰功能
  }
}

// 读取每分钟自动统计记录
async function loadStats() {
  try {
    const response = await fetch(apiUrl('/api/stats'), { cache: 'no-store' });
    if (!response.ok) return;
    const data = await response.json();
    const items = Array.isArray(data.items) ? data.items : [];

    statsList.replaceChildren();

    if (items.length === 0) {
      const li = document.createElement('li');
      li.className = 'empty';
      li.textContent = '暂无统计（每分钟自动更新）';
      statsList.appendChild(li);
      return;
    }

    items.forEach((item) => {
      const li = document.createElement('li');

      const time = document.createElement('span');
      time.className = 'roll-time';
      time.textContent = formatTime(item.stat_at);

      const count = document.createElement('span');
      count.className = 'roll-count';
      count.textContent = item.roll_count + ' 次';

      li.append(time, count);
      statsList.appendChild(li);
    });
  } catch (error) {
    // 统计加载失败不影响掷骰功能
  }
}

button.addEventListener('click', async () => {
  if (rolling) return;
  rolling = true;
  button.disabled = true;
  dice.classList.add('rolling');
  result.textContent = '滚动中...';

  // 动画期间只是视觉滚动，不产生最终结果
  let tick = 0;
  const spinner = setInterval(() => {
    tick = (tick % 6) + 1;
    showFace(tick);
  }, 80);

  try {
    const value = await rollFromServer();
    clearInterval(spinner);
    showFace(value);
    result.textContent = '掷出了 ' + value + ' 点';
    await loadHistory();
    await loadStats();
  } catch (error) {
    clearInterval(spinner);
    result.textContent = '请求失败：' + error.message;
  } finally {
    dice.classList.remove('rolling');
    button.disabled = false;
    rolling = false;
  }
});

// 页面打开时从服务端取一个点数显示，并加载历史和统计
rollFromServer().then(loadHistory).catch(() => loadHistory());
loadStats();
// 统计每分钟才更新一次，前端每 30 秒自动刷新显示
setInterval(loadStats, 30000);
