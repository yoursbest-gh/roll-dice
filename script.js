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
const pips = dice.querySelectorAll('.pip');

let rolling = false;

function showFace(value) {
  const active = faces[value];
  pips.forEach((pip) => {
    pip.classList.toggle('on', active.includes(Number(pip.dataset.pos)));
  });
}

// 从服务端掷骰：结果由服务端生成，前端只负责显示
async function rollFromServer() {
  const response = await fetch('/api/roll', { cache: 'no-store' });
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
  } catch (error) {
    clearInterval(spinner);
    result.textContent = '请求失败：' + error.message;
  } finally {
    dice.classList.remove('rolling');
    button.disabled = false;
    rolling = false;
  }
});

// 页面打开时从服务端取一个点数显示，前端不自己生成
rollFromServer().then(showFace).catch(() => {});
