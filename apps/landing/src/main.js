const button = document.querySelector('#copy');
const commands = document.querySelector('#commands');
const status = document.querySelector('#copy-status');

if (button && commands && status && navigator.clipboard?.writeText) {
  button.hidden = false;
  button.addEventListener('click', async () => {
    status.textContent = '';
    try {
      await navigator.clipboard.writeText(commands.textContent.trim());
      status.textContent = '命令已复制。';
    } catch {
      status.textContent = '无法复制，请手动选中命令。';
    }
  });
}
