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

button.addEventListener('click', () => {
  if (rolling) return;
  rolling = true;
  button.disabled = true;
  dice.classList.add('rolling');
  result.textContent = '滚动中...';

  let ticks = 0;
  const timer = setInterval(() => {
    showFace(Math.floor(Math.random() * 6) + 1);
    ticks++;

    if (ticks >= 12) {
      clearInterval(timer);
      const final = Math.floor(Math.random() * 6) + 1;
      showFace(final);
      dice.classList.remove('rolling');
      result.textContent = '掷出了 ' + final + ' 点';
      button.disabled = false;
      rolling = false;
    }
  }, 80);
});

// 页面打开时先显示一个随机点数
showFace(Math.floor(Math.random() * 6) + 1);
